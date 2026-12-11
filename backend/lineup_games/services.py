"""
Django side of a game: loads cards into engine objects, creates runs with a frozen deck (paid with energy; catalog.py
says which cards), applies
moves under a row lock and builds the payloads (a card's value is only ever sent after it was played). The daily
puzzle is free and created by the first request of the day.
"""

import secrets
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Max, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound

from billing import services as billing
from billing.models import CoinEntry
from lineup_cards.models import Attribute, Card, CardValue

from . import catalog
from .engine import allocate, daily, decks, energy, streak, timeline
from .engine.decks import DeckCard
from .engine.values import Value, sort_key
from .errors import GameConflict
from .models import CustomCard, CustomDeck, DailyPlay, DailyPuzzle, DeckInvite, Energy, JokerStock, Move, Run
from .signals import run_finished

ENERGY_COST = 1  # per Timeline / Streak start; the daily puzzle and accepted challenges are free
STREAK_HISTORY = 8  # revealed cards sent while playing; a finished run sends all of them (its end timeline)


# ---------------------------------------------------------------- cards -> engine
def _value(cv) -> Value:
    """`cv`: a CardValue or a CustomCard."""
    return Value(number=cv.number, year=cv.year, month=cv.month, day=cv.day)


def candidates(attribute: Attribute) -> list[DeckCard]:
    """Daily puzzle: approved cards (in a deck or not) that have a value for the attribute; demo cards stay out."""
    rows = CardValue.objects.filter(attribute=attribute, card__status=Card.Status.APPROVED).select_related("card")
    real = [cv for cv in rows if not cv.card.is_demo]
    pool = real if len(real) >= daily.SIZE else list(rows)  # a development pool may hold only demo cards
    return [DeckCard(id=str(cv.card_id), value=_value(cv), popularity=cv.card.popularity) for cv in pool]


def daily_attribute() -> Attribute:
    """A random active attribute with enough approved real cards (else the richest one, demo cards included)."""
    approved = Q(card_values__card__status=Card.Status.APPROVED)
    attributes = list(Attribute.objects.filter(is_active=True).annotate(
        cards=Count("card_values", filter=approved),
        real=Count("card_values", filter=approved & Q(card_values__card__is_demo=False))))
    rich = [a for a in attributes if a.real >= daily.SIZE]
    if rich:
        return secrets.choice(rich)
    best = max(attributes, key=lambda a: a.cards, default=None)
    if best is None or best.cards < 2:
        raise GameConflict("Oynamak için yeterli kart yok.", code="not_enough_cards")
    return best


def _rows(source, ids) -> dict:
    """id -> the row that holds the value (CardValue of an attribute, or the own deck's card)."""
    if isinstance(source, CustomDeck):
        return {str(c.pk): c for c in CustomCard.objects.filter(deck=source, pk__in=ids).select_related("deck")}
    return {str(v.card_id): v for v in CardValue.objects.filter(card_id__in=ids, attribute=source)
            .select_related("attribute")}


def _values(source, ids) -> dict[str, Value]:
    values = {i: _value(row) for i, row in _rows(source, ids).items()}
    if len(values) != len(set(ids)):  # a card was deleted or lost its value after the deck was frozen
        raise GameConflict("Bu kart artık oyunda değil; lütfen yeni tur başlatın.", code="card_missing")
    return values


# ---------------------------------------------------------------- energy
def energy_rules() -> energy.EnergyRules:
    return energy.EnergyRules(max=settings.LINEUP_ENERGY_MAX,
                              refill=timedelta(minutes=settings.LINEUP_ENERGY_REFILL_MINUTES))


PLUS = "plus"  # monthly subscription
PLUS_FOREVER = datetime.max.replace(tzinfo=UTC)  # an admin grant without an end date


def plus_until(user) -> datetime | None:
    """
    End of the user's Plus (no ads, unlimited energy, daily archive, daily jeton gift, own decks); None = no Plus.
    A subscription ends when it is not renewed; an admin grant may have no end. During the closed test everyone has it.
    """
    if settings.LINEUP_CLOSED_TEST:
        return PLUS_FOREVER
    ent = billing.entitlement(user, PLUS)
    return None if ent is None else ent.expires_at or PLUS_FOREVER


def unlimited_until(user, now: datetime) -> datetime | None:
    """End of the no-limit period: Plus, or new players' first days. None when limited."""
    grace = timedelta(days=settings.LINEUP_ENERGY_GRACE_DAYS)
    ends = [d for d in (plus_until(user),
                        user.date_joined + grace if energy.in_grace(user.date_joined, now, grace) else None) if d]
    return max(ends) if ends else None


def _seconds(until: datetime | None, now: datetime) -> int | None:
    return None if until is None else max(0, int((until - now).total_seconds()))


