from datetime import datetime, timezone as datetime_timezone
from types import SimpleNamespace
from io import StringIO
from unittest.mock import patch
import secrets

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.events.demo import DEMO_NOTICE, demo_description, is_demo_event, preserve_demo_description, public_demo_description
from apps.events.management.commands.preparar_demo_producao import (
    BRANCH_ID, CONFIRMATION, ENDPOINT_HOST, ENDPOINT_ID, PROJECT_ID, USERS,
    assert_config, assert_target,
)
from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.events.recommendations import calcular_recomendacoes
from apps.users.models import UserPreference
from django.contrib.auth import get_user_model
from django.utils import timezone
from pathlib import Path


CONFIG = {
    'ENGINE': 'django.contrib.gis.db.backends.postgis',
    'NAME': 'neondb', 'HOST': ENDPOINT_HOST, 'PORT': '5432',
    'OPTIONS': {'sslmode': 'verify-full'},
}
METADATA = (
    {'id': PROJECT_ID, 'name': 'SIGEO-PS'},
    {'id': BRANCH_ID, 'name': 'production', 'project_id': PROJECT_ID},
    {'id': ENDPOINT_ID, 'host': ENDPOINT_HOST, 'branch_id': BRANCH_ID,
     'project_id': PROJECT_ID, 'type': 'read_write'},
)
MIGRATIONS = {('events', '0010')} | {('users', x) for x in ('0004', '0005', '0006', '0007')}
DATABASE = ('neondb', True, True, MIGRATIONS)


class ProductionDemoSafetyTests(SimpleTestCase):
    def setUp(self):
        super().setUp()
        clock = patch("django.utils.timezone.now", return_value=datetime(2026, 12, 13, 12, tzinfo=datetime_timezone.utc))
        clock.start()
        self.addCleanup(clock.stop)

    def test_dry_run_is_default_and_apply_requires_separate_confirmation(self):
        with patch('apps.events.management.commands.preparar_demo_producao.guard_database') as guard:
            output = StringIO()
            call_command('preparar_demo_producao', stdout=output)
            self.assertIn('DRY-RUN', output.getvalue())
            guard.assert_called_once()
        with self.assertRaises(CommandError):
            call_command('preparar_demo_producao', apply=True, stdout=StringIO())

    def test_exact_target_is_accepted(self):
        assert_target(CONFIG, 'production', METADATA, DATABASE, debug=False)

    def test_other_environments_and_hosts_are_rejected(self):
        for config, mode, debug in (
            (CONFIG, 'test', False), (CONFIG, 'production', True),
            ({**CONFIG, 'HOST': 'db'}, 'production', False),
            ({**CONFIG, 'HOST': 'some-other.neon.tech'}, 'production', False),
            ({**CONFIG, 'NAME': 'other'}, 'production', False),
            ({**CONFIG, 'ENGINE': 'django.db.backends.postgresql'}, 'production', False),
            ({**CONFIG, 'OPTIONS': {}}, 'production', False),
            ({**CONFIG, 'OPTIONS': {'sslmode': 'require'}}, 'production', False),
        ):
            with self.subTest(config=config, mode=mode, debug=debug), self.assertRaises(CommandError):
                assert_config(config, mode, debug)

    def test_neon_identity_tls_postgis_and_migrations_are_mandatory(self):
        wrong_branch = (METADATA[0], {**METADATA[1], 'id': 'other'}, METADATA[2])
        wrong_endpoint = (METADATA[0], METADATA[1], {**METADATA[2], 'host': 'other'})
        for metadata, database in (
            (wrong_branch, DATABASE), (wrong_endpoint, DATABASE),
            (METADATA, ('other', True, True, MIGRATIONS)),
            (METADATA, ('neondb', False, True, MIGRATIONS)),
            (METADATA, ('neondb', True, False, MIGRATIONS)),
            (METADATA, ('neondb', True, True, MIGRATIONS - {('users', '0007')})),
        ):
            with self.subTest(metadata=metadata, database=database), self.assertRaises(CommandError):
                assert_target(CONFIG, 'production', metadata, database, debug=False)

    def test_identifier_and_notice_survive_description_edit(self):
        event = SimpleNamespace(
            descricao=demo_description('verde', 'Mutirão Verde em Maceió'),
            organizador=SimpleNamespace(username='sigeo_demo_matheus'),
        )
        self.assertTrue(is_demo_event(event))
        self.assertNotIn('[SIGEO-DEMO-', public_demo_description(event))
        event.descricao = preserve_demo_description(event, 'Novo texto')
        self.assertTrue(is_demo_event(event))
        self.assertTrue(event.descricao.endswith(DEMO_NOTICE))
        self.assertIn('Novo texto', public_demo_description(event))
        other = SimpleNamespace(descricao=event.descricao, organizador=SimpleNamespace(username='outro'))
        self.assertFalse(is_demo_event(other))


