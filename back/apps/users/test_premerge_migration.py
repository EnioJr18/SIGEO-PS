"""Rehearse the main-branch schema upgrade using only the disposable test DB."""

from datetime import timedelta

from django.contrib.gis.geos import Point
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

from apps.events.models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.users.models import CustomUser


class PremergeMigrationTests(TransactionTestCase):
    def test_main_schema_data_survives_upgrade_to_2_0(self):
        self.assertEqual(connection.settings_dict['NAME'], 'sigeo_ps_test')
        main_schema = [
            ('users', '0002_customuser_role'),
            ('events', '0008_avaliacaoevento'),
        ]
        executor = MigrationExecutor(connection)
        latest_schema = executor.loader.graph.leaf_nodes()
        executor.migrate(main_schema)
        try:
            historical_apps = executor.loader.project_state(main_schema).apps
            User = historical_apps.get_model('users', 'CustomUser')
            Event = historical_apps.get_model('events', 'EventoSocial')
            Enrollment = historical_apps.get_model('events', 'Inscricao')
            Rating = historical_apps.get_model('events', 'AvaliacaoEvento')

            organizer = User.objects.create(username='premerge_organizer', role='organizador')
            participant = User.objects.create(username='premerge_participant', role='comum')
            event = Event.objects.create(
                titulo='Evento anterior ao merge', descricao='Registro sintético',
                categoria='educacao', vagas=2,
                data_hora=timezone.now() + timedelta(days=7),
                localizacao=Point(-35.7, -9.6, srid=4326),
                organizador_id=organizer.pk,
            )
            enrollment = Enrollment.objects.create(
                evento_id=event.pk, participante_id=participant.pk, status='confirmada',
            )
            rating = Rating.objects.create(
                evento_id=event.pk, participante_id=participant.pk,
                nota=4, comentario='Texto anterior ao merge',
            )
        finally:
            MigrationExecutor(connection).migrate(latest_schema)

        self.assertEqual(CustomUser.objects.get(pk=organizer.pk).role, 'organizador')
        self.assertEqual(CustomUser.objects.get(pk=participant.pk).role, 'comum')
        self.assertEqual(EventoSocial.objects.get(pk=event.pk).habilidades_desejadas, [])
        current_enrollment = Inscricao.objects.get(pk=enrollment.pk)
        self.assertEqual((current_enrollment.status, current_enrollment.motivo_cancelamento), ('confirmada', ''))
        self.assertEqual(AvaliacaoEvento.objects.get(pk=rating.pk).comentario, 'Texto anterior ao merge')
