"""Action exports remain compatible under custom installation branding."""
import csv
from io import StringIO
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Customer, Project, Scan, SiteBranding

class BrandedActionExportTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser("action-owner","action-owner@example.test","long-test-password")
        self.customer=Customer.objects.create(name="Brand Customer")
        self.project=Project.objects.create(customer=self.customer,name="Audit Project")
        self.scan=Scan.objects.create(project=self.project,state="complete")
        self.url=reverse("export_unique_actions",args=[self.scan.pk])
        self.client.force_login(self.owner)

    def test_default_file_name_and_schema_are_preserved(self):
        response=self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response["Content-Disposition"],f'attachment; filename="creator-actions-{self.scan.pk}.csv"')
        rows=list(csv.DictReader(StringIO(response.content.decode("utf-8"))))
        self.assertEqual(rows,[])
        self.assertEqual(list(csv.reader(StringIO(response.content.decode("utf-8"))))[0][:4],
                         ["priority","review_bucket","recommended_creator_action","evidence_summary"])

    def test_custom_brand_changes_only_filename_not_csv_body(self):
        default=self.client.get(self.url)
        SiteBranding.objects.create(product_name="Acme / Audit!",organization_name="Acme")
        branded=self.client.get(self.url)
        self.assertEqual(branded["Content-Disposition"],
                         f'attachment; filename="acme-audit-{self.scan.pk}-actions.csv"')
        self.assertEqual(default.content,branded.content)

    def test_non_ascii_html_in_product_name_cannot_inject_headers(self):
        SiteBranding.objects.create(product_name="<script>Été</script>",organization_name="Acme")
        response=self.client.get(self.url)
        filename=response["Content-Disposition"]
        self.assertNotIn("<",filename)
        self.assertNotIn(">",filename)
        self.assertNotIn("\r",filename)
        self.assertNotIn("\n",filename)

    def test_customer_access_stays_scoped(self):
        outsider=User.objects.create_user("action-outsider",password="long-test-password")
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(self.url).status_code,404)