def energy_payload(user, now: datetime | None = None) -> dict:
    now = now or timezone.now()
    rules = energy_rules()
    row = Energy.objects.filter(user=user).first()
    state = energy.settle(row.state(), now, rules) if row else energy.full(now, rules)
    unlimited = unlimited_until(user, now)
    return {
        "current": state.stored, "max": rules.max, "cost": ENERGY_COST,
        "unlimited": unlimited is not None,
        "unlimited_seconds": None if unlimited in (None, PLUS_FOREVER) else _seconds(unlimited, now),
        "plus": plus_until(user) is not None,
        "next_in_seconds": _seconds(energy.next_at(state, rules), now),
        "full_in_seconds": _seconds(energy.full_at(state, rules), now),
    }


def _spend_energy(user, now: datetime) -> None:
    """Inside the start transaction: the row lock serializes parallel starts."""
    if unlimited_until(user, now):
        return
    rules = energy_rules()
    row, _ = Energy.objects.select_for_update().get_or_create(user=user, defaults={"stored": rules.max, "since": now})
    try:
        row.set_state(energy.spend(row.state(), now, rules, ENERGY_COST))
    except energy.NotEnoughEnergy:
        raise GameConflict("Enerjin bitti.", code="no_energy") from None
    row.save()


# ---------------------------------------------------------------- runs
def _new_run(user, mode: str, category: str, deck: str, attribute: str, random: bool = False,
             owned_only: bool = False) -> Run:
    """Cards from the catalog scope, split evenly over its decks (Timeline) or all of them shuffled (Streak)."""
    scope = catalog.resolve(user, category, deck, attribute, random, owned_only)
    run = Run(user=user, mode=mode, attribute=scope.attribute, scope_category=scope.category,
              play_category=scope.play_category, scope_random=scope.random, random_owned=scope.owned_only,
              seed=secrets.token_hex(8))
    if mode == Run.Mode.TIMELINE:
        ids = allocate.allocate(run.seed, scope.root, timeline.deck_size())
    else:
        ids = allocate.shuffle(run.seed, scope.root, streak.DECK_SIZE)
    return _dealt(run, ids)


def _new_custom_run(user, mode: str, deck_id) -> Run:
    """Every card of an own deck; a long Timeline is played in sections."""
    from . import custom_decks

    deck = custom_decks.playable(user, deck_id)
    run = Run(user=user, mode=mode, custom_deck=deck, seed=secrets.token_hex(8))
    root = allocate.Node("custom", cards=tuple(allocate.PoolCard(str(pk)) for pk in
                                               deck.cards.values_list("pk", flat=True)))
    ids = allocate.shuffle(run.seed, root, custom_decks.MAX_CARDS)
    return _dealt(run, ids, timeline.split_sections(len(ids)))


def _dealt(run: Run, ids: list[str], sections: tuple[int, ...] | None = None) -> Run:
    if len(ids) < 2:
        raise GameConflict("Oynamak için yeterli kart yok.", code="not_enough_cards")
    run.deck = ids
    if run.mode == Run.Mode.STREAK:
        run.set_streak_state(streak.start(ids))
        run.target = 0
    else:
        run.set_timeline_state(timeline.start(ids, sections))
    return run


@transaction.atomic
def start_run(user, mode: str, category: str = "", deck: str = "", attribute: str = "", custom_deck=None,
              random: bool = False, owned_only: bool = False) -> Run:
    """
    New run for one energy point; a run of the same mode still being played is abandoned. Scope: an own deck (Plus),
    a play category the user owns decks in (with an optional attribute), else random (below `category` if given;
    `owned_only`: on the user's own decks).
    """
    if mode not in Run.Mode.values:
        raise GameConflict("Geçersiz mod.", code="unknown_mode")
    run = (_new_custom_run(user, mode, custom_deck) if custom_deck
           else _new_run(user, mode, category, deck, attribute, random, owned_only))
    now = timezone.now()
    _spend_energy(user, now)
    Run.objects.filter(user=user, mode=mode, status=Run.Status.PLAYING, is_challenge=False).update(
        status=Run.Status.ABANDONED, finished_at=now)
    run.dealt_at = now
    run.save()
    return run


RUN_RELATED = ("attribute", "scope_category", "scope_deck", "custom_deck", "play_category")


def locked_run(user, run_id) -> Run:
    """The user's run, row locked (inside a transaction)."""
    run = (Run.objects.select_for_update(of=("self",)).select_related(*RUN_RELATED)
           .filter(user=user, pk=run_id).first())
    if run is None:
        raise NotFound("Tur bulunamadı.", code="run_not_found")
    return run


MAX_ELAPSED_MS = 2**31 - 1  # Move.elapsed_ms column limit (~24 days); a run can be resumed much later


