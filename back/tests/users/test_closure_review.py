from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv6Address
from threading import Barrier, Event
from unittest.mock import patch
from uuid import uuid4

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.gis.geos import Point
from django.db import connection
from django.test import RequestFactory, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from datetime import timedelta

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from sigeo_core.throttling import RateLimitStorageUnavailable

from apps.users.services.privacy.requests import review_closure
from apps.users.models import PrivacyRequest, PrivacyRequestEvent

User = get_user_model()


class ClosureReviewTests(APITestCase):
    def setUp(self):
        self.subject = User.objects.create_user(username="subject", password="StrongPass123!", role="comum")
        self.other = User.objects.create_user(username="other", role="comum")
        self.reviewer = User.objects.create_user(username="reviewer", password="StrongPass123!", role="admin", is_staff=True)
        self.reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        self.organizer = User.objects.create_user(username="organizer", role="organizador")
        self.closure = PrivacyRequest.objects.create(subject=self.subject)
        self.list_url = reverse("admin-privacy-request-list")
        self.detail_url = reverse("admin-privacy-request-detail", kwargs={"request_id": self.closure.pk})
        self.transition_url = reverse("admin-privacy-request-transition", kwargs={"request_id": self.closure.pk})
        self.client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")

    def transition(self, action, reason, version):
        return self.client.post(self.transition_url, {
            "action": action, "reason_code": reason, "expected_version": version,
        }, format="json")

    def test_permission_list_detail_and_minimization(self):
        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        for user in (self.subject, self.organizer):
            self.auth(user)
            self.assertEqual(self.client.get(self.list_url).status_code, 403)
            self.assertEqual(self.client.get(self.detail_url).status_code, 403)
            self.assertEqual(self.transition("iniciar_analise", "review_started", 1).status_code, 403)
        staff_without_permission = User.objects.create_user(username="staff-no-permission", is_staff=True, role="admin")
        self.auth(staff_without_permission)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.auth(self.reviewer)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(set(response.data["results"][0]), {"id", "subject_id", "status", "requested_at", "updated_at", "version", "public_reason_code"})
        detail = self.client.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["events"], [])
        self.assertNotIn("email", str(detail.data))

    def test_all_valid_transitions_and_audit(self):
        self.auth(self.reviewer)
        steps = [
            ("iniciar_analise", "review_started", "em_analise"),
            ("registrar_pendencia", "information_pending", "suspensa"),
            ("retomar_analise", "review_resumed", "em_analise"),
            ("indeferir", "rejection_unverified", "indeferida"),
        ]
        for version, (action, reason, expected_status) in enumerate(steps, start=1):
            response = self.transition(action, reason, version)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual((response.data["status"], response.data["version"]), (expected_status, version + 1))
            event = PrivacyRequestEvent.objects.get(request=self.closure, version=version + 1)
            self.assertEqual((event.actor_id, event.reason_code, event.next_status), (self.reviewer.pk, reason, expected_status))
        self.subject.refresh_from_db()
        self.assertTrue(self.subject.is_active)
        self.auth(self.subject)
        own = self.client.get(reverse("closure-request"))
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.data[0]["status"], "indeferida")
        self.assertIn("indeferida", own.data[0]["public_message"])
        self.assertNotIn("actor", str(own.data))
        self.assertEqual(self.client.post(reverse("closure-request-cancel", kwargs={"request_id": self.closure.pk})).status_code, 409)
        self.assertEqual(self.client.delete(reverse("perfil")).status_code, 409)
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 200)
        repeated = self.client.post(reverse("closure-request"), {}, format="json")
        self.assertEqual(repeated.status_code, 202)
        self.assertNotEqual(repeated.data["id"], str(self.closure.pk))

    def test_conflicts_invalid_actions_and_rollback(self):
        self.auth(self.reviewer)
        self.assertEqual(self.transition("em_execucao", "review_started", 1).status_code, 400)
        self.assertEqual(self.transition("concluida", "review_started", 1).status_code, 400)
        self.assertEqual(self.transition("iniciar_analise", "information_pending", 1).status_code, 400)
        self.assertEqual(self.transition("registrar_pendencia", "operational_pending", 1).status_code, 409)
        self.assertEqual(self.transition("iniciar_analise", "review_started", 2).data["code"], "closure_transition_conflict")
        with patch.object(PrivacyRequestEvent.objects, "create", side_effect=RuntimeError("audit failed")):
            with self.assertRaises(RuntimeError):
                self.transition("iniciar_analise", "review_started", 1)
        self.closure.refresh_from_db()
        self.assertEqual((self.closure.status, self.closure.version), ("solicitada", 1))
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=self.closure).count(), 0)

    def test_subject_cancellation_during_review_and_suspension(self):
        self.auth(self.reviewer)
        self.assertEqual(self.transition("iniciar_analise", "review_started", 1).status_code, 200)
        self.auth(self.subject)
        cancelled = self.client.post(reverse("closure-request-cancel", kwargs={"request_id": self.closure.pk}))
        self.assertEqual((cancelled.status_code, cancelled.data["status"]), (200, "cancelada"))
        self.auth(self.reviewer)
        self.assertEqual(self.transition("registrar_pendencia", "operational_pending", 2).status_code, 409)
        second = PrivacyRequest.objects.create(subject=self.other)
        self.assertEqual(self.client.post(reverse("admin-privacy-request-transition", kwargs={"request_id": second.pk}), {"action":"iniciar_analise","reason_code":"review_started","expected_version":1}, format="json").status_code, 200)
        self.assertEqual(self.client.post(reverse("admin-privacy-request-transition", kwargs={"request_id": second.pk}), {"action":"registrar_pendencia","reason_code":"operational_pending","expected_version":2}, format="json").status_code, 200)
        self.auth(self.other)
        result = self.client.post(reverse("closure-request-cancel", kwargs={"request_id": second.pk}))
        self.assertEqual(result.data["status"], "cancelada")
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=second).last().previous_status, "suspensa")

    def test_admin_is_read_only(self):
        model_admin = admin.site._registry[PrivacyRequest]
        request = RequestFactory().get("/admin/")
        request.user = self.reviewer
        self.assertTrue(model_admin.has_view_permission(request, self.closure))
        self.assertFalse(model_admin.has_change_permission(request, self.closure))
        self.assertFalse(model_admin.has_delete_permission(request, self.closure))
        self.assertFalse(model_admin.has_add_permission(request))

    def test_review_preserves_operational_data_and_jwt(self):
        event = EventoSocial.objects.create(
            titulo="Conservado", descricao="Teste", categoria="educacao", vagas=2,
            data_hora=timezone.now() + timedelta(days=4),
            localizacao=Point(-35.7, -9.6, srid=4326), organizador=self.organizer,
        )
        enrollment = Inscricao.objects.create(participante=self.subject, evento=event, status="confirmada")
        rating = AvaliacaoEvento.objects.create(participante=self.subject, evento=event, nota=4)
        token = str(RefreshToken.for_user(self.subject).access_token)
        self.auth(self.reviewer)
        self.assertEqual(self.transition("iniciar_analise", "review_started", 1).status_code, 200)
        self.assertEqual(self.transition("registrar_pendencia", "operational_pending", 2).status_code, 200)
        self.subject.refresh_from_db()
        self.assertTrue(self.subject.is_active)
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        self.assertEqual(Inscricao.objects.get(pk=enrollment.pk).status, "confirmada")
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=rating.pk).exists())
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 200)
        self.assertEqual(self.client.delete(reverse("evento-detail", kwargs={"pk": event.pk})).status_code, 403)
        self.assertEqual(self.client.post(reverse("closure-request"), {}, format="json").data["id"], str(self.closure.pk))

    def test_admin_transition_rate_and_storage_failures_are_controlled(self):
        self.auth(self.reviewer)
        with patch("sigeo_core.throttling._check_windows", return_value=(False, 30)):
            response = self.transition("iniciar_analise", "review_started", 1)
        self.assertEqual(response.status_code, 429)
        with patch("sigeo_core.throttling._increment_counter", side_effect=RateLimitStorageUnavailable()):
            response = self.transition("iniciar_analise", "review_started", 1)
        self.assertEqual(response.status_code, 503)
        self.closure.refresh_from_db()
        self.assertEqual((self.closure.status, self.closure.version), ("solicitada", 1))
        self.assertFalse(PrivacyRequestEvent.objects.filter(request=self.closure).exists())


