from unittest.mock import patch

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse

from sigeo_core.maintenance import MaintenanceModeMiddleware


class MaintenanceModeTests(SimpleTestCase):
    @override_settings(SIGEO_MAINTENANCE_MODE=True)
    def test_blocks_api_admin_and_authenticated_paths_before_their_views(self):
        for method, path in (
            ("post", "/api/users/login/"),
            ("post", "/api/eventos/1/inscrever/"),
            ("patch", "/api/users/perfil/"),
            ("delete", "/api/eventos/1/"),
            ("post", "/admin/login/"),
            ("get", "/api/eventos/"),
            ("get", "/admin/"),
        ):
            with self.subTest(method=method, path=path):
                response = getattr(self.client, method)(path)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "Serviço temporariamente indisponível."})
                self.assertEqual(response["Cache-Control"], "no-store")
                self.assertEqual(response["Retry-After"], "120")

    @override_settings(SIGEO_MAINTENANCE_MODE=True)
    @patch("sigeo_core.health.caches")
    @patch("sigeo_core.health.connection")
    def test_health_check_remains_active_and_checks_dependencies(self, database, caches):
        response = self.client.get(reverse("readiness"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        database.cursor.assert_called_once()
        caches.__getitem__.assert_called_with("ratelimit")
        self.assertEqual(self.client.post(reverse("readiness")).status_code, 503)

    @override_settings(
        SIGEO_MAINTENANCE_MODE=True,
        SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
    )
    @patch("sigeo_core.health.caches")
    @patch("sigeo_core.health.connection")
    def test_private_health_probe_with_trusted_https_proxy_header(self, database, caches):
        response = self.client.get(reverse("readiness"), HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(response.status_code, 200)
        database.cursor.assert_called_once()
        caches.__getitem__.assert_called_with("ratelimit")

    @override_settings(SIGEO_MAINTENANCE_MODE=False)
    def test_disabling_maintenance_restores_normal_routing(self):
        called = []

        def normal_response(request):
            called.append(request.path)
            return HttpResponse(status=204)

        middleware = MaintenanceModeMiddleware(normal_response)
        response = middleware(RequestFactory().post("/api/users/login/"))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(called, ["/api/users/login/"])
