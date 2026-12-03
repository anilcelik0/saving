"""
Streak mode: one card is open; guess whether the next card's value is higher or lower. Equal values accept either
guess. A right guess extends the streak, a wrong one stops the run; either way the revealed card becomes the open
card. A stopped run can be continued up to MAX_CONTINUES times (paid / granted elsewhere). The swap joker skips the
hidden card; the deck itself never changes, so a challenge plays the same cards.
"""

from dataclasses import dataclass, replace

from .status import FINISHED, LOST, PLAYING
from .values import Value, compare

HIGHER, LOWER = "higher", "lower"
GUESSES = (HIGHER, LOWER)
MAX_CONTINUES = 3
MAX_JOKERS = 3  # show the answer
MAX_SWAPS = 3
DECK_SIZE = 60


@dataclass(frozen=True)
class StreakState:
    deck: tuple[str, ...]
    next_index: int  # the hidden card
    open_index: int = 0
    score: int = 0
    continues_used: int = 0
    swaps_used: int = 0
    status: str = PLAYING

    @property
    def open(self) -> str:
        return self.deck[self.open_index]

    @property
    def current(self) -> str | None:
        if self.status != PLAYING or self.next_index >= len(self.deck):
            return None
        return self.deck[self.next_index]


@dataclass(frozen=True)
class GuessResult:
    state: StreakState
    card_id: str
    correct: bool
    relation: str  # the hidden card vs the open one: higher / lower / equal


def start(deck: list[str]) -> StreakState:
    if len(deck) < 2:
        raise ValueError("A streak needs at least two cards.")
    return StreakState(deck=tuple(deck), next_index=1)


def relation(hidden: Value, open_: Value) -> str:
    """The hidden card vs the open one: higher / lower / equal."""
    order = compare(hidden, open_)
    return "equal" if order == 0 else (HIGHER if order > 0 else LOWER)


def hint(state: StreakState, values: dict[str, Value]) -> str:
    """Joker: the right answer for the current card (equal = either guess is right). `values` as for guess()."""
    card_id = state.current
    if card_id is None:
        raise ValueError("The run is over.")
    return relation(values[card_id], values[state.open])


def guess(state: StreakState, choice: str, values: dict[str, Value]) -> GuessResult:
    """`values` must hold the open card and the current card."""
    if choice not in GUESSES:
        raise ValueError("Unknown guess.")
    card_id = state.current
    if card_id is None:
        raise ValueError("The run is over.")
    rel = relation(values[card_id], values[state.open])
    correct = rel in ("equal", choice)

    score = state.score + (1 if correct else 0)
    next_index = state.next_index + 1
    if not correct:
        status = LOST
    elif next_index >= len(state.deck):
        status = FINISHED
    else:
        status = PLAYING
    new_state = replace(state, open_index=state.next_index, next_index=next_index, score=score, status=status)
    return GuessResult(state=new_state, card_id=card_id, correct=correct, relation=rel)


def can_continue(state: StreakState) -> bool:
    return state.status == LOST and state.continues_used < MAX_CONTINUES and state.next_index < len(state.deck)


def resume(state: StreakState) -> StreakState:
    """Play on after a mistake; the streak keeps its score."""
    if not can_continue(state):
        raise ValueError("This run cannot be continued.")
    return replace(state, continues_used=state.continues_used + 1, status=PLAYING)


def can_swap(state: StreakState) -> bool:
    """Another hidden card must follow."""
    return state.current is not None and state.swaps_used < MAX_SWAPS and state.next_index + 1 < len(state.deck)


def swap(state: StreakState) -> StreakState:
    """Joker: the next card of the deck instead of the hidden one (which stays unseen)."""
    if not can_swap(state):
        raise ValueError("The card cannot be swapped.")
    return replace(state, next_index=state.next_index + 1, swaps_used=state.swaps_used + 1)
