from django.urls import path

from .admin_views import (
    AdminPrivacyRequestDetailView, AdminPrivacyRequestListView,
    AdminPrivacyRequestTransitionView,
    ClosureAffectedEnrollmentsView, ClosureCommunicationUpdateView,
    ClosureCommunicationsView, ClosureInventoryView, ClosurePendingView,
    ClosurePlanView, ClosurePreparationsView,
    ClosureEligibilityView, ClosureAuthorizationView, ClosureExecuteView, ClosureReactivateView,
    ClosureResetAuthorizationView,
)

urlpatterns = [
    path("", AdminPrivacyRequestListView.as_view(), name="admin-privacy-request-list"),
    path("<uuid:request_id>/", AdminPrivacyRequestDetailView.as_view(), name="admin-privacy-request-detail"),
    path("<uuid:request_id>/transicoes/", AdminPrivacyRequestTransitionView.as_view(), name="admin-privacy-request-transition"),
    path("<uuid:request_id>/vinculos/", ClosureInventoryView.as_view(), name="closure-inventory"),
    path("<uuid:request_id>/plano/", ClosurePlanView.as_view(), name="closure-plan"),
    path("<uuid:request_id>/pendencias/", ClosurePendingView.as_view(), name="closure-pending"),
    path("<uuid:request_id>/inscricoes-afetadas/", ClosureAffectedEnrollmentsView.as_view(), name="closure-affected-enrollments"),
    path("<uuid:request_id>/preparacoes/", ClosurePreparationsView.as_view(), name="closure-preparations"),
    path("<uuid:request_id>/comunicacoes/", ClosureCommunicationsView.as_view(), name="closure-communications"),
    path("<uuid:request_id>/comunicacoes/<int:communication_id>/", ClosureCommunicationUpdateView.as_view(), name="closure-communication-update"),
    path("<uuid:request_id>/elegibilidade/", ClosureEligibilityView.as_view(), name="closure-eligibility"),
    path("<uuid:request_id>/autorizar/", ClosureAuthorizationView.as_view(), name="closure-authorize"),
    path("<uuid:request_id>/executar/", ClosureExecuteView.as_view(), name="closure-execute"),
    path("<uuid:request_id>/reativar/", ClosureReactivateView.as_view(), name="closure-reactivate"),
    path("<uuid:request_id>/reabrir-analise/", ClosureResetAuthorizationView.as_view(), name="closure-reset-authorization"),
]
