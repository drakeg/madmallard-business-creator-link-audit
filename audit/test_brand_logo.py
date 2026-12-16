"""Owner logo upload controls, PNG validation and same-origin delivery."""
import struct
import zlib
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .models import SiteBranding, AdminActionLog

def sample_png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    header = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    return b"\\x89PNG\\r\\n\\x1a\\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\\x00\\xff\\x00\\x00\\xff")) + chunk(b"IEND", b"")

class BrandLogoTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser("logo-owner","logo@example.test","long-test-password")
        self.staff=User.objects.create_user("logo-staff","staff@example.test","long-test-password",is_staff=True)
        self.settings_url=reverse("branding_settings")
        self.logo_url=reverse("branding_logo")

    def upload(self, data):
        return self.client.post(self.settings_url, {"action":"upload_logo", "logo":SimpleUploadedFile("logo.png",data,content_type="image/png")})

    def test_valid_logo_round_trip_and_print_display(self):
        self.client.force_login(self.owner)
        png=sample_png()
        self.assertRedirects(self.upload(png),self.settings_url)
        self.assertEqual(bytes(SiteBranding.objects.get(pk=1).logo_png),png)
        response=self.client.get(self.logo_url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response["Content-Type"],"image/png")
        self.assertEqual(response["X-Content-Type-Options"],"nosniff")
        self.assertIn("no-store",response["Cache-Control"])
        self.assertEqual(response.content,png)
        self.assertContains(self.client.get(reverse("dashboard")),"branding/logo.png")

    def test_invalid_or_oversized_upload_cannot_replace_existing_logo(self):
        self.client.force_login(self.owner)
        self.upload(sample_png())
        before=bytes(SiteBranding.objects.get(pk=1).logo_png)
        for bad in (b"<svg onload=alert(1)>", b"\\x89PNG\\r\\n\\x1a\\n" + b"bad", sample_png() + b"extra", b"x" * (96*1024+1)):
            self.assertEqual(self.upload(bad).status_code,400)
            self.assertEqual(bytes(SiteBranding.objects.get(pk=1).logo_png),before)
        self.assertEqual(AdminActionLog.objects.filter(action_type="settings_changed").count(),1)

    def test_nonowner_cannot_upload_or_remove(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.upload(sample_png()).status_code,403)
        self.assertEqual(self.client.post(self.settings_url,{"action":"remove_logo"}).status_code,403)
        self.assertFalse(SiteBranding.objects.exists())

    def test_remove_restores_brand_mark(self):
        self.client.force_login(self.owner)
        self.upload(sample_png())
        self.assertRedirects(self.client.post(self.settings_url,{"action":"remove_logo"}),self.settings_url)
        self.assertEqual(self.client.get(self.logo_url).status_code,404)
        self.assertNotContains(self.client.get(reverse("dashboard")),'src="'+self.logo_url+'"')
