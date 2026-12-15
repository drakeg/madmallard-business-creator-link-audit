"""Branding on exported reports, safe filenames, and functioning HTML download."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Customer, Project, Scan, SiteBranding

class BrandedExportTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner-exports", "exports@example.test", "long-test-password")
        self.customer = Customer.objects.create(name="Private Creator")
        self.project = Project.objects.create(customer=self.customer, name="Creator Project")
        self.scan = Scan.objects.create(project=self.project, state="complete")
        self.client.force_login(self.owner)
        self.export_url = reverse("export", args=[self.scan.pk])

    def test_default_csv_filename_and_schema_remain_compatible(self):
        response = self.client.get(self.export_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Disposition"], f'attachment; filename="audit-{self.scan.pk}.csv"')
        import csv, io
        rows = list(csv.reader(io.StringIO(b"".join(response.streaming_content).decode("utf-8"))))
        self.assertEqual(rows[0][:3], ["project", "customer", "source"])

    def test_print_page_uses_brand_and_download_link_not_broken_javascript(self):
        SiteBranding.objects.create(product_name="Acme Audit", organization_name="Acme LLC", tagline="Review smarter",
                                    brand_mark="A", footer_text="Acme owns this workspace")
        page = self.client.get(self.export_url, {"format":"html"})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Acme Audit Report")
        self.assertContains(page, "Acme LLC")
        self.assertContains(page, "Review smarter")
        self.assertContains(page, "Acme owns this workspace")
        self.assertContains(page, f"?format=html&amp;download=1", html=False)
        self.assertNotContains(page, "downloadReport()")

    def test_downloaded_html_is_attachment_with_branded_filename(self):
        SiteBranding.objects.create(product_name="Acme / Audit!", organization_name="Acme")
        response = self.client.get(self.export_url, {"format":"html", "download":"1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Disposition"], f'attachment; filename="acme-audit-{self.scan.pk}.html"')
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertContains(response, "Acme / Audit! Report")

    def test_custom_branded_csv_filename_does_not_change_csv_columns(self):
        SiteBranding.objects.create(product_name="Acme / Audit!", organization_name="Acme")
        response = self.client.get(self.export_url)
        self.assertEqual(response["Content-Disposition"], f'attachment; filename="acme-audit-{self.scan.pk}.csv"')
        self.assertTrue(response.streaming)

    def test_filename_is_safe_with_html_and_non_ascii_product_name(self):
        SiteBranding.objects.create(product_name="<script>Été</script>", organization_name="Acme")
        response = self.client.get(self.export_url, {"format":"html", "download":"1"})
        filename = response["Content-Disposition"]
        self.assertNotIn("<", filename)
        self.assertNotIn(">", filename)
        self.assertNotIn("/", filename)
        self.assertNotIn("\\r", filename)
        self.assertNotIn("\\n", filename)

    def test_access_remains_tenant_scoped(self):
        outsider = User.objects.create_user("outsider-exports", password="long-test-password")
        self.client.force_login(outsider)
        for query in ({}, {"format":"html"}, {"format":"html","download":"1"}):
            self.assertEqual(self.client.get(self.export_url, query).status_code, 404)
