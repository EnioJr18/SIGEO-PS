import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q
from sigeo_core.domain_choices import AVAILABLE_PERIOD_CHOICES, EVENT_CATEGORY_CHOICES, WEEKDAY_CHOICES
from sigeo_core.normalization import normalize_string_list

class CustomUser(AbstractUser):
    # Opções de perfis no sistema
    ROLE_CHOICES = (
        ('comum', 'Usuário Comum'),
        ('organizador', 'Organizador de Eventos'),
        ('admin', 'Administrador'),
    )
    
    # O campo que o serializer do Guilherme estava procurando
    role = models.CharField(
        max_length=20, 
        choices=ROLE_CHOICES, 
        default='comum'
    )
    session_version = models.PositiveIntegerField(default=0, editable=False)


class UserPreference(models.Model):
    MAX_RADIUS_KM = 500
    MAX_SKILLS = 20
    MAX_SKILL_LENGTH = 80

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="preferencias",
    )
    categorias_interesse = models.JSONField(default=list, blank=True)
    habilidades = models.JSONField(default=list, blank=True)
    dias_disponiveis = models.JSONField(default=list, blank=True)
    periodos_disponiveis = models.JSONField(default=list, blank=True)
    regiao_interesse = models.CharField(max_length=120, blank=True)
    localizacao_referencia = models.PointField(srid=4326, null=True, blank=True)
    raio_km = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_RADIUS_KM)],
    )
    personalizacao_ativa = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    def clean(self):
        errors = {}
        category_values = {value for value, _label in EVENT_CATEGORY_CHOICES}
        weekdays = {value for value, _label in WEEKDAY_CHOICES}
        periods = {value for value, _label in AVAILABLE_PERIOD_CHOICES}

        for field, allowed in (
            ("categorias_interesse", category_values),
            ("dias_disponiveis", weekdays),
            ("periodos_disponiveis", periods),
        ):
            value = getattr(self, field)
            if not isinstance(value, list) or any(
                not isinstance(item, str) or item not in allowed for item in value
            ):
                errors[field] = "A lista contém valores inválidos."
            else:
                setattr(self, field, list(dict.fromkeys(value)))

        try:
            self.habilidades = normalize_string_list(
                self.habilidades,
                max_items=self.MAX_SKILLS,
                max_length=self.MAX_SKILL_LENGTH,
            )
        except ValueError as exc:
            errors["habilidades"] = str(exc)

        if self.raio_km is not None and not 1 <= self.raio_km <= self.MAX_RADIUS_KM:
            errors["raio_km"] = f"O raio deve estar entre 1 e {self.MAX_RADIUS_KM} km."
        if self.raio_km is not None and self.localizacao_referencia is None:
            errors["raio_km"] = "Informe uma localização aproximada para definir o raio."
        if self.localizacao_referencia and self.localizacao_referencia.srid != 4326:
            errors["localizacao_referencia"] = "A localização deve usar SRID 4326."
        elif self.localizacao_referencia and not (
            -90 <= self.localizacao_referencia.y <= 90
            and -180 <= self.localizacao_referencia.x <= 180
        ):
            errors["localizacao_referencia"] = "As coordenadas estão fora dos limites geográficos."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Preferências de {self.user.username}"


class PrivacyRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "solicitada", "Solicitada"
        IN_REVIEW = "em_analise", "Em análise"
        SUSPENDED = "suspensa", "Suspensa"
        AUTHORIZED = "autorizada", "Execução autorizada"
        COMPLETED = "concluida", "Conta desativada"
        REACTIVATED = "reativada", "Conta reativada"
        DENIED = "indeferida", "Indeferida"
        CANCELLED = "cancelada", "Cancelada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subject = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="closure_requests",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    public_reason_code = models.CharField(max_length=40, blank=True, default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-requested_at", "-id"]
        permissions = [
            ("review_privacyrequest", "Pode analisar solicitações de encerramento"),
            ("execute_privacyrequest", "Pode executar operações autorizadas de encerramento"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["subject"],
                condition=Q(status__in=("solicitada", "em_analise", "suspensa", "autorizada")),
                name="unique_open_privacy_request_per_user",
            ),
        ]


