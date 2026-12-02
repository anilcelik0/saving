"""
Line Up's former subscription key `pro` becomes `plus` (10.8f): old admin / dev grants keep their end date and source.
A user who already has a `plus` row keeps that one (the `pro` row is dropped). Only Line Up users are touched.
"""
from django.db import migrations


def pro_to_plus(apps, schema_editor):
    Entitlement = apps.get_model("billing", "Entitlement")
    for ent in Entitlement.objects.filter(key="pro", user__app__slug="lineup"):
        if Entitlement.objects.filter(user_id=ent.user_id, key="plus").exists():
            ent.delete()
        else:
            ent.key = "plus"
            ent.save(update_fields=["key"])


class Migration(migrations.Migration):
    dependencies = [
        ("lineup_games", "0009_help_texts"),
        ("billing", "0005_entitlement_key_no_default"),
    ]

    operations = [migrations.RunPython(pro_to_plus, migrations.RunPython.noop)]
