from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial


User = get_user_model()


class RoleBasedEventPermissionTests(APITestCase):
    def setUp(self):
        self.participant = User.objects.create_user(
            username="participant", password="pass", role="comum"
        )
        self.organizer = User.objects.create_user(
            username="organizer", password="pass", role="organizador"
        )
        self.other_organizer = User.objects.create_user(
            username="other-organizer", password="pass", role="organizador"
        )
        self.admin = User.objects.create_user(
            username="admin-role", password="pass", role="admin"
        )
        self.event = EventoSocial.objects.create(
            titulo="Evento próprio",
            descricao="Descrição do evento",
            categoria="educacao",
            vagas=10,
            data_hora=timezone.now() + timedelta(days=5),
            localizacao=Point(-35.7, -9.6, srid=4326),
            organizador=self.organizer,
        )
        self.create_payload = {
            "titulo": "Novo evento",
            "descricao": "Descrição do novo evento",
            "categoria": "educacao",
            "vagas": 10,
            "data_hora": (timezone.now() + timedelta(days=6)).isoformat(),
            "latitude": -9.6,
            "longitude": -35.7,
        }

    def test_public_can_list_and_view_events(self):
        list_response = self.client.get(reverse("evento-list-create"))
        detail_response = self.client.get(
            reverse("evento-detail", kwargs={"pk": self.event.id})
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

    def test_participant_cannot_create_event(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.post(
            reverse("evento-list-create"), self.create_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_organizer_can_create_event(self):
        self.client.force_authenticate(user=self.organizer)

        response = self.client.post(
            reverse("evento-list-create"), self.create_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["organizador"], self.organizer.id)

    def test_organizer_can_edit_own_event(self):
        self.client.force_authenticate(user=self.organizer)

        response = self.client.patch(
            reverse("evento-detail", kwargs={"pk": self.event.id}),
            {"titulo": "Título atualizado"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.event.refresh_from_db()
        self.assertEqual(self.event.titulo, "Título atualizado")

    def test_organizer_cannot_edit_another_organizers_event(self):
        self.client.force_authenticate(user=self.other_organizer)

        response = self.client.patch(
            reverse("evento-detail", kwargs={"pk": self.event.id}),
            {"titulo": "Alteração indevida"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_organizer_cannot_delete_another_organizers_event(self):
        self.client.force_authenticate(user=self.other_organizer)

        response = self.client.delete(
            reverse("evento-detail", kwargs={"pk": self.event.id})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(EventoSocial.objects.filter(pk=self.event.pk).exists())

    def test_participant_cannot_access_impact_dashboard(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.get(reverse("impacto-social"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_organizer_and_admin_can_access_impact_dashboard(self):
        for user in (self.organizer, self.admin):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user=user)
                response = self.client.get(reverse("impacto-social"))
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_organizer_cannot_access_participant_agenda_endpoint(self):
        self.client.force_authenticate(user=self.organizer)

        response = self.client.get(reverse("minhas-inscricoes"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_manage_another_organizers_event(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            reverse("evento-detail", kwargs={"pk": self.event.id}),
            {"titulo": "Atualizado pela administração"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
