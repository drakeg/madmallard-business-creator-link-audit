"""Prevent staff users from granting or disabling privileged accounts."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Customer, AdminActionLog


class PrivilegedAccountBoundaryTests(TestCase):
    def setUp(self):
        self.root = User.objects.create_superuser(
            "root-operator", "root@example.test", "long-test-password"
        )
        self.staff = User.objects.create_user(
            "staff-operator", "staff@example.test", "long-test-password", is_staff=True
        )
        self.creator = User.objects.create_user(
            "creator", "creator@example.test", "long-test-password"
        )
        self.customer = Customer.objects.create(name="Example tenant")

    def new_user_payload(self, username, administrator):
        return {
            "username": username,
            "email": username + "@example.test",
            "password1": "strong-password-for-test-2026",
            "password2": "strong-password-for-test-2026",
            "customer": str(self.customer.pk),
            "administrator": "on" if administrator else "",
        }

    def test_staff_cannot_create_another_administrator(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("accounts"), self.new_user_payload("created-admin", True)
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Only a superuser can create administrator accounts.")
        self.assertFalse(User.objects.filter(username="created-admin").exists())

    def test_superuser_can_create_admin_and_staff_can_create_regular_creator(self):
        self.client.force_login(self.root)
        response = self.client.post(
            reverse("accounts"), self.new_user_payload("new-admin", True)
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.get(username="new-admin").is_staff)

        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("accounts"), self.new_user_payload("new-creator", False)
        )
        self.assertEqual(response.status_code, 302)
        created = User.objects.get(username="new-creator")
        self.assertFalse(created.is_staff)
        self.assertTrue(self.customer.members.filter(pk=created.pk).exists())

    def test_staff_cannot_disable_or_reactivate_privileged_users(self):
        self.client.force_login(self.staff)
        for target in (self.root, self.staff):
            status_url = reverse("manage_account_status", args=[target.pk])
            disable_url = reverse("disable_account", args=[target.pk, "security"])
            self.assertEqual(self.client.get(status_url).status_code, 403)
            self.assertEqual(self.client.post(status_url, {"status": "disabled"}).status_code, 403)
            self.assertEqual(self.client.post(status_url, {"status": "active"}).status_code, 403)
            self.assertEqual(self.client.get(disable_url).status_code, 403)
            self.assertEqual(self.client.post(disable_url).status_code, 403)
            target.refresh_from_db()
            self.assertTrue(target.is_active)
        self.assertEqual(AdminActionLog.objects.count(), 0)

    def test_superuser_cannot_disable_own_session_through_alternate_route(self):
        self.client.force_login(self.root)
        url = reverse("disable_account", args=[self.root.pk, "security"])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.root.refresh_from_db()
        self.assertTrue(self.root.is_active)
        self.assertEqual(AdminActionLog.objects.count(), 0)

    def test_superuser_can_disable_staff_account(self):
        self.client.force_login(self.root)
        url = reverse("manage_account_status", args=[self.staff.pk])
        response = self.client.post(
            url, {"status": "disabled", "disabled_reason": "Security review"}
        )
        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertFalse(self.staff.is_active)
        self.assertEqual(
            AdminActionLog.objects.filter(target_user=self.staff, action_type="user_disabled").count(), 1
        )
