"""Unit tests of the pure-Python engine (no database). Run: python manage.py test lineup_games"""

from datetime import datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from lineup_games.engine import allocate, daily, decks, energy, streak, timeline
from lineup_games.engine.allocate import Node, PoolCard
from lineup_games.engine.decks import DeckCard, DeckParams
from lineup_games.engine.values import Value, compare, gap, sort_key


def year(y, m=None, d=None):
    return Value(year=y, month=m, day=d)


def num(n):
    return Value(number=Decimal(n))


class CompareTests(TestCase):
    def test_dates_order(self):
        self.assertEqual(compare(year(1453), year(1923)), -1)
        self.assertEqual(compare(year(1923), year(1453)), 1)

    def test_bc_before_ad(self):
        self.assertEqual(compare(year(-1200), year(1)), -1)
        self.assertEqual(compare(year(-1200), year(-500)), -1)

    def test_coarser_precision_tie(self):
        self.assertEqual(compare(year(2001), year(2001, 5, 3)), 0)
        self.assertEqual(compare(year(2001, 5), year(2001, 5, 30)), 0)

    def test_same_precision_decides(self):
        self.assertEqual(compare(year(2001, 5), year(2001, 6, 2)), -1)
        self.assertEqual(compare(year(1453, 5, 29), year(1453, 5, 30)), -1)
        self.assertEqual(compare(year(1999, 8, 17), year(1999, 8, 17)), 0)

    def test_numbers(self):
        self.assertEqual(compare(num("4479525"), num("15840900")), -1)
        self.assertEqual(compare(num("10.5"), num("10.50")), 0)

    def test_date_vs_number_rejected(self):
        with self.assertRaises(ValueError):
            compare(year(2000), num("2000"))

    def test_sort_key_follows_compare(self):
        values = [year(-500, 3), year(-500), year(1453, 5, 29), year(1453), year(1923, 10, 29), year(1)]
        ordered = sorted(values, key=sort_key)
        self.assertEqual(ordered, [year(-500), year(-500, 3), year(1), year(1453), year(1453, 5, 29), year(1923, 10, 29)])
        self.assertLess(sort_key(num("-3.5")), sort_key(num("2")))
        self.assertEqual(sort_key(num("10.50")), 10.5)

    def test_gap(self):
        self.assertEqual(gap(year(1950), year(1999, 3)), 49)
        self.assertAlmostEqual(gap(num("80"), num("100")), 0.2)
        self.assertEqual(gap(num("0"), num("0")), 0.0)


def pool(count=30, start=1900, step=5, **kw):
    return [DeckCard(id=f"c{i:02d}", value=year(start + i * step), **kw) for i in range(count)]


class DeckTests(TestCase):
    def test_same_seed_same_deck(self):
        params = DeckParams(size=13)
        self.assertEqual(decks.generate("abc", pool(), params), decks.generate("abc", pool(), params))

    def test_candidate_order_does_not_matter(self):
        params = DeckParams(size=13)
        self.assertEqual(decks.generate("abc", pool(), params), decks.generate("abc", list(reversed(pool())), params))

    def test_different_seed_different_deck(self):
        params = DeckParams(size=13)
        self.assertNotEqual(decks.generate("abc", pool(), params), decks.generate("xyz", pool(), params))

    def test_size_and_unique(self):
        deck = decks.generate("s", pool(), DeckParams(size=13))
        self.assertEqual(len(deck), 13)
        self.assertEqual(len(set(deck)), 13)

    def test_small_pool_gives_short_deck(self):
        self.assertEqual(len(decks.generate("s", pool(count=5), DeckParams(size=13))), 5)

    def test_min_gap_respected_when_possible(self):
        cards = pool(count=200, step=1)  # 1900..2099: plenty of room for 10 cards 5 years apart
        deck = decks.generate("s", cards, DeckParams(size=10, min_gap=5))
        years = sorted(int(c[1:]) + 1900 for c in deck)
        self.assertTrue(all(b - a >= 5 for a, b in zip(years, years[1:])), years)

    def test_gap_relaxed_when_pool_too_small(self):
        cards = pool(count=13, step=1)  # 13 consecutive years: a 15-year gap cannot hold 13 cards
        self.assertEqual(len(decks.generate("s", cards, DeckParams(size=13, min_gap=15))), 13)

    def test_popularity_filter(self):
        cards = [DeckCard(id=f"c{i}", value=year(1900 + i), popularity=10 if i % 2 else 90) for i in range(20)]
        deck = decks.generate("s", cards, DeckParams(size=20, min_popularity=60))
        self.assertEqual(len(deck), 10)
        self.assertTrue(all(int(c[1:]) % 2 == 0 for c in deck))


