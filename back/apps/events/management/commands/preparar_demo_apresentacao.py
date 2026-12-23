"""Prepare four synthetic accounts and 16 events exclusively in local sigeo_ps_test.

Copy to back/apps/events/management/commands/preparar_demo_apresentacao.py.
Dry-run by default. --apply writes only to a checked isolated PostgreSQL database.
"""
import json
import os
import secrets
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.events.services.enrollments import cancelar_inscricao, inscrever_participante, pode_avaliar_inscricao
from apps.users.models import UserPreference

MARK = '[DEMO SIGEO 16DEZ]'
USERS = (
    ('enio', 'Enio', 'comum'),
    ('guilherme', 'Guilherme', 'comum'),
    ('matheus', 'Matheus', 'organizador'),
    ('david', 'David', 'organizador'),
)
# All coordinates are approximate, demonstration-only Maceio map points.
MAP = {
    'centro': (-35.735, -9.665, 'Centro de Maceió, AL — local fictício de demonstração'),
    'ponta_verde': (-35.700, -9.661, 'Ponta Verde, Maceió, AL — local fictício de demonstração'),
    'jaragua': (-35.721, -9.674, 'Jaraguá, Maceió, AL — local fictício de demonstração'),
    'farol': (-35.738, -9.650, 'Farol, Maceió, AL — local fictício de demonstração'),
    'jatiuca': (-35.704, -9.644, 'Jatiúca, Maceió, AL — local fictício de demonstração'),
}
# key, title, category, ISO local time, organizer, vacancies, area, skills, canceled
EVENTS = (
    ('verde', 'Mutirão Verde em Maceió', 'meio_ambiente', '2026-12-18T09:00', 'matheus', 12, 'centro', ['Organização', 'Trabalho em equipe'], False),
    ('arvores', 'Plantio de Árvores Comunitário', 'meio_ambiente', '2027-01-09T09:00', 'david', 10, 'ponta_verde', ['Organização', 'Educação ambiental'], False),
    ('reforco', 'Reforço Escolar Solidário', 'educacao', '2026-12-19T14:00', 'matheus', 8, 'farol', ['Didática', 'Comunicação'], False),
    ('alfabetizacao', 'Oficina de Alfabetização Digital', 'educacao', '2027-01-08T14:00', 'david', 7, 'centro', ['Didática', 'Tecnologia'], False),
    ('feira_saude', 'Feira de Saúde Comunitária', 'saude', '2026-12-20T09:00', 'matheus', 10, 'jatiuca', ['Acolhimento', 'Organização'], False),
    ('prevencao', 'Campanha de Prevenção e Bem-Estar', 'saude', '2027-01-10T09:00', 'david', 6, 'farol', ['Comunicação', 'Acolhimento'], True),
    ('festival', 'Festival Cultural Solidário', 'cultura', '2026-12-17T18:00', 'matheus', 6, 'jaragua', ['Criatividade', 'Organização'], False),
    ('musica', 'Oficina de Música e Arte', 'cultura', '2027-01-15T15:00', 'david', 8, 'jaragua', ['Criatividade', 'Comunicação'], False),
    ('futsal', 'Torneio Solidário de Futsal', 'esporte', '2026-12-21T09:00', 'matheus', 1, 'ponta_verde', ['Trabalho em equipe', 'Organização'], False),
    ('caminhada', 'Caminhada Comunitária pela Saúde', 'esporte', '2027-01-16T07:00', 'david', 10, 'jatiuca', ['Acolhimento', 'Trabalho em equipe'], False),
    ('natal', 'Natal Solidário para Famílias', 'assistencia_social', '2026-12-22T14:00', 'matheus', 12, 'centro', ['Acolhimento', 'Organização'], False),
    ('alimentos', 'Arrecadação de Alimentos', 'assistencia_social', '2026-12-11T10:00', 'david', 8, 'farol', ['Acolhimento', 'Organização'], False),
    ('programacao', 'Introdução à Programação', 'tecnologia', '2027-01-07T14:00', 'matheus', 8, 'centro', ['Tecnologia', 'Didática'], False),
    ('idosos', 'Inclusão Digital para Idosos', 'tecnologia', '2026-12-23T09:00', 'david', 6, 'farol', ['Tecnologia', 'Comunicação'], False),
    ('cidadania', 'Ação de Cidadania Comunitária', 'outro', '2026-12-10T10:00', 'matheus', 10, 'centro', ['Comunicação', 'Organização'], False),
    ('curriculos', 'Feira de Oportunidades e Currículos', 'outro', '2027-01-14T14:00', 'david', 10, 'jatiuca', ['Comunicação', 'Acolhimento'], False),
)


