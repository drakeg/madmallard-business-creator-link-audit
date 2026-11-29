"""Membership changes must be repeatable and auditable without fake events."""
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import AdminActionLog, Customer, CustomerMembership


class CustomerMembershipHistoryTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            "operator", "operator@example.test", "long-test-password"
        )
        self.creator = User.objects.create_user(
            "creator", "creator@example.test", "long-test-password"
        )
        self.customer = Customer.objects.create(name="Tenant A")
        self.other = Customer.objects.create(name="Tenant B")
        self.manage = reverse("manage_membership", args=[self.customer.pk])

    def post_change(self, action, extra=None):
        data = {"action": action, "user": self.creator.pk}
        if extra:
            data.update(extra)
        return self.client.post(self.manage, data)

    def test_add_remove_readd_preserves_all_three_history_events(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.manage).status_code, 200)
        # URL-scoped customer must win over any forged POST customer field.
        self.assertEqual(
            self.post_change("added", {"customer": self.other.pk}).status_code, 302
        )
        self.assertTrue(self.customer.members.filter(pk=self.creator.pk).exists())
        self.assertFalse(self.other.members.filter(pk=self.creator.pk).exists())
        self.assertEqual(CustomerMembership.objects.count(), 1)
        duplicate = self.post_change("added")
        self.assertEqual(duplicate.status_code, 200)
        self.assertContains(duplicate, "already a member")
        self.assertEqual(CustomerMembership.objects.count(), 1)
        self.assertEqual(self.post_change("removed").status_code, 302)
        self.assertFalse(self.customer.members.filter(pk=self.creator.pk).exists())
        self.assertEqual(self.post_change("added").status_code, 302)
        self.assertTrue(self.customer.members.filter(pk=self.creator.pk).exists())
        events = list(CustomerMembership.objects.order_by("created_at", "pk"))
        self.assertEqual([event.action for event in events], ["added", "removed", "added"])
        self.assertTrue(all(event.performed_by_id == self.admin.pk for event in events))
        self.assertEqual(
            list(AdminActionLog.objects.order_by("created_at", "pk").values_list("action_type", flat=True)),
            ["membership_added", "membership_removed", "membership_added"],
        )
        self.assertContains(self.client.get(self.manage), "Recent membership events")

    def test_alternate_member_routes_also_write_history_only_on_transitions(self):
        self.client.force_login(self.admin)
        add = reverse("add_member", args=[self.customer.pk])
        remove = reverse("remove_member", args=[self.customer.pk, self.creator.pk])
        self.assertEqual(self.client.get(add).status_code,200)
        self.assertEqual(self.client.get(remove).status_code,200)
        self.assertEqual(self.client.post(add, {"username": "creator"}).status_code,302)
        self.assertEqual(self.client.post(add, {"username": "creator"}).status_code,302)
        self.assertEqual(CustomerMembership.objects.count(),1)
        self.assertEqual(self.client.post(remove).status_code,302)
        self.assertEqual(self.client.post(remove).status_code,302)
        self.assertEqual(CustomerMembership.objects.count(),2)
        self.assertEqual(self.client.post(add, {"username": "creator"}).status_code,302)
        self.assertEqual(
            list(CustomerMembership.objects.order_by("created_at", "pk").values_list("action",flat=True)),
            ["added","removed","added"],
        )
        self.assertEqual(AdminActionLog.objects.count(),3)

    def test_invalid_action_or_nonmember_removal_never_creates_audit(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.post_change("removed").status_code,200)
        self.assertEqual(self.post_change("bogus").status_code,200)
        self.assertFalse(CustomerMembership.objects.exists())
        self.assertFalse(AdminActionLog.objects.exists())

    def test_nonstaff_and_missing_csrf_cannot_change_membership(self):
        self.client.force_login(self.creator)
        self.assertEqual(self.post_change("added").status_code,302)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        self.assertEqual(strict.post(self.manage, {"action":"added","user":self.creator.pk}).status_code,403)
        self.assertFalse(self.customer.members.filter(pk=self.creator.pk).exists())
        self.assertFalse(CustomerMembership.objects.exists())
