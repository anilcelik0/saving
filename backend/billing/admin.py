from django.contrib import admin

from . import services
from .models import CoinEntry, CoinProduct, CoinRate, CoinWallet, Entitlement, RewardIntent, StoreEvent


@admin.register(RewardIntent)
class RewardIntentAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "kind", "status", "granted_at", "detail"]
    list_filter = ["status", "kind"]
    search_fields = ["user__username", "transaction_id", "ref"]
    list_select_related = ["user"]
    readonly_fields = ["user", "kind", "ref", "status", "detail", "transaction_id", "ad_unit", "callback",
                       "granted_at", "created_at"]

    def has_add_permission(self, request):
        return False


@admin.register(Entitlement)
class EntitlementAdmin(admin.ModelAdmin):
    """Store entitlements come from RevenueCat; an admin can also give one (e.g. Plus for a tester)."""

    list_display = ["user", "key", "expires_at", "active", "source", "product_id", "updated_at"]
    list_filter = ["key", "source"]
    search_fields = ["user__username", "user__email"]
    list_select_related = ["user"]
    autocomplete_fields = ["user"]
    readonly_fields = ["last_event_at", "created_at", "updated_at"]

    @admin.display(boolean=True, description="aktif")
    def active(self, obj):
        return obj.is_active


@admin.register(StoreEvent)
class StoreEventAdmin(admin.ModelAdmin):
    list_display = ["created_at", "provider", "event_type", "app_slug", "user", "result"]
    list_filter = ["provider", "event_type", "app_slug"]
    search_fields = ["event_id", "user__username"]
    readonly_fields = ["provider", "event_id", "event_type", "app_slug", "user", "result", "payload", "created_at"]

    def has_add_permission(self, request):
        return False


@admin.register(CoinRate)
class CoinRateAdmin(admin.ModelAdmin):
    """Prices / earnings in jeton. Rows are created from the apps' registered defaults on migrate."""

    list_display = ["key", "label", "amount", "updated_at"]
    list_editable = ["amount"]
    search_fields = ["key", "label"]
    readonly_fields = ["key", "updated_at"]

    def has_add_permission(self, request):
        return False


@admin.register(CoinWallet)
class CoinWalletAdmin(admin.ModelAdmin):
    list_display = ["user", "balance", "updated_at"]
    search_fields = ["user__username", "user__email"]
    list_select_related = ["user"]
    readonly_fields = ["user", "balance", "updated_at"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CoinEntry)
class CoinEntryAdmin(admin.ModelAdmin):
    """Read-only ledger; "add" gives (or with a negative amount takes) jeton through the service (reason admin)."""

    list_display = ["created_at", "user", "amount", "balance_after", "reason", "ref", "note"]
    list_filter = ["reason"]
    search_fields = ["user__username", "user__email", "ref", "idem_key"]
    list_select_related = ["user"]
    autocomplete_fields = ["user"]

    def get_fields(self, request, obj=None):
        if obj is None:
            return ["user", "amount", "note"]
        return ["user", "amount", "balance_after", "reason", "ref", "idem_key", "note", "created_at"]

    def get_readonly_fields(self, request, obj=None):
        return [] if obj is None else self.get_fields(request, obj)

    def save_model(self, request, obj, form, change):
        if change:
            return
        entry = services.credit(obj.user, obj.amount, "admin", note=obj.note or f"admin: {request.user}")
        obj.pk, obj.balance_after, obj.reason, obj.created_at = entry.pk, entry.balance_after, entry.reason, entry.created_at

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CoinProduct)
class CoinProductAdmin(admin.ModelAdmin):
    """Store products that buy jeton; the product id must match Play Console / RevenueCat."""

    list_display = ["app", "product_id", "coins", "is_active"]
    list_editable = ["coins", "is_active"]
    list_filter = ["app", "is_active"]
