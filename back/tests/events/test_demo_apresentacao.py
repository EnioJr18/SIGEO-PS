from datetime import datetime, timezone as datetime_timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import secrets

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.events.management.commands.preparar_demo_apresentacao import USERS
from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao


class LocalDemoSafetyTests(SimpleTestCase):
    def test_non_test_mode_is_rejected_before_database_access(self):
        from apps.events.management.commands.preparar_demo_apresentacao import guard_database

        with patch('apps.events.management.commands.preparar_demo_apresentacao.settings.MODE', 'production'):
            with patch('apps.events.management.commands.preparar_demo_apresentacao.connection') as db:
                db.settings_dict = {
                    'ENGINE': 'django.contrib.gis.db.backends.postgis',
                    'NAME': 'neondb',
                    'HOST': 'remote.example.invalid',
                }
                with self.assertRaises(CommandError):
                    guard_database()
                db.cursor.assert_not_called()


class LocalDemoCommandTests(TestCase):
    def setUp(self):
        super().setUp()
        clock = patch("django.utils.timezone.now", return_value=datetime(2026, 12, 13, 12, tzinfo=datetime_timezone.utc))
        clock.start()
        self.addCleanup(clock.stop)

    def test_dry_run_does_not_create_records(self):
        output = StringIO()
        call_command('preparar_demo_apresentacao', stdout=output)
        self.assertIn('DRY-RUN', output.getvalue())
        self.assertEqual(EventoSocial.objects.count(), 0)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_apply_is_idempotent_in_test_database(self):
        credentials = {
            key: {'login': f'sigeo_demo_{key}', 'senha': secrets.token_urlsafe(24)}
            for key, _name, _role in USERS
        }
        with (patch('apps.events.management.commands.preparar_demo_apresentacao.credentials_path', return_value=Path('/tmp/local-demo.json')),
              patch('apps.events.management.commands.preparar_demo_apresentacao.planned_passwords', return_value=(credentials, True)),
              patch('apps.events.management.commands.preparar_demo_apresentacao.write_credentials_exclusive')):
            for _ in range(2):
                call_command('preparar_demo_apresentacao', apply=True, stdout=StringIO())

        self.assertEqual(get_user_model().objects.count(), 4)
        self.assertEqual(EventoSocial.objects.count(), 16)
        self.assertEqual(Inscricao.objects.count(), 10)
        self.assertEqual(AvaliacaoEvento.objects.count(), 2)


class HistoricalDemoExpiryTests(SimpleTestCase):
    def test_expired_plan_is_rejected_before_writing_credentials(self):
        with (patch('apps.events.management.commands.preparar_demo_apresentacao.guard_database'),
              patch('django.utils.timezone.now', return_value=datetime(2030, 1, 1, tzinfo=datetime_timezone.utc)),
              patch('apps.events.management.commands.preparar_demo_apresentacao.write_credentials_exclusive') as write):
            with self.assertRaises(CommandError):
                call_command('preparar_demo_apresentacao', stdout=StringIO())
            write.assert_not_called()