def _elapsed_ms(dealt_at, now) -> int:
    return min(MAX_ELAPSED_MS, int((now - dealt_at).total_seconds() * 1000)) if dealt_at else 0


@transaction.atomic
def play_move(user, run_id, slot: int | None = None, guess: str | None = None):
    """Timeline takes `slot`, Streak takes `guess`. Returns (run, engine result)."""
    run = locked_run(user, run_id)
    if run.status != Run.Status.PLAYING:
        raise GameConflict("Bu tur bitti.", code="run_over")
    now = timezone.now()
    move = Move(run=run, number=run.moves.count() + 1, elapsed_ms=_elapsed_ms(run.dealt_at, now),
                used_joker=run.joker_at == run.next_index)
    if run.mode == Run.Mode.STREAK:
        if guess not in streak.GUESSES:
            raise GameConflict("Geçersiz tahmin.", code="invalid_guess")
        state = run.streak_state()
        result = streak.guess(state, guess, _values(run.source, [state.open, state.current]))
        move.guess = guess
        run.set_streak_state(result.state)
    else:
        if slot is None:
            raise GameConflict("Geçersiz yer.", code="invalid_slot")
        state = run.timeline_state()
        try:
            result = timeline.place(state, slot, _values(run.source, [*state.line, state.current]))
        except ValueError:
            raise GameConflict("Geçersiz yer.", code="invalid_slot") from None
        move.slot = slot
        run.set_timeline_state(result.state)
    if run.custom_deck_id:
        move.custom_card_id = result.card_id
    else:
        move.card_id = result.card_id
    move.correct = result.correct
    move.save()
    playing = run.status == Run.Status.PLAYING
    run.dealt_at = now if playing else None
    run.finished_at = None if playing else now
    run.save()
    if not playing and not can_continue(run):
        run_finished.send(sender=Run, run=run)
    return run, result


def can_continue(run: Run) -> bool:
    if run.given_up:
        return False
    if run.mode == Run.Mode.STREAK:
        return streak.can_continue(run.streak_state())
    return timeline.can_continue(run.timeline_state())


def can_swap(run: Run) -> bool:
    if run.mode == Run.Mode.STREAK:
        return streak.can_swap(run.streak_state())
    return timeline.can_swap(run.timeline_state())


def swap_card(run: Run) -> None:
    """Swap joker (caller checked it and holds the row lock)."""
    if run.mode == Run.Mode.STREAK:
        run.set_streak_state(streak.swap(run.streak_state()))
    else:
        run.set_timeline_state(timeline.swap(run.timeline_state()))
    run.joker_at = None  # a hint bought for the old card
    run.dealt_at = timezone.now()
    run.save()


@transaction.atomic
def give_up(user, run_id) -> Run:
    """"Turu bitir" after a mistake: no more continues, the result counts now."""
    run = locked_run(user, run_id)
    if can_continue(run):
        run.given_up = True
        run.save(update_fields=["given_up", "updated_at"])
        run_finished.send(sender=Run, run=run)
    return run


def new_challenge_run(user, source: Run) -> Run:
    """A free run on another run's frozen deck (challenge accepted): same mode, attribute, deck and rules."""
    run = Run(user=user, mode=source.mode, attribute=source.attribute, seed=source.seed, is_challenge=True,
              scope_category=source.scope_category, scope_deck=source.scope_deck)
    _dealt(run, list(source.deck), tuple(source.sections or [source.target]))
    run.dealt_at = timezone.now()
    run.save()
    return run


def resume_run(run: Run) -> None:
    """Play on after a mistake (caller checked it can continue and holds the row lock)."""
    if run.mode == Run.Mode.STREAK:
        run.set_streak_state(streak.resume(run.streak_state()))
    else:
        state = run.timeline_state()
        run.set_timeline_state(timeline.resume(state, _values(run.source, [*state.line, state.missed])))
    playing = run.status == Run.Status.PLAYING
    run.dealt_at, run.finished_at = (timezone.now(), None) if playing else (None, timezone.now())
    run.save()
    if not playing:  # the missed card was the last one
        run_finished.send(sender=Run, run=run)


# ---------------------------------------------------------------- payloads
def _cards(ids, source) -> dict:
    """id -> (card, value row); for an own deck both are the CustomCard."""
    rows = _rows(source, ids)
    if isinstance(source, CustomDeck):
        return {i: (rows[i], rows[i]) for i in ids if i in rows}
    cards = Card.objects.filter(pk__in=ids).select_related("card_type").prefetch_related("card_type__fields")
    found = {str(c.pk): c for c in cards}
    return {i: (found[i], rows.get(i)) for i in ids if i in found}