def deck_node(key, cards=12, subjects=None):
    return Node(key, cards=tuple(PoolCard(f"{key}:{i:02d}", (subjects or {}).get(i, "")) for i in range(cards)))


def per_deck(ids):
    counts = {}
    for i in ids:
        counts[i.split(":")[0]] = counts.get(i.split(":")[0], 0) + 1
    return counts


class AllocateTests(TestCase):
    def test_single_deck_gives_all_its_cards(self):
        ids = allocate.allocate("s", deck_node("a"), 12)
        self.assertEqual(sorted(ids), [f"a:{i:02d}" for i in range(12)])

    def test_two_and_four_decks(self):
        gs = Node("gs", (deck_node("gs1"), deck_node("gs2")))
        fb = Node("fb", (deck_node("fb1"), deck_node("fb2")))
        self.assertEqual(per_deck(allocate.allocate("s", gs, 12)), {"gs1": 6, "gs2": 6})
        football = Node("futbol", (gs, fb))
        self.assertEqual(per_deck(allocate.allocate("s", football, 12)), {"gs1": 3, "gs2": 3, "fb1": 3, "fb2": 3})

    def test_branches_first_then_decks(self):
        root = Node("r", (Node("gs", tuple(deck_node(f"gs{i}") for i in range(5))), Node("fb", (deck_node("fb1"),))))
        counts = per_deck(allocate.allocate("s", root, 12))
        self.assertEqual(counts["fb1"], 6)
        self.assertEqual(sum(v for k, v in counts.items() if k.startswith("gs")), 6)

    def test_five_decks_remainder_is_random(self):
        root = Node("r", tuple(deck_node(f"d{i}") for i in range(5)))
        seen = set()
        for seed in range(30):
            counts = per_deck(allocate.allocate(str(seed), root, 12))
            self.assertEqual(sorted(counts.values()), [2, 2, 2, 3, 3])
            seen.add(tuple(sorted(k for k, v in counts.items() if v == 3)))
        self.assertGreater(len(seen), 3)

    def test_more_decks_than_cards(self):
        root = Node("r", tuple(deck_node(f"d{i:02d}") for i in range(13)))
        counts = per_deck(allocate.allocate("s", root, 12))
        self.assertEqual(sorted(counts.values()), [1] * 12)

    def test_small_branch_passes_its_share_on(self):
        root = Node("r", (deck_node("a", 2), deck_node("b")))
        self.assertEqual(per_deck(allocate.allocate("s", root, 12)), {"a": 2, "b": 10})
        self.assertEqual(allocate.shares(12, [1, 1, 20]), [1, 1, 10])
        self.assertEqual(allocate.shares(12, [2, 3]), [2, 3])

    def test_same_seed_same_cards_any_order(self):
        a, b = deck_node("a"), deck_node("b")
        self.assertEqual(allocate.allocate("s", Node("r", (a, b)), 12), allocate.allocate("s", Node("r", (b, a)), 12))
        self.assertNotEqual(allocate.allocate("s", Node("r", (a, b)), 12),
                            allocate.allocate("t", Node("r", (a, b)), 12))

    def test_a_subject_comes_once(self):
        a = deck_node("a", subjects={i: f"p{i}" for i in range(12)})
        b = deck_node("b", subjects={i: f"p{i}" for i in range(6)})  # the same six people
        subject = {c.id: c.subject for c in (*a.cards, *b.cards)}
        for seed in range(40):
            ids = allocate.allocate(str(seed), Node("r", (a, b)), 12)
            names = [subject[i] for i in ids if subject[i]]
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(len(ids), 12)

    def test_too_few_different_cards(self):
        a = deck_node("a", 4, {0: "x", 1: "x"})
        self.assertEqual(len(allocate.allocate("s", a, 12)), 3)
        self.assertEqual(allocate.allocate("s", Node("empty"), 12), [])

    def test_shuffle_takes_the_whole_scope(self):
        root = Node("r", (deck_node("a", subjects={0: "x"}), deck_node("b", subjects={0: "x"})))
        ids = allocate.shuffle("s", root, 60)
        self.assertEqual(len(ids), 23)
        self.assertEqual(ids, allocate.shuffle("s", root, 60))
        self.assertEqual(len(allocate.shuffle("s", root, 5)), 5)


