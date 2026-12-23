"""Public user HTTP adapters; URLs retain their existing import paths."""
from .authentication import RegisterView, LogoutView, PasswordChangeView
from .profile import PerfilView, UserProfileView
from .privacy import ClosureRequestView, ClosureRequestCancelView
from .preferences import UserPreferenceView

__all__ = ['RegisterView', 'LogoutView', 'PasswordChangeView', 'PerfilView', 'UserProfileView', 'ClosureRequestView', 'ClosureRequestCancelView', 'UserPreferenceView']
