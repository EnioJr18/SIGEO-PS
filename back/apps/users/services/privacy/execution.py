"""Controlled account closure. No notification channel is assumed to exist."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.events.models import EventoSocial
from apps.users.services.privacy.preparation import (
    _fingerprint, coordinate_cancel_future_projects, inspect_closure,
)
from apps.users.models import (
    ClosureCancellationAuthorization, ClosureCommunication, ClosurePreparation,
    CustomUser, PrivacyRequest, PrivacyRequestEvent,
)


class ClosureExecutionConflict(APIException):
    status_code = 409
    default_detail = {"code": "closure_execution_conflict", "detail": "As condições mudaram. Revise a solicitação e as pendências."}
    default_code = "closure_execution_conflict"


def _executor(actor):
    return bool(actor.is_authenticated and actor.is_active and actor.is_staff
                and actor.has_perm("users.execute_privacyrequest"))


def _subject_and_request(request_id):
    subject_id = get_object_or_404(PrivacyRequest, pk=request_id).subject_id
    subject = CustomUser.objects.select_for_update().get(pk=subject_id)
    closure_request = PrivacyRequest.objects.select_for_update().get(pk=request_id)
    return subject, closure_request


def _base_blockers(subject, closure_request, preparation, plan):
    blockers = []
    if not subject.is_active:
        blockers.append("conta_ja_inativa")
    if subject.is_staff or subject.is_superuser or subject.role == "admin":
        blockers.append("conta_privilegiada_exige_procedimento_especifico")
    if preparation is None:
        blockers.append("preparacao_ausente")
    elif _fingerprint(plan) != preparation.snapshot_fingerprint:
        blockers.append("preparacao_desatualizada")
    if plan["inscricoes_titular"]["confirmadas_futuras"] or plan["inscricoes_titular"]["pendentes_futuras"]:
        blockers.append("inscricoes_futuras_ativas")
    if "conclusao_de_projetos_nao_verificada" in plan["bloqueios"]:
        blockers.append("conclusao_de_projetos_nao_verificada")
    if "status_inscricao_desconhecido" in plan["bloqueios"]:
        blockers.append("status_inscricao_desconhecido")
    if any(project["categoria_operacional"] == "futuro_cancelado" and (
        project["inscricoes"]["confirmada"] or project["inscricoes"]["pendente"]
    ) for project in plan["projetos"]):
        blockers.append("projeto_cancelado_com_inscricoes_ativas")
    if plan["inscricoes_afetadas_total"]:
        # Existing records prove only a manual attempt. No delivery channel is
        # approved, so neither a reviewer nor an executor can waive this gate.
        blockers.append("comunicacao_sem_procedimento_verificavel")
    if preparation and ClosureCommunication.objects.filter(preparation=preparation).exists():
        blockers.append("comunicacoes_sem_entrega_comprovada")
    return blockers


def closure_eligibility(closure_request):
    plan = inspect_closure(closure_request)
    subject = closure_request.subject
    authorization_query = ClosureCancellationAuthorization.objects.filter(request=closure_request)
    if closure_request.status == PrivacyRequest.Status.AUTHORIZED:
        authorization_query = authorization_query.filter(request_version=closure_request.version)
    authorization = authorization_query.order_by("-created_at", "-pk").first()
    preparation = authorization.preparation if closure_request.status == PrivacyRequest.Status.AUTHORIZED and authorization else (
        ClosurePreparation.objects.filter(request=closure_request).first()
    )
    blockers = _base_blockers(subject, closure_request, preparation, plan)
    if closure_request.status not in {PrivacyRequest.Status.IN_REVIEW, PrivacyRequest.Status.AUTHORIZED}:
        blockers.append("estado_nao_elegivel")
    if closure_request.status == PrivacyRequest.Status.IN_REVIEW:
        if preparation and preparation.request_version != closure_request.version:
            blockers.append("preparacao_desatualizada")
    elif closure_request.status == PrivacyRequest.Status.AUTHORIZED:
        if not authorization or authorization.request_version != closure_request.version or not authorization.communication_verified:
            blockers.append("autorizacao_invalida")
        elif preparation.request_version != closure_request.version - 1:
            blockers.append("preparacao_desatualizada")
    return {
        "solicitacao_id": str(closure_request.pk),
        "status": closure_request.status,
        "versao_solicitacao": closure_request.version,
        "preparacao_id": preparation.pk if preparation else None,
        "autorizacao_id": authorization.pk if authorization else None,
        "bloqueios": list(dict.fromkeys(blockers)),
        "pode_autorizar": closure_request.status == PrivacyRequest.Status.IN_REVIEW and not blockers,
        "pode_executar": closure_request.status == PrivacyRequest.Status.AUTHORIZED and not blockers,
        "pode_reabrir_analise": closure_request.status == PrivacyRequest.Status.AUTHORIZED and subject.is_active,
        "comunicacao_verificada": bool(preparation and not ClosureCommunication.objects.filter(preparation=preparation).exists()),
    }


@transaction.atomic
def authorize_closure(*, actor, request_id, expected_version):
    if not _executor(actor):
        raise PermissionDenied("A autorização exige permissão de execução.")
    subject, closure_request = _subject_and_request(request_id)
    if closure_request.status == PrivacyRequest.Status.AUTHORIZED:
        existing = ClosureCancellationAuthorization.objects.filter(request=closure_request, request_version=closure_request.version).first()
        if existing and expected_version in {closure_request.version, closure_request.version - 1}:
            return closure_request, existing, False
    if closure_request.status != PrivacyRequest.Status.IN_REVIEW or closure_request.version != expected_version:
        raise ClosureExecutionConflict()
    list(EventoSocial.objects.select_for_update().filter(organizador=subject).order_by("pk"))
    eligibility = closure_eligibility(closure_request)
    preparation = ClosurePreparation.objects.filter(request=closure_request).first()
    if not eligibility["pode_autorizar"] or preparation.actor_id == actor.pk or actor.pk == subject.pk:
        raise ClosureExecutionConflict()
    next_version = closure_request.version + 1
    authorization = ClosureCancellationAuthorization.objects.create(
        request=closure_request, preparation=preparation, approved_by=actor,
        request_version=next_version, communication_verified=True,
    )
    closure_request.status = PrivacyRequest.Status.AUTHORIZED
    closure_request.version = next_version
    closure_request.public_reason_code = ""
    closure_request.save(update_fields=["status", "version", "public_reason_code", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request, actor=actor, previous_status=PrivacyRequest.Status.IN_REVIEW,
        next_status=PrivacyRequest.Status.AUTHORIZED,
        reason_code=PrivacyRequestEvent.Reason.EXECUTION_AUTHORIZED, version=next_version,
    )
    return closure_request, authorization, True


@transaction.atomic
def execute_closure(*, actor, request_id, expected_version):
    if not _executor(actor):
        raise PermissionDenied("A execução exige permissão específica.")
    subject, closure_request = _subject_and_request(request_id)
    if closure_request.status == PrivacyRequest.Status.COMPLETED:
        if closure_request.version == expected_version + 1:
            return closure_request, False
        raise ClosureExecutionConflict()
    if closure_request.status != PrivacyRequest.Status.AUTHORIZED or closure_request.version != expected_version:
        raise ClosureExecutionConflict()
    authorization = get_object_or_404(
        ClosureCancellationAuthorization.objects.select_for_update().select_related("preparation"),
        request=closure_request, request_version=expected_version,
    )
    if actor.pk in {subject.pk, authorization.approved_by_id, authorization.preparation.actor_id}:
        raise ClosureExecutionConflict()
    list(EventoSocial.objects.select_for_update().filter(organizador=subject).order_by("pk"))
    if not closure_eligibility(closure_request)["pode_executar"]:
        raise ClosureExecutionConflict()
    coordinate_cancel_future_projects(
        actor=actor, authorization_id=authorization.pk,
        request_id=request_id, expected_version=expected_version,
    )
    # Outstanding refresh tokens remain stored for audit, but are unusable.
    for token in OutstandingToken.objects.select_for_update().filter(user=subject):
        BlacklistedToken.objects.get_or_create(token=token)
    subject.is_active = False
    subject.session_version += 1
    subject.save(update_fields=["is_active", "session_version"])
    closure_request.status = PrivacyRequest.Status.COMPLETED
    closure_request.version += 1
    closure_request.save(update_fields=["status", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request, actor=actor, previous_status=PrivacyRequest.Status.AUTHORIZED,
        next_status=PrivacyRequest.Status.COMPLETED,
        reason_code=PrivacyRequestEvent.Reason.EXECUTION_COMPLETED, version=closure_request.version,
    )
    return closure_request, True


@transaction.atomic
def reset_closure_authorization(*, actor, request_id, expected_version):
    if not _executor(actor):
        raise PermissionDenied("A revisão da autorização exige permissão de execução.")
    subject, closure_request = _subject_and_request(request_id)
    if (closure_request.status != PrivacyRequest.Status.AUTHORIZED
            or closure_request.version != expected_version or not subject.is_active
            or closure_request.project_cancellations.exists()):
        raise ClosureExecutionConflict()
    closure_request.status = PrivacyRequest.Status.IN_REVIEW
    closure_request.version += 1
    closure_request.save(update_fields=["status", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request, actor=actor, previous_status=PrivacyRequest.Status.AUTHORIZED,
        next_status=PrivacyRequest.Status.IN_REVIEW,
        reason_code=PrivacyRequestEvent.Reason.AUTHORIZATION_RESET,
        version=closure_request.version,
    )
    return closure_request


@transaction.atomic
def reactivate_closure(*, actor, request_id, expected_version):
    if not actor.is_authenticated or not actor.is_active or not actor.is_superuser:
        raise PermissionDenied("A reativação exige superusuário.")
    subject, closure_request = _subject_and_request(request_id)
    if actor.pk == subject.pk:
        raise PermissionDenied("O titular não pode reativar a própria conta.")
    if closure_request.status == PrivacyRequest.Status.REACTIVATED and closure_request.version == expected_version + 1:
        return closure_request, False
    if closure_request.status != PrivacyRequest.Status.COMPLETED or closure_request.version != expected_version or subject.is_active:
        raise ClosureExecutionConflict()
    subject.is_active = True
    subject.session_version += 1
    subject.save(update_fields=["is_active", "session_version"])
    closure_request.status = PrivacyRequest.Status.REACTIVATED
    closure_request.version += 1
    closure_request.save(update_fields=["status", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request, actor=actor, previous_status=PrivacyRequest.Status.COMPLETED,
        next_status=PrivacyRequest.Status.REACTIVATED,
        reason_code=PrivacyRequestEvent.Reason.ACCOUNT_REACTIVATED, version=closure_request.version,
    )
    return closure_request, True
