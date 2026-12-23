import hashlib
import json

from django.contrib.admin.models import LogEntry
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.users.services.privacy.requests import ClosureTransitionConflict
from apps.users.models import (
    ClosureCancellationAuthorization, ClosureCommunication, ClosureCommunicationEvent,
    ClosurePreparation, ClosureProjectCancellation,
    CustomUser, PrivacyRequest, PrivacyRequestEvent, UserPreference,
)


class ClosurePreparationConflict(APIException):
    status_code = 409
    default_detail = {"code": "closure_preparation_conflict", "detail": "A preparação mudou. Consulte a prévia novamente."}
    default_code = "closure_preparation_conflict"


def _can_contact_by_email(email):
    try:
        validate_email(email or "")
    except DjangoValidationError:
        return False
    return True


def _fingerprint(snapshot):
    workflow_fields = {
        "gerado_em", "solicitacao_status", "versao_solicitacao",
        "bloqueios", "acoes_propostas", "execucao_possivel",
    }
    stable_data = {key: value for key, value in snapshot.items() if key not in workflow_fields}
    return hashlib.sha256(json.dumps(stable_data, sort_keys=True).encode()).hexdigest()


def preparation_is_stale(preparation, plan):
    return bool(preparation and (
        preparation.request_version != plan["versao_solicitacao"]
        or preparation.snapshot_fingerprint != _fingerprint(plan)
    ))


def inspect_closure(closure_request, *, at=None):
    """Read-only inventory; a past date does not prove a project concluded."""
    at = at or timezone.now()
    subject_id = closure_request.subject_id
    projects = []
    affected_enrollment_ids = []
    for project in EventoSocial.objects.filter(organizador_id=subject_id).order_by("data_hora", "pk"):
        enrollments = list(
            Inscricao.objects.filter(evento_id=project.pk)
            .select_related("participante")
            .order_by("data_inscricao", "pk")
        )
        counts = {"confirmada": 0, "pendente": 0, "cancelada": 0}
        for enrollment in enrollments:
            counts[enrollment.status] = counts.get(enrollment.status, 0) + 1
        if project.data_hora <= at:
            category = "passado_sem_confirmacao_conclusao"
        elif project.cancelado:
            category = "futuro_cancelado"
        else:
            category = "futuro_ativo"
            affected_enrollment_ids.extend(
                enrollment.pk for enrollment in enrollments
                if enrollment.status in {"confirmada", "pendente"}
            )
        projects.append({
            "id": project.pk, "categoria_operacional": category,
            "data_hora": project.data_hora.isoformat(), "cancelado": project.cancelado,
            "inscricoes": counts,
            "inscricoes_ativas_ids": [
                enrollment.pk for enrollment in enrollments
                if enrollment.status in {"confirmada", "pendente"}
            ],
            "contatos_sem_email_valido": sum(
                not _can_contact_by_email(enrollment.participante.email)
                for enrollment in enrollments
                if enrollment.status in {"confirmada", "pendente"}
            ),
        })

    own_enrollments = list(
        Inscricao.objects.filter(participante_id=subject_id)
        .select_related("evento")
        .order_by("pk")
    )
    own_counts = {
        "confirmadas_futuras": 0, "pendentes_futuras": 0,
        "canceladas": 0, "historicas": 0,
    }
    for enrollment in own_enrollments:
        if enrollment.status == "cancelada":
            own_counts["canceladas"] += 1
        elif enrollment.evento.data_hora <= at:
            own_counts["historicas"] += 1
        elif enrollment.status == "confirmada":
            own_counts["confirmadas_futuras"] += 1
        elif enrollment.status == "pendente":
            own_counts["pendentes_futuras"] += 1

    blockers = []
    if any(
        set(project["inscricoes"]) - {"confirmada", "pendente", "cancelada"}
        for project in projects
    ) or any(enrollment.status not in {"confirmada", "pendente", "cancelada"} for enrollment in own_enrollments):
        blockers.append("status_inscricao_desconhecido")
    if closure_request.status not in {
        PrivacyRequest.Status.IN_REVIEW, PrivacyRequest.Status.SUSPENDED,
        PrivacyRequest.Status.AUTHORIZED,
    }:
        blockers.append("solicitacao_sem_analise_ativa")
    if any(project["categoria_operacional"] == "futuro_ativo" for project in projects):
        blockers.append("projetos_futuros_ativos")
    if any(project["categoria_operacional"] == "passado_sem_confirmacao_conclusao" for project in projects):
        blockers.append("conclusao_de_projetos_nao_verificada")
    if own_counts["confirmadas_futuras"] or own_counts["pendentes_futuras"]:
        blockers.append("inscricoes_futuras_ativas")
    if any(project["categoria_operacional"] == "futuro_ativo" and project["contatos_sem_email_valido"] for project in projects):
        blockers.append("contatos_sem_email_valido")
    blockers.extend(("procedimento_de_comunicacao_nao_aprovado", "autorizacao_de_execucao_ausente"))

    return {
        "titular_id": subject_id,
        "solicitacao_id": str(closure_request.pk),
        "solicitacao_status": closure_request.status,
        "versao_solicitacao": closure_request.version,
        "gerado_em": at.isoformat(),
        "projetos": projects,
        "inscricoes_titular": own_counts,
        "inscricoes_afetadas_total": len(affected_enrollment_ids),
        "avaliacoes_total": AvaliacaoEvento.objects.filter(participante_id=subject_id).count(),
        "preferencias_presentes": UserPreference.objects.filter(user_id=subject_id).exists(),
        "solicitacoes_anteriores": PrivacyRequest.objects.filter(subject_id=subject_id).exclude(pk=closure_request.pk).count(),
        "acoes_administrativas": LogEntry.objects.filter(user_id=subject_id).count(),
        "acoes_em_outras_solicitacoes": PrivacyRequestEvent.objects.filter(actor_id=subject_id).exclude(request_id=closure_request.pk).count(),
        "bloqueios": blockers,
        "acoes_propostas": ["verificar_vinculos", "definir_comunicacao", "obter_autorizacao_de_execucao"],
        "execucao_possivel": False,
    }


