from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.urls import reverse
from apps.users.models import PrivacyRequest


User = get_user_model()


class UserAdminPrivilegeTests(TestCase):
    def setUp(self):
        self.root = User.objects.create_superuser("root-admin", "root@example.test", "StrongPass123!")
        self.limited = User.objects.create_user("limited-admin", "limited@example.test", "StrongPass123!", is_staff=True)
        self.viewer = User.objects.create_user("view-only", "view@example.test", "StrongPass123!", is_staff=True)
        self.target = User.objects.create_user("ordinary", "ordinary@example.test", "StrongPass123!", role="comum")
        self.group = Group.objects.create(name="reviewers")
        for codename in ("view_customuser", "change_customuser", "add_customuser", "delete_customuser"):
            self.limited.user_permissions.add(Permission.objects.get(codename=codename))
        self.viewer.user_permissions.add(Permission.objects.get(codename="view_customuser"))
        self.limited.groups.add(self.group)
        self.model_admin = admin.site._registry[User]

    def admin_request(self, user):
        request = RequestFactory().get("/admin/users/customuser/")
        request.user = user
        return request

    def test_limited_staff_can_view_and_edit_only_ordinary_users(self):
        request = self.admin_request(self.limited)
        self.assertTrue(self.model_admin.has_view_permission(request, self.target))
        self.assertTrue(self.model_admin.has_change_permission(request, self.target))
        self.assertFalse(self.model_admin.has_change_permission(request, self.limited))
        self.assertFalse(self.model_admin.has_view_permission(request, self.root))
        self.assertFalse(self.model_admin.has_change_permission(request, self.root))
        self.assertFalse(self.model_admin.has_add_permission(request))
        self.assertFalse(self.model_admin.has_delete_permission(request, self.target))
        self.assertEqual(list(self.model_admin.get_queryset(request)), [self.target])
        visible_fields = str(self.model_admin.get_fieldsets(request, self.target))
        for field in ("is_staff", "is_superuser", "groups", "user_permissions", "role", "password", "is_active"):
            self.assertNotIn(field, visible_fields)

    def test_forged_post_cannot_grant_staff_superuser_group_permission_or_role(self):
        self.client.force_login(self.limited)
        url = reverse("admin:users_customuser_change", args=[self.target.pk])
        response = self.client.post(url, {
            "username": self.target.username, "first_name": "Novo nome", "last_name": "Nome",
            "email": self.target.email, "is_staff": "on", "is_superuser": "on",
            "role": "admin", "is_active": "off",
            "groups": [str(self.group.pk)],
            "user_permissions": [str(Permission.objects.get(codename="execute_privacyrequest").pk)],
            "_save": "Salvar",
        })
        self.assertEqual(response.status_code, 302)
        self.target.refresh_from_db()
        self.assertEqual(self.target.first_name, "Novo nome")
        self.assertEqual(self.target.role, "comum")
        self.assertFalse(self.target.is_staff)
        self.assertFalse(self.target.is_superuser)
        self.assertTrue(self.target.is_active)
        self.assertFalse(self.target.groups.exists())
        self.assertFalse(self.target.user_permissions.exists())
        self.assertTrue(self.target.check_password("StrongPass123!"))

    def test_self_and_privileged_accounts_cannot_be_changed_or_have_password_reset(self):
        self.client.force_login(self.limited)
        for target in (self.limited, self.root):
            response = self.client.post(reverse("admin:users_customuser_change", args=[target.pk]), {
                "username": target.username, "is_superuser": "on", "role": "admin", "_save": "Salvar",
            })
            self.assertIn(response.status_code, (403, 404))
            self.assertIn(
                self.client.get(f"/admin/users/customuser/{target.pk}/password/").status_code,
                (403, 404),
            )
        self.limited.refresh_from_db()
        self.assertFalse(self.limited.is_superuser)
        self.assertFalse(self.limited.has_perm("users.review_privacyrequest"))

    def test_view_only_staff_cannot_change_and_superuser_keeps_user_management(self):
        request = self.admin_request(self.viewer)
        self.assertTrue(self.model_admin.has_view_permission(request, self.target))
        self.assertFalse(self.model_admin.has_change_permission(request, self.target))
        request = self.admin_request(self.root)
        self.assertTrue(self.model_admin.has_add_permission(request))
        self.assertTrue(self.model_admin.has_change_permission(request, self.limited))
        self.assertIn("user_permissions", str(self.model_admin.get_fieldsets(request, self.limited)))
        self.assertTrue(self.model_admin.has_delete_permission(request, self.target))
        self.client.force_login(self.root)
        self.assertEqual(self.client.get(f"/admin/users/customuser/{self.target.pk}/password/").status_code, 200)

    def test_group_permission_cannot_be_used_for_indirect_self_grant(self):
        self.limited.user_permissions.add(Permission.objects.get(codename="change_group"))
        self.client.force_login(self.limited)
        response = self.client.post(reverse("admin:auth_group_change", args=[self.group.pk]), {
            "name": self.group.name,
            "permissions": [str(Permission.objects.get(codename="execute_privacyrequest").pk)],
            "_save": "Salvar",
        })
        self.assertIn(response.status_code, (403, 404))
        self.group.refresh_from_db()
        self.assertFalse(self.group.permissions.filter(codename="review_privacyrequest").exists())
        self.limited = User.objects.get(pk=self.limited.pk)
        self.assertFalse(self.limited.has_perm("users.review_privacyrequest"))
        self.assertFalse(self.limited.has_perm("users.execute_privacyrequest"))
        group_admin = admin.site._registry[Group]
        self.assertFalse(group_admin.has_change_permission(self.admin_request(self.limited), self.group))
        self.assertTrue(group_admin.has_change_permission(self.admin_request(self.root), self.group))

    def test_superuser_cannot_bypass_audited_closure_reactivation(self):
        PrivacyRequest.objects.create(subject=self.target, status="concluida")
        self.target.is_active = False
        self.target.save(update_fields=["is_active"])
        changed = User.objects.get(pk=self.target.pk)
        changed.is_active = True
        with self.assertRaises(PermissionDenied):
            self.model_admin.save_model(self.admin_request(self.root), changed, None, True)
        self.assertFalse(User.objects.get(pk=self.target.pk).is_active)
