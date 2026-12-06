from unittest.mock import patch

from django.core.cache import caches
from django.test import RequestFactory
from django.test import override_settings
from django.urls import reverse
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework import status
from rest_framework.test import APITestCase

from apps.users.models import CustomUser
from sigeo_core.throttling import get_client_ip


TEST_RATES = {
    "global": {"ip": {"minute": 100}, "user": {"minute": 100}},
    "login": {"ip": {"minute": 2, "hour": 10}},
    "register": {"ip": {"hour": 10}},
    "token_refresh": {"ip": {"hour": 10}},
    "ai_chat": {
        "user": {"minute": 1, "day": 10},
        "ip": {"minute": 10, "day": 100},
    },
    "ai_description": {
        "user": {"minute": 1, "day": 10},
        "ip": {"minute": 10, "day": 100},
    },
    "geocoding": {
        "user": {"minute": 10, "hour": 100},
        "ip": {"minute": 10, "hour": 100},
    },
    "event_write": {"user": {"minute": 10}, "ip": {"minute": 20}},
    "enrollment": {"user": {"minute": 10}, "ip": {"minute": 20}},
    "evaluation": {"user": {"minute": 10}, "ip": {"minute": 20}},
    "profile_write": {"user": {"minute": 10}, "ip": {"minute": 20}},
}


class FakeUrlOpenResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        import json

        return json.dumps(self.payload).encode("utf-8")


