from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from sigeo_core.throttling import ScopedRateLimitMixin
from apps.users.services.privacy.requests import review_closure
from apps.users.services.privacy.preparation import (
    affected_enrollments, inspect_closure, preparation_is_stale,
    register_preparation, update_communication,
)
from apps.users.services.privacy.execution import authorize_closure, closure_eligibility, execute_closure, reactivate_closure, reset_closure_authorization
from .models import ClosureCancellationAuthorization, ClosureCommunication, ClosurePreparation, PrivacyRequest
from .permissions import CanExecutePrivacyRequest, CanInspectPrivacyRequest, CanReviewPrivacyRequest
from .serializers import (
    AdminPrivacyRequestDetailSerializer, AdminPrivacyRequestSerializer, AdminTransitionInputSerializer,
    AffectedEnrollmentSerializer, ClosureCommunicationSerializer, ClosurePlanSerializer,
    ClosurePreparationSerializer, RegisterPreparationInputSerializer, UpdateCommunicationInputSerializer,
    ClosureVersionInputSerializer,
)


class PrivacyRequestPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AdminPrivacyRequestListView(generics.ListAPIView):
    permission_classes = (IsAuthenticated, CanInspectPrivacyRequest)
    serializer_class = AdminPrivacyRequestSerializer
    pagination_class = PrivacyRequestPagination
    queryset = PrivacyRequest.objects.order_by("-requested_at", "-id")


class AdminPrivacyRequestDetailView(APIView):
    permission_classes = (IsAuthenticated, CanInspectPrivacyRequest)

    def get(self, request, request_id):
        closure_request = get_object_or_404(
            PrivacyRequest.objects.prefetch_related("events"), pk=request_id,
        )
        return Response(AdminPrivacyRequestDetailSerializer(closure_request).data)


class AdminPrivacyRequestTransitionView(ScopedRateLimitMixin, APIView):
    permission_classes = (IsAuthenticated, CanReviewPrivacyRequest)
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"POST"}

    def post(self, request, request_id):
        serializer = AdminTransitionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        closure_request = review_closure(
            actor=request.user, request_id=request_id, **serializer.validated_data,
        )
        return Response(AdminPrivacyRequestDetailSerializer(closure_request).data)


class ClosurePreparationBase(APIView):
    permission_classes = (IsAuthenticated, CanInspectPrivacyRequest)

    def get_request(self, request_id):
        return get_object_or_404(PrivacyRequest, pk=request_id)


class ClosureInventoryView(ClosurePreparationBase):
    def get(self, request, request_id):
        return Response(ClosurePlanSerializer(inspect_closure(self.get_request(request_id))).data)


class ClosurePlanView(ClosureInventoryView):
    pass


class ClosureAffectedEnrollmentsView(ClosurePreparationBase):
    def get(self, request, request_id):
        closure_request = self.get_request(request_id)
        paginator = PrivacyRequestPagination()
        page = paginator.paginate_queryset(affected_enrollments(closure_request), request, view=self)
        return paginator.get_paginated_response(AffectedEnrollmentSerializer(page, many=True).data)


class ClosurePendingView(ClosurePreparationBase):
    def get(self, request, request_id):
        closure_request = self.get_request(request_id)
        plan = inspect_closure(closure_request)
        latest = ClosurePreparation.objects.filter(request=closure_request).first()
        communications = ClosureCommunication.objects.filter(preparation=latest) if latest else ClosureCommunication.objects.none()
        counts = {status: communications.filter(status=status).count() for status in ClosureCommunication.Status.values}
        return Response({
            "solicitacao_id": str(closure_request.pk),
            "versao_solicitacao": closure_request.version,
            "bloqueios": plan["bloqueios"],
            "preparacao_id": latest.pk if latest else None,
            "preparacao_desatualizada": preparation_is_stale(latest, plan),
            "comunicacoes": counts,
            "execucao_possivel": False,
        })


class ClosurePreparationsView(ScopedRateLimitMixin, ClosurePreparationBase):
    permission_classes = (IsAuthenticated, CanReviewPrivacyRequest)
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"POST"}

    def get(self, request, request_id):
        closure_request = self.get_request(request_id)
        paginator = PrivacyRequestPagination()
        page = paginator.paginate_queryset(
            ClosurePreparation.objects.filter(request=closure_request), request, view=self,
        )
        return paginator.get_paginated_response(ClosurePreparationSerializer(page, many=True).data)

    def post(self, request, request_id):
        serializer = RegisterPreparationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        preparation, created = register_preparation(
            actor=request.user, request_id=request_id,
            expected_version=serializer.validated_data["expected_version"],
        )
        return Response(ClosurePreparationSerializer(preparation).data, status=201 if created else 200)