def card_payload(card, value=None) -> dict:
    """Public card. `value` only for cards already revealed (on the line, open, or just played)."""
    if isinstance(card, CustomCard):
        data = {"id": str(card.pk), "title": card.title, "subtitle": card.subtitle, "emoji": "", "type": "",
                "details": []}
    else:
        labels = {f.key: f.label for f in card.card_type.fields.all()}
        data = {
            "id": str(card.pk), "title": card.title, "subtitle": card.subtitle, "emoji": card.card_type.emoji,
            "type": card.card_type.name,
            "details": [f"{labels[k]}: {v}" for k, v in (card.extra or {}).items() if k in labels],
        }
    if value is not None:
        data["value"] = value.display()
        data["sort"] = sort_key(_value(value))  # display order for the value axes, never used to judge
    return data


def _record_runs(user_id, mode: str):
    """Runs that count for records: not challenges, not own decks."""
    return Run.objects.filter(user_id=user_id, mode=mode, is_challenge=False, custom_deck__isnull=True)


def _mixed(runs):
    """Random runs (anywhere or in a branch) and the mixed runs from before play categories."""
    return runs.filter(Q(scope_random=True) | Q(scope_category__isnull=True, scope_deck__isnull=True))


def _same_scope(runs, run: Run):
    """Random runs: the record of the play category that was played (the overall one is best_streak)."""
    if run.scope_random:
        return runs.filter(scope_random=True, play_category_id=run.play_category_id)
    return runs.filter(scope_random=False, scope_category_id=run.scope_category_id, scope_deck_id=run.scope_deck_id)


def best_streak(user_id) -> int:
    """Record of mixed runs; a category / deck keeps its own (catalog). Joker / continue runs count (by request)."""
    return _mixed(_record_runs(user_id, Run.Mode.STREAK)).aggregate(best=Max("score"))["best"] or 0


def best_of(run: Run) -> int:
    """The user's record on the same scope as the run."""
    if run.custom_deck_id:
        runs = Run.objects.filter(user_id=run.user_id, mode=run.mode, custom_deck_id=run.custom_deck_id)
    else:
        runs = _same_scope(_record_runs(run.user_id, run.mode), run)
    return runs.aggregate(best=Max("score"))["best"] or 0


def is_new_record(run: Run) -> bool:
    """Better than every other run of its scope (an equal score is not a record; challenges / own decks have none)."""
    if run.is_challenge or run.custom_deck_id or not run.score:
        return False
    others = _same_scope(_record_runs(run.user_id, run.mode), run).exclude(pk=run.pk)
    return not others.filter(score__gte=run.score).exists()


MAX_CONTINUES = {Run.Mode.TIMELINE: timeline.MAX_CONTINUES, Run.Mode.STREAK: streak.MAX_CONTINUES}
MAX_JOKERS = {Run.Mode.TIMELINE: timeline.MAX_JOKERS, Run.Mode.STREAK: streak.MAX_JOKERS}
MAX_SWAPS = {Run.Mode.TIMELINE: timeline.MAX_SWAPS, Run.Mode.STREAK: streak.MAX_SWAPS}
JOKER_KINDS = ("joker", "swap")  # JokerStock fields: show the place / answer, swap the card


def joker_stock(user_id) -> dict:
    """Jokers the user holds (bought in packs; used before jeton)."""
    row = JokerStock.objects.filter(user_id=user_id).values(*JOKER_KINDS).first()
    return row or dict.fromkeys(JOKER_KINDS, 0)


def take_joker(user, kind: str) -> bool:
    """Uses one held joker of [kind] if there is one (row locked); False = none left, jeton pays."""
    row = JokerStock.objects.select_for_update().filter(user=user).first()
    if row is None or getattr(row, kind) <= 0:
        return False
    setattr(row, kind, getattr(row, kind) - 1)
    row.save(update_fields=[kind, "updated_at"])
    return True


def add_jokers(user, kind: str, count: int) -> None:
    JokerStock.objects.bulk_create([JokerStock(user=user)], ignore_conflicts=True)
    JokerStock.objects.filter(user=user).update(**{kind: F(kind) + count}, updated_at=timezone.now())


def _attribute_payload(run: Run) -> dict:
    a = run.source
    return {"key": "" if run.custom_deck else a.key, "name": run.attribute_name, "unit": a.unit,
            "lower_label": a.lower_label, "higher_label": a.higher_label}


