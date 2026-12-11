"""
Line Up rewards and coins ("jeton") for the shared billing app (registered in apps.ready).
Rewarded ads: +1 energy, a continue for a run stopped by a mistake (3 per run, however paid), or jeton (lineup.coin). check() runs when the client asks and
again when AdMob's verified callback arrives. Earnings (amounts editable in admin): ad, welcome, solved daily
puzzle (+3; the puzzle itself has no ads and no paid help), Plus daily gift and Plus's second daily puzzle reward.
Spends (prices editable in admin; ref = run id / puzzle number / deck slug): jokers (show the place, swap the card;
free when one is held), joker packs (1 / 5 / 10, held in JokerStock, never turned back into jeton), continue,
archive puzzle, energy refill, deck (for good, own price per deck). A spend's check runs under the wallet
lock, apply locks the run / row.
"""

from django.conf import settings
from django.utils import timezone

from billing import services as billing
from lineup_cards.models import Deck
from billing.registry import RewardRefused, register_earning, register_reward, register_spend, set_daily_cap

from . import catalog, services
from .engine import energy
from .models import DailyPlay, DailyPuzzle, DeckUnlock, Energy, Run

ENERGY = "lineup.energy"
CONTINUE = "lineup.continue"
COIN = "lineup.coin"  # rewarded ad → jeton

EARN_AD = "lineup.ad"
EARN_DAILY = "lineup.daily_solved"
EARN_WELCOME = "lineup.welcome"
EARN_PLUS_DAILY = "lineup.plus_daily"
EARN_PLUS_DAILY_SOLVED = "lineup.plus_daily_solved"
EARN_TEST = "lineup.test_coins"  # closed test top-up (amount from settings.LINEUP_TEST_COINS, not this rate)

SPEND_JOKER = "lineup.joker"
SPEND_SWAP = "lineup.swap"
SPEND_CONTINUE = "lineup.continue"  # same name as the ad reward: the jeton way to the same continue
SPEND_ARCHIVE = "lineup.archive"
SPEND_ENERGY = "lineup.energy_refill"
SPEND_DECK = catalog.SPEND_DECK  # ref = deck slug; the user's for good
JOKER_SPENDS = {"joker": SPEND_JOKER, "swap": SPEND_SWAP}
JOKER_PACKS = {1: 1, 5: 4, 10: 7}  # size -> default price (admin: lineup.joker_x5 ...)


def pack_key(kind: str, size: int) -> str:
    return f"{JOKER_SPENDS[kind]}_x{size}"


def _held_price(kind: str):
    """A held joker costs nothing (its spend entry is 0); none held = the key's jeton price."""
    return lambda user, ref: 0 if services.joker_stock(user.pk)[kind] > 0 else None


def check_energy(user, ref: str) -> None:
    now = timezone.now()
    if services.unlimited_until(user, now):
        raise RewardRefused("Enerjin zaten sınırsız.", code="energy_unlimited")
    if services.energy_payload(user, now)["current"] >= services.energy_rules().max:
        raise RewardRefused("Enerjin zaten dolu.", code="energy_full")


def grant_energy(user, ref: str) -> None:
    now = timezone.now()
    rules = services.energy_rules()
    row, _ = Energy.objects.select_for_update().get_or_create(user=user, defaults={"stored": rules.max, "since": now})
    row.set_state(energy.grant(energy.settle(row.state(), now, rules), now, rules, 1))
    row.save()


def _run(user, ref: str, lock: bool = False) -> Run:
    qs = Run.objects.select_for_update(of=("self",)) if lock else Run.objects
    run = qs.select_related(*services.RUN_RELATED).filter(user=user, pk=ref).first() if ref else None
    if run is None:
        raise RewardRefused("Tur bulunamadı.", code="run_not_found")
    return run


def check_continue(user, ref: str) -> None:
    if not services.can_continue(_run(user, ref)):
        raise RewardRefused("Bu tur devam ettirilemez.", code="cannot_continue")


def grant_continue(user, ref: str) -> None:
    run = _run(user, ref, lock=True)
    if not services.can_continue(run):
        raise RewardRefused("Bu tur devam ettirilemez.", code="cannot_continue")
    services.resume_run(run)


def check_coin(user, ref: str) -> None:
    """Nothing to refuse: the daily ad cap is checked by billing."""


def grant_coin(user, ref: str) -> None:
    billing.earn(user, EARN_AD)  # the intent's transaction id already makes the grant happen once


# ---------------------------------------------------------------- jeton spends
def _playing_run(user, ref: str, lock: bool = False) -> Run:
    run = _run(user, ref, lock)
    if run.status != Run.Status.PLAYING:
        raise RewardRefused("Bu tur bitti.", code="run_over")
    return run


def check_joker(user, ref: str, lock: bool = False) -> Run:
    run = _playing_run(user, ref, lock)
    if run.joker_at == run.next_index:
        raise RewardRefused("Bu kart için joker zaten kullanıldı.", code="joker_used")
    if run.jokers_used >= services.MAX_JOKERS[run.mode]:
        raise RewardRefused("Bu turdaki yer gösterme jokerlerin bitti.", code="joker_limit")
    return run


