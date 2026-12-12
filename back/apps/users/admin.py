from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.admin.models import LogEntry
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied

from apps.events.admin_protection import ProtectedDeletionAdminMixin
from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from .models import CustomUser, PrivacyRequest


@admin.register(CustomUser)
class CustomUserAdmin(ProtectedDeletionAdminMixin, UserAdmin):
    deletion_message = "A conta possui vínculos ou solicitação de encerramento e não pode ser excluída pelo painel."

    def deletion_conflict(self, obj):
        return (
            EventoSocial.objects.filter(organizador=obj).exists()
            or Inscricao.objects.filter(participante=obj).exists()
            or AvaliacaoEvento.objects.filter(participante=obj).exists()
            or LogEntry.objects.filter(user=obj).exists()
            or PrivacyRequest.objects.filter(subject=obj).exists()
        )

    fieldsets = UserAdmin.fieldsets + (
        ("Perfil SIGEO-PS", {"fields": ("role",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Perfil SIGEO-PS", {"fields": ("role",)}),
    )
    list_display = (*UserAdmin.list_display, "role")
    list_filter = (*UserAdmin.list_filter, "role")

    limited_fieldsets = (("Dados básicos", {"fields": ("username", "first_name", "last_name", "email")}),)

    def _privileged_target(self, obj):
        return bool(obj and (obj.is_staff or obj.is_superuser or obj.role == "admin"))

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(is_staff=False, is_superuser=False).exclude(role="admin").exclude(pk=request.user.pk)

    def has_view_permission(self, request, obj=None):
        if not request.user.is_superuser and (self._privileged_target(obj) or (obj and obj.pk == request.user.pk)):
            return False
        return super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if not request.user.is_superuser and (obj is None or self._privileged_target(obj) or obj.pk == request.user.pk):
            # The change list uses obj=None. Limited staff may still access it
            # with the separate view permission and edit ordinary accounts.
            return False
        return super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        return self.limited_fieldsets

    def save_model(self, request, obj, form, change):
        if change and request.user.is_superuser:
            current = CustomUser.objects.get(pk=obj.pk)
            if current.is_active != obj.is_active and PrivacyRequest.objects.filter(
                subject=obj, status__in=(PrivacyRequest.Status.AUTHORIZED, PrivacyRequest.Status.COMPLETED),
            ).exists():
                raise PermissionDenied("Use o procedimento auditado de encerramento ou reativação.")
        if not request.user.is_superuser:
            if not change or not self.has_change_permission(request, obj):
                raise PermissionDenied("Esta conta não pode ser alterada por este administrador.")
            current = CustomUser.objects.get(pk=obj.pk)
            if any(getattr(current, field) != getattr(obj, field) for field in ("is_staff", "is_superuser", "role", "password", "is_active")):
                raise PermissionDenied("Alterações de privilégios exigem superusuário.")
        return super().save_model(request, obj, form, change)


admin.site.unregister(Group)


@admin.register(Group)
class RestrictedGroupAdmin(GroupAdmin):
    """Group permissions can grant review access to existing group members."""

    def has_module_permission(self, request):
        return request.user.is_superuser and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)


@admin.register(PrivacyRequest)
class PrivacyRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "subject_id", "status", "requested_at", "version")
    readonly_fields = ("id", "subject_id", "status", "public_reason_code", "requested_at", "updated_at", "version")
    fields = readonly_fields
    actions = None

    def has_module_permission(self, request):
        return bool(request.user.is_staff and request.user.has_perm("users.review_privacyrequest"))

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
