"""HTTP adapters for authentication; permissions and serializers retain API contracts."""
from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from apps.users.models import CustomUser
from apps.users.serializers import RegisterSerializer, PasswordChangeSerializer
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
