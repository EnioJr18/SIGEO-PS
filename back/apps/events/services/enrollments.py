from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.events.models import EventoSocial, Inscricao


CONFIRMADA = "confirmada"
PENDENTE = "pendente"
CANCELADA = "cancelada"


def pode_avaliar_inscricao(inscricao, *, agora=None):
    evento = inscricao.evento
    return (
        inscricao.status == CONFIRMADA
        and not evento.cancelado
        and evento.data_hora < (agora or timezone.now())
    )


def _validar_participante(participante):
    if not participante.is_authenticated or participante.role != "comum":
        raise PermissionDenied("Somente participantes podem gerenciar inscrições.")


def _obter_evento_bloqueado(evento_id):
    try:
        return EventoSocial.objects.select_for_update().get(pk=evento_id)
    except EventoSocial.DoesNotExist as exc:
        raise NotFound("Projeto não encontrado.") from exc


def _proximo_status(evento):
    confirmadas = Inscricao.objects.filter(
        evento=evento,
        status=CONFIRMADA,
    ).count()
    return PENDENTE if confirmadas >= evento.vagas else CONFIRMADA


@transaction.atomic
def inscrever_participante(*, evento_id, participante):
    """Create or reactivate an enrollment while serializing changes per event."""
    _validar_participante(participante)
    if not get_user_model().objects.select_for_update().get(pk=participante.pk).is_active:
        raise PermissionDenied("Conta desativada.")
    evento = _obter_evento_bloqueado(evento_id)

    if evento.organizador_id == participante.pk:
        raise ValidationError({"error": "Você não pode se inscrever no seu próprio evento."})
    if evento.cancelado:
        raise ValidationError({"detail": "Este projeto foi cancelado e não aceita inscrições."})
    if evento.data_hora <= timezone.now():
        raise ValidationError({"detail": "Este projeto já aconteceu e não aceita inscrições."})

    inscricao = Inscricao.objects.select_for_update().filter(
        evento=evento,
        participante=participante,
    ).first()

    if inscricao and inscricao.status != CANCELADA:
        raise ValidationError({"error": "Você já está inscrito neste evento."})

    novo_status = _proximo_status(evento)
    if inscricao:
        inscricao.status = novo_status
        inscricao.motivo_cancelamento = ""
        inscricao.save(update_fields=["status", "motivo_cancelamento"])
        return inscricao

    return Inscricao.objects.create(
        evento=evento,
        participante=participante,
        status=novo_status,
    )


@transaction.atomic
def cancelar_inscricao(*, evento_id, participante):
    """Cancel an enrollment and promote at most one oldest waitlisted participant."""
    _validar_participante(participante)
    if not get_user_model().objects.select_for_update().get(pk=participante.pk).is_active:
        raise PermissionDenied("Conta desativada.")
    evento = _obter_evento_bloqueado(evento_id)

    inscricao = Inscricao.objects.select_for_update().filter(
        evento=evento,
        participante=participante,
    ).first()
    if inscricao is None:
        raise NotFound("Inscrição não encontrada.")
    if inscricao.status == CANCELADA:
        raise ValidationError({"detail": "Esta inscrição já está cancelada."})

    era_confirmada = inscricao.status == CONFIRMADA
    inscricao.status = CANCELADA
    inscricao.motivo_cancelamento = "desistencia_participante"
    inscricao.save(update_fields=["status", "motivo_cancelamento"])

    promovida = None
    if era_confirmada:
        promovida = (
            Inscricao.objects.select_for_update()
            .filter(evento=evento, status=PENDENTE)
            .order_by("data_inscricao", "pk")
            .first()
        )
        if promovida:
            promovida.status = CONFIRMADA
            promovida.save(update_fields=["status"])

    return inscricao, promovida
