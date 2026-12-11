from django.contrib.auth import get_user_model
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken


class ClosureAwareJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if validated_token.get("session_version", 0) != user.session_version:
            raise AuthenticationFailed("Esta sessão não está mais ativa.", code="session_revoked")
        return user


class ClosureAwareTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["session_version"] = user.session_version
        return token


class ClosureAwareTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = RefreshToken(attrs["refresh"])
        user_id = token.get("user_id")
        user = get_user_model().objects.filter(pk=user_id).first()
        if user is None or not user.is_active or token.get("session_version", 0) != user.session_version:
            raise InvalidToken("Esta sessão não está mais ativa.")
        return super().validate(attrs)
