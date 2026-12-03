"""
Reward intents (ask → watch the ad → AdMob SSV grants), entitlements, coins ("jeton") and RevenueCat webhook events.
A reward is never granted on the client's word: only the signed SSV callback (or, in development, the DEBUG-only
dev grant) calls grant().
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException

from . import registry
from .models import CoinEntry, CoinProduct, CoinRate, CoinWallet, Entitlement, RewardIntent, StoreEvent

logger = logging.getLogger(__name__)
INTENT_TTL = timedelta(minutes=30)  # an ad is shown right after asking; older pending intents can't be granted


class BillingConflict(APIException):
    status_code = 409
    default_detail = "Bu işlem şu an yapılamaz."
    default_code = "billing_conflict"


# ---------------------------------------------------------------- rewards
def _today_start():
    now = timezone.localtime()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def ads_left_today(user) -> int | None:
    """Rewards the user can still get today in their app (None = no cap)."""
    app = user.app.slug if user.app_id else ""
    cap = registry.daily_cap(app)
    if cap is None:
        return None
    used = RewardIntent.objects.filter(user=user, kind__startswith=f"{app}.", status=RewardIntent.Status.GRANTED,
                                       granted_at__gte=_today_start()).count()
    return max(0, cap - used)


def _kind_for(user, kind: str) -> registry.RewardKind:
    reward = registry.reward_kind(kind)
    if reward is None or not user.app_id or kind.split(".", 1)[0] != user.app.slug:
        raise BillingConflict("Bu ödül bu uygulamada yok.", code="unknown_reward")
    return reward


def create_intent(user, kind: str, ref: str = "") -> RewardIntent:
    reward = _kind_for(user, kind)
    if ads_left_today(user) == 0:
        raise BillingConflict("Bugünlük reklam hakkın bitti. Yarın yine izleyebilirsin.", code="daily_ad_cap")
    try:
        reward.check(user, ref)
    except registry.Refused as e:
        raise BillingConflict(e.message, code=e.code) from None
    return RewardIntent.objects.create(user=user, kind=kind, ref=ref)


def _reject(intent: RewardIntent, detail: str) -> RewardIntent:
    intent.status, intent.detail = RewardIntent.Status.REJECTED, detail[:200]
    intent.save(update_fields=["status", "detail", "transaction_id", "ad_unit", "callback", "updated_at"])
    return intent


@transaction.atomic
def _grant(intent_id, transaction_id: str, user_id: str | None, ad_unit: str = "",
           callback: dict | None = None) -> RewardIntent | None:
    """Idempotent by transaction id; checks the intent again, then applies the registered reward."""
    done = RewardIntent.objects.filter(transaction_id=transaction_id).first()
    if done:
        return done
    try:
        intent_id = uuid.UUID(str(intent_id))
    except ValueError:
        intent_id = None
    locked = RewardIntent.objects.select_for_update(of=("self",)).select_related("user__app")  # user.app is nullable
    intent = locked.filter(pk=intent_id).first() if intent_id else None
    if intent is None:
        logger.warning("SSV for unknown intent %s (tx %s)", intent_id, transaction_id)
        return None
    if intent.status != RewardIntent.Status.PENDING:
        return intent
    intent.transaction_id, intent.ad_unit, intent.callback = transaction_id, ad_unit, callback or {}
    if user_id is not None and user_id != str(intent.user_id):
        return _reject(intent, "user_id does not match the intent")
    if timezone.now() - intent.created_at > INTENT_TTL:
        return _reject(intent, "intent expired")
    reward = registry.reward_kind(intent.kind)
    if reward is None:
        return _reject(intent, "reward kind no longer registered")
    try:
        reward.check(intent.user, intent.ref)
        reward.grant(intent.user, intent.ref)
    except registry.Refused as e:
        return _reject(intent, e.message)
    intent.status, intent.granted_at = RewardIntent.Status.GRANTED, timezone.now()
    intent.save()
    return intent


def grant_from_ssv(params: dict) -> RewardIntent | None:
    """Verified SSV parameters → grant (custom_data = intent id, user_id = our user id)."""
    transaction_id = params.get("transaction_id")
    if not transaction_id:
        return None
    return _grant(params.get("custom_data"), transaction_id, params.get("user_id"),
                  ad_unit=params.get("ad_unit", ""), callback=params)


def grant_dev(user, intent_id) -> RewardIntent | None:
    """Development only (DEBUG): what the SSV callback would do after a test ad."""
    return _grant(intent_id, f"dev-{uuid.uuid4().hex}", str(user.pk), ad_unit="dev")


def intent_payload(intent: RewardIntent) -> dict:
    return {
        "id": str(intent.pk), "kind": intent.kind, "ref": intent.ref, "status": intent.status, "detail": intent.detail,
        "user_id": str(intent.user_id), "custom_data": str(intent.pk),
        "ads_left_today": ads_left_today(intent.user),
    }


# ---------------------------------------------------------------- entitlements
def entitlement(user, key: str) -> Entitlement | None:
    """The active entitlement, else None."""
    ent = Entitlement.objects.filter(user=user, key=key).first()
    return ent if ent and ent.is_active else None


@transaction.atomic  # own transaction for callers outside one (dev toggle); joins the webhook's otherwise
def set_entitlement(user, key: str, expires_at, source: str, product_id: str = "", store: str = "",
                    event_at=None) -> Entitlement:
    ent, _ = Entitlement.objects.select_for_update().get_or_create(user=user, key=key)
    ent.expires_at, ent.source, ent.product_id, ent.store = expires_at, source, product_id, store
    ent.last_event_at = event_at or ent.last_event_at
    ent.save()
    return ent


# ---------------------------------------------------------------- coins ("jeton")
def _app_slug(user) -> str:
    return user.app.slug if user.app_id else ""


def coin_rates(app_slug: str) -> dict[str, int]:
    """Every registered price / earning of an app: the admin's CoinRate row, else the registered default."""
    overrides = dict(CoinRate.objects.filter(key__startswith=f"{app_slug}.").values_list("key", "amount"))
    return {u.key: overrides.get(u.key, u.default) for u in registry.coin_uses() if u.key.startswith(f"{app_slug}.")}


