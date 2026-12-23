from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse


class ReadinessTests(SimpleTestCase):
    @patch('sigeo_core.health.caches')
    @patch('sigeo_core.health.connection')
    def test_ready_when_database_and_redis_respond(self, database, caches):
        self.assertEqual(self.client.get(reverse('readiness')).json(), {'status': 'ok'})
        database.cursor.assert_called_once()
        caches.__getitem__.assert_called_with('ratelimit')

    @patch('sigeo_core.health.caches')
    @patch('sigeo_core.health.connection')
    def test_dependency_failure_is_generic_503(self, database, caches):
        database.cursor.side_effect = RuntimeError('private connection detail')
        response = self.client.get(reverse('readiness'))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})
        self.assertNotIn(b'private connection detail', response.content)
        caches.__getitem__.assert_not_called()

    @patch('sigeo_core.health.caches')
    @patch('sigeo_core.health.connection')
    def test_redis_failure_is_generic_503(self, database, caches):
        caches.__getitem__.return_value.get.side_effect = RuntimeError('private Redis detail')
        response = self.client.get(reverse('readiness'))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})
        self.assertNotIn(b'private Redis detail', response.content)
