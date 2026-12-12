from datetime import timedelta
from ipaddress import IPv6Address
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao
from apps.users.models import UserPreference


User = get_user_model()


class RegistrationRoleTests(APITestCase):
    def register(self, username, role):
        return self.client.post(
            reverse("register"),
            {
                "username": username,
                "email": f"{username}@example.test",
                "password": "StrongPass123!",
                "role": role,
            },
            format="json",
            REMOTE_ADDR=str(IPv6Address(uuid4().int)),
        )

    def test_public_registration_creates_common_user(self):
        response = self.register("common_user", "comum")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(username="common_user").role, "comum")

    def test_public_registration_creates_organizer(self):
        response = self.register("organizer_user", "organizador")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(username="organizer_user").role, "organizador")

    def test_public_registration_rejects_admin_role(self):
        response = self.register("admin_user", "admin")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="admin_user").exists())

    def test_user_cannot_change_own_role(self):
        user = User.objects.create_user(username="participant", password="pass", role="comum")
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            reverse("perfil"), {"role": "admin"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.role, "comum")


class UserPreferenceModelTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="preference_model_user", password="pass", role="comum"
        )

    def test_empty_preferences_default_to_inactive(self):
        preference = UserPreference.objects.create(user=self.user)

        self.assertFalse(preference.personalizacao_ativa)
        self.assertEqual(preference.categorias_interesse, [])
        self.assertEqual(preference.habilidades, [])
        self.assertIsNone(preference.localizacao_referencia)

    def test_invalid_category_is_rejected_by_model_validation(self):
        preference = UserPreference(
            user=self.user,
            categorias_interesse=["categoria-inexistente"],
        )

        with self.assertRaises(ValidationError):
            preference.full_clean()

    def test_radius_requires_location_and_is_limited(self):
        without_location = UserPreference(user=self.user, raio_km=10)
        with self.assertRaises(ValidationError):
            without_location.full_clean()

        too_far = UserPreference(
            user=self.user,
            localizacao_referencia=Point(-35.7, -9.6, srid=4326),
            raio_km=UserPreference.MAX_RADIUS_KM + 1,
        )
        with self.assertRaises(ValidationError):
            too_far.full_clean()

    def test_model_rejects_coordinates_outside_geographic_bounds(self):
        preference = UserPreference(
            user=self.user,
            localizacao_referencia=Point(181, 0, srid=4326),
        )

        with self.assertRaises(ValidationError):
            preference.full_clean()


