from django.contrib import admin
from django.db.models import Count

from .models import (CustomCard, CustomDeck, DailyPlay, DailyPuzzle, DeckInvite, DeckUnlock, Energy, JokerStock, Move,
                     Run)


class MoveInline(admin.TabularInline):
    model = Move
    extra = 0
    can_delete = False
    fields = ["number", "card", "custom_card", "slot", "guess", "correct", "elapsed_ms", "created_at"]
    readonly_fields = fields


@admin.register(Run)
class RunAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "mode", "attribute", "play_category", "scope_random", "scope_category", "scope_deck", "custom_deck", "status",
                    "score", "continues_used"]
    list_filter = ["mode", "status", "attribute"]
    search_fields = ["user__username", "seed"]
    list_select_related = ["user", "attribute", "play_category", "scope_category", "scope_deck", "custom_deck__owner"]
    readonly_fields = ["user", "mode", "attribute", "play_category", "scope_random", "scope_category", "scope_deck", "custom_deck", "sections", "seed", "deck", "line", "next_index",
                       "target", "score", "continues_used", "status", "dealt_at", "finished_at", "created_at"]
    inlines = [MoveInline]

    def has_add_permission(self, request):
        return False


@admin.register(Energy)
class EnergyAdmin(admin.ModelAdmin):
    """Stored points as of `since`; the live value adds the refill periods passed since then."""

    list_display = ["user", "stored", "since", "updated_at"]
    search_fields = ["user__username"]
    list_select_related = ["user"]
    readonly_fields = ["user", "created_at", "updated_at"]

    def has_add_permission(self, request):
        return False


class DailyPlayInline(admin.TabularInline):
    model = DailyPlay
    extra = 0
    can_delete = False
    fields = ["user", "status", "attempts", "finished_at"]
    readonly_fields = fields


@admin.register(JokerStock)
class JokerStockAdmin(admin.ModelAdmin):
    list_display = ("user", "joker", "swap", "updated_at")
    search_fields = ("user__username", "user__email")
    raw_id_fields = ("user",)


@admin.register(DailyPuzzle)
class DailyPuzzleAdmin(admin.ModelAdmin):
    """Created by the first request of the day; frozen afterwards."""

    list_display = ["number", "date", "attribute", "plays"]
    list_select_related = ["attribute"]
    readonly_fields = ["date", "number", "attribute", "seed", "deck", "created_at"]
    inlines = [DailyPlayInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(play_count=Count("plays"))

    @admin.display(description="oyun", ordering="play_count")
    def plays(self, obj):
        return obj.play_count

    def has_add_permission(self, request):
        return False


@admin.register(DeckUnlock)
class DeckUnlockAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "deck"]
    list_filter = ["deck"]
    search_fields = ["user__username"]
    raw_id_fields = ["user"]
    list_select_related = ["user", "deck"]


class CustomCardInline(admin.TabularInline):
    model = CustomCard
    extra = 0
    can_delete = False
    fields = ["title", "subtitle", "number", "year", "month", "day"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class DeckInviteInline(admin.TabularInline):
    model = DeckInvite
    extra = 0
    can_delete = False
    fields = ["user", "status", "created_at"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(CustomDeck)
class CustomDeckAdmin(admin.ModelAdmin):
    """User content: read-only here; a reported deck is closed with "gizli"."""

    list_display = ["name", "owner", "attribute_name", "card_total", "is_hidden", "created_at"]
    list_editable = ["is_hidden"]
    list_filter = ["is_hidden"]
    search_fields = ["name", "owner__username"]
    readonly_fields = ["owner", "name", "attribute_name", "value_type", "unit", "lower_label", "higher_label"]
    list_select_related = ["owner"]
    inlines = [CustomCardInline, DeckInviteInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(cards_n=Count("cards"))

    @admin.display(description="kart", ordering="cards_n")
    def card_total(self, obj):
        return obj.cards_n

    def has_add_permission(self, request):
        return False
