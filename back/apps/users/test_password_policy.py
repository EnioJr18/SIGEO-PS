from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from ipaddress import IPv6Address
from uuid import uuid4


class PasswordPolicyTests(APITestCase):
    def register(self, username, password):
        return self.client.post(reverse('register'), {
            'username': username,
            'email': f'{username}@example.test',
            'password': password,
            'role': 'comum',
        }, format='json', REMOTE_ADDR=str(IPv6Address(uuid4().int)))

    def test_weak_passwords_are_rejected_with_field_error(self):
        for index, password in enumerate(('short', 'password123', '1234567890', 'userprofile2026')):
            username = 'userprofile' if index == 3 else f'weak_user_{index}'
            with self.subTest(password=password):
                response = self.register(username, password)
                self.assertEqual(response.status_code, 400)
                self.assertIn('password', response.data)
                self.assertFalse(get_user_model().objects.filter(username=username).exists())

    def test_valid_password_is_hashed_not_exposed_and_can_login(self):
        password = 'StrongPass123!'
        response = self.register('valid_user', password)
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)
        user = get_user_model().objects.get(username='valid_user')
        self.assertNotEqual(user.password, password)
        self.assertTrue(user.check_password(password))
        self.assertTrue(self.client.login(username='valid_user', password=password))
