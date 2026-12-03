"""
The daily puzzle's cards: the same seed and the same candidate pool always give the same deck. (Runs take their cards
from 12-card decks: allocate.py.)
"""

import random
from dataclasses import dataclass

from .values import Value, compare, gap


@dataclass(frozen=True)
class DeckCard:
    """What the generator needs to know about a card for one compared attribute."""

    id: str
    value: Value
    popularity: int = 50


@dataclass(frozen=True)
class DeckParams:
    """
    min_gap: years between any two dates, or relative difference for numbers (0.2 = 20%). When the pool is too small
    for the gap, it is halved until the deck is full (down to 0).
    """

    size: int
    min_popularity: int = 0
    min_gap: float = 0


# known cards, no near-ties
DAILY_POPULARITY = 40
DAILY_DATE_GAP = 4
DAILY_NUMBER_GAP = 0.12


def generate(seed: str, candidates: list[DeckCard], params: DeckParams) -> list[str]:
    """Card ids in play order. Shorter than params.size only when the pool is too small."""
    rng = random.Random(seed)
    pool = sorted((c for c in candidates if c.popularity >= params.min_popularity), key=lambda c: c.id)
    rng.shuffle(pool)
    min_gap = params.min_gap
    while True:
        picked: list[DeckCard] = []
        for card in pool:
            if all(gap(card.value, other.value) >= min_gap for other in picked):
                picked.append(card)
                if len(picked) == params.size:
                    return [c.id for c in picked]
        if min_gap <= 0:
            return [c.id for c in picked]
        # relax: halve three times (4 -> 2 -> 1 -> 0.5 years), then no gap at all
        min_gap = min_gap / 2 if min_gap / 2 >= params.min_gap / 8 else 0


def daily_deck(seed: str, candidates: list[DeckCard], size: int, is_date: bool) -> list[str]:
    """
    The daily puzzle's cards in the order they are shown. Known cards with a gap (no near-ties), else the whole pool.
    The shown order is never already sorted, so there is always something to do.
    """
    min_gap = DAILY_DATE_GAP if is_date else DAILY_NUMBER_GAP
    deck = generate(seed, candidates, DeckParams(size, DAILY_POPULARITY, min_gap))
    if len(deck) < size:
        deck = generate(seed, candidates, DeckParams(size))
    values = {c.id: c.value for c in candidates}
    if len(deck) > 1 and all(compare(values[a], values[b]) <= 0 for a, b in zip(deck, deck[1:])):
        deck = deck[1:] + deck[:1]  # rotating a sorted run of distinct values unsorts it
    return deck
