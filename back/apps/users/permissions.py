from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsCommonParticipant(BasePermission):
    """Allows only authenticated users with the common participant role."""

    message = "Esta ação está disponível apenas para participantes."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == "comum")


class CanReviewPrivacyRequest(BasePermission):
    message = "A análise de solicitações exige permissão específica."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff and user.has_perm("users.review_privacyrequest"))


class CanExecutePrivacyRequest(BasePermission):
    message = "A execução exige permissão específica."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff and user.has_perm("users.execute_privacyrequest"))


class CanInspectPrivacyRequest(BasePermission):
    message = "A consulta exige permissão de análise ou execução."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff and (
            user.has_perm("users.review_privacyrequest") or user.has_perm("users.execute_privacyrequest")
        ))


class IsOrganizerOrAdmin(BasePermission):
    """Allows authenticated organizers and application admins."""

    message = "Esta ação está disponível apenas para organizadores ou administradores."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role in {"organizador", "admin"}
        )


class IsOrganizerAdminOrReadOnly(BasePermission):
    """Keeps resources public for reads and limits writes to organizers/admins."""

    message = "Apenas organizadores ou administradores podem alterar projetos."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return IsOrganizerOrAdmin().has_permission(request, view)


class IsEventOwnerOrAdmin(BasePermission):
    """Allows public reads, owner-organizer changes, and admin changes."""

    message = "Você só pode alterar projetos próprios."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return IsOrganizerOrAdmin().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.role == "admin" or (
            user.role == "organizador" and obj.organizador_id == user.id
        )