def scope_payload(run: Run) -> dict | None:
    """What the run was narrowed to ("Yeni tur" plays it again); None = mixed (before play categories)."""
    if run.custom_deck:
        return {"custom_deck": str(run.custom_deck_id), "name": run.custom_deck.name}
    if run.scope_random:
        return {"random": True, "owned_only": run.random_owned,
                "category": run.scope_category.slug if run.scope_category else None,
                "name": _play_name(run.play_category)}
    if run.scope_deck:
        return {"deck": run.scope_deck.slug, "attribute": run.attribute.key, "name": run.scope_deck.name}
    if run.scope_category:
        return {"category": run.scope_category.slug, "attribute": run.attribute.key,
                "name": _play_name(run.scope_category)}
    return None


def _play_name(category) -> str:
    """Header of a play category run: "Tarih › Osmanlı" (main category › play category)."""
    if category is None:
        return ""
    path = category.path()
    return category.name if len(path) == 1 else f"{path[0].name} › {category.name}"


def _played(run: Run) -> list[tuple[str, bool]]:
    """(card id, correct) of every move, in order."""
    return [(str(c or k), ok) for c, k, ok in
            run.moves.order_by("number").values_list("card_id", "custom_card_id", "correct") if c or k]


def run_payload(run: Run) -> dict:
    source = run.source
    over = run.status != Run.Status.PLAYING
    played = _played(run) if over or run.mode == Run.Mode.STREAK else []
    data = {
        "id": str(run.pk), "mode": run.mode, "status": run.status,
        "score": run.score, "continues_used": run.continues_used, "max_continues": MAX_CONTINUES[run.mode],
        "can_continue": can_continue(run),
        "is_challenge": run.is_challenge, "own_deck": run.custom_deck_id is not None,
        "jokers_used": run.jokers_used, "jokers_left": max(0, MAX_JOKERS[run.mode] - run.jokers_used),
        "swaps_used": run.swaps_used, "swaps_left": max(0, MAX_SWAPS[run.mode] - run.swaps_used),
        "can_swap": can_swap(run), "hint": joker_hint(run), "jokers": joker_stock(run.user_id),
        "scope": scope_payload(run), "attribute": _attribute_payload(run),
        "missed": [c for c, ok in played if not ok] if over else [],
        "best": best_of(run), "new_record": over and is_new_record(run),
        "created_at": run.created_at.isoformat(),
    }
    if run.mode == Run.Mode.STREAK:
        state = run.streak_state()
        current = state.current
        # every revealed card before the open one, newest first (a few while playing)
        history = [run.deck[0], *(c for c, _ in played)][:-1][::-1]
        if not over:
            history = history[:STREAK_HISTORY]
        cards = _cards([state.open, *history, *([current] if current else [])], source)
        data.update({
            "open": card_payload(*cards[state.open]) if state.open in cards else None,
            "current": card_payload(cards[current][0]) if current and current in cards else None,
            "history": [card_payload(*cards[c]) for c in history if c in cards],
        })
    else:
        state = run.timeline_state()
        current = state.current
        # an own deck's whole run on its summary page (its line only holds the last section)
        all_ids = list(run.deck[:run.next_index]) if over and run.custom_deck_id else []
        cards = _cards([*run.line, *all_ids, *([current] if current else []), *([state.missed] if state.missed else [])],
                       source)
        data.update({
            "target": state.target, "goal": state.goal, "section": state.section, "sections": list(state.sections),
            "line": [card_payload(*cards[c]) for c in run.line if c in cards],
            "current": card_payload(cards[current][0]) if current and current in cards else None,
            "missed_card": card_payload(*cards[state.missed]) if state.missed and state.missed in cards else None,
            "cards": [card_payload(*cards[c]) for c in all_ids if c in cards],
        })
    return data


def joker_hint(run: Run) -> dict | None:
    """The joker bought for the current card: Timeline {"slots": gaps where it fits}, Streak {"answer": ...}."""
    if run.status != Run.Status.PLAYING or run.joker_at != run.next_index:
        return None
    if run.mode == Run.Mode.STREAK:
        state = run.streak_state()
        return {"answer": streak.hint(state, _values(run.source, [state.open, state.current]))}
    state = run.timeline_state()
    return {"slots": list(timeline.hint(state, _values(run.source, [*state.line, state.current])))}


def move_payload(run: Run, result, slot: int | None = None, guess: str | None = None) -> dict:
    card, value = _cards([result.card_id], run.source)[result.card_id]
    if run.mode == Run.Mode.STREAK:
        outcome = {"correct": result.correct, "guess": guess, "relation": result.relation}
    else:
        outcome = {"correct": result.correct, "slot": slot, "valid_slots": list(result.valid_slots)}
    return {"result": {**outcome, "card": card_payload(card, value)}, "run": run_payload(run)}


# ---------------------------------------------------------------- daily puzzle
DAILY_TZ = ZoneInfo("Europe/Istanbul")
SHARE_MARKS = {daily.RIGHT: "🟩", daily.NEAR: "🟨", daily.WRONG: "🟥"}


