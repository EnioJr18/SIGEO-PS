from datetime import timedelta
from ipaddress import IPv6Address
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken


class JWTSessionTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='jwt_participant', password='StrongPass123!', role='comum')
        self.other = get_user_model().objects.create_user(username='jwt_other', password='StrongPass123!', role='comum')

    def login(self):
        return self.client.post(reverse('login'), {
            'username': self.user.username, 'password': 'StrongPass123!',
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))

    def authenticate(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    def test_login_tokens_and_access_lifetime(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        access = AccessToken(response.data['access'])
        refresh = RefreshToken(response.data['refresh'])
        self.assertEqual(str(access['user_id']), str(self.user.pk))
        self.assertEqual(str(refresh['user_id']), str(self.user.pk))
        self.assertEqual(access['exp'] - access['iat'], 900)
        self.assertEqual(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'], timedelta(days=7))
        self.authenticate(response.data['access'])
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)

    def test_rotation_blacklists_old_refresh(self):
        original = self.login().data['refresh']
        response = self.client.post(reverse('token_refresh'), {'refresh': original}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertNotEqual(response.data['refresh'], original)
        self.assertEqual(self.client.post(reverse('token_refresh'), {'refresh': original}, format='json').status_code, 401)
        self.assertEqual(self.client.post(reverse('token_refresh'), {'refresh': response.data['refresh']}, format='json').status_code, 200)

    def test_logout_revokes_refresh_and_returns_no_tokens(self):
        tokens = self.login().data
        self.authenticate(tokens['access'])
        response = self.client.post(reverse('logout'), {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(response.content)
        self.assertEqual(self.client.post(reverse('token_refresh'), {'refresh': tokens['refresh']}, format='json').status_code, 401)
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': tokens['refresh']}, format='json').status_code, 400)

    def test_logout_rejects_other_users_refresh_and_bad_input(self):
        tokens = self.login().data
        self.authenticate(tokens['access'])
        foreign = str(RefreshToken.for_user(self.other))
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': foreign}, format='json').status_code, 403)
        self.assertEqual(self.client.post(reverse('token_refresh'), {'refresh': foreign}, format='json').status_code, 200)
        self.assertEqual(self.client.post(reverse('logout'), {}, format='json').status_code, 400)
        self.assertEqual(self.client.post(reverse('logout'), [], format='json').status_code, 400)
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': 'not-a-token'}, format='json').status_code, 400)
        expired = RefreshToken.for_user(self.user)
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': str(expired)}, format='json').status_code, 400)

    def test_logout_requires_authentication_and_invalid_access_is_rejected(self):
        tokens = self.login().data
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': tokens['refresh']}, format='json').status_code, 401)
        expired_access = RefreshToken.for_user(self.user).access_token
        expired_access.set_exp(lifetime=timedelta(seconds=-1))
        self.authenticate(str(expired_access))
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 401)
        self.authenticate('invalid-access')
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 401)
        self.assertEqual(self.client.post(reverse('logout'), {'refresh': tokens['refresh']}, format='json').status_code, 401)

    def test_role_permissions_remain_enforced_with_jwt(self):
        tokens = self.login().data
        self.authenticate(tokens['access'])
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)
        self.assertEqual(self.client.get(reverse('inscricoes-recebidas')).status_code, 403)

    def test_preexisting_access_with_later_expiration_remains_valid(self):
        legacy_access = RefreshToken.for_user(self.user).access_token
        legacy_access.set_exp(lifetime=timedelta(days=1))
        self.authenticate(str(legacy_access))
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)

    def test_blacklist_migrations_are_applied_in_isolated_test_database(self):
        self.assertEqual(connection.settings_dict['NAME'], 'sigeo_ps_test')
        loader = MigrationLoader(connection)
        available = {key for key in loader.disk_migrations if key[0] == 'token_blacklist'}
        self.assertTrue(available)
        self.assertTrue(available.issubset(loader.applied_migrations))
