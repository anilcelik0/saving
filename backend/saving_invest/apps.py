from django.apps import AppConfig


class SavingInvestConfig(AppConfig):
    name = "saving_invest"
    verbose_name = "Saving Invest"

    def ready(self):
        from . import signals  # noqa: F401
