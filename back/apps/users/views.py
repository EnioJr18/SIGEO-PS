from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .models import CustomUser
from .models import UserPreference
from .serializers import (
    RegisterSerializer,
    UserPreferenceSerializer,
    UserSerializer,
    UserProfileSerializer,
)
from apps.users.permissions import IsCommonParticipant
from sigeo_core.throttling import ScopedRateLimitMixin


class RegisterView(ScopedRateLimitMixin, generics.CreateAPIView):
    queryset = CustomUser.objects.all()    
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer
    rate_limit_scope = "register"
    rate_limit_methods = {"POST"}


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({'detail': 'Informe o refresh token.'}, status=status.HTTP_400_BAD_REQUEST)
        raw_refresh = request.data.get('refresh')
        if not isinstance(raw_refresh, str) or not raw_refresh:
            return Response({'detail': 'Informe o refresh token.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(raw_refresh)
            if str(token.get('user_id')) != str(request.user.pk):
                return Response({'detail': 'Token inválido para esta sessão.'}, status=status.HTTP_403_FORBIDDEN)
            token.blacklist()
        except TokenError:
            return Response({'detail': 'Refresh token inválido, expirado ou já revogado.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)

class PerfilView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

class UserProfileView(ScopedRateLimitMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated] # Só quem está logado entra
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"PUT", "PATCH", "DELETE"}

    def get_object(self):
        # Ignora qualquer ID na URL e garante que o usuário só mexe na própria conta
        return self.request.user


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated, IsCommonParticipant]

    def get(self, request):
        preferences, _created = UserPreference.objects.get_or_create(user=request.user)
        return Response(UserPreferenceSerializer(preferences).data)

    @transaction.atomic
    def patch(self, request):
        # Locking the owner serializes initial creation and overlapping partial updates.
        CustomUser.objects.select_for_update().get(pk=request.user.pk)
        preferences, _created = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(
            preferences,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request):
        UserPreference.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
