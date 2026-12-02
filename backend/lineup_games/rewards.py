"""
Line Up rewards and coins ("jeton") for the shared billing app (registered in apps.ready).
Rewarded ads: +1 energy, one continue for a lost run, or jeton (lineup.coin). check() runs when the client asks and
again when AdMob's verified callback arrives. Earnings (amounts editable in admin): ad, solved daily puzzle, every
7th day of the daily streak, welcome. Spends (prices editable in admin; ref = run id / puzzle number): joker,
continue, archive puzzle, energy refill, tag filter (permanent). A spend's check runs under the wallet lock,
apply locks the run / row.
"""

from django.conf import settings
from django.utils import timezone

from billing import services as billing
from lineup_cards.models import Tag
from billing.registry import RewardRefused, register_earning, register_reward, register_spend, set_daily_cap

from . import services
from .engine import energy, streak, timeline
from .models import DailyPlay, DailyPuzzle, Energy, FilterUnlock, Run

ENERGY = "lineup.energy"
CONTINUE = "lineup.continue"
COIN = "lineup.coin"  # rewarded ad → jeton

EARN_AD = "lineup.ad"
EARN_DAILY = "lineup.daily_solved"
EARN_DAILY_STREAK = "lineup.daily_streak"
EARN_WELCOME = "lineup.welcome"
DAILY_STREAK_EVERY = 7

SPEND_JOKER = "lineup.joker"
SPEND_CONTINUE = "lineup.continue"  # same name as the ad reward: the jeton way to the same continue
SPEND_ARCHIVE = "lineup.archive"
SPEND_ENERGY = "lineup.energy_refill"
SPEND_FILTER = "lineup.filter"  # ref = tag slug; open for good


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


def _run(user, ref: str) -> Run:
    run = Run.objects.filter(user=user, pk=ref).first() if ref else None
    if run is None:
        raise RewardRefused("Tur bulunamadı.", code="run_not_found")
    return run


def can_continue(run: Run) -> bool:
    if run.mode == Run.Mode.STREAK:
        return streak.can_continue(run.streak_state())
    return timeline.can_continue(run.timeline_state())


def check_continue(user, ref: str) -> None:
    if not can_continue(_run(user, ref)):
        raise RewardRefused("Bu tur devam ettirilemez.", code="cannot_continue")


def grant_continue(user, ref: str) -> None:
    run = Run.objects.select_for_update().filter(user=user, pk=ref).first()
    if run is None or not can_continue(run):
        raise RewardRefused("Bu tur devam ettirilemez.", code="cannot_continue")
    services.resume_run(run)


def check_coin(user, ref: str) -> None:
    """Nothing to refuse: the daily ad cap is checked by billing."""


def grant_coin(user, ref: str) -> None:
    billing.earn(user, EARN_AD)  # the intent's transaction id already makes the grant happen once


# ---------------------------------------------------------------- jeton spends
def _playing_run(user, ref: str, lock: bool = False) -> Run:
    qs = Run.objects.select_for_update() if lock else Run.objects
    run = qs.select_related("attribute").filter(user=user, pk=ref).first() if ref else None
    if run is None:
        raise RewardRefused("Tur bulunamadı.", code="run_not_found")
    if run.status != Run.Status.PLAYING:
        raise RewardRefused("Bu tur bitti.", code="run_over")
    return run


def check_joker(user, ref: str) -> None:
    run = _playing_run(user, ref)
    if run.joker_at == run.next_index:
        raise RewardRefused("Bu kart için joker zaten kullanıldı.", code="joker_used")


def apply_joker(user, ref: str) -> dict:
    run = _playing_run(user, ref, lock=True)
    if run.joker_at == run.next_index:
        raise RewardRefused("Bu kart için joker zaten kullanıldı.", code="joker_used")
    run.joker_at, run.jokers_used = run.next_index, run.jokers_used + 1
    run.save(update_fields=["joker_at", "jokers_used", "updated_at"])
    return {"run": services.run_payload(run)}


def apply_continue(user, ref: str) -> dict:
    grant_continue(user, ref)
    return {"run": services.run_payload(Run.objects.select_related("attribute").get(pk=ref))}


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


def _tag(ref: str) -> Tag:
    tag = Tag.objects.filter(slug=ref).first() if ref else None
    if tag is None:
        raise RewardRefused("Böyle bir etiket yok.", code="unknown_tag")
    return tag


def check_filter(user, ref: str) -> None:
    if services.filter_unlocked(user, _tag(ref)):
        raise RewardRefused("Bu filtre zaten açık.", code="filter_open")


def apply_filter(user, ref: str) -> dict:
    _, created = FilterUnlock.objects.get_or_create(user=user, tag=_tag(ref))
    if not created:
        raise RewardRefused("Bu filtre zaten açık.", code="filter_open")
    return {"tag": ref}


def register() -> None:
    register_reward(ENERGY, check_energy, grant_energy)
    register_reward(CONTINUE, check_continue, grant_continue)
    register_reward(COIN, check_coin, grant_coin)
    register_earning(EARN_AD, 1, "Reklam izlendi")
    register_earning(EARN_DAILY, 1, "Günlük bulmaca çözüldü")
    register_earning(EARN_DAILY_STREAK, 3, f"Günlük seri ({DAILY_STREAK_EVERY} günde bir)")
    register_earning(EARN_WELCOME, 5, "Hoş geldin")
    register_spend(SPEND_JOKER, 1, "Joker", check_joker, apply_joker)
    register_spend(SPEND_CONTINUE, 1, "Devam", check_continue, apply_continue)
    register_spend(SPEND_ARCHIVE, 1, "Arşiv bulmacası", check_archive, apply_archive)
    register_spend(SPEND_ENERGY, 3, "Enerji doldurma", check_energy, apply_energy_refill)
    register_spend(SPEND_FILTER, 5, "Filtre (kalıcı)", check_filter, apply_filter)
    set_daily_cap("lineup", settings.LINEUP_DAILY_AD_CAP)