def affected_enrollments(closure_request, *, at=None):
    at = at or timezone.now()
    return (
        Inscricao.objects.filter(
            evento__organizador_id=closure_request.subject_id,
            evento__data_hora__gt=at,
            evento__cancelado=False,
            status__in=("confirmada", "pendente"),
        )
        .select_related("evento", "participante")
        .order_by("evento_id", "data_inscricao", "pk")
    )


@transaction.atomic
def register_preparation(*, actor, request_id, expected_version):
    if not actor.is_authenticated or not actor.is_staff or not actor.has_perm("users.review_privacyrequest"):
        raise PermissionDenied("A preparação exige permissão de revisão.")
    subject_id = PrivacyRequest.objects.filter(pk=request_id).values_list("subject_id", flat=True).first()
    if subject_id is None:
        raise ClosurePreparationConflict()
    CustomUser.objects.select_for_update().get(pk=subject_id)
    closure_request = get_object_or_404(PrivacyRequest.objects.select_for_update(), pk=request_id)
    if closure_request.version != expected_version or closure_request.status not in {
        PrivacyRequest.Status.IN_REVIEW, PrivacyRequest.Status.SUSPENDED,
    }:
        raise ClosureTransitionConflict()
    # Enrollment writes lock their event first. Lock all owned events before
    # reading registrations so the recorded snapshot is internally consistent.
    list(EventoSocial.objects.select_for_update().filter(organizador_id=subject_id).order_by("pk"))
    at = timezone.now()
    snapshot = inspect_closure(closure_request, at=at)
    fingerprint = _fingerprint(snapshot)
    preparation, created = ClosurePreparation.objects.get_or_create(
        request=closure_request, request_version=closure_request.version,
        snapshot_fingerprint=fingerprint,
        defaults={"actor": actor, "snapshot": snapshot},
    )
    if created:
        for enrollment in affected_enrollments(closure_request, at=at):
            contact_available = _can_contact_by_email(enrollment.participante.email)
            status = ClosureCommunication.Status.PENDING if contact_available else ClosureCommunication.Status.IMPOSSIBLE
            reason = "" if contact_available else "email_indisponivel"
            communication = ClosureCommunication.objects.create(
                preparation=preparation, enrollment=enrollment,
                status=status, reason_code=reason,
            )
            ClosureCommunicationEvent.objects.create(
                communication=communication, actor=actor, previous_status="",
                next_status=status, reason_code="preparacao_registrada", version=1,
            )
    return preparation, created


COMMUNICATION_REASONS = {
    ClosureCommunication.Status.REGISTERED: {"tentativa_manual_registrada"},
    ClosureCommunication.Status.FAILED: {"tentativa_falhou"},
    ClosureCommunication.Status.IMPOSSIBLE: {"contato_indisponivel"},
    ClosureCommunication.Status.PENDING: {"nova_tentativa_pendente"},
}


