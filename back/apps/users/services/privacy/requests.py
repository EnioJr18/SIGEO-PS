from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from apps.users.models import ClosureCancellationAuthorization, CustomUser, PrivacyRequest, PrivacyRequestEvent


class ClosureTransitionConflict(APIException):
    status_code = 409
    default_detail = {
        "code": "closure_transition_conflict",
        "detail": "O estado ou a versão da solicitação mudou. Consulte-a novamente.",
    }
    default_code = "closure_transition_conflict"


OPEN_STATUSES = (
    PrivacyRequest.Status.REQUESTED,
    PrivacyRequest.Status.IN_REVIEW,
    PrivacyRequest.Status.SUSPENDED,
    PrivacyRequest.Status.AUTHORIZED,
)

ADMIN_TRANSITIONS = {
    "iniciar_analise": (
        PrivacyRequest.Status.REQUESTED,
        PrivacyRequest.Status.IN_REVIEW,
        {PrivacyRequestEvent.Reason.REVIEW_STARTED},
    ),
    "registrar_pendencia": (
        PrivacyRequest.Status.IN_REVIEW,
        PrivacyRequest.Status.SUSPENDED,
        {
            PrivacyRequestEvent.Reason.OPERATIONAL_PENDING,
            PrivacyRequestEvent.Reason.INFORMATION_PENDING,
        },
    ),
    "retomar_analise": (
        PrivacyRequest.Status.SUSPENDED,
        PrivacyRequest.Status.IN_REVIEW,
        {PrivacyRequestEvent.Reason.REVIEW_RESUMED},
    ),
    "indeferir": (
        PrivacyRequest.Status.IN_REVIEW,
        PrivacyRequest.Status.DENIED,
        {
            PrivacyRequestEvent.Reason.REJECTION_UNVERIFIED,
            PrivacyRequestEvent.Reason.REJECTION_OPERATIONAL,
        },
    ),
}

PUBLIC_MESSAGES = {
    PrivacyRequest.Status.REQUESTED: "Solicitação registrada para análise.",
    PrivacyRequest.Status.IN_REVIEW: "Sua solicitação está em análise. Sua conta permanece ativa.",
    PrivacyRequest.Status.CANCELLED: "Solicitação cancelada. Sua conta permanece ativa.",
    PrivacyRequest.Status.AUTHORIZED: "A execução foi autorizada. O cancelamento da solicitação não está mais disponível; sua conta permanece ativa até a conclusão.",
    PrivacyRequest.Status.COMPLETED: "Sua conta foi desativada. Seus registros não foram eliminados.",
    PrivacyRequest.Status.REACTIVATED: "Sua conta foi reativada administrativamente. Seus registros permanecem preservados.",
    (PrivacyRequest.Status.SUSPENDED, PrivacyRequestEvent.Reason.OPERATIONAL_PENDING): (
        "A análise está suspensa porque há vínculos operacionais que precisam de avaliação. Sua conta permanece ativa."
    ),
    (PrivacyRequest.Status.SUSPENDED, PrivacyRequestEvent.Reason.INFORMATION_PENDING): (
        "A análise está suspensa porque são necessárias informações adicionais. Sua conta permanece ativa."
    ),
    (PrivacyRequest.Status.DENIED, PrivacyRequestEvent.Reason.REJECTION_UNVERIFIED): (
        "A solicitação foi indeferida nesta análise porque não foi possível confirmar os requisitos do pedido. Sua conta permanece ativa."
    ),
    (PrivacyRequest.Status.DENIED, PrivacyRequestEvent.Reason.REJECTION_OPERATIONAL): (
        "A solicitação foi indeferida nesta análise por pendências operacionais não resolvidas. Sua conta permanece ativa."
    ),
}


def public_message_for(closure_request):
    if (closure_request.status == PrivacyRequest.Status.IN_REVIEW
            and ClosureCancellationAuthorization.objects.filter(request=closure_request).exists()):
        return "A autorização anterior foi devolvida para nova análise. O cancelamento da solicitação não está mais disponível; sua conta permanece ativa."
    return PUBLIC_MESSAGES.get(
        (closure_request.status, closure_request.public_reason_code),
        PUBLIC_MESSAGES.get(closure_request.status, "Consulte o estado da solicitação."),
    )


@transaction.atomic
def request_closure(*, subject, reason_code):
    # All requests for the same subject serialize on the user row. The partial
    # unique constraint also protects writes outside this service.
    CustomUser.objects.select_for_update().get(pk=subject.pk)
    existing = PrivacyRequest.objects.filter(
        subject_id=subject.pk, status__in=OPEN_STATUSES,
    ).first()
    if existing:
        return existing, False

    closure_request = PrivacyRequest.objects.create(subject_id=subject.pk)
    PrivacyRequestEvent.objects.create(
        request=closure_request,
        actor_id=subject.pk,
        previous_status="",
        next_status=PrivacyRequest.Status.REQUESTED,
        reason_code=reason_code,
        version=closure_request.version,
    )
    return closure_request, True


@transaction.atomic
def cancel_closure(*, subject, request_id):
    CustomUser.objects.select_for_update().get(pk=subject.pk)
    closure_request = get_object_or_404(
        PrivacyRequest.objects.select_for_update(),
        pk=request_id,
        subject_id=subject.pk,
    )
    if closure_request.status == PrivacyRequest.Status.CANCELLED:
        return closure_request, False
    if (closure_request.status not in OPEN_STATUSES
            or closure_request.status == PrivacyRequest.Status.AUTHORIZED
            or ClosureCancellationAuthorization.objects.filter(request=closure_request).exists()):
        raise ClosureTransitionConflict()

    previous_status = closure_request.status
    closure_request.status = PrivacyRequest.Status.CANCELLED
    closure_request.public_reason_code = ""
    closure_request.version += 1
    closure_request.save(update_fields=["status", "public_reason_code", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request,
        actor_id=subject.pk,
        previous_status=previous_status,
        next_status=PrivacyRequest.Status.CANCELLED,
        reason_code=PrivacyRequestEvent.Reason.SUBJECT_CANCEL,
        version=closure_request.version,
    )
    return closure_request, True


@transaction.atomic
def review_closure(*, actor, request_id, action, reason_code, expected_version):
    if not (
        actor.is_authenticated
        and actor.is_staff
        and actor.has_perm("users.review_privacyrequest")
    ):
        raise PermissionDenied("A análise de solicitações exige permissão específica.")

    transition = ADMIN_TRANSITIONS.get(action)
    if transition is None or reason_code not in transition[2]:
        raise ClosureTransitionConflict()

    subject_id = PrivacyRequest.objects.filter(pk=request_id).values_list("subject_id", flat=True).first()
    if subject_id is None:
        raise NotFound("Solicitação não encontrada.")
    # Same lock order as creation and subject cancellation.
    CustomUser.objects.select_for_update().get(pk=subject_id)
    closure_request = get_object_or_404(PrivacyRequest.objects.select_for_update(), pk=request_id)
    previous_status, next_status, _reasons = transition
    if closure_request.version != expected_version or closure_request.status != previous_status:
        raise ClosureTransitionConflict()

    closure_request.status = next_status
    closure_request.public_reason_code = reason_code if next_status in (
        PrivacyRequest.Status.SUSPENDED, PrivacyRequest.Status.DENIED,
    ) else ""
    closure_request.version += 1
    closure_request.save(update_fields=["status", "public_reason_code", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request,
        actor=actor,
        previous_status=previous_status,
        next_status=next_status,
        reason_code=reason_code,
        version=closure_request.version,
    )
    return closure_request
