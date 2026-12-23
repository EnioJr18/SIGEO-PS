from ipaddress import IPv6Address
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase


class PasswordChangeTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='password-owner', password='StrongPass123!', role='comum',
        )
        self.url = reverse('password-change')

    def login(self):
        response = self.client.post(reverse('login'), {
            'username': self.user.username, 'password': 'StrongPass123!',
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response.data

    def change(self, **overrides):
        data = {
            'current_password': 'StrongPass123!',
            'new_password': 'DifferentPass456!',
            'confirm_password': 'DifferentPass456!',
            **overrides,
        }
        return self.client.post(self.url, data, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))

    def test_requires_authentication(self):
        self.assertEqual(self.change().status_code, 401)

    def test_wrong_current_password(self):
        self.login()
        response = self.change(current_password='WrongPass123!')
        self.assertEqual(response.status_code, 400)
        self.assertIn('current_password', response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('StrongPass123!'))
        self.assertEqual(self.user.session_version, 0)

    def test_confirmation_and_weak_password(self):
        self.login()
        self.assertIn('confirm_password', self.change(confirm_password='Mismatch456!').data)
        self.assertIn('new_password', self.change(new_password='1234567890', confirm_password='1234567890').data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('StrongPass123!'))
        self.assertEqual(self.user.session_version, 0)

    def test_success_hashes_and_revokes_old_access_and_refresh(self):
        tokens = self.login()
        response = self.change()
        self.assertEqual(response.status_code, 204)
        self.assertFalse(response.content)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.password, 'DifferentPass456!')
        self.assertTrue(self.user.check_password('DifferentPass456!'))
        self.assertEqual(self.user.session_version, 1)
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 401)
        self.client.credentials()
        self.assertEqual(self.client.post(reverse('token_refresh'), {
            'refresh': tokens['refresh'],
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int))).status_code, 401)
        old_login = self.client.post(reverse('login'), {
            'username': self.user.username, 'password': 'StrongPass123!',
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))
        self.assertEqual(old_login.status_code, 401)
        new_login = self.client.post(reverse('login'), {
            'username': self.user.username, 'password': 'DifferentPass456!',
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))
        self.assertEqual(new_login.status_code, 200)
