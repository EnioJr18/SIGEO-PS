from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.admin.models import LogEntry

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