class ValidSlotsTests(TestCase):
    line = [year(1900), year(1950), year(2000)]

    def test_single_slot(self):
        self.assertEqual(timeline.valid_slots(self.line, year(1920)), (1,))
        self.assertEqual(timeline.valid_slots(self.line, year(1800)), (0,))
        self.assertEqual(timeline.valid_slots(self.line, year(2020)), (3,))

    def test_tie_gives_both_sides(self):
        self.assertEqual(timeline.valid_slots(self.line, year(1950)), (1, 2))
        self.assertEqual(timeline.valid_slots(self.line, year(1950, 6, 1)), (1, 2))  # year-only neighbour

    def test_precision_tie_with_neighbours(self):
        line = [year(2001, 1, 5), year(2001, 12, 30)]
        self.assertEqual(timeline.valid_slots(line, year(2001)), (0, 1, 2))


def make_values(deck_years):
    return {f"c{i}": year(y) for i, y in enumerate(deck_years)}


class TimelineTests(TestCase):
    def setUp(self):
        # c0 starts the line (1950); then 1900, 2000, 1925, 1975 ...
        self.years = [1950, 1900, 2000, 1925, 1975, 1960, 1910, 1990, 1930, 1940, 1980, 1995, 1905]
        self.values = make_values(self.years)
        self.state = timeline.start([f"c{i}" for i in range(len(self.years))])

    def correct_slot(self, state):
        return timeline.valid_slots([self.values[c] for c in state.line], self.values[state.current])[0]

    def wrong_slot(self, state):
        slots = timeline.valid_slots([self.values[c] for c in state.line], self.values[state.current])
        return next(i for i in range(len(state.line) + 1) if i not in slots)

    def test_start(self):
        self.assertEqual(self.state.line, ("c0",))
        self.assertEqual(self.state.current, "c1")
        self.assertEqual((self.state.score, self.state.status), (0, timeline.PLAYING))
        self.assertEqual((self.state.target, self.state.goal), (9, 8))

    def test_hint_lists_the_valid_slots(self):
        self.assertEqual(timeline.hint(self.state, self.values), (0,))  # 1900 before 1950
        state = timeline.place(self.state, 0, self.values).state  # line 1900, 1950
        slots = timeline.hint(state, self.values)  # 2000 after 1950
        self.assertEqual(slots, (2,))
        self.assertTrue(timeline.place(state, slots[0], self.values).correct)

    def test_hint_on_a_tie_gives_every_valid_slot(self):
        values = {"a": year(1950), "b": year(1950), "c": year(1950)}
        state = timeline.place(timeline.start(["a", "b", "c"]), 0, values).state  # line b, a (both 1950)
        self.assertEqual(timeline.hint(state, values), (0, 1, 2))

    def test_hint_after_the_run(self):
        state = timeline.start(["c0", "c1"])
        over = timeline.place(state, 0, self.values).state
        with self.assertRaises(ValueError):
            timeline.hint(over, self.values)

    def test_correct_move_inserts_in_order(self):
        result = timeline.place(self.state, 0, self.values)  # 1900 before 1950
        self.assertTrue(result.correct)
        self.assertEqual(result.state.line, ("c1", "c0"))
        self.assertEqual(result.state.score, 1)
        self.assertEqual(result.state.current, "c2")

    def lose(self, state):
        while state.status == timeline.PLAYING:
            state = timeline.place(state, self.wrong_slot(state), self.values).state
        return state

    def resume(self, state):
        return timeline.resume(state, self.values)

    def test_continue_places_the_missed_card_and_scores(self):
        state = timeline.place(self.state, 1, self.values).state  # 1900 after 1950: wrong
        self.assertEqual((state.missed, state.score, state.line), ("c1", 0, ("c0",)))
        state = self.resume(state)
        self.assertEqual((state.line, state.score, state.status, state.continues_used),
                         (("c1", "c0"), 1, timeline.PLAYING, 1))
        self.assertEqual(state.current, "c2")

    def test_continue_three_times(self):
        state = self.state
        for used in range(1, timeline.MAX_CONTINUES + 1):
            state = self.lose(state)
            self.assertTrue(timeline.can_continue(state))
            state = self.resume(state)
            self.assertEqual((state.status, state.continues_used, state.score), (timeline.PLAYING, used, used))
        state = self.lose(state)
        self.assertFalse(timeline.can_continue(state))
        with self.assertRaises(ValueError):
            self.resume(state)

    def test_continue_with_the_last_card_wins(self):
        state = self.state
        while len(state.line) < timeline.TARGET - 1:
            state = timeline.place(state, self.correct_slot(state), self.values).state
        state = self.resume(self.lose(state))
        self.assertEqual((state.status, state.score, len(state.line)), (timeline.WON, 8, 9))

    def test_no_continue_unless_stopped_by_a_mistake(self):
        self.assertFalse(timeline.can_continue(self.state))
        values = make_values([1950, 1900])
        done = timeline.place(timeline.start(["c0", "c1"]), 0, values).state
        self.assertEqual(done.status, timeline.WON)  # a two-card line
        self.assertFalse(timeline.can_continue(done))

    def test_twelve_cards_last_for_three_swaps_and_three_mistakes(self):
        state = timeline.start(list(self.values)[:timeline.deck_size()])
        for _ in range(timeline.MAX_SWAPS):
            before = state.current
            state = timeline.swap(state)
            self.assertNotEqual(state.current, before)
        self.assertFalse(timeline.can_swap(state))
        with self.assertRaises(ValueError):
            timeline.swap(state)
        for _ in range(timeline.MAX_CONTINUES):
            state = self.resume(self.lose(state))
        while state.status == timeline.PLAYING:
            state = timeline.place(state, self.correct_slot(state), self.values).state
        self.assertEqual((state.status, state.next_index, state.score), (timeline.WON, 12, 8))

    def test_swap_without_spare_cards_moves_the_card_to_the_section_end(self):
        deck = list(self.values)[:9]
        state = timeline.start(deck)
        self.assertEqual(timeline.spare(state), 0)
        swapped = timeline.swap(state)
        self.assertEqual((swapped.current, swapped.deck[-1], swapped.next_index), ("c2", "c1", 1))
        self.assertEqual(sorted(swapped.deck), sorted(deck))
        two = timeline.start(["c0", "c1"])
        self.assertFalse(timeline.can_swap(two))  # nothing to swap with
        with self.assertRaises(ValueError):
            timeline.swap(two)

    def test_split_sections(self):
        self.assertEqual(timeline.split_sections(25), (9, 8, 8))
        self.assertEqual(timeline.split_sections(9), (9,))
        self.assertEqual(timeline.split_sections(10), (5, 5))
        self.assertEqual(timeline.split_sections(4), (4,))
        for n in range(4, 201):
            sections = timeline.split_sections(n)
            self.assertEqual(sum(sections), n)
            self.assertTrue(all(2 <= x <= 9 for x in sections))

    def test_sections(self):
        values = make_values(range(1900, 1925))
        state = timeline.start(list(values), timeline.split_sections(25))
        self.assertEqual(state.goal, 22)
        seen = [state.section]
        while state.status == timeline.PLAYING:
            line = [values[c] for c in state.line]
            state = timeline.place(state, timeline.valid_slots(line, values[state.current])[0], values).state
            if state.section != seen[-1]:
                seen.append(state.section)
                self.assertEqual(len(state.line), 1)
        self.assertEqual((seen, state.status, state.score, state.next_index), ([0, 1, 2], timeline.WON, 22, 25))

    def test_swap_stays_inside_its_section(self):
        values = make_values(range(1900, 1925))
        state = timeline.swap(timeline.start(list(values), (9, 8, 8)))
        self.assertEqual(state.deck[8], "c1")
        self.assertEqual(state.deck[9:], tuple(values)[9:])

    def test_sections_must_fit(self):
        for bad in ((9, 8), (1, 2)):
            with self.assertRaises(ValueError):
                timeline.start(["a", "b", "c"], bad)

    def test_wrong_move_stops_and_discards(self):
        result = timeline.place(self.state, 1, self.values)  # 1900 after 1950: wrong
        self.assertFalse(result.correct)
        self.assertEqual(result.valid_slots, (0,))
        self.assertEqual((result.state.line, result.state.status), (("c0",), timeline.LOST))
        self.assertIsNone(result.state.current)
        with self.assertRaises(ValueError):
            timeline.place(result.state, 0, self.values)

    def test_slot_out_of_range(self):
        with self.assertRaises(ValueError):
            timeline.place(self.state, 5, self.values)

    def test_win_at_target(self):
        state = self.state
        while state.status == timeline.PLAYING:
            state = timeline.place(state, self.correct_slot(state), self.values).state
        self.assertEqual(state.status, timeline.WON)
        self.assertEqual(len(state.line), timeline.TARGET)
        line_years = [self.values[c].year for c in state.line]
        self.assertEqual(line_years, sorted(line_years))

    def test_tie_accepted_on_either_side(self):
        values = {"a": year(1999), "b": year(1999, 8, 17), "c": year(1999)}
        left = timeline.place(timeline.start(["a", "b", "c"]), 0, values)
        right = timeline.place(timeline.start(["a", "b", "c"]), 1, values)
        self.assertTrue(left.correct and right.correct)

    def test_needs_two_cards(self):
        with self.assertRaises(ValueError):
            timeline.start(["only"])

    def test_deck_size(self):
        self.assertEqual(timeline.deck_size(), 12)


