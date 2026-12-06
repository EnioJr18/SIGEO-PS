from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class RegistrationRoleTests(APITestCase):
    def register(self, username, role):
        return self.client.post(
            reverse("register"),
            {
                "username": username,
                "email": f"{username}@example.test",
                "password": "StrongPass123!",
                "role": role,
            },
            format="json",
        )

    def test_public_registration_creates_common_user(self):
        response = self.register("common_user", "comum")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(username="common_user").role, "comum")

    def test_public_registration_creates_organizer(self):
        response = self.register("organizer_user", "organizador")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(username="organizer_user").role, "organizador")

    def test_public_registration_rejects_admin_role(self):
        response = self.register("admin_user", "admin")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="admin_user").exists())

    def test_user_cannot_change_own_role(self):
        user = User.objects.create_user(username="participant", password="pass", role="comum")
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            reverse("perfil"), {"role": "admin"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.role, "comum")
