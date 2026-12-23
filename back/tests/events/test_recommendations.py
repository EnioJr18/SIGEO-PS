from datetime import datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao
from apps.users.models import CustomUser, UserPreference
from sigeo_core.domain_choices import WEEKDAY_CHOICES


class RecommendationAPITests(APITestCase):
    def setUp(self):
        self.participant = CustomUser.objects.create_user(
            username="recommendation_participant",
            password="pass",
            role="comum",
        )
        self.other_participant = CustomUser.objects.create_user(
            username="recommendation_other",
            password="pass",
            role="comum",
        )
        self.organizer = CustomUser.objects.create_user(
            username="recommendation_organizer",
            password="pass",
            role="organizador",
        )
        self.admin = CustomUser.objects.create_user(
            username="recommendation_admin",
            password="pass",
            role="admin",
        )
        self.url = reverse("eventos-recomendados")

    def create_event(self, **overrides):
        defaults = {
            "titulo": "Projeto comunitário",
            "descricao": "Atividade de apoio comunitário.",
            "categoria": "educacao",
            "vagas": 10,
            "data_hora": timezone.now() + timedelta(days=14),
            "localizacao": Point(-35.7, -9.6, srid=4326),
            "organizador": self.organizer,
            "habilidades_desejadas": [],
        }
        defaults.update(overrides)
        return EventoSocial.objects.create(**defaults)

    def create_preferences(self, **overrides):
        defaults = {"personalizacao_ativa": True}
        defaults.update(overrides)
        return UserPreference.objects.create(user=self.participant, **defaults)

    def fetch_recommendations(self):
        self.client.force_authenticate(user=self.participant)
        return self.client.get(self.url)

    @staticmethod
    def next_local_datetime(*, weekday=None, hour=10, minute=0):
        current = timezone.localtime()
        target_day = current.date()
        if weekday is not None:
            days_ahead = (weekday - current.weekday()) % 7
            target_day += timedelta(days=days_ahead)
        target_time = time(hour, minute)
        candidate = timezone.make_aware(
            datetime.combine(target_day, target_time),
            timezone.get_current_timezone(),
        )
        if candidate <= timezone.now():
            candidate += timedelta(days=7 if weekday is not None else 1)
        return candidate

    def test_participant_can_access_recommendations(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()

        response = self.fetch_recommendations()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["estado"], "ok")
        self.assertEqual(len(response.data["resultados"]), 1)

    def test_anonymous_user_gets_401(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_organizer_and_admin_get_403(self):
        for user in (self.organizer, self.admin):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user=user)
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_disabled_personalization_returns_empty_without_changing_preferences(self):
        preferences = self.create_preferences(
            personalizacao_ativa=False,
            categorias_interesse=["educacao"],
        )
        self.create_event()

        response = self.fetch_recommendations()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["estado"], "personalizacao_desativada")
        self.assertEqual(response.data["resultados"], [])
        preferences.refresh_from_db()
        self.assertFalse(preferences.personalizacao_ativa)
        self.assertEqual(preferences.categorias_interesse, ["educacao"])

    def test_missing_or_empty_preferences_do_not_create_artificial_results(self):
        self.create_event()

        missing = self.fetch_recommendations()
        self.assertEqual(missing.data["estado"], "sem_preferencias")
        self.assertEqual(missing.data["resultados"], [])
        self.assertFalse(UserPreference.objects.filter(user=self.participant).exists())

        self.create_preferences()
        empty = self.fetch_recommendations()
        self.assertEqual(empty.data["estado"], "criterios_insuficientes")
        self.assertEqual(empty.data["resultados"], [])

    def test_textual_region_alone_is_not_compared_arbitrarily(self):
        self.create_preferences(regiao_interesse="Centro")
        self.create_event(endereco_texto="Centro")

        response = self.fetch_recommendations()

        self.assertEqual(response.data["estado"], "criterios_insuficientes")
        self.assertEqual(response.data["resultados"], [])

    def test_recommendation_calculation_does_not_call_external_services(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()
        self.client.force_authenticate(user=self.participant)

        with (
            patch("apps.events.geocoding.urlopen") as nominatim,
            patch("apps.ai_integration.views.get_ai_response") as gemini,
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        nominatim.assert_not_called()
        gemini.assert_not_called()

    def test_no_eligible_events_returns_structured_empty_result(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event(cancelado=True)

        response = self.fetch_recommendations()

        self.assertEqual(response.data["estado"], "sem_eventos_elegiveis")
        self.assertTrue(response.data["personalizacao_ativa"])
        self.assertEqual(response.data["resultados"], [])

    def test_cancelled_past_and_self_organized_events_are_excluded(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event(titulo="Elegível")
        self.create_event(titulo="Cancelado", cancelado=True)
        self.create_event(
            titulo="Passado",
            data_hora=timezone.now() - timedelta(days=1),
        )
        self.create_event(titulo="Organizado pelo participante", organizador=self.participant)

        response = self.fetch_recommendations()

        self.assertEqual(
            [item["evento"]["titulo"] for item in response.data["resultados"]],
            ["Elegível"],
        )

    def test_confirmed_and_pending_enrollments_exclude_but_cancelled_does_not(self):
        self.create_preferences(categorias_interesse=["educacao"])
        confirmed = self.create_event(titulo="Confirmada")
        pending = self.create_event(titulo="Pendente")
        cancelled = self.create_event(titulo="Cancelada anteriormente")
        Inscricao.objects.create(
            evento=confirmed,
            participante=self.participant,
            status="confirmada",
        )
        Inscricao.objects.create(
            evento=pending,
            participante=self.participant,
            status="pendente",
        )
        Inscricao.objects.create(
            evento=cancelled,
            participante=self.participant,
            status="cancelada",
        )

        response = self.fetch_recommendations()

        self.assertEqual(
            [item["evento"]["titulo"] for item in response.data["resultados"]],
            ["Cancelada anteriormente"],
        )

    def test_full_event_remains_eligible_for_waitlist(self):
        self.create_preferences(categorias_interesse=["educacao"])
        event = self.create_event(vagas=1, titulo="Lotado")
        other = CustomUser.objects.create_user(
            username="another_registered_participant", password="pass", role="comum"
        )
        Inscricao.objects.create(evento=event, participante=other, status="confirmada")

        response = self.fetch_recommendations()

        self.assertEqual(response.data["resultados"][0]["evento"]["titulo"], "Lotado")

    def test_matching_category_scores_100_and_mismatch_scores_zero(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event(titulo="Correspondente", categoria="educacao")
        self.create_event(titulo="Diferente", categoria="saude")

        response = self.fetch_recommendations()
        results = {item["evento"]["titulo"]: item for item in response.data["resultados"]}

        self.assertEqual(results["Correspondente"]["detalhamento"]["categorias"], 100)
        self.assertEqual(results["Diferente"]["detalhamento"]["categorias"], 0)

    def test_skills_are_proportional_accent_insensitive_and_deduplicated(self):
        self.create_preferences(
            habilidades=["Comunicação", "Design", "DESIGN"],
        )
        self.create_event(
            habilidades_desejadas=["comunicacao", "Fotografia", "Design", "DESIGN"],
        )

        response = self.fetch_recommendations()
        result = response.data["resultados"][0]

        self.assertEqual(result["detalhamento"]["habilidades"], 66.67)
        self.assertIn("2 de 3", result["justificativas"][0])
        self.assertIn("comunicacao", result["justificativas"][0])

    def test_unprovided_dimensions_are_not_penalized_or_included_in_weights(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertEqual(result["pontuacao"], 100)
        self.assertEqual(result["pesos_normalizados"], {"categorias": 100.0})
        self.assertIsNone(result["detalhamento"]["habilidades"])
        self.assertIn("habilidades", result["dimensoes_nao_avaliadas"])

    def test_weights_are_normalized_across_available_dimensions(self):
        self.create_preferences(
            categorias_interesse=["educacao"],
            habilidades=["Comunicação", "Design"],
        )
        self.create_event(
            categoria="educacao",
            habilidades_desejadas=["Comunicação", "Design", "Fotografia"],
        )

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertEqual(result["pontuacao"], 86.11)
        self.assertEqual(result["pesos_normalizados"], {
            "categorias": 58.33,
            "habilidades": 41.67,
        })

    def test_event_without_comparable_skills_does_not_reduce_category_score(self):
        self.create_preferences(
            categorias_interesse=["educacao"],
            habilidades=["Programação"],
        )
        self.create_event(habilidades_desejadas=[])

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertEqual(result["pontuacao"], 100)
        self.assertIsNone(result["detalhamento"]["habilidades"])

    def test_availability_scores_days_periods_and_partial_matches(self):
        saturday = next(value for value, _label in WEEKDAY_CHOICES if value == "sabado")
        saturday_number = dict((label, index) for index, (label, _name) in enumerate(WEEKDAY_CHOICES))[saturday]
        event = self.create_event(
            data_hora=self.next_local_datetime(weekday=saturday_number, hour=9),
        )
        local_day = timezone.localtime(event.data_hora).weekday()
        day_code = WEEKDAY_CHOICES[local_day][0]
        self.create_preferences(
            dias_disponiveis=[day_code],
            periodos_disponiveis=["manha"],
        )

        response = self.fetch_recommendations()

        self.assertEqual(response.data["resultados"][0]["detalhamento"]["disponibilidade"], 100)

    def test_availability_evaluates_only_the_supplied_day_or_period(self):
        event = self.create_event(data_hora=self.next_local_datetime(hour=14))
        local_day = timezone.localtime(event.data_hora).weekday()
        self.create_preferences(dias_disponiveis=[WEEKDAY_CHOICES[local_day][0]])

        day_result = self.fetch_recommendations().data["resultados"][0]
        self.assertEqual(day_result["detalhamento"]["disponibilidade"], 100)

        preference = UserPreference.objects.get(user=self.participant)
        preference.dias_disponiveis = []
        preference.periodos_disponiveis = ["tarde"]
        preference.save(update_fields=["dias_disponiveis", "periodos_disponiveis"])
        period_result = self.fetch_recommendations().data["resultados"][0]
        self.assertEqual(period_result["detalhamento"]["disponibilidade"], 100)

    def test_availability_both_criteria_average_to_fifty_when_one_matches(self):
        event = self.create_event(data_hora=self.next_local_datetime(hour=14))
        other_day = WEEKDAY_CHOICES[(timezone.localtime(event.data_hora).weekday() + 1) % 7][0]
        self.create_preferences(
            dias_disponiveis=[other_day],
            periodos_disponiveis=["tarde"],
        )

        result = self.fetch_recommendations().data["resultados"][0]
        self.assertEqual(result["detalhamento"]["disponibilidade"], 50)

    def test_local_timezone_is_used_for_event_period(self):
        event_date = timezone.localtime(timezone.now()).date() + timedelta(days=10)
        event_utc = datetime.combine(event_date, time(8), tzinfo=ZoneInfo("UTC"))
        event = self.create_event(data_hora=event_utc)
        local_hour = timezone.localtime(event.data_hora).hour
        self.create_preferences(periodos_disponiveis=["manha"])

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertEqual(local_hour, 5)
        self.assertEqual(result["detalhamento"]["disponibilidade"], 100)

    def test_location_scores_inside_and_outside_radius_without_returning_coordinates(self):
        self.create_preferences(
            localizacao_referencia=Point(-35.7, -9.6, srid=4326),
            raio_km=10,
        )
        self.create_event(titulo="Próximo", localizacao=Point(-35.7, -9.6, srid=4326))
        self.create_event(titulo="Distante", localizacao=Point(-34.0, -9.6, srid=4326))

        response = self.fetch_recommendations()
        results = {item["evento"]["titulo"]: item for item in response.data["resultados"]}

        self.assertEqual(results["Próximo"]["detalhamento"]["localizacao"], 100)
        self.assertEqual(results["Distante"]["detalhamento"]["localizacao"], 0)
        self.assertNotIn("localizacao", results["Próximo"]["evento"])
        self.assertNotIn("-9.6", str(response.data))

    def test_location_without_participant_coordinates_is_not_evaluated(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertIsNone(result["detalhamento"]["localizacao"])
        self.assertEqual(result["pontuacao"], 100)

    def test_no_evaluable_dimension_returns_null_score_and_keeps_event(self):
        self.create_preferences(habilidades=["Programação"])
        self.create_event(habilidades_desejadas=[])

        result = self.fetch_recommendations().data["resultados"][0]

        self.assertIsNone(result["pontuacao"])
        self.assertEqual(result["pesos_normalizados"], {})
        self.assertEqual(result["justificativas"], [])

    def test_low_score_events_remain_in_results_and_scores_sort_descending(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event(titulo="Baixa compatibilidade", categoria="saude")
        self.create_event(
            titulo="Alta compatibilidade",
            categoria="educacao",
            data_hora=timezone.now() + timedelta(days=20),
        )

        response = self.fetch_recommendations()

        self.assertEqual(len(response.data["resultados"]), 2)
        self.assertEqual(
            response.data["resultados"][0]["evento"]["titulo"],
            "Alta compatibilidade",
        )
        self.assertEqual(response.data["resultados"][1]["pontuacao"], 0)

    def test_tied_scores_use_event_date_as_stable_secondary_order(self):
        self.create_preferences(categorias_interesse=["educacao"])
        later = self.create_event(
            titulo="Mais tarde",
            data_hora=timezone.now() + timedelta(days=20),
        )
        earlier = self.create_event(
            titulo="Mais cedo",
            data_hora=timezone.now() + timedelta(days=10),
        )

        response = self.fetch_recommendations()

        self.assertEqual(
            [item["evento"]["id"] for item in response.data["resultados"]],
            [earlier.pk, later.pk],
        )

    def test_other_users_preferences_are_not_used_and_private_data_is_not_exposed(self):
        UserPreference.objects.create(
            user=self.other_participant,
            categorias_interesse=["educacao"],
            habilidades=["Informações secretas"],
            localizacao_referencia=Point(-35.7, -9.6, srid=4326),
            raio_km=5,
            personalizacao_ativa=True,
        )
        self.create_event()

        response = self.fetch_recommendations()

        self.assertEqual(response.data["estado"], "sem_preferencias")
        self.assertEqual(response.data["resultados"], [])
        self.assertNotIn("Informações secretas", str(response.data))
        self.assertNotIn("localizacao_referencia", str(response.data))

    def test_response_contains_only_public_event_fields_and_not_participant_details(self):
        self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()

        response = self.fetch_recommendations()
        serialized = str(response.data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("email", serialized)
        self.assertNotIn("preferencias", serialized)
        self.assertNotIn("localizacao_referencia", serialized)

    def test_personalization_flag_is_not_changed_by_calculation(self):
        preference = self.create_preferences(categorias_interesse=["educacao"])
        self.create_event()

        self.fetch_recommendations()
        preference.refresh_from_db()

        self.assertTrue(preference.personalizacao_ativa)