class StreakTests(TestCase):
    def setUp(self):
        self.values = make_values([1950, 1900, 2000, 2000, 1800])
        self.state = streak.start(["c0", "c1", "c2", "c3", "c4"])

    def test_start(self):
        self.assertEqual((self.state.open, self.state.current), ("c0", "c1"))
        self.assertEqual((self.state.score, self.state.status), (0, streak.PLAYING))

    def test_right_guess_extends_and_moves_on(self):
        result = streak.guess(self.state, streak.LOWER, self.values)  # 1900 < 1950
        self.assertTrue(result.correct)
        self.assertEqual(result.relation, streak.LOWER)
        self.assertEqual((result.state.score, result.state.open, result.state.current), (1, "c1", "c2"))

    def test_wrong_guess_stops_the_run(self):
        result = streak.guess(self.state, streak.HIGHER, self.values)
        self.assertFalse(result.correct)
        self.assertEqual((result.state.status, result.state.score), (streak.LOST, 0))
        self.assertIsNone(result.state.current)
        with self.assertRaises(ValueError):
            streak.guess(result.state, streak.LOWER, self.values)

    def test_equal_values_accept_either_guess(self):
        state = streak.guess(self.state, streak.LOWER, self.values).state
        state = streak.guess(state, streak.HIGHER, self.values).state  # 2000 after 1900
        for choice in streak.GUESSES:
            result = streak.guess(state, choice, self.values)  # 2000 after 2000
            self.assertTrue(result.correct)
            self.assertEqual(result.relation, "equal")

    def test_precision_tie(self):
        values = {"a": year(2001, 5, 3), "b": year(2001)}
        state = streak.start(["a", "b"])
        self.assertTrue(streak.guess(state, streak.LOWER, values).correct)
        self.assertTrue(streak.guess(state, streak.HIGHER, values).correct)

    def test_deck_runs_out(self):
        state = self.state
        for choice in (streak.LOWER, streak.HIGHER, streak.HIGHER, streak.LOWER):
            state = streak.guess(state, choice, self.values).state
        self.assertEqual((state.status, state.score), (streak.FINISHED, 4))

    def test_unknown_guess(self):
        with self.assertRaises(ValueError):
            streak.guess(self.state, "same", self.values)

    def test_continue_three_times(self):
        values = make_values([1950, 1900, 1800, 1700, 1600, 1500])  # always lower
        state = streak.start([f"c{i}" for i in range(6)])
        for used in range(1, streak.MAX_CONTINUES + 1):
            lost = streak.guess(state, streak.HIGHER, values).state
            self.assertTrue(streak.can_continue(lost))
            state = streak.resume(lost)
            self.assertEqual((state.status, state.continues_used, state.score), (streak.PLAYING, used, 0))
            self.assertEqual(state.current, f"c{used + 1}")
        lost = streak.guess(state, streak.HIGHER, values).state
        self.assertFalse(streak.can_continue(lost))
        with self.assertRaises(ValueError):
            streak.resume(lost)

    def test_hint_is_the_right_answer(self):
        self.assertEqual(streak.hint(self.state, self.values), streak.LOWER)  # 1900 after 1950
        state = streak.guess(self.state, streak.LOWER, self.values).state
        self.assertEqual(streak.hint(state, self.values), streak.HIGHER)  # 2000 after 1900
        state = streak.guess(state, streak.HIGHER, self.values).state
        self.assertEqual(streak.hint(state, self.values), "equal")  # 2000 after 2000: either guess
        for choice in streak.GUESSES:
            self.assertTrue(streak.guess(state, choice, self.values).correct)

    def test_hint_after_the_run(self):
        lost = streak.guess(self.state, streak.HIGHER, self.values).state
        with self.assertRaises(ValueError):
            streak.hint(lost, self.values)

    def test_no_continue_while_playing_or_without_cards(self):
        self.assertFalse(streak.can_continue(self.state))
        values = make_values([1950, 2000])
        lost = streak.guess(streak.start(["c0", "c1"]), streak.LOWER, values).state
        self.assertEqual(lost.status, streak.LOST)
        self.assertFalse(streak.can_continue(lost))

    def test_swap_skips_the_hidden_card(self):
        state = streak.swap(self.state)
        self.assertEqual((state.open, state.current, state.swaps_used, state.deck), ("c0", "c2", 1, self.state.deck))
        result = streak.guess(state, streak.HIGHER, self.values)  # 2000 after 1950
        self.assertTrue(result.correct)
        self.assertEqual((result.state.open, result.state.current), ("c2", "c3"))

    def test_swap_limits(self):
        state = streak.start([f"c{i}" for i in range(10)])
        for _ in range(streak.MAX_SWAPS):
            state = streak.swap(state)
        self.assertFalse(streak.can_swap(state))
        with self.assertRaises(ValueError):
            streak.swap(state)
        self.assertFalse(streak.can_swap(streak.start(["c0", "c1"])))  # no card to come after it


