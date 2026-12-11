"""
Offline pack (decided 2026-12-11): the user's owned decks (bought or free) and, with Plus, the own decks they may play,
with every card's values, so the mobile can play them without a connection.

This is the one deliberate exception to "values never before the move" (CLAUDE.md rule 8): the pack holds only what
the user owns. Offline runs cost no energy; jeton can be spent (jokers, continue) but not earned. The phone keeps each
run as its dealt cards + a list of events and uploads it when it is over and a connection is there (`upload`): the
server checks the cards are the user's, replays the events with the engine, takes the jeton once and stores a normal
run, so records and challenges work as for an online run.
"""

import hashlib
import json

from django.db import transaction
from django.utils import timezone

from billing import services as billing
from lineup_cards.models import Card

from . import catalog, custom_decks, rewards, services
from .engine import streak, timeline
from .engine.values import sort_key
from .errors import GameConflict
from .models import CustomDeck, Move, Run
from .services import MAX_JOKERS, MAX_ELAPSED_MS, _dealt, _play_name, _value, _values, can_continue, run_finished

PACK_VERSION = 1  # bump when the shape changes


def _value_row(row) -> dict:
    value = _value(row)
    data = {"v": row.display(), "s": sort_key(value)}
    if value.is_date:
        data.update({"y": value.year, "m": value.month, "d": value.day})
    else:
        data["n"] = f"{value.number.normalize():f}"
    return data


def _catalog_part(user) -> tuple[list, list, dict]:
    cat = catalog.load()
    owned = catalog.owned_ids(user, cat.decks)
    decks = [d for d in cat.decks if d.pk in owned]
    cards = (Card.objects.filter(deck__in=decks, status=Card.Status.APPROVED)
             .select_related("card_type").prefetch_related("card_type__fields", "values__attribute"))
    by_deck = {}
    for card in cards:
        by_deck.setdefault(card.deck_id, []).append(card)

    attributes, deck_rows, play = {}, [], {}
    for deck in decks:
        usable = cat.attributes[deck.pk]
        for key, a in usable.items():
            attributes[key] = {"name": a.name, "unit": a.unit, "lower_label": a.lower_label,
                               "higher_label": a.higher_label, "type": a.value_type}
        category = cat.play_category(deck)
        path = cat.path(deck)
        play[category.slug] = {"slug": category.slug, "name": _play_name(category),
                               "main": path[0].name}
        rows = []
        for card in by_deck.get(deck.pk, []):
            labels = {f.key: f.label for f in card.card_type.fields.all()}
            rows.append({
                "id": str(card.pk), "title": card.title, "subtitle": card.subtitle, "emoji": card.card_type.emoji,
                "type": card.card_type.name, "subject": card.subject_key,
                "details": [f"{labels[k]}: {v}" for k, v in (card.extra or {}).items() if k in labels],
                "values": {v.attribute.key: _value_row(v) for v in card.values.all() if v.attribute.key in usable},
            })
        deck_rows.append({"slug": deck.slug, "name": deck.name, "play_category": category.slug,
                          "attributes": sorted(usable), "cards": rows})
    return deck_rows, list(play.values()), attributes


def _own_part(user) -> list:
    if not custom_decks._plus(user):
        return []
    decks = (CustomDeck.objects.filter(custom_decks.accessible(user), is_hidden=False).distinct()
             .select_related("owner").prefetch_related("cards"))
    found = []
    for deck in decks:
        cards = list(deck.cards.all())
        if len(cards) < custom_decks.MIN_CARDS:
            continue
        for card in cards:
            card.deck = deck  # display() reads the unit
        found.append({
            "id": str(deck.pk), "name": deck.name, "mine": deck.owner_id == user.pk,
            "attribute": {"name": deck.attribute_name, "unit": deck.unit, "lower_label": deck.lower_label,
                          "higher_label": deck.higher_label, "type": deck.value_type},
            "cards": [{"id": str(c.pk), "title": c.title, "subtitle": c.subtitle, "value": _value_row(c)}
                      for c in cards],
        })
    return found