def daily_reset() -> time:
    """Istanbul time a new puzzle starts (LINEUP_DAILY_RESET, "07:30")."""
    return time.fromisoformat(settings.LINEUP_DAILY_RESET)


def daily_date(now: datetime | None = None) -> date:
    """The puzzle day: before the reset time it is still the previous day's puzzle."""
    reset = daily_reset()
    local = timezone.localtime(now or timezone.now(), DAILY_TZ)
    return (local - timedelta(hours=reset.hour, minutes=reset.minute)).date()


def next_daily_seconds(now: datetime | None = None) -> int:
    now = now or timezone.now()
    nxt = datetime.combine(daily_date(now) + timedelta(days=1), daily_reset(), tzinfo=DAILY_TZ)
    return _seconds(nxt, now)


def daily_puzzle(day: date | None = None) -> DailyPuzzle:
    """The day's puzzle; the first request of the day creates it (random playable attribute, frozen deck)."""
    day = day or daily_date()
    puzzle = DailyPuzzle.objects.select_related("attribute").filter(date=day).first()
    if puzzle:
        return puzzle
    attribute = daily_attribute()
    seed = secrets.token_hex(8)
    deck = decks.daily_deck(seed, candidates(attribute), daily.SIZE,
                            is_date=attribute.value_type == Attribute.ValueType.DATE)
    if len(deck) < 2:
        raise GameConflict("Bulmaca için yeterli kart yok.", code="not_enough_cards")
    try:
        with transaction.atomic():
            number = (DailyPuzzle.objects.aggregate(n=Max("number"))["n"] or 0) + 1
            return DailyPuzzle.objects.create(date=day, number=number, attribute=attribute, seed=seed, deck=deck)
    except IntegrityError:  # a parallel request created it first
        return DailyPuzzle.objects.select_related("attribute").get(date=day)


ARCHIVE_SIZE = 60


def archive_unlocked(user, puzzle: DailyPuzzle) -> bool:
    """Plus opens every past puzzle; otherwise one bought with jeton (its DailyPlay row exists)."""
    return plus_until(user) is not None or DailyPlay.objects.filter(user=user, puzzle=puzzle).exists()


ARCHIVE_LOCKED = "Bu bulmaca kilitli; jetonla açabilirsin."


def daily_by_number(user, number: int | None) -> DailyPuzzle:
    """Today's puzzle, or a past one when unlocked (Plus / jeton). A future / unknown number is not found."""
    today = daily_puzzle()
    if number is None or number == today.number:
        return today
    puzzle = DailyPuzzle.objects.select_related("attribute").filter(number=number, date__lt=today.date).first()
    if puzzle is None:
        raise NotFound("Bulmaca bulunamadı.", code="daily_not_found")
    if not archive_unlocked(user, puzzle):
        raise GameConflict(ARCHIVE_LOCKED, code="archive_locked")
    return puzzle


def daily_archive(user) -> list[dict]:
    """Past puzzles (newest first) with how far the user got; locked ones are bought with jeton (or Plus)."""
    plus = plus_until(user) is not None
    today = daily_puzzle()
    puzzles = list(DailyPuzzle.objects.filter(date__lt=today.date).select_related("attribute")[:ARCHIVE_SIZE])
    plays = {p.puzzle_id: p for p in DailyPlay.objects.filter(user=user, puzzle__in=puzzles)}
    rows = []
    for puzzle in puzzles:
        play = plays.get(puzzle.pk)
        rows.append({"number": puzzle.number, "date": puzzle.date.isoformat(), "attribute": puzzle.attribute.name,
                     "unlocked": plus or play is not None,
                     "status": play.status if play and play.attempts else "new",
                     "solved_in": play.solved_in if play else None})
    return rows


@transaction.atomic
def submit_daily(user, number: int, order: list[str]):
    """
    One attempt (free). Today's puzzle for everyone; a past one when unlocked (Plus / jeton). A locked old number is
    "expired" (the day changed while playing). Returns (play, engine result, jeton earned).
    """
    today = daily_puzzle()
    if number == today.number:
        puzzle = today
    else:
        puzzle = DailyPuzzle.objects.select_related("attribute").filter(number=number, date__lt=today.date).first()
        if puzzle is None or not archive_unlocked(user, puzzle):
            raise GameConflict("Bu bulmacanın günü geçti; yeni bulmaca hazır.", code="daily_expired")
    play, created = DailyPlay.objects.select_for_update().get_or_create(
        user=user, puzzle=puzzle, defaults={"late": puzzle.pk != today.pk})
    if play.status != DailyPlay.Status.PLAYING:
        raise GameConflict("Bugünkü bulmacayı bitirdin.", code="daily_over")
    try:
        result = daily.submit(play.state(), order, _values(puzzle.attribute, puzzle.deck))
    except ValueError:
        raise GameConflict("Geçersiz sıralama.", code="invalid_order") from None
    play.attempts.append({"order": list(order), "marks": list(result.marks)})
    play.status = result.state.status
    play.finished_at = None if play.status == DailyPlay.Status.PLAYING else timezone.now()
    play.save()
    return play, result, _daily_coins(user, puzzle, play)


