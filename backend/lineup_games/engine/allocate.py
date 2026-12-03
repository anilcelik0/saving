"""
Which cards of a scope go into a run: a tree of categories whose leaves are decks. The wanted number is split evenly
over the branches of every level (then over decks); remainders go to seeded random branches, a branch without enough
cards passes its share on. A subject (the same person / thing on several cards) comes at most once.
"""

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class PoolCard:
    id: str
    subject: str = ""  # empty = the card stands for itself


@dataclass(frozen=True)
class Node:
    """A category (children) or a deck (cards)."""

    key: str
    children: tuple["Node", ...] = ()
    cards: tuple[PoolCard, ...] = ()

    @property
    def size(self) -> int:
        return len(self.cards) + sum(c.size for c in self.children)


def all_cards(node: Node) -> list[PoolCard]:
    found = list(node.cards)
    for child in node.children:
        found.extend(all_cards(child))
    return found


def shares(wanted: int, capacities: list[int]) -> list[int]:
    """Even split over branches given in (already shuffled) order; full branches pass their share on."""
    result = [0] * len(capacities)
    left = min(wanted, sum(capacities))
    while left:
        active = [i for i, cap in enumerate(capacities) if result[i] < cap]
        base, extra = divmod(left, len(active))
        for position, i in enumerate(active):
            take = min(base + (1 if position < extra else 0), capacities[i] - result[i])
            result[i] += take
            left -= take
    return result


def _take(cards: list[PoolCard], wanted: int, used: set[str]) -> list[str]:
    """The first cards whose subject has not come yet; their subjects become used."""
    picked = []
    for card in cards:
        if len(picked) == wanted:
            break
        if card.subject:
            if card.subject in used:
                continue
            used.add(card.subject)
        picked.append(card.id)
    return picked


def _shuffled(rng: random.Random, items, key) -> list:
    items = sorted(items, key=key)  # order-independent of the caller
    rng.shuffle(items)
    return items


def _pick(rng: random.Random, node: Node, wanted: int, used: set[str]) -> list[str]:
    if node.cards:
        return _take(_shuffled(rng, node.cards, lambda c: c.id), wanted, used)
    picked = []
    children = _shuffled(rng, node.children, lambda c: c.key)
    for child, share in zip(children, shares(wanted, [c.size for c in children])):
        if share:
            picked.extend(_pick(rng, child, share, used))
    return picked


def allocate(seed: str, root: Node, wanted: int) -> list[str]:
    """Card ids in play order; shorter than wanted only when the scope has too few different cards."""
    rng = random.Random(seed)
    used: set[str] = set()
    picked = _pick(rng, root, wanted, used)
    if len(picked) < wanted:  # repeated subjects left a hole: fill it from the rest of the scope
        have = set(picked)
        rest = _shuffled(rng, [c for c in all_cards(root) if c.id not in have], lambda c: c.id)
        picked.extend(_take(rest, wanted - len(picked), used))
    rng.shuffle(picked)
    return picked


def shuffle(seed: str, root: Node, limit: int) -> list[str]:
    """Streak: every card of the scope in seeded random order (a subject once), at most `limit`."""
    return _take(_shuffled(random.Random(seed), all_cards(root), lambda c: c.id), limit, set())
