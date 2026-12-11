"""
Offline pack (decided 2026-12-11): the user's owned decks (bought or free) and, with Plus, the own decks they may play,
with every card's values, so the mobile can play them without a connection.

This is the one deliberate exception to "values never before the move" (CLAUDE.md rule 8): the pack holds only what
the user owns, and offline runs never count (no record, challenge, jeton or energy; the server never hears of them).
"""

import hashlib
import json

from lineup_cards.models import Card

from . import catalog, custom_decks
from .engine.values import sort_key
from .models import CustomDeck
from .services import _play_name, _value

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
