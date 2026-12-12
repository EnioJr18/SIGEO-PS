"""Block application traffic during a controlled release window."""

from django.conf import settings
from django.http import JsonResponse


class MaintenanceModeMiddleware:
    """Keep the dependency probe available while denying application requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.SIGEO_MAINTENANCE_MODE and not (
            request.path_info == "/api/health/" and request.method in {"GET", "HEAD"}
        ):
            response = JsonResponse({"detail": "Serviço temporariamente indisponível."}, status=503)
            response["Cache-Control"] = "no-store"
            response["Retry-After"] = "120"
            return response
        return self.get_response(request)
