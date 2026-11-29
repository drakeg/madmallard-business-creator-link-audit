"""Allow append-only membership events for repeated add/remove cycles."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0007_discountcode"),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name="customermembership",
            unique_together=set(),
        ),
    ]
