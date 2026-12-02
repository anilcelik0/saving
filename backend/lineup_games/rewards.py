"""
Line Up rewards and coins ("jeton") for the shared billing app (registered in apps.ready).
Rewarded ads: +1 energy, one continue for a lost run, or jeton (lineup.coin). check() runs when the client asks and
again when AdMob's verified callback arrives. Earnings (amounts editable in admin): ad, solved daily puzzle, every
7th day of the daily streak, welcome.
"""

from django.conf import settings
from django.utils import timezone

from billing import services as billing
from billing.registry import RewardRefused, register_earning, register_reward, set_daily_cap

from . import services
from .engine import energy, streak, timeline
from .models import Energy, Run

ENERGY = "lineup.energy"
CONTINUE = "lineup.continue"
COIN = "lineup.coin"  # rewarded ad → jeton

EARN_AD = "lineup.ad"
EARN_DAILY = "lineup.daily_solved"
EARN_DAILY_STREAK = "lineup.daily_streak"
EARN_WELCOME = "lineup.welcome"
DAILY_STREAK_EVERY = 7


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


def register() -> None:
    register_reward(ENERGY, check_energy, grant_energy)
    register_reward(CONTINUE, check_continue, grant_continue)
    register_reward(COIN, check_coin, grant_coin)
    register_earning(EARN_AD, 1, "Reklam izlendi")
    register_earning(EARN_DAILY, 1, "Günlük bulmaca çözüldü")
    register_earning(EARN_DAILY_STREAK, 3, f"Günlük seri ({DAILY_STREAK_EVERY} günde bir)")
    register_earning(EARN_WELCOME, 5, "Hoş geldin")
    set_daily_cap("lineup", settings.LINEUP_DAILY_AD_CAP)
