"""Private manual creator invitations: expiry, rotation, CSRF and tenant isolation."""
import uuid
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import AccountInvitation, AdminActionLog, Customer


class ManualCreatorInvitationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            "invite-admin", "admin@example.test", "long-test-password"
        )
        self.staff = User.objects.create_user(
            "invite-staff", "staff@example.test", "long-test-password",
            is_staff=True,
        )
        self.member = User.objects.create_user(
            "existing", "existing@example.test", "long-test-password"
        )
        self.customer = Customer.objects.create(name="Invited Creator")
        self.other = Customer.objects.create(name="Other Customer")

    def issue(self, email="new.creator@example.test", expires=7, actor=None):
        self.client.force_login(actor or self.admin)
        response = self.client.post(
            reverse("send_invitation", args=[self.customer.pk]),
            {"email": email, "expires_in_days": expires},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No email was sent.")
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertIn("no-store", response["Cache-Control"])
        invitation = AccountInvitation.objects.get(customer=self.customer, email=email.lower())
        self.assertNotIn(str(invitation.token), AdminActionLog.objects.latest("created_at").details)
        return invitation, response

    def accept(self, invitation, username="new-creator"):
        self.client.logout()
        return self.client.post(
            reverse("accept_invitation", args=[invitation.token]),
            {
                "username": username,
                "password1": "a-Strong-Test-Password-2026!",
                "password2": "a-Strong-Test-Password-2026!",
            },
        )

    def test_valid_private_link_creates_regular_member_exactly_once(self):
        # A pre-existing username matching the email local part must not be reused.
        User.objects.create_user(
            "new.creator", "someone.else@example.test", "another-test-password"
        )
        invitation, response = self.issue()
        self.assertFalse(User.objects.filter(email="new.creator@example.test").exists())
        self.assertIn(
            str(invitation.token), response.context["invitation_link"]
        )
        self.client.logout()
        landing = self.client.get(reverse("accept_invitation", args=[invitation.token]))
        self.assertEqual(landing.status_code, 200)
        self.assertContains(landing, "Create your creator account")
        saved = self.accept(invitation)
        self.assertRedirects(saved, reverse("login"))
        user = User.objects.get(username="new-creator")
        self.assertTrue(user.check_password("a-Strong-Test-Password-2026!"))
        self.assertEqual(user.email, "new.creator@example.test")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(self.customer.members.filter(pk=user.pk).exists())
        self.assertFalse(self.other.members.filter(pk=user.pk).exists())
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "accepted")
        self.assertIsNotNone(invitation.accepted_at)
        replay = self.accept(invitation, username="another-creator")
        self.assertEqual(replay.status_code, 410)
        self.assertFalse(User.objects.filter(username="another-creator").exists())
        self.assertEqual(
            AdminActionLog.objects.filter(action_type="user_created", target_user=user).count(), 1
        )

    def test_only_staff_can_issue_and_get_does_not_issue(self):
        url = reverse("send_invitation", args=[self.customer.pk])
        self.assertEqual(self.client.post(url, {"email": "new@example.test"}).status_code, 302)
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url, {"email": "new@example.test"}).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(AccountInvitation.objects.count(), 0)
        issued, _ = self.issue("new@example.test", actor=self.staff)
        self.assertEqual(issued.status, "pending")

    def test_password_mismatch_and_existing_email_cannot_create_accounts(self):
        invitation, _ = self.issue()
        self.client.logout()
        response = self.client.post(
            reverse("accept_invitation", args=[invitation.token]),
            {"username": "member-new", "password1": "different-test-password-2026", "password2": "not-matching"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="member-new").exists())
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")
        self.client.force_login(self.admin)
        issue_existing = self.client.post(
            reverse("send_invitation", args=[self.customer.pk]),
            {"email": "EXISTING@example.test", "expires_in_days": 7},
        )
        self.assertEqual(issue_existing.status_code, 400)
        self.assertEqual(AccountInvitation.objects.count(), 1)

    def test_expired_and_revoked_links_cannot_create_accounts(self):
        expired, _ = self.issue()
        expired.expires_at = timezone.now() - timedelta(minutes=1)
        expired.save(update_fields=["expires_at"])
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("accept_invitation", args=[expired.token])).status_code, 410
        )
        self.assertEqual(User.objects.filter(email=expired.email).count(), 0)
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.post(reverse("revoke_invitation",args=[self.customer.pk, expired.token])).status_code,302
        )
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("accept_invitation", args=[expired.token])).status_code, 410
        )

    def test_reissue_rotates_token_and_invalidates_previous_link(self):
        original, _ = self.issue()
        previous = original.token
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("resend_invitation", args=[self.customer.pk, previous])
        )
        self.assertEqual(response.status_code, 200)
        invitation = AccountInvitation.objects.get(customer=self.customer)
        self.assertNotEqual(invitation.token, previous)
        self.assertEqual(AccountInvitation.objects.count(), 1)
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("accept_invitation", args=[previous])).status_code, 404
        )
        accepted = self.accept(invitation)
        self.assertEqual(accepted.status_code,302)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "accepted")
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.post(reverse("resend_invitation", args=[self.customer.pk, invitation.token])).status_code, 400
        )

    def test_revoke_is_tenant_scoped_and_post_only(self):
        invitation, _ = self.issue()
        revoke = reverse("revoke_invitation", args=[self.customer.pk, invitation.token])
        self.assertEqual(self.client.get(revoke).status_code, 405)
        wrong = reverse("revoke_invitation", args=[self.other.pk, invitation.token])
        self.assertEqual(self.client.post(wrong).status_code, 404)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status,"pending")
        self.assertEqual(self.client.post(revoke).status_code,302)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status,"revoked")

    def test_csrf_guards_creation_and_acceptance(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(
            client.post(reverse("send_invitation",args=[self.customer.pk]), {"email":"secure@example.test"}).status_code,403
        )
        self.assertFalse(AccountInvitation.objects.exists())
        invitation, _ = self.issue()
        client.logout()
        self.assertEqual(
            client.post(
                reverse("accept_invitation",args=[invitation.token]),
                {"username":"csrf-bypass","password1":"strong-password-2026","password2":"strong-password-2026"},
            ).status_code,403
        )
        self.assertFalse(User.objects.filter(username="csrf-bypass").exists())

    def test_invalid_expiry_rejected(self):
        self.client.force_login(self.admin)
        for days in (0, 15, 365):
            response = self.client.post(
                reverse("send_invitation",args=[self.customer.pk]),
                {"email":"new@example.test","expires_in_days":days},
            )
            self.assertEqual(response.status_code,400)
        self.assertFalse(AccountInvitation.objects.exists())

    def test_authenticated_session_must_sign_out_to_accept(self):
        invitation, _ = self.issue()
        url = reverse("accept_invitation", args=[invitation.token])
        for actor in (self.admin, self.staff, self.member):
            self.client.force_login(actor)
            for method in ("get", "post"):
                response = getattr(self.client, method)(url, {
                    "username": "unwanted-second-account",
                    "password1": "a-Strong-Test-Password-2026!",
                    "password2": "a-Strong-Test-Password-2026!",
                })
                self.assertEqual(response.status_code, 403)
                self.assertIn("no-store", response["Cache-Control"])
                self.assertEqual(response["Referrer-Policy"], "no-referrer")
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, "pending")
        self.assertFalse(User.objects.filter(username="unwanted-second-account").exists())
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_invitation_acceptance_pages_are_not_cached(self):
        invitation, _ = self.issue()
        url = reverse("accept_invitation", args=[invitation.token])
        self.client.logout()
        landing = self.client.get(url)
        self.assertEqual(landing.status_code, 200)
        self.assertIn("no-store", landing["Cache-Control"])
        self.assertEqual(landing["Referrer-Policy"], "no-referrer")
        bad = self.client.post(url, {
            "username": "missing-matching-password",
            "password1": "a-Strong-Test-Password-2026!",
            "password2": "different-password",
        })
        self.assertEqual(bad.status_code, 200)
        self.assertIn("no-store", bad["Cache-Control"])
        self.assertEqual(bad["Referrer-Policy"], "no-referrer")
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])
        invalid = self.client.get(url)
        self.assertEqual(invalid.status_code, 410)
        self.assertIn("no-store", invalid["Cache-Control"])
        self.assertEqual(invalid["Referrer-Policy"], "no-referrer")