def _daily_coins(user, puzzle: DailyPuzzle, play: DailyPlay) -> int:
    """Jeton for solving today's puzzle (not archive plays), more with Plus; the puzzle itself has no paid help."""
    from .rewards import EARN_DAILY, EARN_PLUS_DAILY_SOLVED

    if play.status != DailyPlay.Status.WON or play.late:
        return 0
    keys = [EARN_DAILY, EARN_PLUS_DAILY_SOLVED] if plus_until(user) is not None else [EARN_DAILY]
    entries = [billing.earn(user, key, ref=str(puzzle.number), idem_key=f"{key}:{user.pk}:{puzzle.number}")
               for key in keys]
    return sum(e.amount for e in entries if e)


def share_text(puzzle: DailyPuzzle, play: DailyPlay) -> str:
    """Wordle-style result: one row of squares per attempt, no card names (no spoilers).
    Squares follow the app's grid (highest card first), so the stored marks (lowest first) are reversed."""
    rows = ["".join(SHARE_MARKS[m] for m in reversed(a["marks"])) for a in play.attempts]
    end = f"{play.solved_in}. deneme" if play.solved_in else "çözülemedi"
    rows[-1] = f"{rows[-1]} – {end}"
    return "\n".join([f"Line Up · Günlük #{puzzle.number} ({puzzle.attribute.name})", *rows])


def daily_payload(user, puzzle: DailyPuzzle | None = None, play: DailyPlay | None = None) -> dict:
    """Cards in the current order (last attempt, else as shown); values, solution and share text once finished."""
    puzzle = puzzle or daily_puzzle()
    play = play or DailyPlay.objects.filter(user=user, puzzle=puzzle).first()
    attempts = play.attempts if play else []
    state = play.status if play and attempts else "new"
    finished = state in (DailyPlay.Status.WON, DailyPlay.Status.LOST)
    a = puzzle.attribute
    cards = _cards(puzzle.deck, a)
    order = attempts[-1]["order"] if attempts else puzzle.deck
    data = {
        "number": puzzle.number, "date": puzzle.date.isoformat(), "status": state,
        "archived": puzzle.date < daily_date(),
        "max_attempts": daily.ATTEMPTS, "attempts_left": daily.ATTEMPTS - len(attempts),
        "solved_in": play.solved_in if play else None,
        "attribute": {"key": a.key, "name": a.name, "unit": a.unit,
                      "lower_label": a.lower_label, "higher_label": a.higher_label},
        "cards": [card_payload(*cards[c]) if finished else card_payload(cards[c][0]) for c in order if c in cards],
        "attempts": attempts,
        "next_in_seconds": next_daily_seconds(),
    }
    if finished:
        values = {c: _value(cv) for c, (_, cv) in cards.items() if cv is not None}
        data["solution"] = [card_payload(*cards[c]) for c in daily.solution(list(values), values)]
        data["share"] = share_text(puzzle, play)
    return data


def daily_home(user) -> dict | None:
    """Home tile: today's number and how far the user got; None when no puzzle can be made."""
    try:
        puzzle = daily_puzzle()
    except GameConflict:
        return None
    play = DailyPlay.objects.filter(user=user, puzzle=puzzle).first()
    return {
        "number": puzzle.number,
        "status": play.status if play and play.attempts else "new",
        "attempts_used": len(play.attempts) if play else 0,
        "max_attempts": daily.ATTEMPTS,
        "cards": len(puzzle.deck),
        "solved_in": play.solved_in if play else None,
        "streak": daily_streaks(user, puzzle, play)[0],
        "next_in_seconds": next_daily_seconds(),
    }


def daily_streaks(user, puzzle: DailyPuzzle, play: DailyPlay | None) -> tuple[int, int]:
    """(current, best) consecutive solved puzzles; today's open puzzle does not break the run yet."""
    won = set(DailyPlay.objects.filter(user=user, status=DailyPlay.Status.WON, late=False)
              .values_list("puzzle__number", flat=True))
    lost = bool(play and play.status == DailyPlay.Status.LOST)
    return daily.streaks(won, puzzle.number, current_lost=lost)