def pack(user) -> dict:
    decks, play_categories, attributes = _catalog_part(user)
    data = {"format": PACK_VERSION, "decks": decks, "play_categories": play_categories, "attributes": attributes,
            "own_decks": _own_part(user)}
    data["version"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]
    return data


# ---------------------------------------------------------------- state sent with every pack answer
SPENDS = {"joker": rewards.SPEND_JOKER, "swap": rewards.SPEND_SWAP, "continue": rewards.SPEND_CONTINUE}


def state(user) -> dict:
    """Changes often, so outside the pack version: jeton balance, offline spend prices, records per play category."""
    bests = catalog._bests(user)
    slugs = {c.pk: c.slug for c in catalog.load().categories.values()}
    return {
        "coins": billing.coin_balance(user),
        "jokers": services.joker_stock(user.pk),
        "prices": {name: billing.coin_rate(key) for name, key in SPENDS.items()},
        "records": {slugs[pk]: modes for pk, modes in bests.items() if pk in slugs},
    }


# ---------------------------------------------------------------- upload
MAX_EVENTS = 400


def _invalid(detail: str = "Çevrimdışı tur doğrulanamadı.") -> GameConflict:
    return GameConflict(detail, code="offline_invalid")


def _catalog_run(user, mode: str, data: dict, ids: list[str]) -> Run:
    """A play category run on the user's owned decks: every card must be in one of them and have the attribute."""
    cat = catalog.load()
    slug = str(data.get("play_category") or "")
    decks = [d for d in cat.decks if cat.play_category(d).slug == slug]
    owned = catalog.owned_ids(user, decks)
    decks = [d for d in decks if d.pk in owned]
    attribute = cat.common_attributes(decks).get(str(data.get("attribute") or ""))
    if not decks or attribute is None:
        raise _invalid("Bu destelerin sahibi değilsin.")
    limit = timeline.deck_size() if mode == Run.Mode.TIMELINE else streak.DECK_SIZE
    found = Card.objects.filter(pk__in=ids, deck__in=decks, status=Card.Status.APPROVED).count()
    if len(ids) > limit or found != len(ids):
        raise _invalid()
    category = cat.play_category(decks[0])
    random = bool(data.get("random"))
    return Run(user=user, mode=mode, attribute=attribute, play_category=category,
               scope_category=None if random else category, scope_random=random, random_owned=random)


def _custom_run(user, mode: str, data: dict, ids: list[str]) -> Run:
    deck = custom_decks.playable(user, data.get("custom_deck"))
    cards = {str(pk) for pk in deck.cards.values_list("pk", flat=True)}
    if not set(ids) <= cards or len(ids) > custom_decks.MAX_CARDS:
        raise _invalid("Deste değişmiş; bu tur kaydedilemedi.")
    return Run(user=user, mode=mode, custom_deck=deck)


def _ms(event: dict) -> int:
    ms = event.get("ms")
    return min(max(ms, 0), MAX_ELAPSED_MS) if isinstance(ms, int) else 0


def _charge(user, run: Run, name: str, number: int) -> None:
    """
    Always charged: a held joker first, else jeton. The phone allowed the spend from the balance it knew; if that has
    gone since, the balance goes below zero, which blocks spending until jeton is earned (no free jokers from a stale
    balance).
    """
    if name in services.JOKER_KINDS and services.take_joker(user, name):
        return
    key = SPENDS[name]
    price = billing.coin_rate(key)
    if price > 0:
        billing.credit(user, -price, key, ref=str(run.pk), idem_key=f"offline:{run.pk}:{number}")