class ClosureCommunicationsView(ClosurePreparationBase):
    def get(self, request, request_id):
        closure_request = self.get_request(request_id)
        latest = ClosurePreparation.objects.filter(request=closure_request).first()
        queryset = (
            ClosureCommunication.objects.filter(preparation=latest).select_related("enrollment")
            if latest else ClosureCommunication.objects.none()
        )
        paginator = PrivacyRequestPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(ClosureCommunicationSerializer(page, many=True).data)


class ClosureCommunicationUpdateView(ScopedRateLimitMixin, ClosurePreparationBase):
    permission_classes = (IsAuthenticated, CanReviewPrivacyRequest)
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"PATCH"}

    def patch(self, request, request_id, communication_id):
        serializer = UpdateCommunicationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        communication, _changed = update_communication(
            actor=request.user, request_id=request_id, communication_id=communication_id,
            **serializer.validated_data,
        )
        return Response(ClosureCommunicationSerializer(communication).data)


class ClosureEligibilityView(ClosurePreparationBase):
    def get(self, request, request_id):
        data = closure_eligibility(self.get_request(request_id))
        user = request.user
        permitted = user.is_staff and user.has_perm("users.execute_privacyrequest")
        preparation = ClosurePreparation.objects.filter(pk=data["preparacao_id"]).first() if data["preparacao_id"] else None
        data["pode_autorizar"] = bool(data["pode_autorizar"] and permitted and preparation and preparation.actor_id != user.pk)
        data["pode_executar"] = bool(data["pode_executar"] and permitted and preparation and preparation.actor_id != user.pk
                                      and not ClosureCancellationAuthorization.objects.filter(pk=data["autorizacao_id"], approved_by=user).exists())
        data["pode_reabrir_analise"] = bool(data["pode_reabrir_analise"] and permitted)
        data["pode_reativar"] = bool(data["status"] == PrivacyRequest.Status.COMPLETED and user.is_superuser)
        return Response(data)


class ClosureExecutionBase(ScopedRateLimitMixin, APIView):
    permission_classes = (IsAuthenticated, CanExecutePrivacyRequest)
    rate_limit_scope = "profile_write"
    rate_limit_methods = {"POST"}
    confirmation = ""

    def parse_version(self, request):
        serializer = ClosureVersionInputSerializer(data=request.data, context={"required_confirmation": self.confirmation})
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data["expected_version"]


class ClosureAuthorizationView(ClosureExecutionBase):
    confirmation = "AUTORIZAR ENCERRAMENTO"

    def post(self, request, request_id):
        closure_request, authorization, created = authorize_closure(
            actor=request.user, request_id=request_id, expected_version=self.parse_version(request),
        )
        return Response({"solicitacao_id": str(closure_request.pk), "status": closure_request.status,
                         "versao_solicitacao": closure_request.version, "autorizacao_id": authorization.pk},
                        status=201 if created else 200)


class ClosureExecuteView(ClosureExecutionBase):
    confirmation = "DESATIVAR CONTA"

    def post(self, request, request_id):
        closure_request, created = execute_closure(
            actor=request.user, request_id=request_id, expected_version=self.parse_version(request),
        )
        return Response({"solicitacao_id": str(closure_request.pk), "status": closure_request.status,
                         "versao_solicitacao": closure_request.version, "conta_ativa": False},
                        status=200)


class ClosureReactivateView(ClosureExecutionBase):
    confirmation = "REATIVAR CONTA"

    def post(self, request, request_id):
        closure_request, created = reactivate_closure(
            actor=request.user, request_id=request_id, expected_version=self.parse_version(request),
        )
        return Response({"solicitacao_id": str(closure_request.pk), "status": closure_request.status,
                         "versao_solicitacao": closure_request.version, "conta_ativa": True},
                        status=200)


class ClosureResetAuthorizationView(ClosureExecutionBase):
    confirmation = "REABRIR ANALISE"

    def post(self, request, request_id):
        closure_request = reset_closure_authorization(
            actor=request.user, request_id=request_id, expected_version=self.parse_version(request),
        )
        return Response({"solicitacao_id": str(closure_request.pk), "status": closure_request.status,
                         "versao_solicitacao": closure_request.version})
