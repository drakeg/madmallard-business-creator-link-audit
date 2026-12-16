"""Legal attribution must survive rebranding and downloaded HTML exports."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Customer, Project, Scan, SiteBranding

class LegalNoticesTests(TestCase):
    def setUp(self):
        self.url=reverse("legal_notices")
        self.owner=User.objects.create_superuser("legal-owner","legal@example.test","long-test-password")
        customer=Customer.objects.create(name="Private creator")
        project=Project.objects.create(customer=customer,name="Audit")
        self.scan=Scan.objects.create(project=project,state="complete")

    def test_notices_public_and_linked_from_anonymous_login(self):
        response=self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        self.assertContains(response,"MIT License")
        self.assertContains(response,"Greg Drake / Mad Mallard")
        self.assertContains(response,"Lychee")
        login=self.client.get(reverse("login"))
        self.assertContains(login,self.url)
        self.assertContains(login,"Legal &amp; open-source notices",html=False)

    def test_white_label_does_not_hide_legal_notices(self):
        SiteBranding.objects.create(product_name="Acme Audit",organization_name="Acme")
        response=self.client.get(self.url)
        self.assertContains(response,"Acme Audit")
        self.assertContains(response,"MIT License")
        self.assertContains(response,"Third-party notices")
        self.assertContains(response,"Lychee")

    def test_download_embeds_legal_notices_without_changing_print_preview(self):
        self.client.force_login(self.owner)
        url=reverse("export",args=[self.scan.pk])
        downloaded=self.client.get(url,{"format":"html","download":"1"})
        self.assertEqual(downloaded.status_code,200)
        self.assertContains(downloaded,"Application MIT license")
        self.assertContains(downloaded,"Greg Drake / Mad Mallard")
        self.assertContains(downloaded,"Lychee")
        preview=self.client.get(url,{"format":"html"})
        self.assertEqual(preview.status_code,200)
        self.assertNotContains(preview,"Application MIT license")

    def test_unauthorized_download_cannot_access_private_scan(self):
        user=User.objects.create_user("legal-outsider",password="long-test-password")
        self.client.force_login(user)
        response=self.client.get(reverse("export",args=[self.scan.pk]),{"format":"html","download":"1"})
        self.assertEqual(response.status_code,404)
