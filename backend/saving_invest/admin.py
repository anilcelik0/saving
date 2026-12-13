from django.contrib import admin

from .models import Asset, AssetPrice, Deposit, Fund, FundEntry, ManualEntry, ManualInvestment, Trade


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "asset_type", "unit", "provider", "source_code", "sort_order", "is_active"]
    list_filter = ["asset_type", "provider", "is_active"]


@admin.register(AssetPrice)
class AssetPriceAdmin(admin.ModelAdmin):
    list_display = ["asset", "date", "buy", "sell", "source_time"]
    list_filter = ["asset"]
    date_hierarchy = "date"


@admin.register(Trade)
class TradeAdmin(admin.ModelAdmin):
    list_display = ["date", "user", "asset", "side", "quantity", "unit_price", "proceeds", "account"]
    list_filter = ["side", "asset"]
    search_fields = ["user__username", "note"]


@admin.register(Deposit)
class DepositAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "principal", "annual_rate", "start_date", "maturity_date", "maturity_amount",
                    "status"]
    list_filter = ["status"]
    search_fields = ["name", "user__username"]


class ManualEntryInline(admin.TabularInline):
    model = ManualEntry
    extra = 0
    fields = ["date", "kind", "amount", "account", "note"]
    readonly_fields = fields
    can_delete = False


@admin.register(ManualInvestment)
class ManualInvestmentAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "is_closed", "created_at"]
    list_filter = ["is_closed"]
    search_fields = ["name", "user__username"]
    inlines = [ManualEntryInline]


class FundEntryInline(admin.TabularInline):
    model = FundEntry
    extra = 0
    fields = ["date", "direction", "asset", "quantity", "amount", "account", "note"]
    readonly_fields = fields
    can_delete = False


@admin.register(Fund)
class FundAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "target_amount", "target_date", "is_default", "created_at"]
    list_filter = ["is_default"]
    search_fields = ["name", "user__username"]
    inlines = [FundEntryInline]
