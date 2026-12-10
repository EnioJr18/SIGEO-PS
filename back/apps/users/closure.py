from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException

from .models import CustomUser, PrivacyRequest, PrivacyRequestEvent


class ClosureTransitionConflict(APIException):
    status_code = 409
    default_detail = "A solicitação não pode ser cancelada neste estado."
    default_code = "closure_transition_conflict"


@transaction.atomic
def request_closure(*, subject, reason_code):
    # All requests for the same subject serialize on the user row. The partial
    # unique constraint also protects writes outside this service.
    CustomUser.objects.select_for_update().get(pk=subject.pk)
    existing = PrivacyRequest.objects.filter(
        subject_id=subject.pk, status=PrivacyRequest.Status.REQUESTED,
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
    if closure_request.status != PrivacyRequest.Status.REQUESTED:
        raise ClosureTransitionConflict()

    closure_request.status = PrivacyRequest.Status.CANCELLED
    closure_request.version += 1
    closure_request.save(update_fields=["status", "version", "updated_at"])
    PrivacyRequestEvent.objects.create(
        request=closure_request,
        actor_id=subject.pk,
        previous_status=PrivacyRequest.Status.REQUESTED,
        next_status=PrivacyRequest.Status.CANCELLED,
        reason_code=PrivacyRequestEvent.Reason.SUBJECT_CANCEL,
    )
    return closure_request, True
