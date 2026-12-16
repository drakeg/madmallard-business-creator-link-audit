"""Standalone HTML reports retain a safe, embedded logo after download."""
import base64
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Customer, Project, Scan, SiteBranding
from .test_brand_logo import sample_png

class OfflineReportLogoTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser("offline-owner","offline@example.test","long-test-password")
        self.customer=Customer.objects.create(name="Acme")
        self.project=Project.objects.create(name="Demo",customer=self.customer)
        self.scan=Scan.objects.create(project=self.project,state="complete")
        self.client.force_login(self.owner)
        self.report=reverse("export",args=[self.scan.pk])
        self.logo_url=reverse("branding_logo")

    def test_download_embeds_logo_in_header_and_print_report(self):
        png=sample_png()
        SiteBranding.objects.create(product_name="Acme Audit",organization_name="Acme",logo_png=png)
        response=self.client.get(self.report,{"format":"html","download":"1"})
        self.assertEqual(response.status_code,200)
        encoded="data:image/png;base64,"+base64.b64encode(png).decode("ascii")
        self.assertEqual(response.content.decode().count('src="'+encoded+'"'),2)
        self.assertNotIn('src="'+self.logo_url+'"',response.content.decode())
        self.assertContains(response,"Acme Audit Report")
        self.assertIn("attachment;",response["Content-Disposition"])

    def test_online_print_report_uses_same_origin_logo_endpoint(self):
        SiteBranding.objects.create(product_name="Acme Audit",logo_png=sample_png())
        response=self.client.get(self.report,{"format":"html"})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'src="'+self.logo_url+'"',count=2)
        self.assertNotContains(response,"data:image/png;base64,")

    def test_no_logo_does_not_create_embedded_image(self):
        response=self.client.get(self.report,{"format":"html","download":"1"})
        self.assertEqual(response.status_code,200)
        self.assertNotContains(response,"data:image/png;base64,")
        self.assertNotContains(response,'src="'+self.logo_url+'"')

    def test_unrelated_creator_cannot_get_embedded_logo_or_report(self):
        SiteBranding.objects.create(logo_png=sample_png())
        outsider=User.objects.create_user("outsider-offline",password="long-test-password")
        self.client.force_login(outsider)
        response=self.client.get(self.report,{"format":"html","download":"1"})
        self.assertEqual(response.status_code,404)
        self.assertNotIn(b"data:image/png",response.content)
