from django.contrib import admin
from .admin_protection import ProtectedDeletionAdminMixin
from .models import AvaliacaoEvento, EventoSocial, Inscricao


@admin.register(EventoSocial)
class EventoSocialAdmin(ProtectedDeletionAdminMixin, admin.ModelAdmin):
    deletion_message = "O projeto possui inscrições ou avaliações e não pode ser excluído pelo painel."

    def deletion_conflict(self, obj):
        return (
            Inscricao.objects.filter(evento=obj).exists()
            or AvaliacaoEvento.objects.filter(evento=obj).exists()
        )


@admin.register(Inscricao)
class InscricaoAdmin(ProtectedDeletionAdminMixin, admin.ModelAdmin):
    deletion_message = "Inscrições são histórico operacional; cancele pela API de inscrições."

    def deletion_conflict(self, obj):
        return True


@admin.register(AvaliacaoEvento)
class AvaliacaoEventoAdmin(ProtectedDeletionAdminMixin, admin.ModelAdmin):
    deletion_message = "Avaliações são histórico operacional e não podem ser excluídas pelo painel."

    def deletion_conflict(self, obj):
        return True
