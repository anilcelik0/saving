"""
Rewards for watched ads (granted only after AdMob server-side verification), store entitlements (e.g. "plus",
kept up to date by RevenueCat webhooks) and coins (user-facing "jeton": ledger + cached balance). Shared by every client app; what a reward does is registered by the client
app (billing.registry), so this app never imports client apps.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.base_models import BaseModel


class RewardIntent(BaseModel):
    """
    The client asks for a reward before showing an ad; its id travels as the ad's custom_data and comes back in the
    SSV callback, which grants it once (transaction_id unique).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        GRANTED = "granted", "Verildi"
        REJECTED = "rejected", "Reddedildi"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reward_intents")
    kind = models.CharField("tür", max_length=50, help_text='Registered reward, "<app>.<name>" e.g. lineup.energy')
    ref = models.CharField(max_length=64, blank=True, help_text="Object the reward is for (e.g. a run id)")
    status = models.CharField("durum", max_length=10, choices=Status.choices, default=Status.PENDING)
    detail = models.CharField(max_length=200, blank=True, help_text="Why it was rejected")
    transaction_id = models.CharField(max_length=128, null=True, blank=True, unique=True)
    ad_unit = models.CharField(max_length=100, blank=True)
    callback = models.JSONField(default=dict, blank=True, help_text="SSV query parameters (signature dropped)")
    granted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "reklam ödülü"
        verbose_name_plural = "reklam ödülleri"
        indexes = [models.Index(fields=["user", "status", "created_at"], name="billing_intent_user_status")]

    def __str__(self):
        return f"{self.kind} · {self.user} · {self.get_status_display()}"

    @property
    def app_slug(self) -> str:
        return self.kind.split(".", 1)[0]


class Entitlement(BaseModel):
    """A paid feature of a user (e.g. "plus"). Active while expires_at is empty (lifetime) or in the future."""

    class Source(models.TextChoices):
        REVENUECAT = "revenuecat", "RevenueCat"
        ADMIN = "admin", "Yönetici"
        DEV = "dev", "Geliştirme"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entitlements")
    key = models.CharField("hak", max_length=30, help_text="Set by the client app, e.g. lineup: plus")
    expires_at = models.DateTimeField("bitiş", null=True, blank=True, help_text="Empty = no end")
    source = models.CharField("kaynak", max_length=20, choices=Source.choices, default=Source.ADMIN)
    product_id = models.CharField("ürün", max_length=100, blank=True)
    store = models.CharField("mağaza", max_length=30, blank=True)
    last_event_at = models.DateTimeField(null=True, blank=True, help_text="Newest store event applied (older ones are ignored)")

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "satın alma hakkı"
        verbose_name_plural = "satın alma hakları"
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="uniq_billing_entitlement")]

    def __str__(self):
        return f"{self.key} · {self.user}"

    @property
    def is_active(self) -> bool:
        return self.expires_at is None or self.expires_at > timezone.now()


class StoreEvent(BaseModel):
    """Every store webhook received (idempotency by event id + audit)."""

    provider = models.CharField(max_length=20, default="revenuecat")
    event_id = models.CharField(max_length=100, unique=True)
    event_type = models.CharField(max_length=40)
    app_slug = models.CharField(max_length=50)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="+")
    result = models.CharField(max_length=100, blank=True)
    payload = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "mağaza olayı"
        verbose_name_plural = "mağaza olayları"

    def __str__(self):
        return f"{self.provider} {self.event_type} · {self.result}"


class CoinWallet(models.Model):
    """Cached coin balance; its row is the lock every coin change takes (services.credit / spend)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True,
                                related_name="coin_wallet")
    balance = models.IntegerField("bakiye", default=0, help_text="Sum of the entries; negative only after a refund")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "jeton cüzdanı"
        verbose_name_plural = "jeton cüzdanları"

    def __str__(self):
        return f"{self.user} · {self.balance}"


class CoinEntry(BaseModel):
    """One coin change (+ earned / bought, - spent / refunded). Never edited; the balance is their sum."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coin_entries")
    amount = models.IntegerField("miktar")
    balance_after = models.IntegerField("sonraki bakiye")
    reason = models.CharField("neden", max_length=50,
                              help_text='Registered key ("lineup.joker"), or purchase / refund / admin / dev')
    ref = models.CharField(max_length=64, blank=True, help_text="Object it is for (run id, product id, ...)")
    idem_key = models.CharField(max_length=150, null=True, blank=True, unique=True,
                                help_text="Applies once (ad transaction, store transaction, daily puzzle ...)")
    note = models.CharField("not", max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "jeton hareketi"
        verbose_name_plural = "jeton hareketleri"
        indexes = [models.Index(fields=["user", "created_at"], name="billing_coin_user_created")]

    def __str__(self):
        return f"{self.amount:+d} · {self.reason} · {self.user}"


class CoinRate(models.Model):
    """Admin override of a registered price / earning (key "<app>.<name>"); missing rows use the app's default."""

    key = models.CharField("anahtar", max_length=50, unique=True)
    amount = models.PositiveIntegerField("jeton")
    label = models.CharField("açıklama", max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]
        verbose_name = "jeton fiyatı"
        verbose_name_plural = "jeton fiyatları"

    def __str__(self):
        return f"{self.key} = {self.amount}"


class CoinProduct(models.Model):
    """A store product that buys jeton (consumable), per client app; RevenueCat purchase events credit `coins`."""

    app = models.ForeignKey("accounts.ClientApp", on_delete=models.CASCADE, related_name="+", verbose_name="uygulama")
    product_id = models.CharField("ürün kimliği", max_length=100, help_text="Play Console / RevenueCat product id")
    coins = models.PositiveIntegerField("jeton")
    is_active = models.BooleanField("satışta", default=True, help_text="Off: hidden from the app (past buys still count)")

    class Meta:
        ordering = ["app", "coins"]
        verbose_name = "jeton paketi"
        verbose_name_plural = "jeton paketleri"
        constraints = [models.UniqueConstraint(fields=["app", "product_id"], name="uniq_billing_coin_product")]

    def __str__(self):
        return f"{self.product_id} = {self.coins}"
