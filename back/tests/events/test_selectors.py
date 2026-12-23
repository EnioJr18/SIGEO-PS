from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.test import TestCase
from django.utils import timezone
from apps.events.models import EventoSocial, Inscricao
from apps.events.selectors import impact_summary

class ImpactSelectorAuthorizationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.actor = User.objects.create_user(username='selector_admin', role='admin')
        other = User.objects.create_user(username='selector_other', role='organizador')
        participant = User.objects.create_user(username='selector_participant', role='comum')
        for owner in (self.actor, other):
            event = EventoSocial.objects.create(titulo='Query fixture', descricao='Synthetic',
                vagas=4, data_hora=timezone.now() + timedelta(days=2),
                localizacao=Point(-35.7, -9.6, srid=4326), organizador=owner)
            Inscricao.objects.create(participante=participant, evento=event,
                status='confirmada' if owner == other else 'pendente')

    def test_admin_role_without_staff_has_only_own_scope(self):
        result = impact_summary(self.actor)
        self.assertEqual(result['escopo'], 'organizador')
        self.assertEqual(result['total_projetos'], 1)
        self.assertEqual(result['total_inscricoes_confirmadas'], 0)
        self.assertEqual(result['participantes_unicos'], 0)

    def test_staff_admin_has_global_scope_and_pending_does_not_inflate_totals(self):
        self.actor.is_staff = True
        result = impact_summary(self.actor)
        self.assertEqual(result['escopo'], 'global')
        self.assertEqual(result['total_projetos'], 2)
        self.assertEqual(result['total_inscricoes_confirmadas'], 1)
        self.assertEqual(result['participantes_unicos'], 1)
