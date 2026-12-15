"""Single-installation branding context; read-only with safe defaults."""
from .models import SiteBranding

DEFAULTS = {
    "product_name": "Creator Link Audit",
    "organization_name": "Your organization",
    "tagline": "",
    "brand_mark": "◈",
    "primary_color": "#155e50",
    "header_color": "#123d36",
    "footer_text": "",
}

def branding_context(request):
    try:
        site_branding = SiteBranding.objects.filter(pk=1).values(*DEFAULTS).first()
    except Exception:
        # Migrations may not yet exist during a new installation.
        site_branding = None
    return {"site_branding": site_branding or DEFAULTS}
