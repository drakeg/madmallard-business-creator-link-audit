from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("audit", "0010_brand_logo")]
    operations = [migrations.CreateModel(
        name="CustomerBranding",
        fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("product_name", models.CharField(max_length=80)),
            ("organization_name", models.CharField(max_length=100)),
            ("tagline", models.CharField(blank=True, max_length=140)),
            ("brand_mark", models.CharField(default="◈", max_length=4)),
            ("primary_color", models.CharField(default="#155e50", max_length=7)),
            ("header_color", models.CharField(default="#123d36", max_length=7)),
            ("footer_text", models.CharField(blank=True, max_length=200)),
            ("customer", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="report_branding", to="audit.customer")),
        ],
    )]
