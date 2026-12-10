"""
Game runs (one played round), their moves, energy, the daily puzzle, bought decks and own decks (Plus). Decks are
frozen at creation: later pool changes never alter a run or a puzzle.
"""

from django.conf import settings
from django.db import models

from core.base_models import BaseModel
from lineup_cards import values
from lineup_cards.models import Attribute, Card, Category, Deck, Tag

from .engine import daily, energy, status, streak, timeline


class CustomDeck(BaseModel):
    """A Plus player's own deck: typed cards and one compared value; outside the catalog (custom_decks.py)."""

    class ValueType(models.TextChoices):
        NUMBER = "number", "Sayı"
        DATE = "date", "Tarih"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_custom_decks",
                              verbose_name="sahibi")
    name = models.CharField("ad", max_length=60)
    attribute_name = models.CharField("değer adı", max_length=60, help_text="ör. Yıl, Nüfus")
    value_type = models.CharField("değer tipi", max_length=10, choices=ValueType.choices)
    unit = models.CharField("birim", max_length=20, blank=True)
    lower_label = models.CharField("küçük olan", max_length=40)
    higher_label = models.CharField("büyük olan", max_length=40)
    is_hidden = models.BooleanField("gizli", default=False, help_text="Denetim: oynanamaz ve paylaşılamaz")

    class Meta:
        ordering = ["name"]
        verbose_name = "kullanıcı destesi"
        verbose_name_plural = "kullanıcı desteleri"

    def __str__(self):
        return f"{self.name} · {self.owner}"


class CustomCard(BaseModel):
    """Card and value in one; duck-types Card + CardValue for the game services."""

    deck = models.ForeignKey(CustomDeck, on_delete=models.CASCADE, related_name="cards")
    title = models.CharField("başlık", max_length=100)
    subtitle = models.CharField("alt başlık", max_length=100, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    number = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    year = models.IntegerField(null=True, blank=True)
    month = models.PositiveSmallIntegerField(null=True, blank=True)
    day = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["order", "created_at"]
        verbose_name = "kullanıcı kartı"
        verbose_name_plural = "kullanıcı kartları"

    def __str__(self):
        return self.title

    def display(self) -> str:
        if self.year is not None:
            return values.format_date(self.year, self.month, self.day)
        return values.format_number(self.number, values.decimal_places_of(self.number), self.deck.unit)

    def input_value(self) -> str:
        """As the owner types it (round-trips through the importer's parser)."""
        if self.year is not None:
            return "-".join([str(self.year), *(f"{p:02d}" for p in (self.month, self.day) if p is not None)])
        return f"{self.number.normalize():f}".replace(".", ",")


class DeckInvite(BaseModel):
    """An own deck offered to another Plus player: previewed, then accepted or declined (no links)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        ACCEPTED = "accepted", "Kabul edildi"
        DECLINED = "declined", "Reddedildi"
        REVOKED = "revoked", "Geri alındı"

    deck = models.ForeignKey(CustomDeck, on_delete=models.CASCADE, related_name="invites")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_deck_invites")
    status = models.CharField("durum", max_length=10, choices=Status.choices, default=Status.PENDING)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "deste daveti"
        verbose_name_plural = "deste davetleri"
        constraints = [models.UniqueConstraint(fields=["deck", "user"], name="uniq_lineup_deck_invite")]


class UserBlock(BaseModel):
    """No invites or challenges between the two."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_blocks")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_blocked_by")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "engelleme"
        verbose_name_plural = "engellemeler"
        constraints = [models.UniqueConstraint(fields=["user", "blocked"], name="uniq_lineup_block")]


