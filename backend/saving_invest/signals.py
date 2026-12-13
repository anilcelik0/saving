from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .services import ensure_default_fund

SAVING_APP_SLUG = "saving"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def seed_saving_funds(sender, instance, created, **kwargs):
    """Every Saving user starts with the "Acil durum fonu" (deletable like any other fund)."""
    if created and instance.app_id and instance.app.slug == SAVING_APP_SLUG:
        ensure_default_fund(instance)
