"""Owner-controlled installation branding must not cross privilege boundaries."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import SiteBranding, AdminActionLog

class BrandingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner", "owner@example.test", "long-test-password")
        self.staff = User.objects.create_user("staff", "staff@example.test", "long-test-password", is_staff=True)
        self.member = User.objects.create_user("member", "member@example.test", "long-test-password")
        self.url = reverse("branding_settings")

    def test_defaults_render_without_writing_configuration(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "Creator Link Audit")
        self.assertEqual(SiteBranding.objects.count(), 0)

    def test_only_superuser_can_edit(self):
        data = {"product_name":"Acme Audit", "organization_name":"Acme", "tagline":"",
                "brand_mark":"A", "primary_color":"#224466",
                "header_color":"#123456", "footer_text":"Acme Inc"}
        for actor in (self.staff, self.member):
            self.client.force_login(actor)
            self.assertEqual(self.client.post(self.url, data).status_code, 403)
        self.assertFalse(SiteBranding.objects.exists())
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(self.url, data), self.url)
        self.assertEqual(SiteBranding.objects.get(pk=1).product_name, "Acme Audit")
        self.assertEqual(AdminActionLog.objects.filter(action_type="settings_changed").count(), 1)
        self.assertContains(self.client.get(reverse("dashboard")), "Acme Audit")
        self.assertContains(self.client.get(reverse("dashboard")), "#224466")

    def test_invalid_color_never_persists_or_injects_css(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.url, {
            "product_name":"Danger", "organization_name":"Example", "tagline":"",
            "brand_mark":"X", "primary_color":"red;}</style><script>",
            "header_color":"#123456", "footer_text":""
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SiteBranding.objects.exists())
        self.assertEqual(AdminActionLog.objects.count(), 0)

    def test_brand_text_is_html_escaped_and_anonymous_login_branded(self):
        SiteBranding.objects.create(product_name="<script>alert(1)</script>", organization_name="Acme", brand_mark="A")
        response = self.client.get(reverse("login"))
        self.assertNotIn(b"<script>alert(1)</script>", response.content)
        self.assertContains(response, "&lt;script&gt;", html=False)
        self.assertContains(response, "Acme")
