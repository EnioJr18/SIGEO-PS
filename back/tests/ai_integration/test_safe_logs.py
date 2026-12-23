from unittest.mock import patch

from django.test import SimpleTestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.ai_integration.services import AIExternalServiceError, AIProviderUnavailableError, get_event_description_suggestion


class SafeAILogTests(SimpleTestCase):
    def test_provider_error_logs_only_controlled_metadata(self):
        secret = 'secret-api-key-and-private-prompt'
        data = {'titulo': 'Evento', 'categoria': 'Saúde', 'local': 'Maceió', 'data': 'futura', 'descricao_atual': 'Texto'}
        with patch('apps.ai_integration.services.descriptions._generate_content', side_effect=AIProviderUnavailableError(secret)):
            with self.assertLogs('apps.ai_integration.services', level='WARNING') as logs:
                result = get_event_description_suggestion(data)
        self.assertEqual(result['fonte'], 'fallback')
        self.assertNotIn(secret, '\n'.join(logs.output))
        self.assertIn('tipo=AIProviderUnavailableError', '\n'.join(logs.output))


class SafeAIEndpointLogTests(APITestCase):
    def test_endpoint_does_not_log_provider_exception_payload(self):
        user = get_user_model().objects.create_user(username='safe_log_org', password='local_test', role='organizador')
        self.client.force_authenticate(user)
        secret = 'secret-api-key-and-private-response'
        with patch('apps.ai_integration.views.get_event_description_suggestion', side_effect=AIExternalServiceError(secret)):
            with self.assertLogs('apps.ai_integration.views', level='WARNING') as logs:
                response = self.client.post(reverse('sugerir-descricao-evento'), {'titulo': 'Evento'}, format='json')
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(secret, '\n'.join(logs.output))
        self.assertIn('categoria=chamada_gemini', '\n'.join(logs.output))
