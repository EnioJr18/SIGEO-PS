from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.admin.models import LogEntry
from django.contrib.gis.geos import Point
from django.db import transaction
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.users.models import UserPreference
from apps.users.views import UserProfileView


User = get_user_model()


def make_event(organizer):
    return EventoSocial.objects.create(
        titulo='Evento com histórico',
        descricao='Descrição de teste',
        categoria='educacao',
        vagas=2,
        data_hora=timezone.now() + timedelta(days=3),
        localizacao=Point(-35.7, -9.6, srid=4326),
        organizador=organizer,
    )


class AccountDeletionTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username='organizer', password='StrongPass123!', role='organizador',
        )
        self.participant = User.objects.create_user(
            username='participant', email='participant@example.test',
            password='StrongPass123!', role='comum',
        )
        self.other_participant = User.objects.create_user(
            username='other', password='StrongPass123!', role='comum',
        )
        self.url = reverse('perfil')

    def delete_as(self, user, data=None):
        self.client.force_authenticate(user=user)
        return self.client.delete(self.url, data=data or {}, format='json')

    def assert_conflict(self, response):
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'account_deletion_conflict')
        self.assertIn('procedimento específico', response.data['detail'])
        self.assertNotIn('participant@example.test', str(response.data))
        self.assertNotIn('other', str(response.data))

    def test_organizer_with_event_keeps_other_users_records(self):
        event = make_event(self.organizer)
        enrollment = Inscricao.objects.create(
            participante=self.participant, evento=event, status='confirmada',
        )
        rating = AvaliacaoEvento.objects.create(
            participante=self.participant, evento=event, nota=5,
        )
        response = self.delete_as(self.organizer)
        self.assert_conflict(response)
        self.assertTrue(User.objects.filter(pk=self.organizer.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.participant.pk).exists())
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        self.assertTrue(Inscricao.objects.filter(pk=enrollment.pk).exists())
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=rating.pk).exists())

    def test_organizer_without_related_records_can_delete(self):
        response = self.delete_as(self.organizer)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(pk=self.organizer.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.participant.pk).exists())

    def test_participant_with_confirmed_enrollment_cannot_bypass_waitlist_service(self):
        event = make_event(self.organizer)
        confirmed = Inscricao.objects.create(
            participante=self.participant, evento=event, status='confirmada',
        )
        waiting = Inscricao.objects.create(
            participante=self.other_participant, evento=event, status='pendente',
        )
        self.assert_conflict(self.delete_as(self.participant))
        self.assertTrue(User.objects.filter(pk=self.participant.pk).exists())
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        confirmed.refresh_from_db()
        waiting.refresh_from_db()
        self.assertEqual(confirmed.status, 'confirmada')
        self.assertEqual(waiting.status, 'pendente')

    def test_pending_and_cancelled_enrollments_are_preserved(self):
        for enrollment_status in ('pendente', 'cancelada'):
            with self.subTest(status=enrollment_status):
                event = make_event(self.organizer)
                enrollment = Inscricao.objects.create(
                    participante=self.participant, evento=event,
                    status=enrollment_status,
                )
                self.assert_conflict(self.delete_as(self.participant))
                self.assertTrue(Inscricao.objects.filter(pk=enrollment.pk).exists())
                enrollment.delete()
                event.delete()

    def test_participant_with_rating_is_blocked_even_without_enrollment(self):
        event = make_event(self.organizer)
        rating = AvaliacaoEvento.objects.create(
            participante=self.participant, evento=event, nota=4,
        )
        self.assert_conflict(self.delete_as(self.participant))
        self.assertTrue(AvaliacaoEvento.objects.filter(pk=rating.pk).exists())

    def test_participant_without_operational_records_can_delete_preferences(self):
        preference = UserPreference.objects.create(user=self.participant)
        response = self.delete_as(self.participant)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(pk=self.participant.pk).exists())
        self.assertFalse(UserPreference.objects.filter(pk=preference.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.other_participant.pk).exists())

    def test_admin_with_operational_log_cannot_delete_it_through_profile(self):
        admin = User.objects.create_user(
            username='admin', password='StrongPass123!', role='admin', is_staff=True,
        )
        log = LogEntry.objects.create(
            user=admin, object_repr='Evento', action_flag=1,
        )
        self.assert_conflict(self.delete_as(admin))
        self.assertTrue(User.objects.filter(pk=admin.pk).exists())
        self.assertTrue(LogEntry.objects.filter(pk=log.pk).exists())

    def test_payload_cannot_select_another_account(self):
        event = make_event(self.organizer)
        Inscricao.objects.create(participante=self.participant, evento=event)
        response = self.delete_as(self.participant, {'id': self.other_participant.pk})
        self.assert_conflict(response)
        self.assertTrue(User.objects.filter(pk=self.other_participant.pk).exists())

    def test_error_after_delete_rolls_back_account_and_preferences(self):
        preference = UserPreference.objects.create(user=self.participant)

        def fail_after_delete(_view, user):
            user.delete()
            raise RuntimeError('simulated failure after delete')

        with patch.object(UserProfileView, 'perform_destroy', fail_after_delete):
            with self.assertRaises(RuntimeError):
                self.delete_as(self.participant)
        self.assertTrue(User.objects.filter(pk=self.participant.pk).exists())
        self.assertTrue(UserPreference.objects.filter(pk=preference.pk).exists())

    def test_anonymous_user_cannot_delete(self):
        self.client.force_authenticate(user=None)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AccountDeletionConcurrencyTests(TransactionTestCase):
    def test_event_committed_while_deletion_waits_prevents_account_delete(self):
        organizer = User.objects.create_user(
            username='race-organizer', password='StrongPass123!', role='organizador',
        )
        started = Event()

        def delete_account():
            client = APIClient()
            client.force_authenticate(user=organizer)
            started.set()
            return client.delete(reverse('perfil')).status_code

        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                User.objects.select_for_update().get(pk=organizer.pk)
                result = executor.submit(delete_account)
                self.assertTrue(started.wait(timeout=5))
                event = make_event(organizer)
            self.assertEqual(result.result(timeout=10), status.HTTP_409_CONFLICT)

        self.assertTrue(User.objects.filter(pk=organizer.pk).exists())
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
