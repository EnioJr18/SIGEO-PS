"""Prepare the academic demo only for the pinned Neon production branch.

Dry-run is the default. Writes require --apply and a separate confirmation.
The local-only command and its protections remain independent.
"""
import json
import os
import secrets
from datetime import datetime
from pathlib import Path

import requests

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.events.services.enrollments import cancelar_inscricao, inscrever_participante, pode_avaliar_inscricao
from apps.users.models import UserPreference
from apps.events.demo import demo_description
from apps.events.management.commands.preparar_demo_apresentacao import USERS, MAP, EVENTS

PROJECT_ID = 'red-breeze-19215836'
BRANCH_ID = 'br-proud-king-acu4naww'
ENDPOINT_ID = 'ep-dawn-water-acsvshhv'
ENDPOINT_HOST = 'ep-dawn-water-acsvshhv.sa-east-1.aws.neon.tech'
CONFIRMATION = 'APLICAR DEMO SIGEO 16DEZ EM PRODUCTION/NEONDB'

def credentials_path():
    home = Path(os.environ.get('LOCALAPPDATA') or Path.home()).resolve()
    repository = settings.BASE_DIR.parent.resolve()
    if home == repository or repository in home.parents:
        raise CommandError('O arquivo de credenciais deve ficar fora do repositório.')
    return home / 'SIGEO-Backups' / 'demo-16dez-production-private' / 'demo-16dez-credentials.json'


def guard_database():
    api_key = os.environ.get('NEON_API_KEY')
    if not api_key:
        raise CommandError('NEON_API_KEY é necessária para confirmar o destino por API somente leitura.')
    config = connection.settings_dict
    assert_config(config, getattr(settings, 'MODE', None), settings.DEBUG)
    metadata = _neon_metadata(api_key)
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), (SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()), EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'postgis')")
        name, ssl_active, postgis = cursor.fetchone()
        cursor.execute("SELECT app, name FROM django_migrations WHERE app IN ('events', 'users')")
        migrations = set(cursor.fetchall())
    assert_target(config, getattr(settings, 'MODE', None), metadata, (name, ssl_active, postgis, migrations))
    return name, ENDPOINT_HOST


def _neon_metadata(api_key):
    base = f'https://console.neon.tech/api/v2/projects/{PROJECT_ID}'
    headers = {'Authorization': f'Bearer {api_key}'}
    result = []
    for path, field in zip(('', f'/branches/{BRANCH_ID}', f'/endpoints/{ENDPOINT_ID}'),
                           ('project', 'branch', 'endpoint')):
        try:
            response = requests.get(base + path, headers=headers, timeout=8)
            response.raise_for_status()
            value = response.json()[field]
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            raise CommandError('A identidade não pôde ser confirmada na API Neon; nenhuma gravação.') from exc
        result.append(value)
    return result


def assert_target(config, mode, metadata, database, *, debug=None):
    """Fail closed on any mismatch; pure enough to test without a database."""
    if debug is None:
        debug = settings.DEBUG
    assert_config(config, mode, debug)
    project, branch, endpoint = metadata
    if (project.get('id') != PROJECT_ID or project.get('name') != 'SIGEO-PS'
            or branch.get('id') != BRANCH_ID or branch.get('name') != 'production'
            or branch.get('project_id') != PROJECT_ID
            or endpoint.get('id') != ENDPOINT_ID or endpoint.get('branch_id') != BRANCH_ID
            or endpoint.get('project_id') != PROJECT_ID or endpoint.get('host') != ENDPOINT_HOST
            or endpoint.get('type') != 'read_write'):
        raise CommandError('A API Neon não confirmou projeto, branch e endpoint de produção.')
    name, ssl_active, postgis, migrations = database
    expected = {('events', '0010')} | {('users', number) for number in ('0004', '0005', '0006', '0007')}
    if name != 'neondb' or not ssl_active or not postgis or not expected.issubset(migrations):
        raise CommandError('Banco real, TLS, PostGIS ou migrations 2.0 não foram confirmados.')


def assert_config(config, mode, debug):
    if mode != 'production' or debug:
        raise CommandError('Exige SIGEO_ENV=production e DEBUG=False.')
    if (config.get('ENGINE') != 'django.contrib.gis.db.backends.postgis'
            or config.get('NAME') != 'neondb' or config.get('HOST') != ENDPOINT_HOST
            or str(config.get('PORT') or '5432') != '5432'):
        raise CommandError('Destino diferente de production/neondb ou sem PostGIS.')
    if config.get('OPTIONS', {}).get('sslmode') != 'verify-full':
        raise CommandError('A conexão Neon deve validar certificado e hostname (sslmode=verify-full).')


