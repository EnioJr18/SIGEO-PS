"""HTTP adapters for privacy; permissions and serializers retain API contracts."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.users.models import PrivacyRequest
from apps.users.serializers import ClosureRequestInputSerializer, PrivacyRequestSerializer
from apps.users.services.privacy.requests import cancel_closure, request_closure
from sigeo_core.throttling import ScopedRateLimitMixin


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
