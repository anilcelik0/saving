"""
Saving plans (decided 2026-12-13): the budget itself is free. Plus ("plus" entitlement in shared billing, from
the store through RevenueCat) adds the monthly summary assistant and the summary PDF, and more quick entries by
photo / voice (free 2 a month, Plus 60). Claude reads unverified statements on both plans (the reads are the engine's learning data), with a
smaller monthly quota on the free plan.
"""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from billing.services import entitlement

from .models import StatementAIUsage

PLUS = "plus"


def plus_entitlement(user):
    return entitlement(user, PLUS)


def is_plus(user) -> bool:
    return plus_entitlement(user) is not None


def _month() -> str:
    return timezone.localdate().strftime("%Y-%m")


def statement_ai_limit(user) -> int:
    return settings.STATEMENT_AI_PLUS_MONTHLY_LIMIT if is_plus(user) else settings.STATEMENT_AI_FREE_MONTHLY_LIMIT


def statement_ai_used(user) -> int:
    row = StatementAIUsage.objects.filter(user=user, month=_month()).first()
    return row.reads if row else 0


@transaction.atomic
def take_statement_ai_read(user) -> bool:
    """Count one Claude read if the month's quota allows it."""
    row, _ = StatementAIUsage.objects.select_for_update().get_or_create(user=user, month=_month())
    if row.reads >= statement_ai_limit(user):
        return False
    row.reads += 1
    row.save(update_fields=["reads", "updated_at"])
    return True


def payload(user) -> dict:
    from . import capture

    ent = plus_entitlement(user)
    limit, used = statement_ai_limit(user), statement_ai_used(user)
    return {
        "plus": ent is not None,
        "expires_at": ent.expires_at if ent else None,
        "statement_ai": {"limit": limit, "used": used, "remaining": max(limit - used, 0)},
        "capture": {"limit": capture.limit(user), "remaining": capture.remaining(user)},
        # RevenueCat public SDK key (not a secret); "" = buying is off in the app
        "store_key": settings.SAVING_REVENUECAT_API_KEY,
    }
