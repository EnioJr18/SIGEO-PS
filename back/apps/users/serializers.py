import math

from rest_framework import serializers
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from .models import (
    ClosureCancellationAuthorization, ClosureCommunication, ClosurePreparation, CustomUser, PrivacyRequest,
    PrivacyRequestEvent, UserPreference,
)
from apps.users.services.privacy.requests import ADMIN_TRANSITIONS, public_message_for
from apps.users.services.privacy.preparation import COMMUNICATION_REASONS, _can_contact_by_email
from sigeo_core.domain_choices import AVAILABLE_PERIOD_CHOICES, EVENT_CATEGORY_CHOICES, WEEKDAY_CHOICES
from sigeo_core.normalization import normalize_string_list

class UserSerializer(serializers.ModelSerializer):
    can_manage_closure = serializers.SerializerMethodField()

    def get_can_manage_closure(self, obj):
        return obj.is_staff and (obj.has_perm("users.review_privacyrequest") or obj.has_perm("users.execute_privacyrequest"))

    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'first_name', 'role', 'can_manage_closure')
        read_only_fields = ['id', 'username']

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'first_name', 'password', 'role')

    def validate_role(self, value):
        if value == 'admin':
            raise serializers.ValidationError(
                'O perfil administrador só pode ser concedido por um mecanismo administrativo.'
            )
        return value

    def validate(self, attrs):
        user = CustomUser(
            username=attrs.get('username', ''),
            email=attrs.get('email', ''),
            first_name=attrs.get('first_name', ''),
        )
        try:
            validate_password(attrs['password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        user = CustomUser.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            role=validated_data.get('role', 'comum')
        )
        return user
    
class UserProfileSerializer(serializers.ModelSerializer):
    can_manage_closure = serializers.SerializerMethodField()

    def get_can_manage_closure(self, obj):
        return obj.is_staff and (obj.has_perm("users.review_privacyrequest") or obj.has_perm("users.execute_privacyrequest"))

    class Meta:
        model = CustomUser
        # Liberamos apenas os campos que o usuário pode ver/editar
        fields = ['id', 'username', 'first_name', 'email', 'role', 'can_manage_closure']
        # Protegemos ID, username e role para ele não virar admin por conta própria!
        read_only_fields = ['id', 'username', 'role']


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context['user']
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({'current_password': 'Senha atual incorreta.'})
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'As novas senhas não coincidem.'})
        if attrs['new_password'] == attrs['current_password']:
            raise serializers.ValidationError({'new_password': 'Escolha uma senha diferente da atual.'})
        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)}) from exc
        return attrs


class ClosureRequestInputSerializer(serializers.Serializer):
    reason_code = serializers.ChoiceField(
        choices=[
            PrivacyRequestEvent.Reason.NOT_USING,
            PrivacyRequestEvent.Reason.PRIVACY,
            PrivacyRequestEvent.Reason.OTHER,
        ],
        required=False,
        default=PrivacyRequestEvent.Reason.SUBJECT_REQUEST,
    )

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - {"reason_code"}:
            raise serializers.ValidationError({"detail": "Informe apenas um motivo estruturado opcional."})
        return super().to_internal_value(data)


class PrivacyRequestSerializer(serializers.ModelSerializer):
    public_message = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    def get_public_message(self, obj):
        return public_message_for(obj)

    def get_can_cancel(self, obj):
        return obj.status in {PrivacyRequest.Status.REQUESTED, PrivacyRequest.Status.IN_REVIEW, PrivacyRequest.Status.SUSPENDED} and not ClosureCancellationAuthorization.objects.filter(request=obj).exists()

    class Meta:
        model = PrivacyRequest
        fields = ("id", "status", "requested_at", "updated_at", "version", "public_message", "can_cancel")
        read_only_fields = fields


class AdminPrivacyRequestSerializer(serializers.ModelSerializer):
    subject_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = PrivacyRequest
        fields = ("id", "subject_id", "status", "requested_at", "updated_at", "version", "public_reason_code")
        read_only_fields = fields


class AdminPrivacyRequestEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = PrivacyRequestEvent
        fields = ("id", "actor_id", "previous_status", "next_status", "created_at", "reason_code", "version")
        read_only_fields = fields


class AdminPrivacyRequestDetailSerializer(AdminPrivacyRequestSerializer):
    events = AdminPrivacyRequestEventSerializer(many=True, read_only=True)

    class Meta(AdminPrivacyRequestSerializer.Meta):
        fields = AdminPrivacyRequestSerializer.Meta.fields + ("events",)


class AdminTransitionInputSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=tuple(ADMIN_TRANSITIONS))
    expected_version = serializers.IntegerField(min_value=1)
    reason_code = serializers.CharField(max_length=40)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) != {"action", "expected_version", "reason_code"}:
            raise serializers.ValidationError({"detail": "Informe action, expected_version e reason_code."})
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["reason_code"] not in ADMIN_TRANSITIONS[attrs["action"]][2]:
            raise serializers.ValidationError({"reason_code": "Motivo incompatível com a ação."})
        return attrs


class ClosureProjectPlanSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    categoria_operacional = serializers.CharField()
    data_hora = serializers.CharField()
    cancelado = serializers.BooleanField()
    inscricoes = serializers.DictField(child=serializers.IntegerField())
    inscricoes_ativas_ids = serializers.ListField(child=serializers.IntegerField())
    contatos_sem_email_valido = serializers.IntegerField()


class ClosurePlanSerializer(serializers.Serializer):
    titular_id = serializers.IntegerField()
    solicitacao_id = serializers.UUIDField()
    solicitacao_status = serializers.CharField()
    versao_solicitacao = serializers.IntegerField()
    gerado_em = serializers.CharField()
    projetos = ClosureProjectPlanSerializer(many=True)
    inscricoes_titular = serializers.DictField(child=serializers.IntegerField())
    inscricoes_afetadas_total = serializers.IntegerField()
    avaliacoes_total = serializers.IntegerField()
    preferencias_presentes = serializers.BooleanField()
    solicitacoes_anteriores = serializers.IntegerField()
    acoes_administrativas = serializers.IntegerField()
    acoes_em_outras_solicitacoes = serializers.IntegerField()
    bloqueios = serializers.ListField(child=serializers.CharField())
    acoes_propostas = serializers.ListField(child=serializers.CharField())
    execucao_possivel = serializers.BooleanField()


class ClosurePreparationSerializer(serializers.ModelSerializer):
    request_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = ClosurePreparation
        fields = ("id", "request_id", "request_version", "created_at", "snapshot")
        read_only_fields = fields


class ClosureCommunicationSerializer(serializers.ModelSerializer):
    enrollment_id = serializers.IntegerField(read_only=True)
    project_id = serializers.IntegerField(source="enrollment.evento_id", read_only=True)
    participant_id = serializers.IntegerField(source="enrollment.participante_id", read_only=True)

    class Meta:
        model = ClosureCommunication
        fields = ("id", "enrollment_id", "project_id", "participant_id", "status", "reason_code", "version", "updated_at")
        read_only_fields = fields


class AffectedEnrollmentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    project_id = serializers.IntegerField(source="evento_id")
    participant_id = serializers.IntegerField(source="participante_id")
    status = serializers.CharField()
    data_inscricao = serializers.DateTimeField()
    contato_email_disponivel = serializers.SerializerMethodField()

    def get_contato_email_disponivel(self, obj):
        return _can_contact_by_email(obj.participante.email)


class RegisterPreparationInputSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(min_value=1)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) != {"expected_version"}:
            raise serializers.ValidationError({"detail": "Informe apenas expected_version."})
        return super().to_internal_value(data)


class UpdateCommunicationInputSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(choices=ClosureCommunication.Status.choices)
    reason_code = serializers.CharField(max_length=32)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) != {"expected_version", "status", "reason_code"}:
            raise serializers.ValidationError({"detail": "Informe expected_version, status e reason_code."})
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["reason_code"] not in COMMUNICATION_REASONS[attrs["status"]]:
            raise serializers.ValidationError({"reason_code": "Motivo incompatível com o estado."})
        return attrs


class ClosureVersionInputSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(min_value=1)
    confirmation = serializers.CharField()

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) != {"expected_version", "confirmation"}:
            raise serializers.ValidationError({"detail": "Informe expected_version e confirmation."})
        return super().to_internal_value(data)

    def validate_confirmation(self, value):
        if value != self.context["required_confirmation"]:
            raise serializers.ValidationError("Confirmação explícita inválida.")
        return value


class ApproximateLocationField(serializers.Field):
    default_error_messages = {
        "invalid": "Informe latitude e longitude válidas para a localização aproximada.",
        "latitude": "A latitude deve estar entre -90 e 90.",
        "longitude": "A longitude deve estar entre -180 e 180.",
    }

    def to_internal_value(self, data):
        if data is None:
            return None
        if not isinstance(data, dict) or set(data) != {"latitude", "longitude"}:
            self.fail("invalid")
        try:
            latitude = float(data["latitude"])
            longitude = float(data["longitude"])
        except (TypeError, ValueError):
            self.fail("invalid")
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            self.fail("invalid")
        if not -90 <= latitude <= 90:
            self.fail("latitude")
        if not -180 <= longitude <= 180:
            self.fail("longitude")
        return Point(longitude, latitude, srid=4326)

    def to_representation(self, value):
        if value is None:
            return None
        return {"latitude": value.y, "longitude": value.x}


class UserPreferenceSerializer(serializers.ModelSerializer):
    categorias_interesse = serializers.ListField(
        child=serializers.ChoiceField(choices=EVENT_CATEGORY_CHOICES),
        required=False,
        max_length=len(EVENT_CATEGORY_CHOICES),
    )
    habilidades = serializers.ListField(
        child=serializers.CharField(max_length=UserPreference.MAX_SKILL_LENGTH),
        required=False,
        max_length=UserPreference.MAX_SKILLS,
    )
    dias_disponiveis = serializers.ListField(
        child=serializers.ChoiceField(choices=WEEKDAY_CHOICES),
        required=False,
        max_length=len(WEEKDAY_CHOICES),
    )
    periodos_disponiveis = serializers.ListField(
        child=serializers.ChoiceField(choices=AVAILABLE_PERIOD_CHOICES),
        required=False,
        max_length=len(AVAILABLE_PERIOD_CHOICES),
    )
    localizacao_referencia = ApproximateLocationField(required=False, allow_null=True)

    class Meta:
        model = UserPreference
        fields = [
            "categorias_interesse",
            "habilidades",
            "dias_disponiveis",
            "periodos_disponiveis",
            "regiao_interesse",
            "localizacao_referencia",
            "raio_km",
            "personalizacao_ativa",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = ["criado_em", "atualizado_em"]

    def validate_categorias_interesse(self, value):
        return list(dict.fromkeys(value))

    def validate_dias_disponiveis(self, value):
        return list(dict.fromkeys(value))

    def validate_periodos_disponiveis(self, value):
        return list(dict.fromkeys(value))

    def validate_habilidades(self, value):
        try:
            return normalize_string_list(
                value,
                max_items=UserPreference.MAX_SKILLS,
                max_length=UserPreference.MAX_SKILL_LENGTH,
            )
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate(self, attrs):
        location = attrs.get(
            "localizacao_referencia",
            getattr(self.instance, "localizacao_referencia", None),
        )
        radius = attrs.get("raio_km", getattr(self.instance, "raio_km", None))
        if radius is not None and location is None:
            raise serializers.ValidationError({
                "raio_km": "Informe uma localização aproximada para definir o raio."
            })
        return attrs

    def create(self, validated_data):
        instance = UserPreference(**validated_data)
        try:
            instance.full_clean(exclude=["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        instance.save()
        return instance

    def update(self, instance, validated_data):
        for attribute, value in validated_data.items():
            setattr(instance, attribute, value)
        try:
            instance.full_clean(exclude=["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        instance.save()
        return instance
