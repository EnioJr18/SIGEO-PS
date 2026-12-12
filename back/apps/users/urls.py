from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    ClosureRequestCancelView, ClosureRequestView, LogoutView, PerfilView, PasswordChangeView,
    RegisterView, UserPreferenceView, UserProfileView,
)
from sigeo_core.throttling import ScopedRateLimitMixin
from .jwt_auth import ClosureAwareTokenObtainPairSerializer, ClosureAwareTokenRefreshSerializer


class LoginView(ScopedRateLimitMixin, TokenObtainPairView):
    serializer_class = ClosureAwareTokenObtainPairSerializer
    rate_limit_scope = "login"
    rate_limit_methods = {"POST"}


class TokenRefreshRateLimitedView(ScopedRateLimitMixin, TokenRefreshView):
    serializer_class = ClosureAwareTokenRefreshSerializer
    rate_limit_scope = "token_refresh"
    rate_limit_methods = {"POST"}

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshRateLimitedView.as_view(), name='token_refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('password/change/', PasswordChangeView.as_view(), name='password-change'),
    
    # 👇 ATUALIZAMOS AQUI PARA A VIEW NOVA (A Mágica do DRF)
    path('perfil/', UserProfileView.as_view(), name='perfil'),
    path('preferencias/', UserPreferenceView.as_view(), name='preferencias'),
    path('encerramento/', ClosureRequestView.as_view(), name='closure-request'),
    path('encerramento/<uuid:request_id>/cancelar/', ClosureRequestCancelView.as_view(), name='closure-request-cancel'),
]
