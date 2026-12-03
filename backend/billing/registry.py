"""
Reward kinds registered by client apps (in AppConfig.ready), e.g. lineup registers "lineup.energy". This shared app
calls them without importing client apps.

check(user, ref) runs when the client asks for a reward and again before granting; it raises RewardRefused when the
reward makes no sense now (energy full, run cannot continue). grant(user, ref) applies it inside the grant
transaction. A daily cap per client app limits rewarded ads per user and day.

Coins (user-facing "jeton"): a client app registers what can be bought with them (register_spend: check + apply,
run under the user's wallet lock) and what earns them (register_earning). Each has a default amount; the admin can
override it per key (CoinRate), so prices are never hard-coded in the client.
"""

from collections.abc import Callable
from dataclasses import dataclass


class Refused(Exception):
    """A reward or spend that makes no sense now; message is user-facing (Turkish), code machine-readable."""

    def __init__(self, message: str, code: str = "refused"):
        super().__init__(message)
        self.message, self.code = message, code


RewardRefused = Refused


@dataclass(frozen=True)
class RewardKind:
    key: str
    check: Callable
    grant: Callable


@dataclass(frozen=True)
class CoinUse:
    """A spend (price) or an earning (amount). check/apply exist only for spends."""

    key: str
    default: int
    label: str
    check: Callable | None = None
    apply: Callable | None = None
    price_for: Callable | None = None

    @property
    def is_spend(self) -> bool:
        return self.apply is not None


_kinds: dict[str, RewardKind] = {}
_daily_caps: dict[str, int] = {}
_coin_uses: dict[str, CoinUse] = {}


def _app_key(key: str) -> None:
    if "." not in key:
        raise ValueError('Keys are "<app slug>.<name>".')


def register_spend(key: str, price: int, label: str, check: Callable, apply: Callable,
                   price_for: Callable | None = None) -> None:
    """
    check(user, ref) raises Refused; apply(user, ref) -> dict | None (returned to the client as "result").
    price_for(user, ref) -> int | None: own price of that ref (None = the key's rate); called after check.
    """
    _app_key(key)
    _coin_uses[key] = CoinUse(key, price, label, check, apply, price_for)


def register_earning(key: str, amount: int, label: str) -> None:
    _app_key(key)
    _coin_uses[key] = CoinUse(key, amount, label)


def coin_use(key: str) -> CoinUse | None:
    return _coin_uses.get(key)


def coin_uses() -> list[CoinUse]:
    return [_coin_uses[k] for k in sorted(_coin_uses)]


def register_reward(key: str, check: Callable, grant: Callable) -> None:
    _app_key(key)
    _kinds[key] = RewardKind(key, check, grant)


def set_daily_cap(app_slug: str, cap: int) -> None:
    _daily_caps[app_slug] = cap


def reward_kind(key: str) -> RewardKind | None:
    return _kinds.get(key)


def daily_cap(app_slug: str) -> int | None:
    return _daily_caps.get(app_slug)


def kinds() -> list[str]:
    return sorted(_kinds)