def coin_rate(key: str) -> int:
    use = registry.coin_use(key)
    if use is None:
        raise BillingConflict("Bu işlem bu uygulamada yok.", code="unknown_coin_use")
    row = CoinRate.objects.filter(key=key).values_list("amount", flat=True).first()
    return use.default if row is None else row


def coin_balance(user) -> int:
    return CoinWallet.objects.filter(user=user).values_list("balance", flat=True).first() or 0


def _locked_wallet(user) -> CoinWallet:
    CoinWallet.objects.bulk_create([CoinWallet(user=user)], ignore_conflicts=True)  # no race on the first create
    return CoinWallet.objects.select_for_update().get(user=user)


@transaction.atomic
def credit(user, amount: int, reason: str, ref: str = "", idem_key: str | None = None, note: str = "") -> CoinEntry:
    """
    Add coins (a negative amount takes them, e.g. a refund; the balance may go below zero, which blocks spending).
    With idem_key the change applies once: a repeat returns the first entry.
    """
    wallet = _locked_wallet(user)  # the lock also serializes repeats of the same idem_key
    if idem_key:
        done = CoinEntry.objects.filter(idem_key=idem_key).first()
        if done:
            return done
    wallet.balance += amount
    wallet.save(update_fields=["balance", "updated_at"])
    return CoinEntry.objects.create(user=user, amount=amount, balance_after=wallet.balance, reason=reason,
                                    ref=str(ref)[:64], idem_key=idem_key or None, note=note[:200])


def _coin_use_for(user, key: str, spend: bool) -> registry.CoinUse:
    use = registry.coin_use(key)
    if use is None or use.is_spend != spend or key.split(".", 1)[0] != _app_slug(user):
        raise BillingConflict("Bu işlem bu uygulamada yok.", code="unknown_coin_use")
    return use


