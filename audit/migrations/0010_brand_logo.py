from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("audit", "0009_site_branding")]
    operations = [migrations.AddField(
        model_name="sitebranding", name="logo_png",
        field=models.BinaryField(blank=True, default=bytes),
    )]