def event_datetime(local_iso):
    return timezone.make_aware(datetime.fromisoformat(local_iso))


def planned_passwords(path):
    logins = {key: 'sigeo_demo_' + key for key, _, _ in USERS}
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError('Arquivo de credenciais existente inválido; não sobrescrever.') from exc
        if set(d) != set(logins) or any(d[k].get('login') != v or not d[k].get('senha') for k,v in logins.items()):
            raise CommandError('Arquivo de credenciais incompatível; interrompido para evitar redefinir contas.')
        return d, False
    return {key: {'login': login, 'senha': secrets.token_urlsafe(24)} for key, login in logins.items()}, True


def write_credentials_exclusive(path, creds):
    if not path.parent.is_dir():
        raise CommandError('Prepare uma pasta privada fora do repositório antes de criar credenciais.')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(str(path), flags, 0o600)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as file:
            json.dump(creds, file, indent=2, ensure_ascii=False)
            file.write('\n')
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def require_matching(user, *, first_name, role, password):
    if (user.first_name != first_name or user.role != role or user.is_staff or user.is_superuser
            or not user.is_active or user.groups.exists() or user.user_permissions.exists()
            or not user.check_password(password)):
        raise CommandError(f'Conta de demonstração preexistente incompatível: {user.username}')


class Command(BaseCommand):
    help = 'Planeja 4 contas e 16 eventos acadêmicos na branch Neon production; dry-run por padrão.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Aplicar somente após aprovação operacional específica.')
        parser.add_argument('--confirm-production-demo', default='', help='Frase de confirmação aprovada para a carga.')

    def handle(self, *args, **options):
        if options['apply'] and options['confirm_production_demo'] != CONFIRMATION:
            raise CommandError('A carga exige confirmação explícita; consulte o plano operacional.')
        guard_database()
        now = timezone.now()
        for key, _, _, stamp, *_rest in EVENTS:
            future = key not in {'alimentos', 'cidadania'}
            if future and event_datetime(stamp) <= now:
                raise CommandError(f'O evento futuro {key} já venceu; atualizar datas antes de executar.')
            if not future and event_datetime(stamp) >= now:
                raise CommandError(f'Evento histórico {key} ainda não ocorreu.')

        if not options['apply']:
            self.stdout.write('DRY-RUN: Neon SIGEO-PS/production/neondb, 4 usuários, 16 eventos (8 categorias). Nenhuma gravação.')
            self.stdout.write('Cenários: recomendações, inscrições, espera, cancelamento, histórico e avaliações.')
            self.stdout.write('Aplicação depende de aprovação específica, --apply e --confirm-production-demo.')
            return

        path = credentials_path()
        credentials, fresh = planned_passwords(path)
        User = get_user_model()
        # Verify all collisions BEFORE touching any row.
        for key, name, role in USERS:
            login = credentials[key]['login']
            existing = User.objects.filter(username=login).first()
            if existing:
                require_matching(existing, first_name=name, role=role, password=credentials[key]['senha'])
        for key, title, *_ in EVENTS:
            full_title = title
            if EventoSocial.objects.filter(titulo=full_title).exists():
                # An existing set is allowed only when fully owned by the expected demo account.
                expected_owner = 'sigeo_demo_' + next(x[4] for x in EVENTS if x[0] == key)
                if EventoSocial.objects.filter(titulo=full_title).exclude(organizador__username=expected_owner).exists():
                    raise CommandError(f'Evento com título colidente: {key}')
        # Creating the file first avoids creating accounts with passwords that cannot be recovered.
        if fresh:
            try:
                write_credentials_exclusive(path, credentials)
            except OSError as exc:
                raise CommandError('Falha ao salvar credenciais fora do repositório; nenhum dado alterado.') from exc
        with transaction.atomic():
            users = {}
            for key, name, role in USERS:
                login = credentials[key]['login']
                user, created = User.objects.get_or_create(username=login, defaults={
                    'first_name': name,
                    'email': login + '@example.invalid',
                    'role': role,
                    'is_staff': False,
                    'is_superuser': False,
                })
                if created:
                    user.set_password(credentials[key]['senha'])
                    user.save(update_fields=['password'])
                else:
                    require_matching(user, first_name=name, role=role, password=credentials[key]['senha'])
                users[key] = user

            preferences = {
                'enio': dict(categorias_interesse=['meio_ambiente','educacao','tecnologia'],
                             habilidades=['Organização','Comunicação','Tecnologia','Didática','Trabalho em equipe'],
                             dias_disponiveis=['quinta','sexta','sabado','domingo'],
                             periodos_disponiveis=['manha','tarde'], personalizacao_ativa=True,
                             localizacao_referencia=Point(-35.735,-9.665,srid=4326), raio_km=30,
                             regiao_interesse='Maceió, AL'),
                'guilherme': dict(categorias_interesse=['cultura','esporte','assistencia_social'],
                                  habilidades=['Criatividade','Organização','Acolhimento','Trabalho em equipe'],
                                  dias_disponiveis=['quinta','sexta','sabado','domingo'],
                                  periodos_disponiveis=['manha','tarde','noite'], personalizacao_ativa=True,
                                  localizacao_referencia=Point(-35.721,-9.674,srid=4326), raio_km=30,
                                  regiao_interesse='Maceió, AL'),
            }
            for key, defaults in preferences.items():
                pref, created = UserPreference.objects.get_or_create(user=users[key], defaults=defaults)
                if created:
                    pref.full_clean()
                    pref.save()
                elif any(getattr(pref, k) != v for k,v in defaults.items()):
                    raise CommandError(f'Preferências existentes divergentes: {key}. Não serão sobrescritas.')

            events = {}
            for key, title, category, stamp, owner, capacity, area, skills, cancelled in EVENTS:
                longitude, latitude, address = MAP[area]
                attrs = dict(
                    descricao=demo_description(key, title),
                    categoria=category, vagas=capacity, data_hora=event_datetime(stamp),
                    localizacao=Point(longitude,latitude,srid=4326),
                    endereco_texto=address, endereco=address,
                    habilidades_desejadas=skills, cancelado=cancelled,
                )
                event, created = EventoSocial.objects.get_or_create(
                    titulo=title, organizador=users[owner], defaults=attrs,
                )
                if not created:
                    if any(getattr(event, field) != value for field, value in attrs.items()):
                        raise CommandError(f'Evento existente divergente: {key}. Não será sobrescrito.')
                events[key] = event

            # Use real domain services for future enrollments; never bypass waitlist rules.
            future_enrollments = [
                ('enio','verde'), ('enio','reforco'), ('enio','programacao'),
                ('guilherme','festival'), ('guilherme','natal'),
                ('enio','futsal'), ('guilherme','futsal'),
            ]
            for who, event_key in future_enrollments:
                enrollment = Inscricao.objects.filter(participante=users[who], evento=events[event_key]).first()
                if not enrollment:
                    inscrever_participante(evento_id=events[event_key].pk, participante=users[who])

            # Give Guilherme a canceled future enrollment, including the correct domain reason.
            if not Inscricao.objects.filter(participante=users['guilherme'], evento=events['curriculos']).exists():
                inscrever_participante(evento_id=events['curriculos'].pk, participante=users['guilherme'])
                cancelar_inscricao(evento_id=events['curriculos'].pk, participante=users['guilherme'])

            historical = [('enio','cidadania',5,'Avaliação fictícia: experiência muito positiva para a comunidade.'),
                          ('guilherme','alimentos',4,'Avaliação fictícia: atividade de apoio social bem organizada.')]
            for who, event_key, rating, comment in historical:
                enr, _ = Inscricao.objects.get_or_create(
                    participante=users[who], evento=events[event_key],
                    defaults={'status': 'confirmada'},
                )
                if not pode_avaliar_inscricao(enr):
                    raise CommandError('Cenário histórico não permite avaliação segundo regra de negócio.')
                review, created = AvaliacaoEvento.objects.get_or_create(
                    participante=users[who], evento=events[event_key],
                    defaults={'nota': rating, 'comentario': comment},
                )
                if not created and (review.nota != rating or review.comentario != comment):
                    raise CommandError('Avaliação demo preexistente divergente.')

            expected = {
                ('enio', 'futsal'): 'confirmada',
                ('guilherme', 'futsal'): 'pendente',
                ('guilherme', 'curriculos'): 'cancelada',
            }
            for (who, event_key), status in expected.items():
                if not Inscricao.objects.filter(participante=users[who],evento=events[event_key],status=status).exists():
                    raise CommandError(f'Cenário inconsistente: {who}/{event_key} deveria estar {status}.')
            if len(events) != 16:
                raise CommandError('Número de eventos demonstrativos diferente de 16.')

        self.stdout.write(self.style.SUCCESS('OK: 4 contas, 16 eventos, preferências, inscrições, espera e avaliações.'))
        self.stdout.write(f'Credenciais salvas localmente em: {path} (NÃO versionar nem compartilhar o arquivo).')
        self.stdout.write('Logins: ' + ', '.join(credentials[k]['login'] for k,_,_ in USERS))
        self.stdout.write('Senhas não exibidas no terminal; abra o arquivo privado somente no computador autorizado.')
