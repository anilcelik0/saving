from django.db import migrations


def create_default_funds(apps, schema_editor):
    """Existing Saving users get the ready "Acil durum fonu" (new users get it from the post_save signal)."""
    User = apps.get_model("accounts", "User")
    Fund = apps.get_model("saving_invest", "Fund")
    for user in User.objects.filter(app__slug="saving"):
        Fund.objects.get_or_create(user=user, name="Acil durum fonu", defaults={"is_default": True})


class Migration(migrations.Migration):
    dependencies = [("saving_invest", "0003_funds"), ("accounts", "0001_initial")]
    operations = [migrations.RunPython(create_default_funds, migrations.RunPython.noop)]