@override_settings(SIGEO_RATE_LIMITS=TEST_RATES)
class RateLimitingAPITests(APITestCase):
    def setUp(self):
        caches["ratelimit"].clear()
        caches["geocoding"].clear()
        self.organizer = CustomUser.objects.create_user(
            username="rate_organizer", password="pass", role="organizador"
        )
        self.other_organizer = CustomUser.objects.create_user(
            username="rate_other_organizer", password="pass", role="organizador"
        )

    def test_client_ip_uses_forwarded_chain_after_configured_trusted_hops(self):
        request = RequestFactory().get(
            "/",
            HTTP_X_FORWARDED_FOR="203.0.113.10",
            REMOTE_ADDR="10.0.0.5",
        )

        with self.settings(RATE_LIMIT_TRUSTED_PROXY_HOPS=1):
            client_ip = get_client_ip(request)

        self.assertEqual(client_ip, "203.0.113.10")

    def chat(self, *, user=None, ip="198.51.100.10"):
        if user:
            self.client.force_authenticate(user=user)
        else:
            self.client.force_authenticate(user=None)
        return self.client.post(
            reverse("chatbot"),
            {"message": "Como posso participar?"},
            format="json",
            REMOTE_ADDR=ip,
        )

    def test_authenticated_user_hits_endpoint_limit_and_gets_retry_after(self):
        with patch("apps.ai_integration.views.get_ai_response", return_value="Olá") as mocked:
            first = self.chat(user=self.organizer, ip="198.51.100.10")
            second = self.chat(user=self.organizer, ip="198.51.100.11")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", second)
        self.assertEqual(mocked.call_count, 1)

    def test_anonymous_requests_share_an_ip_limit(self):
        with self.settings(SIGEO_RATE_LIMITS={
            **TEST_RATES,
            "ai_chat": {"ip": {"minute": 1, "day": 10}},
        }):
            with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
                first = self.chat(ip="198.51.100.20")
                second = self.chat(ip="198.51.100.20")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", second)

    def test_two_accounts_have_independent_user_counters(self):
        with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
            first = self.chat(user=self.organizer, ip="198.51.100.30")
            second = self.chat(user=self.other_organizer, ip="198.51.100.31")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)

    def test_two_accounts_share_the_endpoint_ip_counter(self):
        with self.settings(SIGEO_RATE_LIMITS={
            **TEST_RATES,
            "ai_chat": {
                "user": {"minute": 10, "day": 100},
                "ip": {"minute": 1, "day": 10},
            },
        }):
            with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
                first = self.chat(user=self.organizer, ip="198.51.100.40")
                second = self.chat(user=self.other_organizer, ip="198.51.100.40")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_endpoint_scopes_have_independent_counters(self):
        self.client.force_authenticate(user=self.organizer)
        with (
            patch("apps.ai_integration.views.get_ai_response", return_value="Olá"),
            patch(
                "apps.ai_integration.views.get_event_description_suggestion",
                return_value={"sugestao": "Descrição gerada.", "fonte": "fallback"},
            ),
        ):
            chat_response = self.client.post(
                reverse("chatbot"),
                {"message": "Como participar?"},
                format="json",
                REMOTE_ADDR="198.51.100.50",
            )
            description_response = self.client.post(
                reverse("sugerir-descricao-evento"),
                {"titulo": "Ação comunitária"},
                format="json",
                REMOTE_ADDR="198.51.100.50",
            )

        self.assertEqual(chat_response.status_code, status.HTTP_200_OK)
        self.assertEqual(description_response.status_code, status.HTTP_200_OK)

    def test_sustained_ai_limit_is_independent_of_peak_limit(self):
        rates = {
            **TEST_RATES,
            "ai_chat": {
                "user": {"minute": 10, "day": 1},
                "ip": {"minute": 20, "day": 100},
            },
        }
        with self.settings(SIGEO_RATE_LIMITS=rates):
            with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
                with patch("sigeo_core.throttling._current_epoch", return_value=120):
                    first = self.chat(user=self.organizer)
                with patch("sigeo_core.throttling._current_epoch", return_value=121):
                    second = self.chat(user=self.organizer)

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_fixed_window_counter_resets_after_expiration_without_sleep(self):
        with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
            with patch("sigeo_core.throttling._current_epoch", return_value=120):
                first = self.chat(user=self.organizer)
            with patch("sigeo_core.throttling._current_epoch", return_value=121):
                limited = self.chat(user=self.organizer)
            with patch("sigeo_core.throttling._current_epoch", return_value=180):
                after_expiry = self.chat(user=self.organizer)

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(limited.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(after_expiry.status_code, status.HTTP_200_OK)

    def test_chatbot_has_its_own_limit(self):
        with patch("apps.ai_integration.views.get_ai_response", return_value="Olá"):
            first = self.chat(user=self.organizer)
            second = self.chat(user=self.organizer)

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_description_generation_has_its_own_limit(self):
        self.client.force_authenticate(user=self.organizer)
        with patch(
            "apps.ai_integration.views.get_event_description_suggestion",
            return_value={"sugestao": "Descrição gerada.", "fonte": "fallback"},
        ):
            first = self.client.post(
                reverse("sugerir-descricao-evento"), {"titulo": "Ação"}, format="json"
            )
            second = self.client.post(
                reverse("sugerir-descricao-evento"), {"titulo": "Outra ação"}, format="json"
            )

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_nominatim_global_gate_blocks_a_second_uncached_query(self):
        with patch("apps.events.geocoding.NOMINATIM_MIN_INTERVAL_SECONDS", 60):
            with patch(
                "apps.events.geocoding.urlopen",
                return_value=FakeUrlOpenResponse([
                    {"display_name": "Maceió, Alagoas", "lat": "-9.6", "lon": "-35.7"}
                ]),
            ) as mocked_urlopen:
                first = self.client.get(
                    reverse("geocodificar-endereco"), {"q": "Maceio"},
                    REMOTE_ADDR="198.51.100.60",
                )
                second = self.client.get(
                    reverse("geocodificar-endereco"), {"q": "Arapiraca"},
                    REMOTE_ADDR="198.51.100.61",
                )

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(second["Retry-After"], "60")
        mocked_urlopen.assert_called_once()

    def test_geocoding_cache_avoids_a_repeated_external_request(self):
        result = [{"display_name": "Maceió, Alagoas", "lat": "-9.6", "lon": "-35.7"}]
        with patch("apps.events.geocoding.urlopen", return_value=FakeUrlOpenResponse(result)) as mocked:
            first = self.client.get(reverse("geocodificar-endereco"), {"q": "Maceio"})
            second = self.client.get(reverse("geocodificar-endereco"), {"q": "  maceio  "})

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data, second.data)
        mocked.assert_called_once()

    def test_redis_failure_fails_closed_before_calling_chat_provider(self):
        with patch.object(
            caches["ratelimit"],
            "add",
            side_effect=RedisConnectionError("redis offline"),
        ):
            with patch("apps.ai_integration.views.get_ai_response") as mocked:
                response = self.chat(user=self.organizer)

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn("redis", str(response.data).lower())
        mocked.assert_not_called()

    def test_redis_failure_fails_closed_before_nominatim_call(self):
        with patch.object(
            caches["geocoding"],
            "get",
            side_effect=RedisConnectionError("redis offline"),
        ):
            with patch("apps.events.geocoding.urlopen") as mocked:
                response = self.client.get(
                    reverse("geocodificar-endereco"), {"q": "Maceio"}
                )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn("redis", str(response.data).lower())
        mocked.assert_not_called()
