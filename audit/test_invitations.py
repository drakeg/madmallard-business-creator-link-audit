"""Single-use manually shared invitations, tenant scoping and no privilege escalation."""
from datetime import timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import AccountInvitation, AdminActionLog, Customer


class ManualInvitationTests(TestCase):
    def setUp(self):
        self.admin=User.objects.create_superuser('root','root@example.test','long-test-password')
        self.staff=User.objects.create_user('staff','staff@example.test','long-test-password',is_staff=True)
        self.customer=Customer.objects.create(name='One')
        self.other=Customer.objects.create(name='Two')

    def issue(self,email='creator@example.test'):
        self.client.force_login(self.staff)
        return self.client.post(reverse('send_invitation',args=[self.customer.pk]),{
            'customer':self.customer.pk,'email':email,'expires_in_days':7,
        })

    def test_manual_issue_creates_pending_token_without_claiming_email_sent(self):
        response=self.issue()
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'No email was sent')
        invitation=AccountInvitation.objects.get()
        self.assertEqual(invitation.status,'pending')
        self.assertEqual(invitation.customer,self.customer)
        self.assertEqual(AdminActionLog.objects.count(),1)
        self.assertNotIn(str(invitation.token),AdminActionLog.objects.first().details)

    def test_acceptance_is_one_time_regular_user_with_exact_invited_email(self):
        self.issue()
        inv=AccountInvitation.objects.get()
        self.client.logout()
        url=reverse('accept_invitation',args=[inv.token])
        response=self.client.post(url,{'username':'different-username','password1':'Unique-pass-2026!','password2':'Unique-pass-2026!'})
        self.assertRedirects(response,reverse('login'))
        user=User.objects.get(username='different-username')
        self.assertEqual(user.email,'creator@example.test')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(self.customer.members.filter(pk=user.pk).exists())
        self.assertFalse(self.other.members.filter(pk=user.pk).exists())
        inv.refresh_from_db()
        self.assertEqual(inv.status,'accepted')
        self.assertEqual(self.client.post(url,{'username':'another','password1':'Unique-pass-2026!','password2':'Unique-pass-2026!'}).status_code,410)
        self.assertEqual(User.objects.filter(email='creator@example.test').count(),1)

    def test_expired_and_revoked_invites_cannot_create_accounts(self):
        for status,days in [('pending',-1),('revoked',1)]:
            inv=AccountInvitation.objects.create(customer=self.customer,email=status+str(days)+'@example.test',status=status,expires_at=timezone.now()+timedelta(days=days))
            response=self.client.post(reverse('accept_invitation',args=[inv.token]),{'username':'newuser','password1':'Unique-pass-2026!','password2':'Unique-pass-2026!'})
            self.assertEqual(response.status_code,410)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_no_existing_email_takeover_or_duplicate_issue(self):
        User.objects.create_user('existing','creator@example.test','long-test-password')
        self.assertEqual(self.issue().status_code,400)
        self.assertFalse(AccountInvitation.objects.exists())
        self.assertEqual(self.issue('fresh@example.test').status_code,200)
        self.assertEqual(self.issue('FRESH@example.test').status_code,400)
        self.assertEqual(AccountInvitation.objects.count(),1)

    def test_customer_scoping_and_csrf_post_only(self):
        self.client.force_login(self.staff)
        url=reverse('send_invitation',args=[self.customer.pk])
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(self.client.post(url,{'customer':self.other.pk,'email':'new@example.test'}).status_code,400)
        self.assertFalse(AccountInvitation.objects.exists())
        self.issue()
        inv=AccountInvitation.objects.get()
        self.assertEqual(self.client.post(reverse('revoke_invitation',args=[self.other.pk,inv.token])).status_code,404)
        self.assertEqual(self.client.post(reverse('revoke_invitation',args=[self.customer.pk,inv.token])).status_code,302)
        self.assertEqual(self.client.get(reverse('accept_invitation',args=[inv.token])).status_code,410)

    def test_anonymous_issue_denied_and_authenticated_acceptance_denied(self):
        url=reverse('send_invitation',args=[self.customer.pk])
        self.assertEqual(self.client.post(url,{'customer':self.customer.pk,'email':'new@example.test'}).status_code,302)
        self.issue()
        inv=AccountInvitation.objects.get()
        self.assertEqual(self.client.get(reverse('accept_invitation',args=[inv.token])).status_code,403)
        self.assertFalse(User.objects.filter(email='creator@example.test').exists())

    def test_direct_legacy_acceptance_is_disabled(self):
        inv=AccountInvitation.objects.create(customer=self.customer,email='legacy@example.test',expires_at=timezone.now()+timedelta(days=7))
        with self.assertRaises(RuntimeError):
            inv.accept_invitation('any-password')
        self.assertFalse(User.objects.filter(email='legacy@example.test').exists())