# ---------------------------------------------------------------- profile
def profile_payload(user) -> dict:
    """Stats per mode. Played = finished runs (abandoned ones and the run being played do not count)."""
    done = [Run.Status.WON, Run.Status.LOST, Run.Status.FINISHED]
    runs = Run.objects.filter(user=user, status__in=done, is_challenge=False, custom_deck__isnull=True).aggregate(
        timeline_played=Count("id", filter=Q(mode=Run.Mode.TIMELINE)),
        timeline_wins=Count("id", filter=Q(mode=Run.Mode.TIMELINE, status=Run.Status.WON)),
        timeline_best=Max("score", filter=Q(mode=Run.Mode.TIMELINE, scope_category__isnull=True,
                                              scope_deck__isnull=True)),
        streak_played=Count("id", filter=Q(mode=Run.Mode.STREAK)),
    )
    plays = DailyPlay.objects.filter(user=user).exclude(status=DailyPlay.Status.PLAYING)
    distribution = {str(n): 0 for n in range(1, daily.ATTEMPTS + 1)} | {"fail": 0}
    for play in plays.only("status", "attempts"):
        distribution[str(play.solved_in) if play.solved_in else "fail"] += 1
    try:
        puzzle = daily_puzzle()
        current, best = daily_streaks(user, puzzle, DailyPlay.objects.filter(user=user, puzzle=puzzle).first())
    except GameConflict:
        current, best = 0, 0
    played = sum(distribution.values())
    return {
        "timeline": {"played": runs["timeline_played"], "wins": runs["timeline_wins"],
                     "best_score": runs["timeline_best"] or 0},
        "streak": {"played": runs["streak_played"], "best": best_streak(user.pk)},
        "daily": {"played": played, "solved": played - distribution["fail"], "current_streak": current,
                  "best_streak": best, "distribution": distribution},
    }


def welcome_coins(user) -> None:
    """Starting jeton, once per account (the first home load)."""
    from .rewards import EARN_WELCOME

    billing.earn(user, EARN_WELCOME, idem_key=f"{EARN_WELCOME}:{user.pk}")
    test_coins(user)


def test_coins(user) -> None:
    """Closed test: a balance below half of LINEUP_TEST_COINS is topped up to it (testers never run out)."""
    from .rewards import EARN_TEST

    full = settings.LINEUP_TEST_COINS
    if settings.LINEUP_CLOSED_TEST and billing.coin_balance(user) < full // 2:
        billing.credit(user, full - billing.coin_balance(user), EARN_TEST)


# ---------------------------------------------------------------- Plus daily gift
def _gift_key(user) -> str:
    from .rewards import EARN_PLUS_DAILY

    return f"{EARN_PLUS_DAILY}:{user.pk}:{daily_date().isoformat()}"


def gift_payload(user) -> dict | None:
    """Plus: today's jeton gift (a new one with the new daily puzzle); None without Plus or when it is set to 0."""
    from .rewards import EARN_PLUS_DAILY

    amount = billing.coin_rate(EARN_PLUS_DAILY)
    if plus_until(user) is None or not amount:
        return None
    return {"amount": amount, "available": not CoinEntry.objects.filter(idem_key=_gift_key(user)).exists()}


def claim_gift(user) -> dict:
    from .rewards import EARN_PLUS_DAILY

    gift = gift_payload(user)
    if gift is None:
        raise GameConflict("Günlük hediye Plus'a özel.", code="plus_required")
    if not gift["available"]:
        raise GameConflict("Bugünkü hediyeni aldın.", code="gift_claimed")
    entry = billing.earn(user, EARN_PLUS_DAILY, idem_key=_gift_key(user))
    return {"amount": entry.amount, "balance": entry.balance_after}


def home_payload(user) -> dict:
    welcome_coins(user)
    runs = Run.objects.filter(user=user, is_challenge=False)
    playing = {mode: None for mode in Run.Mode.values}
    for run in runs.filter(status=Run.Status.PLAYING).order_by("created_at"):
        playing[run.mode] = {"id": str(run.pk), "score": run.score}
    wins = runs.filter(mode=Run.Mode.TIMELINE, status=Run.Status.WON, custom_deck__isnull=True).count()
    return {
        "energy": energy_payload(user),
        "playing": playing,
        "best_streak": best_streak(user.pk),
        "timeline_wins": wins,
        "daily": daily_home(user),
        "plus": plus_payload(user),
        "gift": gift_payload(user),
        "deck_invites": DeckInvite.objects.filter(user=user, status=DeckInvite.Status.PENDING).count(),
        "coins": billing.coin_balance(user),
        "jokers": joker_stock(user.pk),
        "ads_left_today": billing.ads_left_today(user),
    }


def plus_payload(user) -> dict:
    until = plus_until(user)
    return {"active": until is not None, "test": settings.LINEUP_CLOSED_TEST,
            "expires_at": None if until in (None, PLUS_FOREVER) else until.isoformat()}
