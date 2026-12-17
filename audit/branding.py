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
    configured_logo = SiteBranding.objects.filter(pk=1).exclude(logo_png=b"").exists() if site_branding else False
    from django.urls import reverse
    return {
        "site_branding": site_branding or DEFAULTS,
        "site_branding_has_logo": configured_logo,
        "site_branding_logo_src": reverse("branding_logo") if configured_logo else "",
    }

def branded_report_stem(scan_id):
    """Use safe ASCII file names for local customer-branded report downloads."""
    from django.utils.text import slugify
    try:
        name = SiteBranding.objects.filter(pk=1).values_list("product_name", flat=True).first()
    except Exception:
        name = None
    # Preserve historical default filenames for scripts and existing integrations.
    if not name or name == DEFAULTS["product_name"]:
        return f"audit-{scan_id}"
    slug = slugify(name, allow_unicode=False)[:48].strip("-")
    return f"{slug or 'audit'}-{scan_id}"

def embedded_logo_src():
    """Return a self-contained, trusted raster logo for downloaded HTML only."""
    import base64
    image = SiteBranding.objects.filter(pk=1).values_list("logo_png", flat=True).first()
    if not image:
        return ""
    # Uploaded logos have already passed strict PNG verification. Keep a hard
    # bound on encoded data to avoid accidentally bloating saved reports.
    if len(image) > 96 * 1024:
        return ""
    return "data:image/png;base64," + base64.b64encode(bytes(image)).decode("ascii")

def branded_action_stem(scan_id):
    """Brand action-queue downloads without changing CSV schema or data."""
    report_stem = branded_report_stem(scan_id)
    if report_stem == f"audit-{scan_id}":
        return f"creator-actions-{scan_id}"
    return f"{report_stem}-actions"

def customer_report_context(customer):
    """Resolve report-only presentation from a verified scan's customer FK."""
    from .models import CustomerBranding
    configured = CustomerBranding.objects.filter(customer=customer).values(*DEFAULTS).first()
    if not configured:
        return {}
    # Prevent inadvertently exposing the installation owner's logo in a
    # customer's report. Customer-specific logo uploads are a later sprint.
    return {
        "site_branding": configured,
        "site_branding_has_logo": False,
        "site_branding_logo_src": "",
    }
