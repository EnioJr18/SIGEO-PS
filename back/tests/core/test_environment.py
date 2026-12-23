import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase

from django.core.exceptions import DisallowedHost, ImproperlyConfigured
from django.test import RequestFactory, override_settings

from sigeo_core.environment import allowed_hosts


ROOT = Path(__file__).resolve().parents[3]
PRODUCTION = {
    "SIGEO_ENV": "production",
    "SECRET_KEY": "fixture-production-Aa7!Bb8@Cc9#Dd0$Ee1%Ff2^Gg3&Hh4*Ii5",
    "ALLOWED_HOSTS": "api.example.invalid",
    "DATABASE_URL": "postgis://fixture:fixture@127.0.0.1:5432/config_only",
    "REDIS_URL": "redis://127.0.0.1:6379/0",
}


class EnvironmentTests(TestCase):
    def settings_process(self, overrides, code, *, test_mode=False):
        environment = {
            name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "GDAL_LIBRARY_PATH", "GEOS_LIBRARY_PATH")
            if name in os.environ
        }
        environment.update(overrides)
        environment["DJANGO_SETTINGS_MODULE"] = (
            "sigeo_core.test_settings" if test_mode else "sigeo_core.settings"
        )
        return subprocess.run(
            [sys.executable, "-c", "from django.conf import settings; " + code],
            cwd=ROOT / "back", env=environment, capture_output=True, text=True, timeout=15,
        )

    def test_development_hosts(self):
        with override_settings(ALLOWED_HOSTS=allowed_hosts([], "development")):
            requests = RequestFactory()
            for host in ("localhost:8000", "127.0.0.1:8000", "[::1]:8000"):
                self.assertEqual(requests.get("/", HTTP_HOST=host).get_host(), host)
            with self.assertRaises(DisallowedHost):
                requests.get("/", HTTP_HOST="example.invalid").get_host()
        with self.assertRaises(ImproperlyConfigured):
            allowed_hosts(["*"], "development")

    def test_production_requires_explicit_hosts_and_strong_secret(self):
        for field, value in (("SECRET_KEY", ""), ("SECRET_KEY", "weak"),
                             ("ALLOWED_HOSTS", ""), ("ALLOWED_HOSTS", "*"),
                             ("ALLOWED_HOSTS", "https://api.example.invalid")):
            with self.subTest(field=field, value=value):
                result = self.settings_process({**PRODUCTION, field: value}, "settings.DEBUG")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(field, result.stderr)

    def test_production_https_and_admin_session_cookies(self):
        for trust in ("true", "false"):
            with self.subTest(trust=trust):
                result = self.settings_process(
                    {**PRODUCTION, "SIGEO_TRUST_PROXY_HTTPS": trust, "SECURE_HSTS_SECONDS": "300"},
                    "assert not settings.DEBUG; assert settings.SECURE_SSL_REDIRECT; "
                    "assert settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE; "
                    "assert settings.SECURE_CONTENT_TYPE_NOSNIFF and settings.SECURE_HSTS_SECONDS == 300; "
                    "assert not settings.SECURE_HSTS_INCLUDE_SUBDOMAINS and not settings.SECURE_HSTS_PRELOAD; "
                    f"assert bool(getattr(settings, 'SECURE_PROXY_SSL_HEADER')) == {trust == 'true'}; "
                    "assert 'django.contrib.sessions.middleware.SessionMiddleware' in settings.MIDDLEWARE",
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_local_settings_reject_remote_database(self):
        result = self.settings_process(
            {"SIGEO_ENV": "development", "REDIS_URL": "redis://127.0.0.1:6379/0",
             "DATABASE_URL": "postgis://fixture:fixture@db.example.invalid:5432/sigeo_ps"},
            "settings.DATABASES",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PostgreSQL/PostGIS local", result.stderr)

    def test_test_mode_ignores_application_db_and_uses_reserved_resources(self):
        config = {"DATABASE_URL": "postgis://db.example.invalid/sigeo_ps",
                  "SIGEO_TEST_DATABASE_URL": "postgis://127.0.0.1/sigeo_ps_test",
                  "REDIS_URL": "redis://127.0.0.1:6379/2"}
        result = self.settings_process(
            config,
            "db = settings.DATABASES['default']; assert db['NAME'] == db['TEST']['NAME'] == 'sigeo_ps_test'; "
            "assert db['HOST'] == '127.0.0.1'; assert settings.REDIS_URL.endswith('/2'); "
            "prefix = settings.CACHES['ratelimit']['KEY_PREFIX']; "
            "assert prefix.startswith('sigeo:test:') and prefix.endswith(':ratelimit')",
            test_mode=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for changes in ({"REDIS_URL": config["REDIS_URL"][:-1] + "0"},
                        {"SIGEO_TEST_DATABASE_URL": "postgis://127.0.0.1/sigeo_ps"},
                        {"SIGEO_TEST_DATABASE_URL": "postgis://db/sigeo_ps_test"}):
            result = self.settings_process({**config, **changes}, "settings.DATABASES", test_mode=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ImproperlyConfigured", result.stderr)

    def test_compose_ports_are_published_only_on_loopback(self):
        ports = [line.strip() for line in (ROOT / "compose.yaml").read_text().splitlines()
                 if line.lstrip().startswith('- "') and line.rstrip().endswith(('5432"', '6379"', '5173"', '8000"'))]
        self.assertCountEqual(ports, [f'- "127.0.0.1:{port}:{port}"' for port in (5432, 6379, 5173, 8000)])
