"""
Timeline mode: one card starts the line, each next card is placed into a gap. A card is right when it fits between
its neighbours (ties allowed). The line is full at TARGET cards: 1 start + 8 placed; a 12-card deck leaves 3 spare cards
for the swap joker. A wrong card stops the run (no lives); a continue (MAX_CONTINUES: jeton or rewarded ad) puts it in
its place, where it scores.

Long own decks are played in sections: a full line is cleared and the next section starts with its own open card. The
run is won when the last section is full.
"""

from dataclasses import dataclass, replace

from .status import FINISHED, LOST, PLAYING, WON
from .values import Value, compare

TARGET = 9
MAX_CONTINUES = 3
MAX_JOKERS = 3  # show the place
MAX_SWAPS = 3


def deck_size() -> int:
    """Line + one spare card per swap."""
    return TARGET + MAX_SWAPS


def split_sections(cards: int, limit: int = TARGET) -> tuple[int, ...]:
    """Nearly equal sections of at most `limit` cards (25 -> 9, 8, 8)."""
    count = max(1, -(-cards // limit))
    base, extra = divmod(cards, count)
    return tuple(base + (1 if i < extra else 0) for i in range(count))


@dataclass(frozen=True)
class TimelineState:
    deck: tuple[str, ...]
    line: tuple[str, ...]  # placed cards of the current section, ordered by value
    next_index: int
    sections: tuple[int, ...] = (TARGET,)
    section: int = 0
    score: int = 0  # cards placed, start cards do not count
    status: str = PLAYING
    continues_used: int = 0
    swaps_used: int = 0

    @property
    def target(self) -> int:
        return self.sections[self.section]

    @property
    def goal(self) -> int:
        """Cards to place in the whole run."""
        return sum(self.sections) - len(self.sections)

    @property
    def current(self) -> str | None:
        if self.status != PLAYING or self.next_index >= len(self.deck):
            return None
        return self.deck[self.next_index]

    @property
    def missed(self) -> str | None:
        """The wrongly placed card of a stopped run."""
        return self.deck[self.next_index - 1] if self.status == LOST else None


@dataclass(frozen=True)
class PlaceResult:
    state: TimelineState
    card_id: str
    correct: bool
    valid_slots: tuple[int, ...]


def start(deck: list[str], sections: tuple[int, ...] | None = None) -> TimelineState:
    if len(deck) < 2:
        raise ValueError("A timeline needs at least two cards.")
    if sections is None:
        sections = (min(TARGET, len(deck)),)
    if any(s < 2 for s in sections) or sum(sections) > len(deck):
        raise ValueError("Sections do not fit the deck.")
    return TimelineState(deck=tuple(deck), line=(deck[0],), next_index=1, sections=tuple(sections))


def valid_slots(line_values: list[Value], value: Value) -> tuple[int, ...]:
    """Gap indexes (0 = before the first card, len = after the last) where the value fits; ties give several."""
    slots = []
    for i in range(len(line_values) + 1):
        left = line_values[i - 1] if i > 0 else None
        right = line_values[i] if i < len(line_values) else None
        if (left is None or compare(left, value) <= 0) and (right is None or compare(value, right) <= 0):
            slots.append(i)
    return tuple(slots)


def hint(state: TimelineState, values: dict[str, Value]) -> tuple[int, ...]:
    """Joker: the gaps where the current card fits (several on ties). `values` as for place()."""
    card_id = state.current
    if card_id is None:
        raise ValueError("The run is over.")
    return valid_slots([values[c] for c in state.line], values[card_id])


def _insert(state: TimelineState, card_id: str, slot: int) -> TimelineState:
    """The card joins the line; a full line wins the run or opens the next section."""
    line = state.line[:slot] + (card_id,) + state.line[slot:]
    state = replace(state, line=line, score=state.score + 1, status=PLAYING)
    if len(line) >= state.target:
        if state.section + 1 == len(state.sections):
            return replace(state, status=WON)
        return replace(state, section=state.section + 1, line=(state.deck[state.next_index],),
                       next_index=state.next_index + 1)
    if state.next_index >= len(state.deck):
        return replace(state, status=FINISHED)
    return state


def place(state: TimelineState, slot: int, values: dict[str, Value]) -> PlaceResult:
    """Apply the move for the current card. `values` must hold the line's cards and the current card."""
    card_id = state.current
    if card_id is None:
        raise ValueError("The run is over.")
    slots = valid_slots([values[c] for c in state.line], values[card_id])
    if not 0 <= slot <= len(state.line):
        raise ValueError("Slot out of range.")
    correct = slot in slots
    played = replace(state, next_index=state.next_index + 1)
    new_state = _insert(played, card_id, slot) if correct else replace(played, status=LOST)
    return PlaceResult(state=new_state, card_id=card_id, correct=correct, valid_slots=slots)


def can_continue(state: TimelineState) -> bool:
    return state.status == LOST and state.continues_used < MAX_CONTINUES


def resume(state: TimelineState, values: dict[str, Value]) -> TimelineState:
    """Play on after a mistake: the missed card goes to its place and scores. `values`: the line and the missed card."""
    if not can_continue(state):
        raise ValueError("This run cannot be continued.")
    missed = state.missed
    slot = valid_slots([values[c] for c in state.line], values[missed])[0]
    return _insert(replace(state, continues_used=state.continues_used + 1), missed, slot)


def _left_in_section(state: TimelineState) -> int:
    return state.target - len(state.line)


def spare(state: TimelineState) -> int:
    """Cards of the deck the rest of the run does not need."""
    needed = _left_in_section(state) + sum(state.sections[state.section + 1:])
    return len(state.deck) - state.next_index - needed


def can_swap(state: TimelineState) -> bool:
    return (state.current is not None and state.swaps_used < MAX_SWAPS
            and (spare(state) > 0 or _left_in_section(state) > 1))


def swap(state: TimelineState) -> TimelineState:
    """
    Joker: another card instead of the current one. A spare card replaces it; without spares (own decks) it goes to
    the end of its section.
    """
    if not can_swap(state):
        raise ValueError("The card cannot be swapped.")
    if spare(state) > 0:
        return replace(state, next_index=state.next_index + 1, swaps_used=state.swaps_used + 1)
    i, end = state.next_index, state.next_index + _left_in_section(state)
    deck = state.deck[:i] + state.deck[i + 1:end] + (state.deck[i],) + state.deck[end:]
    return replace(state, deck=deck, swaps_used=state.swaps_used + 1)