class EnergyTests(TestCase):
    rules = energy.EnergyRules(max=5, refill=timedelta(minutes=25))
    t0 = datetime(2026, 1, 1, 12, 0)

    def at(self, minutes):
        return self.t0 + timedelta(minutes=minutes)

    def test_full_start_and_spend_starts_the_clock(self):
        e = energy.spend(energy.full(self.t0, self.rules), self.at(10), self.rules)
        self.assertEqual((e.stored, e.since), (4, self.at(10)))
        self.assertEqual(energy.next_at(e, self.rules), self.at(35))
        self.assertEqual(energy.full_at(e, self.rules), self.at(35))

    def test_refill_keeps_partial_progress(self):
        e = energy.Energy(stored=1, since=self.t0)
        e = energy.spend(e, self.at(30), self.rules)  # +1 at 25 -> 2, spend -> 1, period started at 25 continues
        self.assertEqual((e.stored, e.since), (1, self.at(25)))
        self.assertEqual(energy.settle(e, self.at(49), self.rules).stored, 1)
        self.assertEqual(energy.settle(e, self.at(50), self.rules).stored, 2)

    def test_capped_at_max(self):
        e = energy.settle(energy.Energy(stored=0, since=self.t0), self.at(1000), self.rules)
        self.assertEqual((e.stored, e.since), (5, self.at(1000)))
        self.assertIsNone(energy.next_at(e, self.rules))
        self.assertIsNone(energy.full_at(e, self.rules))

    def test_not_enough(self):
        e = energy.Energy(stored=0, since=self.t0)
        with self.assertRaises(energy.NotEnoughEnergy):
            energy.spend(e, self.at(24), self.rules)
        self.assertEqual(energy.spend(e, self.at(25), self.rules).stored, 0)

    def test_full_at_counts_missing_points(self):
        e = energy.Energy(stored=2, since=self.t0)
        self.assertEqual(energy.full_at(e, self.rules), self.at(75))

    def test_grant_above_max_and_clock_idle(self):
        e = energy.grant(energy.full(self.t0, self.rules), self.at(5), self.rules, 2)
        self.assertEqual(e.stored, 7)
        e = energy.spend(e, self.at(6), self.rules)
        self.assertEqual((e.stored, e.since), (6, self.at(6)))
        self.assertIsNone(energy.next_at(e, self.rules))

    def test_clock_going_backwards_adds_nothing(self):
        e = energy.Energy(stored=2, since=self.t0)
        self.assertEqual(energy.settle(e, self.at(-60), self.rules).stored, 2)

    def test_grace(self):
        grace = timedelta(days=3)
        self.assertTrue(energy.in_grace(self.t0, self.t0 + timedelta(days=2, hours=23), grace))
        self.assertFalse(energy.in_grace(self.t0, self.t0 + timedelta(days=3), grace))
        self.assertFalse(energy.in_grace(self.t0, self.t0, timedelta(0)))


