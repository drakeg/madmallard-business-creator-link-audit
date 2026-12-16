"""Strict server-side validation for customer-controlled brand values."""
import re
from django import forms
from .models import SiteBranding

class SiteBrandingForm(forms.ModelForm):
    class Meta:
        model = SiteBranding
        fields = ("product_name", "organization_name", "tagline", "brand_mark",
                  "primary_color", "header_color", "footer_text")

    def clean(self):
        data = super().clean()
        for key in ("primary_color", "header_color"):
            value = data.get(key)
            if value and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                self.add_error(key, "Use a six-digit hex color, such as #155e50.")
        return data

class CustomerBrandingForm(forms.ModelForm):
    """Dedicated report branding; typed values, never arbitrary CSS or HTML."""
    class Meta:
        from .models import CustomerBranding
        model = CustomerBranding
        fields = ("product_name", "organization_name", "tagline", "brand_mark",
                  "primary_color", "header_color", "footer_text")

    def clean(self):
        data = super().clean()
        for key in ("primary_color", "header_color"):
            value = data.get(key)
            if value and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                self.add_error(key, "Use a six-digit hex color such as #155e50.")
        return data
