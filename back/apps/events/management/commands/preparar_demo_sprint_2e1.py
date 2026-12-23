from datetime import datetime, time, timedelta
import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.events.models import EventoSocial, Inscricao
from apps.events.services.enrollments import cancelar_inscricao, inscrever_participante


DEMO_PREFIX = "[SIGEO-PS 2E.1 DEMO]"
LOCAL_DATABASE_NAME = "sigeo_ps"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1"}
DOCKER_DATABASE_HOST = "db"
DOCKER_DEMO_AUTH_ENV = "SIGEO_ALLOW_DOCKER_DEMO_DB"


def validate_local_database_settings(database, debug):
    """Allow only the Windows loopback DB or explicitly authorized Compose DB."""
    host = (database.get("HOST") or "").strip().lower()
    name = str(database.get("NAME") or "").strip().lower()
    port = str(database.get("PORT") or "5432")
    engine = database.get("ENGINE")
    docker_demo_authorized = os.environ.get(DOCKER_DEMO_AUTH_ENV) == "true"
    host_is_allowed = host in LOOPBACK_HOSTS or (
        host == DOCKER_DATABASE_HOST and docker_demo_authorized
    )

    if (
        not debug
        or engine != "django.contrib.gis.db.backends.postgis"
        or not host_is_allowed
        or name != LOCAL_DATABASE_NAME
        or port != "5432"
    ):
        raise CommandError(
            "Execução bloqueada: a configuração ativa não corresponde ao PostGIS "
            "local sigeo_ps autorizado. Para o host Docker 'db', defina "
            "SIGEO_ALLOW_DOCKER_DEMO_DB=true somente nesta execução. "
            "Nenhuma consulta de dados foi feita."
        )


