from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao
from apps.users.models import UserPreference


User = get_user_model()


class ReceivedEnrollmentTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username='organizer', password='StrongPass123!', role='organizador',
        )
        self.other_organizer = User.objects.create_user(
            username='other-organizer', password='StrongPass123!', role='organizador',
        )
        self.admin = User.objects.create_user(
            username='admin', password='StrongPass123!', role='admin',
        )
        self.participant = User.objects.create_user(
            username='participant', email='participant@example.test',
            password='StrongPass123!', role='comum',
        )
        UserPreference.objects.create(
            user=self.participant, habilidades=['Fotografia'],
        )
        self.own_event = self.make_event(self.organizer)
        self.other_event = self.make_event(self.other_organizer)
        self.own_enrollment = Inscricao.objects.create(
            participante=self.participant, evento=self.own_event,
            status='confirmada',
        )
        self.foreign_enrollment = Inscricao.objects.create(
            participante=self.participant, evento=self.other_event,
            status='pendente',
        )
        self.url = reverse('inscricoes-recebidas')

    def make_event(self, organizer):
        return EventoSocial.objects.create(
            titulo='Evento', descricao='Descrição', categoria='educacao',
            vagas=5, data_hora=timezone.now() + timedelta(days=5),
            localizacao=Point(-35.7, -9.6, srid=4326), organizador=organizer,
        )

    def test_organizer_receives_only_requested_own_event(self):
        another_own_event = self.make_event(self.organizer)
        Inscricao.objects.create(
            participante=self.participant, evento=another_own_event,
            status='cancelada',
        )
        self.client.force_authenticate(user=self.organizer)

        response = self.client.get(self.url, {'evento': self.own_event.pk})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in response.data], [self.own_enrollment.pk])
        self.assertEqual(response.data[0]['status'], 'confirmada')
        self.assertEqual(response.data[0]['participante_email'], 'participant@example.test')
        serialized = str(response.data)
        self.assertNotIn('Fotografia', serialized)
        self.assertNotIn('password', serialized)
        self.assertNotIn('localizacao_referencia', serialized)

    def test_organizer_cannot_read_another_organizers_event(self):
        self.client.force_authenticate(user=self.organizer)
        response = self.client.get(self.url, {'evento': self.other_event.pk})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertNotIn('participant@example.test', str(response.data))

    def test_missing_and_invalid_event_ids_do_not_return_enrollments(self):
        self.client.force_authenticate(user=self.organizer)
        missing = self.client.get(self.url, {'evento': 999999})
        invalid = self.client.get(self.url, {'evento': 'invalid'})
        oversized = self.client.get(self.url, {'evento': '9' * 5000})
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('participant@example.test', str(missing.data))
        self.assertNotIn('participant@example.test', str(invalid.data))
        self.assertNotIn('participant@example.test', str(oversized.data))

    def test_anonymous_and_participant_cannot_read_received_enrollments(self):
        anonymous = self.client.get(self.url, {'evento': self.own_event.pk})
        self.client.force_authenticate(user=self.participant)
        participant = self.client.get(self.url, {'evento': self.own_event.pk})
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(participant.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_read_requested_event_and_statuses_are_preserved(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {'evento': self.other_event.pk})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in response.data], [self.foreign_enrollment.pk])
        self.assertEqual(response.data[0]['status'], 'pendente')

    def test_existing_unfiltered_contract_remains_limited_to_organizer(self):
        self.client.force_authenticate(user=self.organizer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in response.data], [self.own_enrollment.pk])

    def test_confirmed_pending_and_cancelled_statuses_remain_visible_for_event(self):
        waiting = User.objects.create_user(
            username='waiting', password='StrongPass123!', role='comum',
        )
        cancelled = User.objects.create_user(
            username='cancelled', password='StrongPass123!', role='comum',
        )
        Inscricao.objects.create(
            participante=waiting, evento=self.own_event, status='pendente',
        )
        Inscricao.objects.create(
            participante=cancelled, evento=self.own_event, status='cancelada',
        )
        self.client.force_authenticate(user=self.organizer)
        response = self.client.get(self.url, {'evento': self.own_event.pk})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertCountEqual(
            [item['status'] for item in response.data],
            ['confirmada', 'pendente', 'cancelada'],
        )