def apply_joker(user, ref: str) -> dict:
    run = check_joker(user, ref, lock=True)
    services.take_joker(user, "joker")  # same wallet lock as the price: held -> price was 0
    run.joker_at, run.jokers_used = run.next_index, run.jokers_used + 1
    run.save(update_fields=["joker_at", "jokers_used", "updated_at"])
    return {"run": services.run_payload(run)}


def check_swap(user, ref: str, lock: bool = False) -> Run:
    run = _playing_run(user, ref, lock)
    if run.swaps_used >= services.MAX_SWAPS[run.mode]:
        raise RewardRefused("Bu turdaki kart değiştirme jokerlerin bitti.", code="swap_limit")
    if not services.can_swap(run):
        raise RewardRefused("Değiştirecek kart kalmadı.", code="swap_unavailable")
    return run


def apply_swap(user, ref: str) -> dict:
    run = check_swap(user, ref, lock=True)
    services.take_joker(user, "swap")
    services.swap_card(run)
    return {"run": services.run_payload(run)}


def _no_check(user, ref: str) -> None:
    """Joker packs: nothing to refuse."""


def _apply_pack(kind: str, size: int):
    def apply(user, ref: str) -> dict:
        services.add_jokers(user, kind, size)
        return {"jokers": services.joker_stock(user.pk)}
    return apply


def apply_continue(user, ref: str) -> dict:
    grant_continue(user, ref)
    return {"run": services.run_payload(_run(user, ref))}


def _past_puzzle(ref: str) -> DailyPuzzle:
    today = services.daily_date()
    puzzle = DailyPuzzle.objects.filter(number=int(ref), date__lt=today).first() if ref.isdigit() else None
    if puzzle is None:
        raise RewardRefused("Bulmaca bulunamadı.", code="daily_not_found")
    return puzzle


def check_archive(user, ref: str) -> None:
    if services.plus_until(user) is not None:
        raise RewardRefused("Arşiv zaten açık.", code="archive_open")
    if DailyPlay.objects.filter(user=user, puzzle=_past_puzzle(ref)).exists():
        raise RewardRefused("Bu bulmaca zaten açık.", code="archive_open")


def apply_archive(user, ref: str) -> dict:
    puzzle = _past_puzzle(ref)
    _, created = DailyPlay.objects.get_or_create(user=user, puzzle=puzzle, defaults={"late": True})
    if not created:
        raise RewardRefused("Bu bulmaca zaten açık.", code="archive_open")
    return {"number": puzzle.number}


def apply_energy_refill(user, ref: str) -> dict:
    now = timezone.now()
    rules = services.energy_rules()
    row, _ = Energy.objects.select_for_update().get_or_create(user=user, defaults={"stored": rules.max, "since": now})
    row.set_state(energy.full(now, rules))
    row.save()
    return {"energy": services.energy_payload(user, now)}


def _deck(ref: str) -> Deck:
    """Only a deck that can be played now is sold."""
    deck = next((d for d in catalog.load().decks if d.slug == ref), None)
    if deck is None:
        raise RewardRefused("Böyle bir deste yok.", code="unknown_deck")
    return deck


def check_deck(user, ref: str) -> None:
    deck = _deck(ref)
    if deck.pk in catalog.owned_ids(user, [deck]):
        raise RewardRefused("Bu deste zaten senin.", code="deck_owned")


def apply_deck(user, ref: str) -> dict:
    _, created = DeckUnlock.objects.get_or_create(user=user, deck=_deck(ref))
    if not created:
        raise RewardRefused("Bu deste zaten senin.", code="deck_owned")
    return {"deck": ref}


def register() -> None:
    register_reward(ENERGY, check_energy, grant_energy)
    register_reward(CONTINUE, check_continue, grant_continue)
    register_reward(COIN, check_coin, grant_coin)
    register_earning(EARN_AD, 1, "Reklam izlendi")
    register_earning(EARN_DAILY, 3, "Günlük bulmaca çözüldü")
    register_earning(EARN_WELCOME, 5, "Hoş geldin")
    register_earning(EARN_PLUS_DAILY, 5, "Plus günlük hediye")
    register_earning(EARN_PLUS_DAILY_SOLVED, 3, "Plus: günlük bulmaca 2 kat")
    register_earning(EARN_TEST, 0, "Test jetonu")
    register_spend(SPEND_JOKER, 1, "Yer gösterme jokeri", check_joker, apply_joker, price_for=_held_price("joker"))
    register_spend(SPEND_SWAP, 1, "Kart değiştirme jokeri", check_swap, apply_swap, price_for=_held_price("swap"))
    names = {"joker": "Yer gösterme", "swap": "Kart değiştirme"}
    for kind in JOKER_SPENDS:
        for size, price in JOKER_PACKS.items():
            register_spend(pack_key(kind, size), price, f"{names[kind]} jokeri × {size}", _no_check,
                           _apply_pack(kind, size))
    register_spend(SPEND_CONTINUE, 1, "Devam", check_continue, apply_continue)
    register_spend(SPEND_ARCHIVE, 1, "Arşiv bulmacası", check_archive, apply_archive)
    register_spend(SPEND_ENERGY, 3, "Enerji doldurma", check_energy, apply_energy_refill)
    register_spend(SPEND_DECK, 20, "Deste (kalıcı)", check_deck, apply_deck,
                   price_for=lambda user, ref: _deck(ref).price)
    set_daily_cap("lineup", settings.LINEUP_DAILY_AD_CAP)
