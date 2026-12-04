"""Market data feeds. Phase 1 ships MockFeed; MassiveFeed / IBKRFeed plug in behind the same interface."""
from __future__ import annotations

import random
import time
from dataclasses import asdict, dataclass, field
from typing import Protocol


@dataclass
class Level:
    price: float
    size: int
    mpid: str


@dataclass
class Print:
    t: float
    price: float
    size: int
    side: str  # "ask" (lifted), "bid" (hit), "mid"


@dataclass
class Snapshot:
    symbol: str
    last: float
    prev_close: float
    bid: float
    ask: float
    volume: int
    avg_volume: int
    float_shares: int
    bids: list[Level] = field(default_factory=list)
    asks: list[Level] = field(default_factory=list)
    prints: list[Print] = field(default_factory=list)
    source: str = "mock"

    @property
    def rvol(self) -> float:
        return round(self.volume / self.avg_volume, 1) if self.avg_volume else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["rvol"] = self.rvol
        d["change_pct"] = round((self.last / self.prev_close - 1) * 100, 2) if self.prev_close else 0.0
        return d


class DataFeed(Protocol):
    source: str

    def snapshot(self, symbol: str) -> Snapshot: ...


MPIDS = ["NSDQ", "ARCA", "EDGX", "BATS", "MEMX", "IEX", "NITE", "CDRG", "VIRT", "GTSM"]


class MockFeed:
    """Random-walk small cap. Deterministic per symbol so the same ticker looks the same."""

    source = "mock"

    def __init__(self) -> None:
        self._state: dict[str, dict] = {}

    def _init(self, symbol: str) -> dict:
        rng = random.Random(symbol)
        prev = round(rng.uniform(5, 20), 2)
        return {
            "rng": rng,
            "prev": prev,
            "last": round(prev * rng.uniform(1.2, 1.9), 2),  # gapper
            "volume": rng.randint(2_000_000, 8_000_000),
            "avg": rng.randint(400_000, 1_500_000),
            "float": rng.randint(3_000_000, 40_000_000),
            "prints": [],
        }

    def snapshot(self, symbol: str) -> Snapshot:
        symbol = symbol.upper()
        s = self._state.setdefault(symbol, self._init(symbol))
        rng: random.Random = s["rng"]
        tick = 0.01
        n_new = rng.randint(0, 4)
        for _ in range(n_new):
            s["last"] = max(1.0, round(s["last"] + rng.choice([-1, -1, 0, 1, 1]) * tick * rng.randint(1, 3), 2))
            size = rng.choice([100, 100, 200, 300, 500, 1000, 2500])
            s["volume"] += size
            side = rng.choice(["ask", "bid", "mid"])
            s["prints"].insert(0, Print(time.time(), s["last"], size, side))
        s["prints"] = s["prints"][:60]

        last = s["last"]
        bid, ask = round(last - tick, 2), round(last + tick, 2)
        bids = [Level(round(bid - i * tick * rng.randint(1, 2), 2), rng.randint(1, 50) * 100, rng.choice(MPIDS)) for i in range(12)]
        asks = [Level(round(ask + i * tick * rng.randint(1, 2), 2), rng.randint(1, 50) * 100, rng.choice(MPIDS)) for i in range(12)]
        bids.sort(key=lambda l: -l.price)
        asks.sort(key=lambda l: l.price)
        return Snapshot(symbol, last, s["prev"], bid, ask, s["volume"], s["avg"], s["float"], bids, asks, list(s["prints"]), self.source)
