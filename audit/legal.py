"""Canonical legal notices packaged with every application image."""
from pathlib import Path
from django.conf import settings

def legal_texts():
    root = Path(settings.BASE_DIR)
    return {
        "application_license": (root / "LICENSE").read_text(encoding="utf-8"),
        "third_party_notices": (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"),
    }
