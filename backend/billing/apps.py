from django.apps import AppConfig


def _delete_user_billing_data(user) -> None:
    """Account deletion: store events keep the user id in their payload, so they go too (the rest cascades)."""
    from .models import StoreEvent

    StoreEvent.objects.filter(user=user).delete()


class BillingConfig(AppConfig):
    name = "billing"
    verbose_name = "Ödüller, jetonlar ve satın almalar"

    def ready(self):
        from django.db.models.signals import post_migrate

        from accounts.lifecycle import register_user_data_cleanup

        from .services import sync_coin_rates

        register_user_data_cleanup(_delete_user_billing_data)
        post_migrate.connect(sync_coin_rates, sender=self)  # admin-editable rows for registered prices
