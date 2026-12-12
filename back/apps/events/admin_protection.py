from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse


class ProtectedDeletionAdminMixin:
    """Keep routine Admin deletes from bypassing operational history checks."""

    deletion_message = "Este registro possui vínculos e não pode ser excluído pelo painel."

    def deletion_conflict(self, obj):
        raise NotImplementedError

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (
            obj is None or not self.deletion_conflict(obj)
        )

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @transaction.atomic
    def delete_view(self, request, object_id, extra_context=None):
        # Lock the parent row before checking related records. FK inserts also
        # reference this row, so a concurrent insert cannot slip past the check.
        obj = self.get_queryset(request).select_for_update().filter(pk=object_id).first()
        if (
            obj is not None
            and super().has_delete_permission(request, obj)
            and self.deletion_conflict(obj)
        ):
            self.message_user(request, self.deletion_message, level=messages.ERROR)
            opts = self.model._meta
            return redirect(reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"))
        return super().delete_view(request, object_id, extra_context)

    def delete_model(self, request, obj):
        if self.deletion_conflict(obj):
            raise PermissionDenied(self.deletion_message)
        return super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        # Direct calls must not revive the removed bulk action.
        raise PermissionDenied("Exclusão em massa não está disponível neste painel.")