def _replay(user, run: Run, events: list, values: dict) -> None:
    """Every event of the phone through the engine, in order; anything the engine would refuse rejects the run."""
    moves, number = [], 0
    for i, event in enumerate(events):
        kind = event.get("t") if isinstance(event, dict) else None
        playing = run.status == Run.Status.PLAYING
        if kind in ("place", "guess"):
            if not playing:
                raise _invalid()
            number += 1
            move = Move(run=run, number=number, used_joker=run.joker_at == run.next_index,
                        elapsed_ms=_ms(event))
            if kind == "guess" and run.mode == Run.Mode.STREAK and event.get("g") in streak.GUESSES:
                result = streak.guess(run.streak_state(), event["g"], values)
                move.guess = event["g"]
                run.set_streak_state(result.state)
            elif kind == "place" and run.mode == Run.Mode.TIMELINE and isinstance(event.get("slot"), int):
                state = run.timeline_state()
                if not 0 <= event["slot"] <= len(state.line):
                    raise _invalid()
                result = timeline.place(state, event["slot"], values)
                move.slot = event["slot"]
                run.set_timeline_state(result.state)
            else:
                raise _invalid()
            if run.custom_deck_id:
                move.custom_card_id = result.card_id
            else:
                move.card_id = result.card_id
            move.correct = result.correct
            moves.append(move)
        elif kind == "joker":
            if not playing or run.joker_at == run.next_index or run.jokers_used >= MAX_JOKERS[run.mode]:
                raise _invalid()
            run.joker_at, run.jokers_used = run.next_index, run.jokers_used + 1
            _charge(user, run, "joker", i)
        elif kind == "swap":
            engine = streak if run.mode == Run.Mode.STREAK else timeline
            state = run.streak_state() if run.mode == Run.Mode.STREAK else run.timeline_state()
            if not playing or not engine.can_swap(state):
                raise _invalid()
            new = engine.swap(state)
            run.set_streak_state(new) if run.mode == Run.Mode.STREAK else run.set_timeline_state(new)
            run.joker_at = None
            _charge(user, run, "swap", i)
        elif kind == "continue":
            if not can_continue(run):
                raise _invalid()
            if run.mode == Run.Mode.STREAK:
                run.set_streak_state(streak.resume(run.streak_state()))
            else:
                run.set_timeline_state(timeline.resume(run.timeline_state(), values))
            _charge(user, run, "continue", i)
        elif kind == "give_up":
            if not can_continue(run):
                raise _invalid()
            run.given_up = True
        else:
            raise _invalid()
    Move.objects.bulk_create(moves)


@transaction.atomic
def upload(user, data: dict) -> Run:
    """A run played offline (idempotent on its phone id): checked, replayed and stored like an online run."""
    offline_id = str(data.get("id") or "")
    if not offline_id.startswith("off-") or len(offline_id) > 40:
        raise _invalid()
    done = Run.objects.filter(user=user, offline_id=offline_id).first()
    if done is not None:
        return done
    mode, ids, events = data.get("mode"), data.get("deck"), data.get("events")
    if (mode not in Run.Mode.values or not isinstance(ids, list) or not isinstance(events, list)
            or len(events) > MAX_EVENTS):
        raise _invalid()
    ids = [str(i) for i in ids]
    if len(set(ids)) != len(ids) or len(ids) < 2:
        raise _invalid()
    run = (_custom_run if data.get("custom_deck") else _catalog_run)(user, mode, data, ids)
    run.seed, run.offline_id = "offline", offline_id
    _dealt(run, ids, timeline.split_sections(len(ids)) if run.custom_deck_id else None)
    values = _values(run.source, ids)
    run.save()
    try:
        _replay(user, run, events, values)
    except ValueError:
        raise _invalid() from None
    now = timezone.now()
    if run.status == Run.Status.PLAYING:
        run.status = Run.Status.ABANDONED
    run.dealt_at, run.finished_at = None, now
    run.save()
    if not can_continue(run):
        run_finished.send(sender=Run, run=run)
    return run
