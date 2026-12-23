"""HTTP adapters for profile; permissions and serializers retain API contracts."""
from apps.users.services.accounts import delete_account_without_records
from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.users.serializers import UserSerializer, UserProfileSerializer
from sigeo_core.throttling import ScopedRateLimitMixin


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

    def destroy(self, request, *args, **kwargs):
        delete_account_without_records(user_id=self.get_object().pk, perform_destroy=self.perform_destroy)
        return Response(status=status.HTTP_204_NO_CONTENT)