class PrivacyRequestEvent(models.Model):
    class Reason(models.TextChoices):
        SUBJECT_REQUEST = "subject_request", "Solicitação do titular"
        NOT_USING = "not_using", "Não utiliza a plataforma"
        PRIVACY = "privacy", "Privacidade"
        OTHER = "other", "Outro motivo estruturado"
        SUBJECT_CANCEL = "subject_cancel", "Cancelamento pelo titular"
        REVIEW_STARTED = "review_started", "Análise iniciada"
        OPERATIONAL_PENDING = "operational_pending", "Pendência operacional"
        INFORMATION_PENDING = "information_pending", "Pendência de informação"
        REVIEW_RESUMED = "review_resumed", "Análise retomada"
        EXECUTION_AUTHORIZED = "execution_authorized", "Execução autorizada"
        EXECUTION_COMPLETED = "execution_completed", "Conta desativada"
        ACCOUNT_REACTIVATED = "account_reactivated", "Conta reativada administrativamente"
        AUTHORIZATION_RESET = "authorization_reset", "Autorização devolvida para análise"
        REJECTION_UNVERIFIED = "rejection_unverified", "Requisitos não confirmados"
        REJECTION_OPERATIONAL = "rejection_operational", "Pendência operacional não resolvida"

    request = models.ForeignKey(
        PrivacyRequest,
        on_delete=models.PROTECT,
        related_name="events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="closure_request_actions",
    )
    previous_status = models.CharField(max_length=20, blank=True)
    next_status = models.CharField(max_length=20, choices=PrivacyRequest.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    reason_code = models.CharField(max_length=32, choices=Reason.choices)
    version = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]


class ClosurePreparation(models.Model):
    """Immutable evidence that an authorized reviewer inspected a snapshot."""

    request = models.ForeignKey(PrivacyRequest, on_delete=models.PROTECT, related_name="preparations")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_version = models.PositiveIntegerField()
    snapshot_fingerprint = models.CharField(max_length=64)
    snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "request_version", "snapshot_fingerprint"],
                name="unique_closure_preparation_snapshot",
            ),
        ]


class ClosureCommunication(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendente", "Pendente"
        REGISTERED = "registrada", "Tentativa registrada"
        FAILED = "falha", "Falha registrada"
        IMPOSSIBLE = "impossivel", "Contato indisponível"

    preparation = models.ForeignKey(ClosurePreparation, on_delete=models.PROTECT, related_name="communications")
    enrollment = models.ForeignKey("events.Inscricao", on_delete=models.PROTECT)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reason_code = models.CharField(max_length=32, blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["enrollment_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["preparation", "enrollment"], name="unique_closure_communication_enrollment"),
        ]


class ClosureCommunicationEvent(models.Model):
    communication = models.ForeignKey(ClosureCommunication, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    previous_status = models.CharField(max_length=16, blank=True)
    next_status = models.CharField(max_length=16, choices=ClosureCommunication.Status.choices)
    reason_code = models.CharField(max_length=32)
    version = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class ClosureCancellationAuthorization(models.Model):
    """Durable approval bound to one reviewed preparation and request version."""

    request = models.ForeignKey(PrivacyRequest, on_delete=models.PROTECT)
    preparation = models.ForeignKey(ClosurePreparation, on_delete=models.PROTECT)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_version = models.PositiveIntegerField()
    communication_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "request_version"], name="unique_closure_cancellation_authorization"),
        ]


class ClosureProjectCancellation(models.Model):
    request = models.ForeignKey(PrivacyRequest, on_delete=models.PROTECT, related_name="project_cancellations")
    project = models.ForeignKey("events.EventoSocial", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_version = models.PositiveIntegerField()
    confirmed_count = models.PositiveIntegerField()
    pending_count = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "project"], name="unique_closure_project_cancellation"),
        ]