def earn(user, key: str, ref: str = "", idem_key: str | None = None) -> CoinEntry | None:
    """A registered earning (amount from coin_rate); None when its amount is set to 0."""
    _coin_use_for(user, key, spend=False)
    if idem_key:
        done = CoinEntry.objects.filter(idem_key=idem_key).first()  # cheap read; credit() re-checks under the lock
        if done:
            return done
    amount = coin_rate(key)
    return credit(user, amount, key, ref, idem_key) if amount > 0 else None


@transaction.atomic
def spend(user, key: str, ref: str = "") -> tuple[CoinEntry, dict | None]:
    """
    Buy a registered use: lock the wallet, check, take the price, apply; all or nothing. The lock serializes a
    user's spends, so a double tap can't pass the check twice. Returns the entry and apply()'s result.
    """
    use = _coin_use_for(user, key, spend=True)
    wallet = _locked_wallet(user)
    try:
        use.check(user, ref)
    except registry.Refused as e:
        raise BillingConflict(e.message, code=e.code) from None
    price = use.price_for(user, ref) if use.price_for else None
    if price is None:
        price = coin_rate(key)
    if wallet.balance < price:
        raise BillingConflict("Yeterli jetonun yok.", code="not_enough_coins")
    wallet.balance -= price
    wallet.save(update_fields=["balance", "updated_at"])
    entry = CoinEntry.objects.create(user=user, amount=-price, balance_after=wallet.balance, reason=key,
                                     ref=str(ref)[:64])
    try:
        result = use.apply(user, ref)
    except registry.Refused as e:
        raise BillingConflict(e.message, code=e.code) from None  # leaving the atomic block rolls the price back
    return entry, result


def coins_payload(user) -> dict:
    """Balance, the app's prices / earnings and jeton packs (the client shows these, never its own numbers)."""
    rates = coin_rates(_app_slug(user))
    spends = {u.key for u in registry.coin_uses() if u.is_spend}
    packs = CoinProduct.objects.filter(app_id=user.app_id, is_active=True).values("product_id", "coins")
    return {
        "balance": coin_balance(user),
        "prices": {k: v for k, v in rates.items() if k in spends},
        "earnings": {k: v for k, v in rates.items() if k not in spends},
        "packs": list(packs),
    }


PURCHASE, REFUND_REASON = "purchase", "refund"  # CoinEntry reasons of store events


def coin_history(user, limit: int = 50) -> list[dict]:
    labels = {u.key: u.label for u in registry.coin_uses()}
    labels.update({PURCHASE: "Satın alma", REFUND_REASON: "İade", "admin": "Yönetici", "dev": "Geliştirme"})
    return [{"amount": e.amount, "balance_after": e.balance_after, "reason": e.reason,
             "label": labels.get(e.reason, e.reason), "created_at": e.created_at}
            for e in CoinEntry.objects.filter(user=user)[:limit]]


def sync_coin_rates(**kwargs) -> None:
    """post_migrate: a CoinRate row for every registered key (default amount), so the admin can edit it."""
    for use in registry.coin_uses():
        CoinRate.objects.get_or_create(key=use.key, defaults={"amount": use.default, "label": use.label})


# ---------------------------------------------------------------- RevenueCat
GRANTING_EVENTS = {"INITIAL_PURCHASE", "RENEWAL", "PRODUCT_CHANGE", "UNCANCELLATION", "NON_RENEWING_PURCHASE",
                   "SUBSCRIPTION_EXTENDED", "TEMPORARY_ENTITLEMENT_GRANT", "CANCELLATION", "BILLING_ISSUE",
                   "SUBSCRIPTION_PAUSED", "EXPIRATION"}


REFUND = "CUSTOMER_SUPPORT"  # RevenueCat cancel_reason of a refund


