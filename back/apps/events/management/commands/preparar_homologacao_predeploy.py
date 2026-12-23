"""Prepare synthetic E2E data exclusively in the isolated test database."""

import os
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.events.models import EventoSocial, Inscricao
from apps.events.services.enrollments import cancelar_inscricao, inscrever_participante
from apps.users.models import UserPreference


PREFIX = '[SIGEO-PS PREDEPLOY E2E]'
USERS = {
    'participant': ('sigeo_e2e_participant', 'comum', False),
    'waitlist': ('sigeo_e2e_waitlist', 'comum', False),
    'organizer': ('sigeo_e2e_organizer', 'organizador', False),
    'other_organizer': ('sigeo_e2e_other_organizer', 'organizador', False),
    'reviewer': ('sigeo_e2e_reviewer', 'admin', True),
    'executor': ('sigeo_e2e_executor', 'admin', True),
}


def assert_isolated_target(config, mode, *, docker_authorized=False):
    host = config.get('HOST')
    if not (
        mode == 'test'
        and config.get('ENGINE') == 'django.contrib.gis.db.backends.postgis'
        and config.get('NAME') == 'sigeo_ps_test'
        and str(config.get('PORT') or '5432') == '5432'
        and (host in {'127.0.0.1', 'localhost'} or (host == 'db' and docker_authorized))
    ):
        raise CommandError('Somente PostGIS local sigeo_ps_test em modo test é permitido.')


def event_time(days, hour):
    date = timezone.localdate() + timedelta(days=days)
    return timezone.make_aware(datetime.combine(date, time(hour=hour)))


def event_specs():
    common = {'longitude': -35.735, 'latitude': -9.665, 'endereco_texto': 'Centro, Maceió - AL (sintético)'}
    return (
        ('alta', 'Compatibilidade alta', 'meio_ambiente', ['Comunicação', 'Organização'], 8, 7, 10, common, False, 'organizer'),
        ('parcial', 'Compatibilidade parcial', 'educacao', ['Organização'], 5, 8, 14, common, False, 'organizer'),
        ('baixa', 'Compatibilidade baixa', 'saude', ['Assessoria jurídica'], 3, 9, 19,
         {'longitude': -34.877, 'latitude': -8.047, 'endereco_texto': 'Recife - PE (sintético)'}, False, 'organizer'),
        ('espera', 'Lista de espera', 'tecnologia', ['Tecnologia'], 1, 10, 18, common, False, 'organizer'),
        ('cancelada', 'Inscrição cancelada', 'cultura', ['Acolhimento'], 4, 11, 16, common, False, 'organizer'),
        ('historico', 'Evento concluído', 'assistencia_social', ['Acolhimento'], 6, -2, 11, common, False, 'organizer'),
        ('outro', 'Projeto de outro organizador', 'educacao', ['Ensino'], 3, 12, 9, common, False, 'other_organizer'),
        ('evento_cancelado', 'Evento cancelado', 'saude', ['Acolhimento'], 6, 13, 11, common, True, 'organizer'),
    )


class Command(BaseCommand):
    help = 'Prepara massa E2E apenas no banco sigeo_ps_test. Dry-run por padrão; use --apply.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        assert_isolated_target(
            settings.DATABASES['default'], settings.MODE,
            docker_authorized=os.environ.get('SIGEO_ALLOW_DOCKER_TEST_DB') == 'true',
        )
        with connection.cursor() as cursor:
            cursor.execute('SELECT current_database(), PostGIS_Version()')
            actual_database, _ = cursor.fetchone()
        if actual_database != 'sigeo_ps_test':
            raise CommandError('A conexão real não aponta para sigeo_ps_test.')

        if not options['apply']:
            self.stdout.write('DRY-RUN: nenhuma gravação. Destino: sigeo_ps_test; 6 contas e 8 eventos sintéticos.')
            for spec in event_specs():
                self.stdout.write(f'{PREFIX} {spec[1]}: {event_time(spec[5], spec[6]).isoformat()}, {spec[4]} vagas')
            return

        password = os.environ.get('SIGEO_E2E_TEST_PASSWORD', '')
        if len(password) < 20:
            raise CommandError('Defina SIGEO_E2E_TEST_PASSWORD com pelo menos 20 caracteres somente nesta execução.')

        with transaction.atomic():
            users = {}
            User = get_user_model()
            for key, (username, role, staff) in USERS.items():
                user, created = User.objects.get_or_create(
                    username=username,
                    defaults={'role': role, 'is_staff': staff, 'email': f'{username}@example.invalid'},
                )
                if created:
                    user.set_password(password)
                    user.save(update_fields=['password'])
                elif user.role != role or user.is_staff != staff or not user.check_password(password):
                    raise CommandError(f'Conta sintética existente incompatível: {username}. Nenhum dado alterado.')
                users[key] = user

            for key, codename in (('reviewer', 'review_privacyrequest'), ('executor', 'execute_privacyrequest')):
                permission = Permission.objects.get(content_type__app_label='users', codename=codename)
                users[key].user_permissions.add(permission)

            UserPreference.objects.get_or_create(
                user=users['participant'],
                defaults={
                    'categorias_interesse': ['meio_ambiente'],
                    'habilidades': ['Comunicação', 'Organização'],
                    'localizacao_referencia': Point(-35.735, -9.665, srid=4326),
                    'raio_km': 30,
                    'personalizacao_ativa': True,
                },
            )

            events = {}
            for key, title, category, skills, places, days, hour, location, cancelled, owner in event_specs():
                title = f'{PREFIX} {title}'
                if EventoSocial.objects.filter(titulo=title).exclude(organizador=users[owner]).exists():
                    raise CommandError(f'Título sintético em uso por outro organizador: {title}')
                event, _ = EventoSocial.objects.get_or_create(
                    titulo=title, organizador=users[owner],
                    defaults={
                        'descricao': f'{title}. Dados exclusivamente sintéticos para homologação local.',
                        'categoria': category, 'habilidades_desejadas': skills, 'vagas': places,
                        'data_hora': event_time(days, hour),
                        'localizacao': Point(location['longitude'], location['latitude'], srid=4326),
                        'endereco_texto': location['endereco_texto'], 'cancelado': cancelled,
                    },
                )
                if key not in {'historico'} and event.data_hora <= timezone.now():
                    raise CommandError(f'Evento sintético venceu: {title}. Recrie apenas o banco descartável de teste.')
                events[key] = event

            Inscricao.objects.get_or_create(
                evento=events['historico'], participante=users['participant'],
                defaults={'status': 'confirmada'},
            )
            if not Inscricao.objects.filter(evento=events['espera'], participante=users['waitlist']).exists():
                inscrever_participante(evento_id=events['espera'].pk, participante=users['waitlist'])
            if not Inscricao.objects.filter(evento=events['cancelada'], participante=users['participant']).exists():
                inscrever_participante(evento_id=events['cancelada'].pk, participante=users['participant'])
                cancelar_inscricao(evento_id=events['cancelada'].pk, participante=users['participant'])

        self.stdout.write(self.style.SUCCESS('Massa sintética aplicada somente em sigeo_ps_test.'))
        for key, user in users.items():
            self.stdout.write(f'{key}: {user.username} (id={user.pk})')
        for key, event in events.items():
            self.stdout.write(f'{key}: evento_id={event.pk}, data={event.data_hora.isoformat()}')
