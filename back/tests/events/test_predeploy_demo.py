import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.events.management.commands.preparar_homologacao_predeploy import PREFIX, assert_isolated_target
from apps.events.models import EventoSocial, Inscricao
from apps.users.models import UserPreference


LOCAL = {
    'ENGINE': 'django.contrib.gis.db.backends.postgis',
    'HOST': '127.0.0.1',
    'NAME': 'sigeo_ps_test',
    'PORT': '5432',
}


class IsolatedDemoGuardTests(SimpleTestCase):
    def test_only_test_database_and_mode_are_allowed(self):
        assert_isolated_target(LOCAL, 'test')
        for config, mode in (
            ({**LOCAL, 'HOST': 'example.neon.tech'}, 'test'),
            ({**LOCAL, 'NAME': 'sigeo_ps'}, 'test'),
            ({**LOCAL, 'ENGINE': 'django.db.backends.postgresql'}, 'test'),
            (LOCAL, 'production'),
        ):
            with self.subTest(config=config, mode=mode), self.assertRaises(CommandError):
                assert_isolated_target(config, mode, docker_authorized=True)
        with self.assertRaises(CommandError):
            assert_isolated_target({**LOCAL, 'HOST': 'db'}, 'test')
        assert_isolated_target({**LOCAL, 'HOST': 'db'}, 'test', docker_authorized=True)


class IsolatedDemoCommandTests(TestCase):
    def test_dry_run_and_missing_password_do_not_write(self):
        output = StringIO()
        call_command('preparar_homologacao_predeploy', stdout=output)
        self.assertIn('DRY-RUN', output.getvalue())
        self.assertEqual(EventoSocial.objects.count(), 0)
        with patch.dict(os.environ, {'SIGEO_E2E_TEST_PASSWORD': ''}):
            with self.assertRaises(CommandError):
                call_command('preparar_homologacao_predeploy', apply=True, stdout=StringIO())
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_apply_is_identified_and_idempotent(self):
        with patch.dict(os.environ, {'SIGEO_E2E_TEST_PASSWORD': 'OnlyForIsolatedTestDb-123456'}):
            call_command('preparar_homologacao_predeploy', apply=True, stdout=StringIO())
            first_ids = list(EventoSocial.objects.filter(titulo__startswith=PREFIX).order_by('id').values_list('id', flat=True))
            call_command('preparar_homologacao_predeploy', apply=True, stdout=StringIO())
        self.assertEqual(len(first_ids), 8)
        self.assertEqual(first_ids, list(EventoSocial.objects.filter(titulo__startswith=PREFIX).order_by('id').values_list('id', flat=True)))
        self.assertEqual(Inscricao.objects.count(), 3)
        self.assertEqual(UserPreference.objects.count(), 1)
        self.assertEqual(get_user_model().objects.filter(username__startswith='sigeo_e2e_').count(), 6)
