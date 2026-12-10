from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import RegisterView, PerfilView, UserPreferenceView, UserProfileView, LogoutView
from sigeo_core.throttling import ScopedRateLimitMixin


class LoginView(ScopedRateLimitMixin, TokenObtainPairView):
    rate_limit_scope = "login"
    rate_limit_methods = {"POST"}


class TokenRefreshRateLimitedView(ScopedRateLimitMixin, TokenRefreshView):
    rate_limit_scope = "token_refresh"
    rate_limit_methods = {"POST"}

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshRateLimitedView.as_view(), name='token_refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    
    # 👇 ATUALIZAMOS AQUI PARA A VIEW NOVA (A Mágica do DRF)
    path('perfil/', UserProfileView.as_view(), name='perfil'),
    path('preferencias/', UserPreferenceView.as_view(), name='preferencias'),
]