class ProductionDemoDataTests(TestCase):
    def setUp(self):
        super().setUp()
        clock = patch("django.utils.timezone.now", return_value=datetime(2026, 12, 13, 12, tzinfo=datetime_timezone.utc))
        clock.start()
        self.addCleanup(clock.stop)

    def test_existing_reserved_account_is_never_overwritten(self):
        original_password = secrets.token_urlsafe(24)
        user = get_user_model().objects.create_user(
            username='sigeo_demo_enio', password=original_password,
            first_name='Pessoa existente', role='comum',
        )
        credentials = {
            key: {'login': f'sigeo_demo_{key}', 'senha': secrets.token_urlsafe(24)}
            for key, _name, _role in USERS
        }
        with (patch('apps.events.management.commands.preparar_demo_producao.guard_database'),
              patch('apps.events.management.commands.preparar_demo_producao.credentials_path', return_value=Path('/tmp/private-demo.json')),
              patch('apps.events.management.commands.preparar_demo_producao.planned_passwords', return_value=(credentials, True)),
              patch('apps.events.management.commands.preparar_demo_producao.write_credentials_exclusive')):
            with self.assertRaises(CommandError):
                call_command('preparar_demo_producao', apply=True,
                             confirm_production_demo=CONFIRMATION, stdout=StringIO())
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Pessoa existente')
        self.assertTrue(user.check_password(original_password))
        self.assertEqual(EventoSocial.objects.count(), 0)

    def test_apply_creates_planned_records_and_is_idempotent(self):
        credentials = {
            key: {'login': f'sigeo_demo_{key}', 'senha': secrets.token_urlsafe(24)}
            for key, _name, _role in USERS
        }
        with (patch('apps.events.management.commands.preparar_demo_producao.guard_database'),
              patch('apps.events.management.commands.preparar_demo_producao.credentials_path', return_value=Path('/tmp/private-demo.json')),
              patch('apps.events.management.commands.preparar_demo_producao.planned_passwords', return_value=(credentials, True)),
              patch('apps.events.management.commands.preparar_demo_producao.write_credentials_exclusive')):
            for _ in range(2):
                call_command('preparar_demo_producao', apply=True,
                             confirm_production_demo=CONFIRMATION, stdout=StringIO())
        self.assertEqual(get_user_model().objects.filter(username__startswith='sigeo_demo_').count(), 4)
        self.assertFalse(get_user_model().objects.filter(username__startswith='sigeo_demo_', is_staff=True).exists())
        self.assertEqual(EventoSocial.objects.count(), 16)
        self.assertEqual(sum(is_demo_event(e) for e in EventoSocial.objects.select_related('organizador')), 16)
        self.assertEqual(EventoSocial.objects.filter(organizador__username='sigeo_demo_matheus').count(), 8)
        self.assertEqual(EventoSocial.objects.filter(organizador__username='sigeo_demo_david').count(), 8)
        self.assertEqual(EventoSocial.objects.values('categoria').distinct().count(), 8)
        self.assertEqual(EventoSocial.objects.filter(cancelado=True).count(), 1)
        self.assertEqual(EventoSocial.objects.filter(data_hora__lt=timezone.now()).count(), 2)
        self.assertEqual(Inscricao.objects.count(), 10)
        self.assertEqual(Inscricao.objects.filter(status='pendente').count(), 1)
        self.assertEqual(Inscricao.objects.filter(status='cancelada').count(), 1)
        self.assertEqual(AvaliacaoEvento.objects.count(), 2)
        self.assertEqual(UserPreference.objects.count(), 2)
        for username in ('sigeo_demo_enio', 'sigeo_demo_guilherme'):
            participant = get_user_model().objects.get(username=username)
            recommendations = calcular_recomendacoes(participant)
            self.assertEqual(recommendations['estado'], 'ok')
            self.assertGreater(len(recommendations['resultados']), 0)
            self.assertTrue(all(
                not row['evento'].cancelado and row['evento'].data_hora > timezone.now()
                for row in recommendations['resultados']
            ))
