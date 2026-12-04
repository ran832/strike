"""Guard limits. Loaded from config/guards.toml. During the session, limits can only get tighter."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields, replace
from datetime import datetime, time
from pathlib import Path

from .clock import ET, in_session

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "guards.toml"


@dataclass(frozen=True)
class GuardConfig:
    max_shares_per_order: int = 1_000
    max_dollars_per_order: float = 1_000.0
    daily_loss_limit: float = 150.0      # positive number; entries blocked at -150
    daily_profit_target: float = 500.0   # day locks at +500
    max_trades_per_day: int = 3
    min_price: float = 5.0
    cooldown_minutes: int = 10
    no_entries_after: time = time(15, 45)
    flatten_at: time = time(15, 55)
    blocked_sectors: tuple[str, ...] = ("biotech", "pharma")

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> "GuardConfig":
        raw = tomllib.loads(path.read_text())
        kw = {}
        for f in fields(cls):
            if f.name not in raw:
                continue
            v = raw[f.name]
            if f.name in ("no_entries_after", "flatten_at"):
                h, m = map(int, v.split(":"))
                v = time(h, m)
            elif f.name == "blocked_sectors":
                v = tuple(s.lower() for s in v)
            kw[f.name] = v
        return cls(**kw)


# For each limit: True if a bigger number is looser.
_LOOSER_WHEN_BIGGER = {
    "max_shares_per_order": True,
    "max_dollars_per_order": True,
    "daily_loss_limit": True,
    "daily_profit_target": False,  # lower target = stop sooner = tighter
    "max_trades_per_day": True,
    "min_price": False,
    "cooldown_minutes": False,
    "no_entries_after": True,
    "flatten_at": True,
}


class LoosenRefused(Exception):
    pass


def change_limit(cfg: GuardConfig, now: datetime, **changes) -> GuardConfig:
    """Apply slider changes. 9:30-16:00 ET only tightening is allowed."""
    if in_session(now):
        for name, new in changes.items():
            if name == "blocked_sectors":
                if not set(cfg.blocked_sectors) <= {s.lower() for s in new}:
                    raise LoosenRefused("Can't unblock a sector during the session")
                continue
            old = getattr(cfg, name)
            bigger_is_looser = _LOOSER_WHEN_BIGGER[name]
            if (new > old) if bigger_is_looser else (new < old):
                raise LoosenRefused(f"{name}: {old} -> {new} loosens a limit during the session")
    return replace(cfg, **changes)