def credentials_path():
    home = Path(os.environ.get('LOCALAPPDATA') or Path.home()).resolve()
    repository = settings.BASE_DIR.parent.resolve()
    if home == repository or repository in home.parents:
        raise CommandError('O arquivo de credenciais deve ficar fora do repositório.')
    return home / 'SIGEO-Backups' / 'demo-16dez-private' / 'demo-16dez-credentials.json'


def guard_database():
    config = connection.settings_dict
    # Defense in depth: check configured destination AND actual database/host.
    if getattr(settings, 'MODE', None) != 'test' or config.get('ENGINE') != 'django.contrib.gis.db.backends.postgis':
        raise CommandError('Somente modo test com backend PostGIS local é autorizado.')
    if config.get('NAME') != 'sigeo_ps_test' or config.get('HOST') not in ('localhost', '127.0.0.1', 'db'):
        raise CommandError('Destino inválido; exige banco sigeo_ps_test local.')
    if config.get('HOST') == 'db' and os.environ.get('SIGEO_ALLOW_DOCKER_TEST_DB') != 'true':
        raise CommandError('Host db exige autorização SIGEO_ALLOW_DOCKER_TEST_DB=true.')
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database(), inet_server_addr()::text, current_setting(\'transaction_read_only\')')
        name, server_addr, read_only = cursor.fetchone()
    if name != 'sigeo_ps_test' or read_only == 'on':
        raise CommandError('A conexão real não aponta para banco isolado gravável.')
    # settings and host checks are mandatory; never override with --force.
    return name, server_addr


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
            or not user.is_active or not user.check_password(password)):
        raise CommandError(f'Conta de demonstração preexistente incompatível: {user.username}')


class Command(BaseCommand):
    help = 'Cria 4 contas e 16 eventos sintéticos SOMENTE no sigeo_ps_test local. Dry-run por padrão.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Aplicar no banco de testes isolado.')

    def handle(self, *args, **options):
        guard_database()
        now = timezone.now()
        for key, _, _, stamp, *_rest in EVENTS:
            future = key not in {'alimentos', 'cidadania'}
            if future and event_datetime(stamp) <= now:
                raise CommandError(f'O evento futuro {key} já venceu; atualizar datas antes de executar.')
            if not future and event_datetime(stamp) >= now:
                raise CommandError(f'Evento histórico {key} ainda não ocorreu.')

        if not options['apply']:
            self.stdout.write('DRY-RUN: banco sigeo_ps_test, 4 usuários, 16 eventos (8 categorias). Nenhuma gravação.')
            self.stdout.write('Cenários: recomendações, inscrições, espera, cancelamento, histórico e avaliações.')
            self.stdout.write('Para executar: python manage.py preparar_demo_apresentacao --apply')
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
            full_title = f'{MARK} {title}'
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
                    descricao=f'Evento FICTÍCIO criado para demonstração acadêmica do SIGEO-PS 2.0 em 16/12/2026. '
                              f'Atividade social temática: {title}. Não constitui convite público nem compromisso real.',
                    categoria=category, vagas=capacity, data_hora=event_datetime(stamp),
                    localizacao=Point(longitude,latitude,srid=4326),
                    endereco_texto=address, endereco=address,
                    habilidades_desejadas=skills, cancelado=cancelled,
                )
                event, created = EventoSocial.objects.get_or_create(
                    titulo=f'{MARK} {title}', organizador=users[owner], defaults=attrs,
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
