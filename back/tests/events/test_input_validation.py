from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao


class EventInputValidationTests(APITestCase):
    def setUp(self):
        self.organizer = get_user_model().objects.create_user(username='input_org', password='local_test', role='organizador')
        self.participant = get_user_model().objects.create_user(username='input_part', password='local_test', role='comum')
        self.event = EventoSocial.objects.create(
            titulo='Teste', descricao='Descrição', categoria='saude', vagas=2,
            data_hora=timezone.now() + timedelta(days=3),
            localizacao=Point(-35.7, -9.6, srid=4326), organizador=self.organizer,
        )

    def test_invalid_geographic_filters_return_400(self):
        cases = (
            'lat=-9.6', 'lat=-9.6&lon=-35.7', 'lat=&lon=-35.7&raio=10',
            'lat=abc&lon=-35.7&raio=10', 'lat=NaN&lon=-35.7&raio=10',
            'lat=Infinity&lon=-35.7&raio=10', 'lat=91&lon=0&raio=10',
            'lat=0&lon=181&raio=10', 'lat=0&lon=0&raio=0',
            'lat=0&lon=0&raio=-1', 'lat=0&lon=0&raio=501',
        )
        for params in cases:
            with self.subTest(params=params):
                response = self.client.get(f'{reverse("evento-list-create")}?{params}')
                self.assertEqual(response.status_code, 400)

    def test_valid_geographic_filter_preserves_results(self):
        response = self.client.get(f'{reverse("evento-list-create")}?lat=-9.6&lon=-35.7&raio=10')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_search_treats_sql_expression_as_literal_text(self):
        response = self.client.get(reverse('evento-list-create'), {'search': "' OR 1=1 --"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)
        self.assertEqual(EventoSocial.objects.count(), 1)

    def test_event_description_limit_and_unicode(self):
        self.client.force_authenticate(self.organizer)
        url = reverse('evento-detail', kwargs={'pk': self.event.pk})
        self.assertEqual(self.client.patch(url, {'descricao': 'á' * 5001}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'descricao': 'Ação social! <b>texto</b> 😊'}, format='json').status_code, 200)

    def test_evaluation_comment_limit_and_unicode(self):
        self.event.data_hora = timezone.now() - timedelta(days=1)
        self.event.save(update_fields=['data_hora'])
        Inscricao.objects.create(evento=self.event, participante=self.participant, status='confirmada')
        self.client.force_authenticate(self.participant)
        url = reverse('avaliar-evento', kwargs={'evento_id': self.event.pk})
        self.assertEqual(self.client.post(url, {'nota': 5, 'comentario': 'á' * 2001}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'nota': 5, 'comentario': '<img onerror="alert(1)"> & 😊'}, format='json').status_code, 201)
