import os
from unittest.mock import patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from apps.events.management.commands.preparar_demo_sprint_2e1 import (
    validate_local_database_settings,
)


class DemoSprint2E1SafetyTests(SimpleTestCase):
    def setUp(self):
        self.local_database = {
            "ENGINE": "django.contrib.gis.db.backends.postgis",
            "HOST": "127.0.0.1",
            "PORT": "5432",
            "NAME": "sigeo_ps",
        }
        self._environment = patch.dict(os.environ)
        self._environment.start()
        os.environ.pop("SIGEO_ALLOW_DOCKER_DEMO_DB", None)
        self.addCleanup(self._environment.stop)

    def test_accepts_windows_loopback_targets(self):
        for host in ("localhost", "127.0.0.1"):
            with self.subTest(host=host):
                validate_local_database_settings(
                    {**self.local_database, "HOST": host},
                    debug=True,
                )

    def test_accepts_docker_db_with_command_scoped_authorization(self):
        docker_database = {**self.local_database, "HOST": "db"}

        with patch.dict(os.environ, {"SIGEO_ALLOW_DOCKER_DEMO_DB": "true"}):
            validate_local_database_settings(docker_database, debug=True)

    def test_rejects_docker_db_without_authorization(self):
        docker_database = {**self.local_database, "HOST": "db"}

        with self.assertRaises(CommandError):
            validate_local_database_settings(docker_database, debug=True)

    def test_rejects_remote_host_even_with_docker_authorization(self):
        remote = {**self.local_database, "HOST": "example.neon.tech"}

        with patch.dict(os.environ, {"SIGEO_ALLOW_DOCKER_DEMO_DB": "true"}):
            with self.assertRaises(CommandError):
                validate_local_database_settings(remote, debug=True)

    def test_rejects_non_local_database_names(self):
        staging = {**self.local_database, "NAME": "sigeo_staging"}

        with self.assertRaises(CommandError):
            validate_local_database_settings(staging, debug=True)

    def test_rejects_local_database_when_debug_is_disabled(self):
        with self.assertRaises(CommandError):
            validate_local_database_settings(self.local_database, debug=False)

    def test_rejects_database_without_postgis_backend(self):
        non_postgis = {**self.local_database, "ENGINE": "django.db.backends.postgresql"}

        with self.assertRaises(CommandError):
            validate_local_database_settings(non_postgis, debug=True)
