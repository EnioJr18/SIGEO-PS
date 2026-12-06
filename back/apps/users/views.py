from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from .models import CustomUser
from .serializers import RegisterSerializer, UserSerializer, UserProfileSerializer
from sigeo_core.throttling import ScopedRateLimitMixin


class RegisterView(ScopedRateLimitMixin, generics.CreateAPIView):
    queryset = CustomUser.objects.all()    
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer
    rate_limit_scope = "register"
    rate_limit_methods = {"POST"}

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
