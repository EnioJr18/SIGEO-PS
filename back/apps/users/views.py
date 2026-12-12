from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.contrib.admin.models import LogEntry
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .models import CustomUser, PrivacyRequest
from .models import UserPreference
from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from .serializers import (
    RegisterSerializer,
    UserPreferenceSerializer,
    UserSerializer,
    UserProfileSerializer,
    ClosureRequestInputSerializer,
    PrivacyRequestSerializer,
    PasswordChangeSerializer,
)
from .closure import cancel_closure, request_closure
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

class PasswordChangeView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsAuthenticated]
    rate_limit_scope = 'profile_write'
    rate_limit_methods = {'POST'}

    @transaction.atomic
    def post(self, request):
        user = get_object_or_404(CustomUser.objects.select_for_update(), pk=request.user.pk)
        serializer = PasswordChangeSerializer(data=request.data, context={'user': user})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data['new_password'])
        user.session_version += 1
        user.save(update_fields=['password', 'session_version'])
        return Response(status=status.HTTP_204_NO_CONTENT)

class UserProfileView(ScopedRateLimitMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated] # Só quem está logado entra
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"PUT", "PATCH", "DELETE"}

    def get_object(self):
        # Ignora qualquer ID na URL e garante que o usuário só mexe na própria conta
        return self.request.user

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        # Serialize the check and deletion with writes referencing this account.
        user = get_object_or_404(
            CustomUser.objects.select_for_update(), pk=self.get_object().pk,
        )
        if PrivacyRequest.objects.filter(subject=user).exists():
            return Response(
                {
                    'code': 'account_deletion_conflict',
                    'detail': (
                        'A conta possui uma solicitação de encerramento registrada. '
                        'A exclusão direta não está disponível para esta conta.'
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        has_related_records = (
            EventoSocial.objects.filter(organizador=user).exists()
            or Inscricao.objects.filter(participante=user).exists()
            or AvaliacaoEvento.objects.filter(participante=user).exists()
            or LogEntry.objects.filter(user=user).exists()
        )
        if has_related_records:
            return Response(
                {
                    'code': 'account_deletion_conflict',
                    'detail': (
                        'A conta possui registros associados. O encerramento exige '
                        'um procedimento específico que ainda não está disponível.'
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        self.perform_destroy(user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClosureRequestView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsAuthenticated]
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"POST"}

    def get(self, request):
        requests = PrivacyRequest.objects.filter(subject=request.user)
        return Response(PrivacyRequestSerializer(requests, many=True).data)

    def post(self, request):
        serializer = ClosureRequestInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        closure_request, created = request_closure(
            subject=request.user,
            reason_code=serializer.validated_data["reason_code"],
        )
        return Response(
            PrivacyRequestSerializer(closure_request).data,
            status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK,
        )


class ClosureRequestCancelView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsAuthenticated]
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"POST"}

    def post(self, request, request_id):
        closure_request, _cancelled = cancel_closure(
            subject=request.user, request_id=request_id,
        )
        return Response(PrivacyRequestSerializer(closure_request).data)


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated, IsCommonParticipant]

    def get(self, request):
        preferences = UserPreference.objects.filter(user=request.user).first()
        data = UserPreferenceSerializer(preferences or UserPreference(user=request.user)).data
        data['cadastradas'] = preferences is not None
        return Response(data)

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
        return Response({**serializer.data, 'cadastradas': True})

    @transaction.atomic
    def delete(self, request):
        UserPreference.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