class ClosureReviewConcurrencyTests(TransactionTestCase):
    def test_competing_transitions_have_one_winner(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        subject = User.objects.create_user(username="concurrent-subject")
        reviewer = User.objects.create_user(username="concurrent-reviewer", role="admin", is_staff=True)
        reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        closure = PrivacyRequest.objects.create(subject=subject)
        barrier = Barrier(2)

        def run():
            reviewer_copy = User.objects.get(pk=reviewer.pk)
            barrier.wait(timeout=10)
            try:
                review_closure(actor=reviewer_copy, request_id=closure.pk, action="iniciar_analise", reason_code="review_started", expected_version=1)
                return 200
            except Exception as exc:
                if getattr(exc, "status_code", None) == 409:
                    return 409
                raise

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertCountEqual(list(executor.map(lambda _: run(), range(2))), [200, 409])
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=closure).count(), 1)
        closure.refresh_from_db()
        self.assertEqual((closure.status, closure.version), ("em_analise", 2))

    def test_subject_cancellation_and_admin_review_are_serialized_both_orders(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        for winner in ("subject", "admin"):
            with self.subTest(winner=winner):
                subject = User.objects.create_user(username=f"race-subject-{winner}", role="comum")
                reviewer = User.objects.create_user(username=f"race-reviewer-{winner}", role="admin", is_staff=True)
                reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
                closure = PrivacyRequest.objects.create(subject=subject)
                cancel_url = reverse("closure-request-cancel", kwargs={"request_id": closure.pk})
                review_url = reverse("admin-privacy-request-transition", kwargs={"request_id": closure.pk})
                at_audit = Event()
                loser_entered = Event()
                release_winner = Event()
                original_create = PrivacyRequestEvent.objects.create

                def intercept_audit(*args, **kwargs):
                    reason = "subject_cancel" if winner == "subject" else "review_started"
                    if kwargs.get("reason_code") == reason:
                        at_audit.set()
                        if not release_winner.wait(timeout=10):
                            raise AssertionError("The winning transaction was not released")
                    return original_create(*args, **kwargs)

                def cancel(*, loser=False):
                    client = APIClient()
                    client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))
                    client.force_authenticate(user=User.objects.get(pk=subject.pk))
                    if loser:
                        loser_entered.set()
                    response = client.post(cancel_url, {}, format="json")
                    return response.status_code, response.data

                def review(*, loser=False):
                    client = APIClient()
                    client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))
                    client.force_authenticate(user=User.objects.get(pk=reviewer.pk))
                    if loser:
                        loser_entered.set()
                    response = client.post(review_url, {
                        "action": "iniciar_analise", "expected_version": 1, "reason_code": "review_started",
                    }, format="json")
                    return response.status_code, response.data

                first = cancel if winner == "subject" else review
                second = review if winner == "subject" else cancel
                with patch.object(PrivacyRequestEvent.objects, "create", side_effect=intercept_audit):
                    with ThreadPoolExecutor(max_workers=2) as executor:
                        first_result = executor.submit(first)
                        self.assertTrue(at_audit.wait(timeout=10))
                        second_result = executor.submit(second, loser=True)
                        self.assertTrue(loser_entered.wait(timeout=10))
                        release_winner.set()
                        first_status, _first_data = first_result.result(timeout=10)
                        second_status, second_data = second_result.result(timeout=10)

                closure.refresh_from_db()
                events = list(PrivacyRequestEvent.objects.filter(request=closure).order_by("version"))
                if winner == "subject":
                    self.assertEqual((first_status, second_status), (200, 409))
                    self.assertEqual(second_data["code"], "closure_transition_conflict")
                    self.assertEqual((closure.status, closure.version), ("cancelada", 2))
                    self.assertEqual([(event.previous_status, event.next_status, event.version) for event in events], [
                        ("solicitada", "cancelada", 2),
                    ])
                else:
                    self.assertEqual((first_status, second_status), (200, 200))
                    self.assertEqual((closure.status, closure.version), ("cancelada", 3))
                    self.assertEqual([(event.previous_status, event.next_status, event.version) for event in events], [
                        ("solicitada", "em_analise", 2),
                        ("em_analise", "cancelada", 3),
                    ])
                self.assertEqual(len(events), 1 if winner == "subject" else 2)
