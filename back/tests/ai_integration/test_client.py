from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase, override_settings
from apps.ai_integration.services.client import _generate_content

@override_settings(GEMINI_API_KEY='synthetic-local-provider-key')
class GeminiClientLifecycleTests(SimpleTestCase):
    def test_success_closes_client_and_returns_trimmed_text(self):
        with patch('apps.ai_integration.services.client.genai.Client') as factory:
            client = factory.return_value
            client.models.generate_content.return_value = SimpleNamespace(text='  Synthetic response  ')
            self.assertEqual(_generate_content('Synthetic prompt'), 'Synthetic response')
            client.close.assert_called_once_with()

    def test_timeout_still_closes_client_before_fallback_boundary(self):
        with patch('apps.ai_integration.services.client.genai.Client') as factory:
            client = factory.return_value
            client.models.generate_content.side_effect = TimeoutError('synthetic timeout')
            with self.assertRaises(TimeoutError):
                _generate_content('Synthetic prompt')
            client.close.assert_called_once_with()
