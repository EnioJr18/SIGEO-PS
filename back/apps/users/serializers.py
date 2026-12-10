import math

from rest_framework import serializers
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from .models import CustomUser, PrivacyRequest, PrivacyRequestEvent, UserPreference
from sigeo_core.domain_choices import AVAILABLE_PERIOD_CHOICES, EVENT_CATEGORY_CHOICES, WEEKDAY_CHOICES
from sigeo_core.normalization import normalize_string_list

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'first_name', 'role')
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
    class Meta:
        model = CustomUser
        # Liberamos apenas os campos que o usuário pode ver/editar
        fields = ['id', 'username', 'first_name', 'email', 'role']
        # Protegemos ID, username e role para ele não virar admin por conta própria!
        read_only_fields = ['id', 'username', 'role']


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

    def to_internal_value(self, data):
        if not isinstance(data, dict) or set(data) - {"reason_code"}:
            raise serializers.ValidationError({"detail": "Informe apenas um motivo estruturado opcional."})
        return super().to_internal_value(data)


class PrivacyRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrivacyRequest
        fields = ("id", "status", "requested_at", "updated_at", "version")
        read_only_fields = fields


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
