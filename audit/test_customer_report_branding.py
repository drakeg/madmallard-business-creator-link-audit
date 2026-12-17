"""Tenant report theme selection is determined by authenticated project scope."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Customer, CustomerBranding, Project, Scan, SiteBranding, AdminActionLog

class CustomerReportBrandingTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser("tenant-owner","tenant@example.test","long-test-password")
        self.staff=User.objects.create_user("tenant-staff","staff@example.test","long-test-password",is_staff=True)
        self.customer_user=User.objects.create_user("tenant-user","user@example.test","long-test-password")
        self.other_user=User.objects.create_user("tenant-other","other@example.test","long-test-password")
        self.a=Customer.objects.create(name="Alpha")
        self.b=Customer.objects.create(name="Beta")
        self.a.members.add(self.customer_user)
        self.b.members.add(self.other_user)
        self.scan_a=Scan.objects.create(project=Project.objects.create(customer=self.a,name="Alpha Project"),state="complete")
        self.scan_b=Scan.objects.create(project=Project.objects.create(customer=self.b,name="Beta Project"),state="complete")
        self.edit=reverse("customer_report_branding",args=[self.a.pk])
        self.custom={
            "product_name":"Alpha Links","organization_name":"Alpha Studio",
            "tagline":"Private insights","brand_mark":"A",
            "primary_color":"#112233","header_color":"#334455",
            "footer_text":"Alpha Studio reports",
        }

    def test_admin_can_set_customer_theme_and_other_customer_is_unaffected(self):
        SiteBranding.objects.create(product_name="Platform Audit",organization_name="Platform Inc")
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(self.edit,self.custom),self.edit)
        alpha=self.client.get(reverse("export",args=[self.scan_a.pk]),{"format":"html"})
        beta=self.client.get(reverse("export",args=[self.scan_b.pk]),{"format":"html"})
        self.assertContains(alpha,"Alpha Links Report")
        self.assertContains(alpha,"Alpha Studio reports")
        self.assertContains(alpha,"#112233")
        self.assertNotContains(beta,"Alpha Links")
        self.assertContains(beta,"Platform Audit Report")
        dashboard=self.client.get(reverse("dashboard"))
        self.assertContains(dashboard,"Platform Audit")
        self.assertNotContains(dashboard,"Alpha Studio reports")
        audit=AdminActionLog.objects.filter(action_type="settings_changed",target_customer=self.a)
        self.assertEqual(audit.count(),1)

    def test_authorized_customer_sees_only_own_report_brand(self):
        CustomerBranding.objects.create(customer=self.a,**self.custom)
        self.client.force_login(self.customer_user)
        alpha=self.client.get(reverse("report",args=[self.scan_a.pk]))
        self.assertEqual(alpha.status_code,200)
        self.assertContains(alpha,"Alpha Links")
        self.assertEqual(self.client.get(reverse("report",args=[self.scan_b.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse("export",args=[self.scan_b.pk]),{"format":"html","download":"1"}).status_code,404)

    def test_staff_and_member_cannot_edit_or_reset_brand(self):
        CustomerBranding.objects.create(customer=self.a,**self.custom)
        for user in (self.staff,self.customer_user):
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.edit,self.custom).status_code,403)
            self.assertEqual(self.client.post(self.edit,{"action":"reset"}).status_code,403)
        self.assertEqual(CustomerBranding.objects.get(customer=self.a).product_name,"Alpha Links")

    def test_invalid_css_rejected_without_audit(self):
        self.client.force_login(self.owner)
        data={**self.custom,"primary_color":"red; background:url(http://bad)"}
        self.assertEqual(self.client.post(self.edit,data).status_code,200)
        self.assertFalse(CustomerBranding.objects.exists())
        self.assertFalse(AdminActionLog.objects.filter(action_type="settings_changed").exists())

    def test_reset_falls_back_without_affecting_other_tenant(self):
        SiteBranding.objects.create(product_name="Platform Audit")
        CustomerBranding.objects.create(customer=self.a,**self.custom)
        CustomerBranding.objects.create(customer=self.b,**{**self.custom,"product_name":"Beta Product"})
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(self.edit,{"action":"reset"}),self.edit)
        self.assertContains(self.client.get(reverse("export",args=[self.scan_a.pk]),{"format":"html"}),"Platform Audit Report")
        self.assertContains(self.client.get(reverse("export",args=[self.scan_b.pk]),{"format":"html"}),"Beta Product Report")
        self.assertFalse(CustomerBranding.objects.filter(customer=self.a).exists())

    def test_custom_download_keeps_license_text_and_no_installation_logo(self):
        from .test_brand_logo import sample_png
        SiteBranding.objects.create(product_name="Platform Audit",logo_png=sample_png())
        CustomerBranding.objects.create(customer=self.a,**self.custom)
        self.client.force_login(self.owner)
        downloaded=self.client.get(reverse("export",args=[self.scan_a.pk]),{"format":"html","download":"1"})
        self.assertContains(downloaded,"Alpha Links Report")
        self.assertContains(downloaded,"MIT License")
        self.assertContains(downloaded,"Lychee")
        self.assertNotContains(downloaded,"data:image/png;base64")
        self.assertNotContains(downloaded,'src="/branding/logo.png"')