def _event_time(days_from_today, hour):
    local_now = timezone.localtime()
    event_date = local_now.date() + timedelta(days=days_from_today)
    naive = datetime.combine(event_date, time(hour=hour, minute=0))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _event_specs():
    return [
        {
            "key": "compatibilidade-alta",
            "titulo": f"{DEMO_PREFIX} Compatibilidade alta",
            "descricao": "Ação demonstrativa de apoio ambiental em Maceió, próxima ao centro.",
            "categoria": "meio_ambiente",
            "habilidades_desejadas": ["Comunicação", "Organização"],
            "vagas": 8,
            "data_hora": _event_time(2, 9),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "compatibilidade-parcial",
            "titulo": f"{DEMO_PREFIX} Compatibilidade parcial",
            "descricao": "Oficina demonstrativa de educação comunitária com habilidades variadas.",
            "categoria": "educacao",
            "habilidades_desejadas": ["Comunicação", "Primeiros socorros", "Organização"],
            "vagas": 5,
            "data_hora": _event_time(4, 14),
            "longitude": -35.7200,
            "latitude": -9.6400,
            "endereco_texto": "Farol, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "compatibilidade-baixa",
            "titulo": f"{DEMO_PREFIX} Compatibilidade baixa",
            "descricao": "Atividade demonstrativa de orientação em saúde, distante de Maceió.",
            "categoria": "saude",
            "habilidades_desejadas": ["Assessoria jurídica"],
            "vagas": 3,
            "data_hora": _event_time(6, 19),
            "longitude": -34.8770,
            "latitude": -8.0470,
            "endereco_texto": "Recife - PE (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "inscricao-confirmada",
            "titulo": f"{DEMO_PREFIX} Inscrição confirmada",
            "descricao": "Evento demonstrativo para verificar a inscrição confirmada.",
            "categoria": "cultura",
            "habilidades_desejadas": ["Acolhimento"],
            "vagas": 4,
            "data_hora": _event_time(8, 10),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "inscricao-cancelada",
            "titulo": f"{DEMO_PREFIX} Inscrição cancelada",
            "descricao": "Evento demonstrativo para verificar histórico de inscrição cancelada.",
            "categoria": "esporte",
            "habilidades_desejadas": ["Organização"],
            "vagas": 4,
            "data_hora": _event_time(10, 16),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "lista-de-espera",
            "titulo": f"{DEMO_PREFIX} Lista de espera e promoção",
            "descricao": "Evento demonstrativo com uma vaga, participante confirmado e participante pendente.",
            "categoria": "tecnologia",
            "habilidades_desejadas": ["Tecnologia", "Comunicação"],
            "vagas": 1,
            "data_hora": _event_time(12, 18),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
        {
            "key": "evento-cancelado",
            "titulo": f"{DEMO_PREFIX} Evento cancelado",
            "descricao": "Evento demonstrativo cancelado para verificar elegibilidade e inscrição bloqueada.",
            "categoria": "saude",
            "habilidades_desejadas": ["Acolhimento"],
            "vagas": 6,
            "data_hora": _event_time(14, 11),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
            "cancelado": True,
        },
        {
            "key": "evento-passado",
            "titulo": f"{DEMO_PREFIX} Evento passado",
            "descricao": "Evento demonstrativo passado para verificar elegibilidade e inscrição bloqueada.",
            "categoria": "assistencia_social",
            "habilidades_desejadas": ["Acolhimento"],
            "vagas": 6,
            "data_hora": _event_time(-3, 11),
            "longitude": -35.7350,
            "latitude": -9.6650,
            "endereco_texto": "Centro, Maceió - AL (massa local SIGEO-PS 2.0)",
        },
    ]


class Command(BaseCommand):
    help = (
        "Prepara eventos demonstrativos para a Sprint 2E.1. "
        "É somente leitura por padrão; use --apply para gravar no PostGIS local."
    )

    def add_arguments(self, parser):
        parser.add_argument("--organizer-id", type=int, required=True)
        parser.add_argument("--participant-id", type=int, required=True)
        parser.add_argument("--waitlist-participant-id", type=int, required=True)
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Autoriza a criação dos eventos e inscrições demonstrativos locais.",
        )

    def handle(self, *args, **options):
        validate_local_database_settings(settings.DATABASES["default"], settings.DEBUG)
        self._verify_postgis_database()

        users = self._load_and_validate_users(
            options["organizer_id"],
            options["participant_id"],
            options["waitlist_participant_id"],
        )
        organizer, participant, waitlist_participant = users
        specs = _event_specs()
        self._validate_titles(specs, organizer.pk)

        if not options["apply"]:
            self.stdout.write(self.style.WARNING("DRY-RUN: nenhuma gravação foi realizada."))
            self._print_plan(specs, organizer, participant, waitlist_participant)
            return

        with transaction.atomic():
            # Serialize repeated invocations for the same selected organizer.
            UserModel = get_user_model()
            organizer = UserModel.objects.select_for_update().get(pk=organizer.pk)
            participant = UserModel.objects.select_for_update().get(pk=participant.pk)
            waitlist_participant = UserModel.objects.select_for_update().get(
                pk=waitlist_participant.pk
            )
            self._validate_titles(specs, organizer.pk)
            events = self._create_missing_events(specs, organizer)
            self._prepare_enrollments(events, participant, waitlist_participant)

        self.stdout.write(self.style.SUCCESS("Massa demonstrativa aplicada no banco local."))
        for event in EventoSocial.objects.filter(titulo__in=[item["titulo"] for item in specs]):
            self.stdout.write(f"Evento {event.pk}: {event.titulo}; vagas={event.vagas}; cancelado={event.cancelado}")
        self.stdout.write(
            "Inscrições de demonstração: confirmada, cancelada e uma confirmada + "
            "uma pendente na lista de espera."
        )

    def _verify_postgis_database(self):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database(), PostGIS_Version()")
                actual_name, _postgis_version = cursor.fetchone()
        except Exception as exc:
            raise CommandError(
                "Não foi possível confirmar o PostGIS local; nenhuma gravação foi feita."
            ) from exc

        if actual_name != LOCAL_DATABASE_NAME:
            raise CommandError(
                "Execução bloqueada: o servidor respondeu com outro banco de dados."
            )

    def _load_and_validate_users(self, organizer_id, participant_id, waitlist_id):
        if len({organizer_id, participant_id, waitlist_id}) != 3:
            raise CommandError("Os IDs do organizador e dos dois participantes devem ser distintos.")

        UserModel = get_user_model()
        users = list(UserModel.objects.filter(pk__in=(organizer_id, participant_id, waitlist_id)))
        by_id = {user.pk: user for user in users}
        missing = [str(pk) for pk in (organizer_id, participant_id, waitlist_id) if pk not in by_id]
        if missing:
            raise CommandError(f"IDs não encontrados no banco local: {', '.join(missing)}.")

        organizer = by_id[organizer_id]
        participant = by_id[participant_id]
        waitlist_participant = by_id[waitlist_id]
        if organizer.role != "organizador":
            raise CommandError("O ID do organizador selecionado não possui perfil organizador.")
        if participant.role != "comum" or waitlist_participant.role != "comum":
            raise CommandError("Os dois IDs de participantes devem possuir perfil comum.")
        return organizer, participant, waitlist_participant

    def _validate_titles(self, specs, organizer_id):
        titles = [spec["titulo"] for spec in specs]
        conflicting = EventoSocial.objects.filter(titulo__in=titles).exclude(
            organizador_id=organizer_id
        )
        if conflicting.exists():
            raise CommandError(
                "Há um título de demonstração já usado por outro organizador. "
                "Nenhum evento existente será alterado."
            )

    def _print_plan(self, specs, organizer, participant, waitlist_participant):
        database = settings.DATABASES["default"]
        host = database.get("HOST") or "(não informado)"
        docker_authorized = os.environ.get(DOCKER_DEMO_AUTH_ENV) == "true"
        if host == DOCKER_DATABASE_HOST:
            authorization = (
                f"{DOCKER_DEMO_AUTH_ENV}=true"
                if docker_authorized
                else f"{DOCKER_DEMO_AUTH_ENV} ausente"
            )
            location = "Docker Compose"
        else:
            authorization = "não necessária para host loopback"
            location = "Windows/loopback"
        self.stdout.write(
            f"Alvo: PostGIS local {LOCAL_DATABASE_NAME}; host={host}; "
            f"origem={location}; DEBUG={'ativo' if settings.DEBUG else 'inativo'}; "
            f"autorização Docker={authorization}. "
            f"organizador ID {organizer.pk}, participante ID {participant.pk}, "
            f"participante da espera ID {waitlist_participant.pk}."
        )
        for spec in specs:
            existing = EventoSocial.objects.filter(
                organizador=organizer,
                titulo=spec["titulo"],
            ).first()
            action = f"manter evento existente ID {existing.pk}" if existing else "criar evento"
            self.stdout.write(f"- {spec['key']}: {action}; {spec['titulo']}")
        self.stdout.write(
            "- Inscrições: usar os serviços de domínio; preservar estados já existentes; "
            "criar confirmação, cancelamento e fila com uma vaga."
        )

    def _create_missing_events(self, specs, organizer):
        events = {}
        for spec in specs:
            fields = {
                key: value
                for key, value in spec.items()
                if key not in {"key", "longitude", "latitude"}
            }
            fields["descricao"] = f"{DEMO_PREFIX} {fields['descricao']}"
            defaults = {
                **fields,
                "localizacao": Point(spec["longitude"], spec["latitude"], srid=4326),
                "endereco": "",
            }
            event, created = EventoSocial.objects.get_or_create(
                organizador=organizer,
                titulo=spec["titulo"],
                defaults=defaults,
            )
            events[spec["key"]] = event
            verb = "Criado" if created else "Preservado"
            self.stdout.write(f"{verb} evento {event.pk}: {event.titulo}")
        return events

    def _prepare_enrollments(self, events, participant, waitlist_participant):
        confirmed_event = events["inscricao-confirmada"]
        self._ensure_status(confirmed_event, participant, "confirmada")

        canceled_event = events["inscricao-cancelada"]
        canceled_record = Inscricao.objects.filter(
            evento=canceled_event,
            participante=participant,
        ).first()
        if canceled_record is None:
            self._enroll(canceled_event, participant)
            canceled_record, _promoted = cancelar_inscricao(
                evento_id=canceled_event.pk,
                participante=participant,
            )
        elif canceled_record.status != "cancelada":
            raise CommandError(
                "A inscrição do cenário cancelado já existe em outro estado; "
                "ela foi preservada."
            )

        wait_event = events["lista-de-espera"]
        self._ensure_status(wait_event, participant, "confirmada")
        self._ensure_status(wait_event, waitlist_participant, "pendente")

    def _ensure_status(self, event, participant, expected_status):
        record = Inscricao.objects.filter(evento=event, participante=participant).first()
        if record is None:
            record = self._enroll(event, participant)
        if record.status != expected_status:
            raise CommandError(
                f"Inscrição existente do cenário '{event.titulo}' está como "
                f"'{record.status}' e foi preservada; esperado '{expected_status}'."
            )
        return record

    @staticmethod
    def _enroll(event, participant):
        try:
            return inscrever_participante(evento_id=event.pk, participante=participant)
        except APIException as exc:
            raise CommandError(f"Não foi possível criar a inscrição demonstrativa: {exc.detail}") from exc