class DeckUnlock(BaseModel):
    """A deck bought with jeton: the user's for good."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_deck_unlocks")
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="unlocks", verbose_name="deste")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "alınmış deste"
        verbose_name_plural = "alınmış desteler"
        constraints = [models.UniqueConstraint(fields=["user", "deck"], name="uniq_lineup_deck_unlock")]

    def __str__(self):
        return f"{self.deck} · {self.user}"


class Run(BaseModel):
    class Mode(models.TextChoices):
        TIMELINE = "timeline", "Zaman Çizgisi"
        STREAK = "streak", "Seri"

    class Status(models.TextChoices):
        PLAYING = status.PLAYING, "Oynanıyor"
        WON = status.WON, "Kazanıldı"
        LOST = status.LOST, "Kaybedildi"
        FINISHED = status.FINISHED, "Kartlar bitti"
        ABANDONED = status.ABANDONED, "Yarıda bırakıldı"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_runs")
    mode = models.CharField("mod", max_length=20, choices=Mode.choices)
    difficulty = models.CharField("zorluk", max_length=10, default="", blank=True, help_text="Unused since 11.3")
    attribute = models.ForeignKey(Attribute, on_delete=models.PROTECT, related_name="runs", verbose_name="nitelik",
                                  null=True, blank=True, help_text="Empty = own deck (custom_deck)")
    scope_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                       verbose_name="kategori")
    scope_deck = models.ForeignKey(Deck, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                   verbose_name="deste")
    scope_random = models.BooleanField("rastgele", default=False, db_default=False,
                                       help_text="Random play category (below scope_category, or anywhere)")
    random_owned = models.BooleanField("rastgele: destelerim", default=False, db_default=False,
                                       help_text="Random run on the user's own decks only")
    play_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                      verbose_name="oyun kategorisi", help_text="The 3rd level category played")
    custom_deck = models.ForeignKey(CustomDeck, on_delete=models.CASCADE, null=True, blank=True, related_name="runs",
                                    verbose_name="kullanıcı destesi")
    seed = models.CharField(max_length=32)
    deck = models.JSONField(default=list, help_text="Frozen card ids in play order")
    line = models.JSONField(default=list, help_text="Timeline: placed card ids, ordered by value")
    next_index = models.PositiveSmallIntegerField(default=1)
    open_index = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Streak: the open card")
    sections = models.JSONField(null=True, blank=True, help_text="Timeline: line lengths, e.g. [9, 8, 8]")
    section = models.PositiveSmallIntegerField(default=0, db_default=0)
    target = models.PositiveSmallIntegerField(default=timeline.TARGET, help_text="Timeline: line length that wins")
    score = models.PositiveSmallIntegerField("skor", default=0, help_text="Timeline: cards placed; Streak: streak length")
    is_challenge = models.BooleanField("meydan okuma", default=False,
                                       help_text="Free run on a challenge's deck: not resumed from home, no records")
    continues_used = models.PositiveSmallIntegerField(default=0, help_text="Continues after a mistake (jeton / ad / Plus)")
    given_up = models.BooleanField(default=False, db_default=False, help_text="Ended by the player: no more continues")
    swaps_used = models.PositiveSmallIntegerField("değiştirme", default=0, db_default=0)
    jokers_used = models.PositiveSmallIntegerField("joker", default=0, help_text="Jokers bought with jeton")
    joker_at = models.PositiveSmallIntegerField(null=True, blank=True,
                                                help_text="next_index of the card the last joker was bought for")
    filter_type = models.CharField(max_length=50, blank=True, help_text="Unused since 11.3")
    filter_tag = models.CharField(max_length=100, blank=True, help_text="Unused since 11.3")
    status = models.CharField("durum", max_length=10, choices=Status.choices, default=Status.PLAYING)
    dealt_at = models.DateTimeField(null=True, blank=True, help_text="When the current card was shown (for elapsed_ms)")
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "tur"
        verbose_name_plural = "turlar"
        indexes = [models.Index(fields=["user", "status"], name="lineup_run_user_status")]

    def __str__(self):
        return f"{self.get_mode_display()} · {self.user} · {self.get_status_display()}"

    def timeline_state(self) -> timeline.TimelineState:
        return timeline.TimelineState(deck=tuple(self.deck), line=tuple(self.line), next_index=self.next_index,
                                      sections=tuple(self.sections or [self.target]), section=self.section,
                                      score=self.score, status=self.status, continues_used=self.continues_used,
                                      swaps_used=self.swaps_used)

    def set_timeline_state(self, state: timeline.TimelineState) -> None:
        self.deck, self.line = list(state.deck), list(state.line)
        self.next_index, self.status, self.score = state.next_index, state.status, state.score
        self.sections, self.section, self.target = list(state.sections), state.section, state.target
        self.continues_used, self.swaps_used = state.continues_used, state.swaps_used

    def streak_state(self) -> streak.StreakState:
        open_index = self.next_index - 1 if self.open_index is None else self.open_index
        return streak.StreakState(deck=tuple(self.deck), next_index=self.next_index, open_index=open_index,
                                  score=self.score, continues_used=self.continues_used, swaps_used=self.swaps_used,
                                  status=self.status)

    def set_streak_state(self, state: streak.StreakState) -> None:
        self.next_index, self.open_index, self.score = state.next_index, state.open_index, state.score
        self.continues_used, self.swaps_used, self.status = state.continues_used, state.swaps_used, state.status

    @property
    def source(self):
        """What is compared: the attribute, or the own deck (both have name, unit and labels for the payload)."""
        return self.custom_deck or self.attribute

    @property
    def attribute_name(self) -> str:
        return self.custom_deck.attribute_name if self.custom_deck else self.attribute.name


class Move(BaseModel):
    run = models.ForeignKey(Run, on_delete=models.CASCADE, related_name="moves")
    number = models.PositiveSmallIntegerField()
    card = models.ForeignKey(Card, on_delete=models.SET_NULL, null=True, related_name="+")
    custom_card = models.ForeignKey(CustomCard, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    slot = models.SmallIntegerField(null=True, blank=True, help_text="Timeline: chosen gap")
    guess = models.CharField(max_length=10, blank=True, help_text="Streak: higher / lower")
    correct = models.BooleanField()
    used_joker = models.BooleanField(default=False)
    elapsed_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["number"]
        verbose_name = "hamle"
        verbose_name_plural = "hamleler"
        constraints = [models.UniqueConstraint(fields=["run", "number"], name="uniq_lineup_move_number")]


class FilterUnlock(BaseModel):
    """Old tag filter unlocks (unused since 11.3, dropped with the 9.5 reset)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_filter_unlocks")
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name="+", verbose_name="etiket")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "açılmış filtre"
        verbose_name_plural = "açılmış filtreler"
        constraints = [models.UniqueConstraint(fields=["user", "tag"], name="uniq_lineup_filter_unlock")]

    def __str__(self):
        return f"{self.tag} · {self.user}"