class UserPreferenceAPITests(APITestCase):
    def setUp(self):
        self.participant = User.objects.create_user(
            username="preference_participant", password="pass", role="comum"
        )
        self.other_participant = User.objects.create_user(
            username="preference_other", password="pass", role="comum"
        )
        self.organizer = User.objects.create_user(
            username="preference_organizer", password="pass", role="organizador"
        )
        self.admin = User.objects.create_user(
            username="preference_admin", password="pass", role="admin"
        )
        self.url = reverse("preferencias")

    def test_get_returns_empty_preferences_without_creating_a_record(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["personalizacao_ativa"])
        self.assertEqual(response.data["categorias_interesse"], [])
        self.assertIsNone(response.data["localizacao_referencia"])
        self.assertFalse(response.data["cadastradas"])
        self.assertFalse(UserPreference.objects.filter(user=self.participant).exists())

    def test_get_existing_preferences_distinguishes_inactive_from_absent(self):
        UserPreference.objects.create(
            user=self.participant,
            categorias_interesse=["educacao"],
            personalizacao_ativa=False,
        )
        self.client.force_authenticate(user=self.participant)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["cadastradas"])
        self.assertFalse(response.data["personalizacao_ativa"])
        self.assertEqual(response.data["categorias_interesse"], ["educacao"])

    def test_anonymous_user_is_rejected(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_organizer_and_admin_cannot_access_participant_preferences(self):
        for user in (self.organizer, self.admin):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user=user)
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_patch_updates_and_normalizes_preferences(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url,
            {
                "categorias_interesse": ["educacao", "educacao"],
                "habilidades": ["  Primeiros   socorros ", "primeiros socorros", "Fotografia"],
                "dias_disponiveis": ["segunda", "sabado"],
                "periodos_disponiveis": ["manha", "noite"],
                "personalizacao_ativa": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["categorias_interesse"], ["educacao"])
        self.assertEqual(response.data["habilidades"], ["Primeiros socorros", "Fotografia"])
        self.assertTrue(response.data["personalizacao_ativa"])
        self.assertTrue(response.data["cadastradas"])

    def test_patch_preserves_fields_not_sent(self):
        preference = UserPreference.objects.create(
            user=self.participant,
            categorias_interesse=["educacao"],
            habilidades=["Fotografia"],
        )
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(self.url, {"regiao_interesse": "Centro"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        preference.refresh_from_db()
        self.assertEqual(preference.categorias_interesse, ["educacao"])
        self.assertEqual(preference.habilidades, ["Fotografia"])
        self.assertEqual(preference.regiao_interesse, "Centro")

    def test_invalid_categories_are_rejected(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url, {"categorias_interesse": ["invalida"]}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_weekday_and_period_are_rejected(self):
        self.client.force_authenticate(user=self.participant)

        for payload in (
            {"dias_disponiveis": ["dia-invalido"]},
            {"periodos_disponiveis": ["madrugada"]},
        ):
            with self.subTest(payload=payload):
                response = self.client.patch(self.url, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_habilidades_reject_blank_and_overlong_items(self):
        self.client.force_authenticate(user=self.participant)

        for value in (["  "], ["x" * 81]):
            with self.subTest(value=value):
                response = self.client.patch(self.url, {"habilidades": value}, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_location_coordinates_are_validated(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url,
            {"localizacao_referencia": {"latitude": 91, "longitude": 0}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        bad_longitude = self.client.patch(
            self.url,
            {"localizacao_referencia": {"latitude": 0, "longitude": 181}},
            format="json",
        )
        self.assertEqual(bad_longitude.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_finite_coordinates_are_rejected(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url,
            {"localizacao_referencia": {"latitude": "NaN", "longitude": 0}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_radius_requires_location_and_has_maximum(self):
        self.client.force_authenticate(user=self.participant)

        without_location = self.client.patch(self.url, {"raio_km": 10}, format="json")
        self.assertEqual(without_location.status_code, status.HTTP_400_BAD_REQUEST)

        too_far = self.client.patch(
            self.url,
            {
                "localizacao_referencia": {"latitude": -9.6, "longitude": -35.7},
                "raio_km": UserPreference.MAX_RADIUS_KM + 1,
            },
            format="json",
        )
        self.assertEqual(too_far.status_code, status.HTTP_400_BAD_REQUEST)

    def test_location_can_be_stored_without_radius(self):
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url,
            {"localizacao_referencia": {"latitude": -9.6, "longitude": -35.7}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["localizacao_referencia"]["latitude"], -9.6)
        self.assertIsNone(response.data["raio_km"])

    def test_location_is_stored_with_supplied_precision(self):
        self.client.force_authenticate(user=self.participant)
        response = self.client.patch(
            self.url,
            {"localizacao_referencia": {"latitude": -9.600123, "longitude": -35.700456}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        preference = UserPreference.objects.get(user=self.participant)
        self.assertAlmostEqual(preference.localizacao_referencia.y, -9.600123, places=6)
        self.assertAlmostEqual(preference.localizacao_referencia.x, -35.700456, places=6)

    def test_deactivate_preserves_saved_preferences(self):
        preference = UserPreference.objects.create(
            user=self.participant,
            categorias_interesse=["educacao"],
            personalizacao_ativa=True,
        )
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            self.url, {"personalizacao_ativa": False}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        preference.refresh_from_db()
        self.assertFalse(preference.personalizacao_ativa)
        self.assertEqual(preference.categorias_interesse, ["educacao"])
        self.assertTrue(response.data["cadastradas"])

    def test_preferences_are_scoped_to_authenticated_user(self):
        UserPreference.objects.create(
            user=self.other_participant,
            categorias_interesse=["cultura"],
        )
        self.client.force_authenticate(user=self.participant)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["categorias_interesse"], [])

    def test_delete_removes_only_preferences_and_get_stays_read_only(self):
        preference = UserPreference.objects.create(
            user=self.participant,
            categorias_interesse=["educacao"],
        )
        self.client.force_authenticate(user=self.participant)

        deleted = self.client.delete(self.url)
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(UserPreference.objects.filter(pk=preference.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.participant.pk).exists())

        event = EventoSocial.objects.create(
            titulo="Evento mantido",
            descricao="Evento para validar a exclusão isolada das preferências.",
            categoria="educacao",
            vagas=2,
            data_hora=timezone.now() + timedelta(days=1),
            localizacao=Point(-35.7, -9.6, srid=4326),
            organizador=self.organizer,
        )
        registration = Inscricao.objects.create(
            evento=event,
            participante=self.participant,
            status="confirmada",
        )
        self.assertTrue(EventoSocial.objects.filter(pk=event.pk).exists())
        self.assertTrue(Inscricao.objects.filter(pk=registration.pk).exists())

        fetched = self.client.get(self.url)
        self.assertEqual(fetched.status_code, status.HTTP_200_OK)
        self.assertFalse(fetched.data["personalizacao_ativa"])
        self.assertEqual(fetched.data["categorias_interesse"], [])
        self.assertFalse(fetched.data["cadastradas"])
        self.assertFalse(UserPreference.objects.filter(user=self.participant).exists())

    def test_patch_cannot_set_owner_or_access_another_user_id(self):
        UserPreference.objects.create(user=self.other_participant)
        self.client.force_authenticate(user=self.participant)

        response = self.client.patch(
            f"{self.url}?user={self.other_participant.pk}",
            {"user": self.other_participant.pk, "personalizacao_ativa": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            UserPreference.objects.get(user=self.participant).personalizacao_ativa
        )
        self.assertFalse(
            UserPreference.objects.get(user=self.other_participant).personalizacao_ativa
        )
