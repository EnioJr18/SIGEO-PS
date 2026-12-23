"""Transactional account deletion; persistent relations block direct deletion."""
from django.contrib.admin.models import LogEntry
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException
from apps.events.models import EventoSocial, Inscricao, AvaliacaoEvento
from apps.users.models import CustomUser, PrivacyRequest

class AccountDeletionConflict(APIException):
    status_code = 409
    default_code = 'account_deletion_conflict'

@transaction.atomic
def delete_account_without_records(*, user_id, perform_destroy=None):
    # Serialize the check and deletion with writes referencing this account.
    user = get_object_or_404(
        CustomUser.objects.select_for_update(), pk=user_id,
    )
    if PrivacyRequest.objects.filter(subject=user).exists():
        raise AccountDeletionConflict(
            {
                'code': 'account_deletion_conflict',
                'detail': (
                    'A conta possui uma solicitação de encerramento registrada. '
                    'A exclusão direta não está disponível para esta conta.'
                ),
            }
        )
    has_related_records = (
        EventoSocial.objects.filter(organizador=user).exists()
        or Inscricao.objects.filter(participante=user).exists()
        or AvaliacaoEvento.objects.filter(participante=user).exists()
        or LogEntry.objects.filter(user=user).exists()
    )
    if has_related_records:
        raise AccountDeletionConflict(
            {
                'code': 'account_deletion_conflict',
                'detail': (
                    'A conta possui registros associados. O encerramento exige '
                    'um procedimento específico que ainda não está disponível.'
                ),
            }
        )
    if perform_destroy is None:
        user.delete()
    else:
        perform_destroy(user)