@transaction.atomic
def update_communication(*, actor, request_id, communication_id, expected_version, status, reason_code):
    if not actor.is_authenticated or not actor.is_staff or not actor.has_perm("users.review_privacyrequest"):
        raise PermissionDenied("O acompanhamento exige permissão de revisão.")
    if reason_code not in COMMUNICATION_REASONS.get(status, set()):
        raise ClosurePreparationConflict()
    subject_id = PrivacyRequest.objects.filter(pk=request_id).values_list("subject_id", flat=True).first()
    if subject_id is None:
        raise ClosurePreparationConflict()
    CustomUser.objects.select_for_update().get(pk=subject_id)
    closure_request = get_object_or_404(PrivacyRequest.objects.select_for_update(), pk=request_id)
    communication = get_object_or_404(
        ClosureCommunication.objects.select_for_update().select_related("preparation"),
        pk=communication_id, preparation__request_id=request_id,
    )
    if closure_request.status not in {
        PrivacyRequest.Status.IN_REVIEW, PrivacyRequest.Status.SUSPENDED,
    } or closure_request.version != communication.preparation.request_version:
        raise ClosureTransitionConflict()
    if communication.status == status and communication.reason_code == reason_code:
        return communication, False
    if communication.version != expected_version:
        raise ClosurePreparationConflict()
    previous = communication.status
    communication.status = status
    communication.reason_code = reason_code
    communication.version += 1
    communication.save(update_fields=["status", "reason_code", "version", "updated_at"])
    ClosureCommunicationEvent.objects.create(
        communication=communication, actor=actor, previous_status=previous,
        next_status=status, reason_code=reason_code, version=communication.version,
    )
    return communication, True


@transaction.atomic
def coordinate_cancel_future_projects(*, actor, authorization_id, request_id, expected_version):
    """Internal operation, invoked only by the gated account execution service."""
    if not actor.is_authenticated or not actor.is_staff or not actor.has_perm("users.execute_privacyrequest"):
        raise PermissionDenied("A execução exige permissão distinta de análise.")
    subject_id = PrivacyRequest.objects.filter(pk=request_id).values_list("subject_id", flat=True).first()
    if subject_id is None:
        raise ClosurePreparationConflict()
    CustomUser.objects.select_for_update().get(pk=subject_id)
    closure_request = get_object_or_404(PrivacyRequest.objects.select_for_update(), pk=request_id)
    if closure_request.status != PrivacyRequest.Status.AUTHORIZED or closure_request.version != expected_version:
        raise ClosureTransitionConflict()
    authorization = get_object_or_404(
        ClosureCancellationAuthorization.objects.select_for_update().select_related("preparation", "approved_by"),
        pk=authorization_id, request=closure_request, request_version=expected_version,
    )
    if not (
        authorization.communication_verified
        and authorization.preparation.request_id == closure_request.pk
        and authorization.preparation.request_version == expected_version - 1
        and authorization.approved_by.is_active
        and authorization.approved_by.is_staff
        and authorization.approved_by.has_perm("users.execute_privacyrequest")
    ):
        raise ClosurePreparationConflict()

    project_ids = sorted(
        project["id"] for project in authorization.preparation.snapshot["projetos"]
        if project["categoria_operacional"] == "futuro_ativo"
    )
    projects = list(EventoSocial.objects.select_for_update().filter(pk__in=project_ids).order_by("pk"))
    if len(projects) != len(project_ids):
        raise ClosurePreparationConflict()
    existing = list(ClosureProjectCancellation.objects.filter(request=closure_request, project_id__in=project_ids))
    if existing:
        if len(existing) == len(project_ids) and all(project.cancelado for project in projects):
            return existing, False
        raise ClosurePreparationConflict()
    at = timezone.now()
    if any(project.cancelado or project.data_hora <= at for project in projects):
        raise ClosurePreparationConflict()
    enrollments = list(
        Inscricao.objects.select_for_update()
        .filter(evento_id__in=project_ids)
        .order_by("evento_id", "pk")
    )
    current_snapshot = inspect_closure(closure_request, at=at)
    if (
        "status_inscricao_desconhecido" in current_snapshot["bloqueios"]
        or _fingerprint(current_snapshot) != authorization.preparation.snapshot_fingerprint
    ):
        raise ClosurePreparationConflict()
    records = []
    for project in projects:
        relevant = [item for item in enrollments if item.evento_id == project.pk and item.status in {"confirmada", "pendente"}]
        confirmed_count = sum(item.status == "confirmada" for item in relevant)
        pending_count = sum(item.status == "pendente" for item in relevant)
        project.cancelado = True
        project.save(update_fields=["cancelado"])
        for item in relevant:
            item.status = "cancelada"
            item.motivo_cancelamento = "projeto_cancelado"
            item.save(update_fields=["status", "motivo_cancelamento"])
        records.append(ClosureProjectCancellation.objects.create(
            request=closure_request, project=project, actor=actor,
            request_version=expected_version,
            confirmed_count=confirmed_count, pending_count=pending_count,
        ))
    return records, True
