from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from ipaddress import IPv6Address
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.db import connection
from django.test import RequestFactory, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.users.models import PrivacyRequest, PrivacyRequestEvent, UserPreference


User = get_user_model()


def make_event(organizer):
    return EventoSocial.objects.create(
        titulo="Evento mantido", descricao="Teste", categoria="educacao",
        vagas=1, data_hora=timezone.now() + timedelta(days=5),
        localizacao=Point(-35.7, -9.6, srid=4326), organizador=organizer,
    )


class ClosureRequestAPITests(APITestCase):
    def setUp(self):
        self.subject = User.objects.create_user(
            username="closure-person", password="StrongPass123!", role="comum",
        )
        self.other = User.objects.create_user(
            username="closure-other", password="StrongPass123!", role="comum",
        )
        self.organizer = User.objects.create_user(username="closure-org", role="organizador")
        self.url = reverse("closure-request")
        self.client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))
        self.access = str(RefreshToken.for_user(self.subject).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access}")

    def test_jwt_request_creates_minimal_record_and_audit_event(self):
        response = self.client.post(self.url, {"reason_code": "privacy"}, format="json")
        self.assertEqual(response.status_code, 202)
        closure = PrivacyRequest.objects.get(pk=response.data["id"])
        self.assertEqual(closure.subject_id, self.subject.pk)
        self.assertEqual(closure.status, "solicitada")
        self.assertEqual(closure.version, 1)
        self.assertEqual(set(response.data), {"id", "status", "requested_at", "updated_at", "version", "public_message", "can_cancel"})
        event = PrivacyRequestEvent.objects.get(request=closure)
        self.assertEqual(event.actor_id, self.subject.pk)
        self.assertEqual((event.previous_status, event.next_status, event.reason_code), ("", "solicitada", "privacy"))

    def test_empty_body_is_allowed_and_duplicate_is_idempotent(self):
        first = self.client.post(self.url, {}, format="json")
        repeated = self.client.post(self.url, {}, format="json")
        self.assertEqual((first.status_code, repeated.status_code), (202, 200))
        self.assertEqual(first.data["id"], repeated.data["id"])
        self.assertEqual(PrivacyRequest.objects.filter(subject=self.subject).count(), 1)
        self.assertEqual(PrivacyRequestEvent.objects.count(), 1)

    def test_client_cannot_choose_user_or_send_free_text(self):
        for payload in ({"user_id": self.other.pk}, {"reason_code": "private details"}, {"reason": "free text"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post(self.url, payload, format="json").status_code, 400)
        self.assertFalse(PrivacyRequest.objects.exists())

    def test_anonymous_requests_are_rejected(self):
        self.client.credentials()
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 401)

    def test_get_returns_only_subject_records_and_no_audit_details(self):
        own = self.client.post(self.url, {}, format="json").data
        PrivacyRequest.objects.create(subject=self.other)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], own["id"])
        self.assertNotIn("subject", str(response.data))
        self.assertNotIn("actor", str(response.data))
        self.assertNotIn("closure-other", str(response.data))

    def test_cancel_is_authorized_idempotent_and_audited_once(self):
        created = self.client.post(self.url, {}, format="json").data
        cancel_url = reverse("closure-request-cancel", kwargs={"request_id": created["id"]})
        first = self.client.post(cancel_url, {}, format="json")
        second = self.client.post(cancel_url, {}, format="json")
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertEqual((first.data["status"], second.data["status"]), ("cancelada", "cancelada"))
        self.assertEqual(first.data["version"], 2)
        self.assertEqual(second.data["version"], 2)
        self.assertEqual(PrivacyRequestEvent.objects.filter(request_id=created["id"]).count(), 2)
        cancellation = PrivacyRequestEvent.objects.filter(request_id=created["id"]).last()
        self.assertEqual((cancellation.previous_status, cancellation.next_status), ("solicitada", "cancelada"))

    def test_other_subject_cannot_cancel_or_read_by_id(self):
        other_request = PrivacyRequest.objects.create(subject=self.other)
        url = reverse("closure-request-cancel", kwargs={"request_id": other_request.pk})
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 404)
        self.assertEqual(PrivacyRequest.objects.get(pk=other_request.pk).status, "solicitada")

    def test_cancelled_request_allows_new_request_without_erasing_history(self):
        first = self.client.post(self.url, {}, format="json").data
        self.client.post(reverse("closure-request-cancel", kwargs={"request_id": first["id"]}))
        second = self.client.post(self.url, {}, format="json")
        self.assertEqual(second.status_code, 202)
        self.assertNotEqual(first["id"], second.data["id"])
        self.assertEqual(PrivacyRequest.objects.filter(subject=self.subject).count(), 2)
        self.assertEqual(PrivacyRequestEvent.objects.count(), 3)

    def test_request_and_cancel_leave_account_jwt_and_operational_data_unchanged(self):
        event = make_event(self.organizer)
        confirmed = Inscricao.objects.create(participante=self.subject, evento=event, status="confirmada")
        pending = Inscricao.objects.create(participante=self.other, evento=event, status="pendente")
        rating = AvaliacaoEvento.objects.create(participante=self.subject, evento=event, nota=5)
        preference = UserPreference.objects.create(user=self.subject, personalizacao_ativa=True)
        created = self.client.post(self.url, {}, format="json")
        self.client.post(reverse("closure-request-cancel", kwargs={"request_id": created.data["id"]}))
        self.subject.refresh_from_db()
        self.assertTrue(self.subject.is_active)
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 200)
        self.assertEqual(Inscricao.objects.get(pk=confirmed.pk).status, "confirmada")
        self.assertEqual(Inscricao.objects.get(pk=pending.pk).status, "pendente")
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=rating.pk).exists())
        self.assertTrue(UserPreference.objects.filter(pk=preference.pk).exists())
        self.assertEqual(
            self.client.post(reverse("token_refresh"), {"refresh": str(RefreshToken.for_user(self.subject))}, format="json").status_code,
            200,
        )
        self.assertEqual(self.client.delete(reverse("evento-detail", kwargs={"pk": event.pk})).status_code, 403)

    def test_direct_profile_delete_has_controlled_conflict_for_open_and_cancelled(self):
        created = self.client.post(self.url, {}, format="json").data
        for state in ("solicitada", "cancelada"):
            with self.subTest(state=state):
                if state == "cancelada":
                    self.client.post(reverse("closure-request-cancel", kwargs={"request_id": created["id"]}))
                response = self.client.delete(reverse("perfil"))
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.data["code"], "account_deletion_conflict")
                self.assertTrue(User.objects.filter(pk=self.subject.pk).exists())
                self.assertTrue(PrivacyRequest.objects.filter(pk=created["id"]).exists())

    def test_admin_deletion_stays_blocked_by_request(self):
        self.client.post(self.url, {}, format="json")
        staff = User.objects.create_superuser("closure-staff", "staff@example.test", "StrongPass123!")
        model_admin = admin.site._registry[User]
        request = RequestFactory().get("/admin/")
        request.user = staff
        self.assertFalse(model_admin.has_delete_permission(request, self.subject))
        self.client.force_login(staff)
        url = reverse("admin:users_customuser_delete", args=[self.subject.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.subject.pk).exists())

    def test_audit_failure_rolls_back_creation_and_cancellation(self):
        with patch.object(PrivacyRequestEvent.objects, "create", side_effect=RuntimeError("audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, {}, format="json")
        self.assertFalse(PrivacyRequest.objects.exists())
        created = self.client.post(self.url, {}, format="json").data
        with patch.object(PrivacyRequestEvent.objects, "create", side_effect=RuntimeError("audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("closure-request-cancel", kwargs={"request_id": created["id"]}))
        closure = PrivacyRequest.objects.get(pk=created["id"])
        self.assertEqual((closure.status, closure.version), ("solicitada", 1))
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=closure).count(), 1)


class ClosureRequestConcurrencyTests(TransactionTestCase):
    def test_two_simultaneous_requests_create_one_open_request(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        subject = User.objects.create_user(username="closure-race", role="comum")
        barrier = Barrier(2)

        def create_request():
            client = APIClient()
            client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))
            client.force_authenticate(user=subject)
            barrier.wait(timeout=10)
            return client.post(reverse("closure-request"), {}, format="json").status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: create_request(), range(2)))
        self.assertCountEqual(results, [202, 200])
        self.assertEqual(PrivacyRequest.objects.filter(subject=subject, status="solicitada").count(), 1)
        self.assertEqual(PrivacyRequestEvent.objects.filter(request__subject=subject).count(), 1)