class DailyDeckTests(TestCase):
    def setUp(self):
        self.pool = [DeckCard(id=f"y{1900 + i * 7}", value=year(1900 + i * 7), popularity=(90, 50, 10)[i % 3])
                     for i in range(30)]
        self.values = {c.id: c.value for c in self.pool}

    def test_same_seed_same_deck_any_input_order(self):
        a = decks.daily_deck("2026-11-22", self.pool, daily.SIZE, True)
        self.assertEqual(a, decks.daily_deck("2026-11-22", list(reversed(self.pool)), daily.SIZE, True))
        self.assertEqual(len(set(a)), daily.SIZE)
        self.assertNotEqual(a, decks.daily_deck("2026-11-23", self.pool, daily.SIZE, True))

    def test_known_cards_with_a_gap(self):
        deck = decks.daily_deck("s", self.pool, daily.SIZE, True)
        by_id = {c.id: c for c in self.pool}
        self.assertTrue(all(by_id[c].popularity >= 40 for c in deck))
        for i, a in enumerate(deck):
            for b in deck[i + 1:]:
                self.assertGreaterEqual(gap(self.values[a], self.values[b]), 4)

    def test_small_known_pool_falls_back_to_whole_pool(self):
        pool = [DeckCard(id=f"c{i}", value=year(2000 + i * 10), popularity=10) for i in range(8)]
        self.assertEqual(len(decks.daily_deck("s", pool, daily.SIZE, True)), daily.SIZE)

    def test_never_shown_sorted(self):
        pool = [DeckCard(id=f"c{i}", value=year(2000 + i * 10), popularity=90) for i in range(6)]
        values = {c.id: c.value for c in pool}
        for seed in map(str, range(300)):
            deck = decks.daily_deck(seed, pool, 6, True)
            self.assertNotEqual(deck, daily.solution(deck, values), seed)