class Energy(BaseModel):
    """Lazy energy (engine/energy.py): stored points + start of the current refill period. Created full."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_energy")
    stored = models.PositiveSmallIntegerField(default=energy.MAX)
    since = models.DateTimeField()

    class Meta:
        verbose_name = "enerji"
        verbose_name_plural = "enerji"

    def __str__(self):
        return f"{self.user} · {self.stored}"

    def state(self) -> energy.Energy:
        return energy.Energy(stored=self.stored, since=self.since)

    def set_state(self, state: energy.Energy) -> None:
        self.stored, self.since = state.stored, state.since


class DailyPuzzle(BaseModel):
    """The same cards for everyone on one puzzle day (Europe/Istanbul, from LINEUP_DAILY_RESET). Created by the first request of the day."""

    date = models.DateField("tarih", unique=True)
    number = models.PositiveIntegerField("no", unique=True)
    attribute = models.ForeignKey(Attribute, on_delete=models.PROTECT, related_name="daily_puzzles",
                                  verbose_name="nitelik")
    seed = models.CharField(max_length=32)
    deck = models.JSONField(default=list, help_text="Frozen card ids in the order they are shown")

    class Meta:
        ordering = ["-date"]
        verbose_name = "günlük bulmaca"
        verbose_name_plural = "günlük bulmacalar"

    def __str__(self):
        return f"#{self.number} · {self.date}"


class DailyPlay(BaseModel):
    """One user's attempts at one puzzle. Free (no energy); at most engine.daily.ATTEMPTS attempts."""

    class Status(models.TextChoices):
        PLAYING = status.PLAYING, "Oynanıyor"
        WON = status.WON, "Çözüldü"
        LOST = status.LOST, "Çözülemedi"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lineup_daily_plays")
    puzzle = models.ForeignKey(DailyPuzzle, on_delete=models.CASCADE, related_name="plays")
    attempts = models.JSONField(default=list, help_text='[{"order": [card ids], "marks": [right|near|wrong]}]')
    status = models.CharField("durum", max_length=10, choices=Status.choices, default=Status.PLAYING)
    late = models.BooleanField("arşivden", default=False, help_text="Played after its day (archive): no streak")
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "günlük bulmaca oyunu"
        verbose_name_plural = "günlük bulmaca oyunları"
        constraints = [models.UniqueConstraint(fields=["user", "puzzle"], name="uniq_lineup_daily_play")]

    def __str__(self):
        return f"{self.puzzle} · {self.user} · {self.get_status_display()}"

    def state(self) -> daily.DailyState:
        return daily.DailyState(deck=tuple(self.puzzle.deck), attempts=tuple(tuple(a["order"]) for a in self.attempts),
                                status=self.status)

    @property
    def solved_in(self) -> int | None:
        return len(self.attempts) if self.status == self.Status.WON else None
