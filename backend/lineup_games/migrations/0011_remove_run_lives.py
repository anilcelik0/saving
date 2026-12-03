from django.db import migrations, models


class Migration(migrations.Migration):
    """No lives (2026-12-03): a mistake stops the run, continues are counted in continues_used."""

    dependencies = [("lineup_games", "0010_pro_entitlements_to_plus")]

    operations = [
        migrations.RemoveField(model_name="run", name="lives"),
        migrations.AlterField(
            model_name="run",
            name="continues_used",
            field=models.PositiveSmallIntegerField(default=0, help_text="Continues after a mistake (jeton / ad / Plus)"),
        ),
    ]