class DailyTests(TestCase):
    def setUp(self):
        # sorted order: a b c d e f
        self.values = {k: year(y) for k, y in zip("abcdef", [1900, 1920, 1940, 1960, 1980, 2000])}
        self.state = daily.start(list("fedcba"))

    def test_marks_right_near_wrong(self):
        self.assertEqual(daily.marks(list("abcdef"), self.values), (daily.RIGHT,) * 6)
        self.assertEqual(daily.marks(list("bacdfe"), self.values),
                         (daily.NEAR, daily.NEAR, daily.RIGHT, daily.RIGHT, daily.NEAR, daily.NEAR))
        self.assertEqual(daily.marks(list("fbcdea"), self.values)[0], daily.WRONG)

    def test_ties_accept_either_position(self):
        values = {"a": year(1999), "b": year(1999, 5), "c": year(2010)}
        self.assertEqual(daily.rank_range("a", values), (0, 1))
        self.assertEqual(daily.marks(["b", "a", "c"], values), (daily.RIGHT,) * 3)
        self.assertEqual(daily.marks(["a", "b", "c"], values), (daily.RIGHT,) * 3)

    def test_solve_on_second_attempt(self):
        first = daily.submit(self.state, list("bacdef"), self.values)
        self.assertFalse(first.solved)
        self.assertEqual(first.state.status, daily.PLAYING)
        self.assertEqual(first.state.attempts_left, daily.ATTEMPTS - 1)
        second = daily.submit(first.state, list("abcdef"), self.values)
        self.assertTrue(second.solved)
        self.assertEqual(second.state.status, daily.WON)
        self.assertEqual(second.state.solved_in, 2)
        with self.assertRaises(ValueError):
            daily.submit(second.state, list("abcdef"), self.values)

    def test_lost_after_every_attempt_wrong(self):
        state = self.state
        for _ in range(daily.ATTEMPTS):
            state = daily.submit(state, list("bacdef"), self.values).state
        self.assertEqual(state.status, daily.LOST)
        self.assertIsNone(state.solved_in)
        self.assertEqual(daily.solution(state.deck, self.values), list("abcdef"))

    def test_order_must_hold_the_puzzle_cards(self):
        for order in (list("abcde"), list("abcdeX"), list("abcdea")):
            with self.assertRaises(ValueError):
                daily.submit(self.state, order, self.values)

    def test_streaks(self):
        self.assertEqual(daily.streaks(set(), 5), (0, 0))
        self.assertEqual(daily.streaks({3, 4, 5}, 5), (3, 3))  # solved today
        self.assertEqual(daily.streaks({3, 4}, 5), (2, 2))  # today still open: yesterday's run counts
        self.assertEqual(daily.streaks({3, 4}, 5, current_lost=True), (0, 2))  # lost today
        self.assertEqual(daily.streaks({1, 2, 3, 5}, 6), (1, 3))  # day 4 missed
        self.assertEqual(daily.streaks({1, 2}, 6), (0, 2))