def _store_coins(app_slug: str, user, event: dict, event_type: str) -> str | None:
    """
    A jeton pack (consumable, NON_RENEWING_PURCHASE of a CoinProduct) credits its coins once per store transaction;
    its refund takes them back once (the balance may go negative, which blocks spending). None = not a pack event.
    """
    product = CoinProduct.objects.filter(app__slug=app_slug, product_id=str(event.get("product_id") or "")).first()
    refund = event_type == "CANCELLATION" and event.get("cancel_reason") == REFUND
    if product is None or not (event_type == "NON_RENEWING_PURCHASE" or refund):
        return None
    if user is None:
        return "unknown user"
    tx = str(event.get("transaction_id") or event.get("original_transaction_id") or event.get("id"))
    amount, reason, key = ((-product.coins, REFUND_REASON, f"rc-refund:{app_slug}:{tx}") if refund
                           else (product.coins, PURCHASE, f"rc:{app_slug}:{tx}"))
    if CoinEntry.objects.filter(idem_key=key).exists():
        return "coins already applied"
    credit(user, amount, reason, ref=product.product_id, idem_key=key)
    return f"coins {amount:+d}"


def _ms(value) -> datetime | None:
    return datetime.fromtimestamp(int(value) / 1000, tz=UTC) if value else None


def _app_user(app_slug: str, user_id):
    try:
        uuid.UUID(str(user_id))
    except ValueError:
        return None
    return get_user_model().objects.filter(pk=user_id, app__slug=app_slug).first()


@transaction.atomic
def handle_revenuecat(app_slug: str, payload: dict) -> str:
    """
    One webhook body. app_user_id = our user id (the client logs in to RevenueCat with it). Each event carries the
    entitlement's expiration (none = lifetime, e.g. a one-time purchase); CANCELLATION keeps it until then unless it
    is a refund, EXPIRATION ends it. Jeton packs (CoinProduct) credit / take back coins instead. Older events than the last one
    applied are ignored; the same event id twice is a no-op.
    """
    event = payload.get("event") or {}
    event_id, event_type = str(event.get("id") or ""), str(event.get("type") or "")
    if not event_id:
        return "no event id"
    try:
        with transaction.atomic():
            record = StoreEvent.objects.create(event_id=event_id, event_type=event_type, app_slug=app_slug,
                                               payload=payload)
    except IntegrityError:
        return "duplicate"
    user = _app_user(app_slug, event.get("app_user_id")) or _app_user(app_slug, event.get("original_app_user_id"))
    record.user = user

    if event_type == "TEST":
        result = "test"
    elif event_type == "TRANSFER":
        # purchases moved to another app user: end them on the old users; the new one gets its next event
        for old in event.get("transferred_from") or []:
            old_user = _app_user(app_slug, old)
            for key in settings.BILLING_REVENUECAT_ENTITLEMENTS:
                if old_user and entitlement(old_user, key):
                    set_entitlement(old_user, key, timezone.now(), Entitlement.Source.REVENUECAT)
        result = "transfer"
    elif (coins := _store_coins(app_slug, user, event, event_type)) is not None:
        result = coins
    elif event_type not in GRANTING_EVENTS:
        result = "ignored"
    elif user is None:
        result = "unknown user"
    else:
        event_at = _ms(event.get("event_timestamp_ms")) or timezone.now()
        expires = _ms(event.get("expiration_at_ms"))
        if event_type == "EXPIRATION" or (event_type == "CANCELLATION" and event.get("cancel_reason") == REFUND):
            expires = min(expires or event_at, timezone.now())  # a refund ends it now (a lifetime one too)
        keys = [k for k in event.get("entitlement_ids") or [] if k in settings.BILLING_REVENUECAT_ENTITLEMENTS]
        applied = []
        for key in keys:
            current = Entitlement.objects.select_for_update().filter(user=user, key=key).first()
            if current and current.last_event_at and current.last_event_at > event_at:
                continue  # an older event arriving late
            set_entitlement(user, key, expires, Entitlement.Source.REVENUECAT,
                            product_id=str(event.get("product_id") or ""), store=str(event.get("store") or ""),
                            event_at=event_at)
            applied.append(key)
        result = f"applied {','.join(applied)}" if applied else "no matching entitlement"
    record.result = result
    record.save(update_fields=["user", "result", "updated_at"])
    return result
