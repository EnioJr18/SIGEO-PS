from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event

from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction
from django.test import RequestFactory, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao


User = get_user_model()


def make_event(organizer):
    return EventoSocial.objects.create(
        titulo="Projeto protegido",
        descricao="Descrição de teste",
        categoria="educacao",
        vagas=2,
        data_hora=timezone.now() + timedelta(days=5),
        localizacao=Point(-35.7, -9.6, srid=4326),
        organizador=organizer,
    )


class EventDeletionApiTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="org-delete", role="organizador")
        self.other = User.objects.create_user(username="other-delete", role="organizador")
        self.participant = User.objects.create_user(
            username="participant-delete", email="private@example.test", role="comum"
        )
        self.admin = User.objects.create_user(username="admin-delete", role="admin")
        self.event = make_event(self.organizer)
        self.url = reverse("evento-detail", kwargs={"pk": self.event.pk})

    def delete_as(self, user):
        self.client.force_authenticate(user=user)
        return self.client.delete(self.url)

    def test_all_enrollment_statuses_block_and_preserve_history(self):
        for enrollment_status in ("confirmada", "pendente", "cancelada"):
            with self.subTest(status=enrollment_status):
                enrollment = Inscricao.objects.create(
                    evento=self.event, participante=self.participant, status=enrollment_status
                )
                response = self.delete_as(self.organizer)
                self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
                self.assertEqual(response.data["code"], "event_deletion_conflict")
                self.assertNotIn("private@example.test", str(response.data))
                self.assertNotIn("participant-delete", str(response.data))
                self.assertTrue(EventoSocial.objects.filter(pk=self.event.pk).exists())
                self.assertTrue(Inscricao.objects.filter(pk=enrollment.pk).exists())
                enrollment.delete()  # Cleanup only inside the isolated test database.

    def test_evaluation_blocks_and_preserves_record(self):
        rating = AvaliacaoEvento.objects.create(
            evento=self.event, participante=self.participant, nota=5
        )
        response = self.delete_as(self.organizer)
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(EventoSocial.objects.filter(pk=self.event.pk).exists())
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=rating.pk).exists())

    def test_owner_and_admin_can_delete_unlinked_event(self):
        for user in (self.organizer, self.admin):
            with self.subTest(role=user.role):
                event = make_event(self.organizer)
                self.client.force_authenticate(user=user)
                response = self.client.delete(reverse("evento-detail", kwargs={"pk": event.pk}))
                self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
                self.assertFalse(EventoSocial.objects.filter(pk=event.pk).exists())

    def test_other_organizer_cannot_delete_even_unlinked_event(self):
        self.assertEqual(self.delete_as(self.other).status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(EventoSocial.objects.filter(pk=self.event.pk).exists())

    def test_anonymous_cannot_delete(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.delete(self.url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(EventoSocial.objects.filter(pk=self.event.pk).exists())


class AdminAndCommandDeletionTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser(
            username="staff-delete", email="staff@example.test", password="StrongPass123!"
        )
        self.organizer = User.objects.create_user(username="org-admin-delete", role="organizador")
        self.participant = User.objects.create_user(username="person-admin-delete", role="comum")
        self.event = make_event(self.organizer)
        self.enrollment = Inscricao.objects.create(
            evento=self.event, participante=self.participant, status="confirmada"
        )
        self.rating = AvaliacaoEvento.objects.create(
            evento=self.event, participante=self.participant, nota=4
        )
        self.client.force_login(self.staff)

    def admin_delete_url(self, obj):
        opts = obj._meta
        return reverse(f"admin:{opts.app_label}_{opts.model_name}_delete", args=[obj.pk])

    def test_individual_admin_delete_preserves_linked_records(self):
        for obj in (self.organizer, self.participant, self.event, self.enrollment, self.rating):
            with self.subTest(model=obj._meta.model_name):
                response = self.client.post(self.admin_delete_url(obj), {"post": "yes"})
                self.assertEqual(response.status_code, 302)
                self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists())
        self.assertTrue(Inscricao.objects.filter(pk=self.enrollment.pk).exists())
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=self.rating.pk).exists())

    def test_admin_bulk_delete_action_is_unavailable(self):
        for obj in (self.organizer, self.event, self.enrollment, self.rating):
            model_admin = admin.site._registry[type(obj)]
            with self.subTest(model=obj._meta.model_name):
                request = RequestFactory().get("/admin/")
                request.user = self.staff
                self.assertNotIn("delete_selected", model_admin.get_actions(request))
                with self.assertRaises(PermissionDenied):
                    model_admin.delete_queryset(None, type(obj).objects.filter(pk=obj.pk))
                opts = obj._meta
                changelist = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
                self.client.post(changelist, {
                    "action": "delete_selected",
                    "_selected_action": [str(obj.pk)],
                    "index": "0",
                })
                self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists())

    def test_admin_can_delete_unlinked_event_and_user(self):
        event = make_event(self.organizer)
        self.assertEqual(self.client.post(self.admin_delete_url(event), {"post": "yes"}).status_code, 302)
        self.assertFalse(EventoSocial.objects.filter(pk=event.pk).exists())
        user = User.objects.create_user(username="unlinked-admin-delete", role="comum")
        self.assertEqual(self.client.post(self.admin_delete_url(user), {"post": "yes"}).status_code, 302)
        self.assertFalse(User.objects.filter(pk=user.pk).exists())

    def test_admin_log_blocks_user_deletion(self):
        target = User.objects.create_user(username="logged-admin-delete", role="comum")
        log = LogEntry.objects.create(user=target, object_repr="Registro", action_flag=1)
        self.assertEqual(self.client.post(self.admin_delete_url(target), {"post": "yes"}).status_code, 302)
        self.assertTrue(User.objects.filter(pk=target.pk).exists())
        self.assertTrue(LogEntry.objects.filter(pk=log.pk).exists())

    def test_popular_eventos_refuses_without_changing_data(self):
        before = (
            User.objects.count(), EventoSocial.objects.count(),
            Inscricao.objects.count(), AvaliacaoEvento.objects.count(),
        )
        with self.assertRaisesRegex(CommandError, "desabilitado"):
            call_command("popular_eventos")
        self.assertEqual(before, (
            User.objects.count(), EventoSocial.objects.count(),
            Inscricao.objects.count(), AvaliacaoEvento.objects.count(),
        ))


class EventDeletionConcurrencyTests(TransactionTestCase):
    def test_committed_enrollment_before_locked_delete_check_causes_conflict(self):
        organizer = User.objects.create_user(username="org-race-delete", role="organizador")
        participant = User.objects.create_user(username="person-race-delete", role="comum")
        event = make_event(organizer)
        started = Event()

        def delete_event():
            client = APIClient()
            client.force_authenticate(user=organizer)
            started.set()
            return client.delete(reverse("evento-detail", kwargs={"pk": event.pk})).status_code

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                EventoSocial.objects.select_for_update().get(pk=event.pk)
                future = pool.submit(delete_event)
                self.assertTrue(started.wait(timeout=5))
                enrollment = Inscricao.objects.create(
                    evento=event, participante=participant, status="confirmada"
                )
            self.assertEqual(future.result(timeout=10), status.HTTP_409_CONFLICT)

        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        self.assertTrue(Inscricao.objects.filter(pk=enrollment.pk).exists())
