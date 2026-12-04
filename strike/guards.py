"""Guard engine. Every order goes through check_order() before it can reach IBKR.

Exits (orders that only reduce a position) are always allowed, except they get capped
at the position size. Every rule below applies to entries and adds.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

from .clock import et
from .config import GuardConfig


class Side(str, Enum):
    BUY = "BUY"      # open/add long, or cover a short
    SELL = "SELL"    # close/reduce a long
    SHORT = "SHORT"  # open/add short


@dataclass
class Order:
    symbol: str
    side: Side
    qty: int
    price: float                 # limit price, or current quote for market orders
    stop_price: float | None = None
    sector: str = ""
    shortable: bool = True       # IBKR borrow available


@dataclass
class Position:
    qty: int = 0                 # + long, - short
    avg_price: float = 0.0
    last_price: float = 0.0

    @property
    def unrealized(self) -> float:
        return (self.last_price - self.avg_price) * self.qty


@dataclass
class DayState:
    realized_pnl: float = 0.0
    trades_today: int = 0
    last_loss_at: datetime | None = None
    locked: bool = False
    positions: dict[str, Position] = field(default_factory=dict)

    def pos(self, symbol: str) -> Position:
        return self.positions.get(symbol, Position())

    @property
    def total_pnl(self) -> float:
        return self.realized_pnl + sum(p.unrealized for p in self.positions.values())


@dataclass
class Decision:
    allowed: bool
    qty: int = 0
    reasons: list[str] = field(default_factory=list)


def _is_exit(order: Order, pos: Position) -> bool:
    return (order.side == Side.SELL and pos.qty > 0) or (order.side == Side.BUY and pos.qty < 0)


def check_order(order: Order, day: DayState, cfg: GuardConfig, now: datetime) -> Decision:
    pos = day.pos(order.symbol)

    if order.qty <= 0:
        return Decision(False, reasons=["Quantity must be positive"])

    # --- Exits: always allowed, capped at the position ---
    if _is_exit(order, pos):
        return Decision(True, qty=min(order.qty, abs(pos.qty)))
    if order.side == Side.SELL:
        return Decision(False, reasons=["Sell more than held: no long position (use SHORT to open a short)"])

    # --- Entries and adds ---
    r: list[str] = []
    t = et(now)

    if order.side == Side.SHORT and pos.qty > 0:
        r.append("Short while long: sell or flatten first")
    if day.locked or day.total_pnl >= cfg.daily_profit_target:
        r.append(f"Day locked at +${cfg.daily_profit_target:,.0f} target")
    if day.total_pnl <= -cfg.daily_loss_limit:
        r.append(f"Daily loss limit -${cfg.daily_loss_limit:,.0f} hit")
    if day.trades_today >= cfg.max_trades_per_day:
        r.append(f"Max {cfg.max_trades_per_day} trades per day reached")
    if t.time() >= cfg.no_entries_after:
        r.append(f"No new entries after {cfg.no_entries_after:%H:%M} ET")
    if day.last_loss_at and now - day.last_loss_at < timedelta(minutes=cfg.cooldown_minutes):
        left = cfg.cooldown_minutes - (now - day.last_loss_at).seconds // 60
        r.append(f"Cooldown after a loss: {left} min left")
    if order.price < cfg.min_price:
        r.append(f"Price floor: ${order.price:.2f} is under ${cfg.min_price:.2f}")
    if order.sector.lower() in cfg.blocked_sectors:
        r.append(f"Blocked sector: {order.sector}")
    if order.qty > cfg.max_shares_per_order:
        r.append(f"Max {cfg.max_shares_per_order:,} shares per order")
    if order.qty * order.price > cfg.max_dollars_per_order:
        r.append(f"Max ${cfg.max_dollars_per_order:,.0f} per order (this is ${order.qty * order.price:,.0f})")
    if order.side == Side.SHORT and not order.shortable:
        r.append("No borrow available at IBKR")

    # Stop at entry, on the correct side
    if order.stop_price is None:
        r.append("Stop required at entry")
    elif order.side == Side.SHORT and order.stop_price <= order.price:
        r.append("Short stop must be above entry")
    elif order.side == Side.BUY and order.stop_price >= order.price:
        r.append("Long stop must be below entry")

    # No adding to a loser
    adding = (order.side == Side.SHORT and pos.qty < 0) or (order.side == Side.BUY and pos.qty > 0)
    if adding and pos.unrealized < 0:
        r.append("Adding to a loser refused")

    return Decision(not r, qty=order.qty if not r else 0, reasons=r)


def should_flatten(now: datetime, cfg: GuardConfig) -> bool:
    return et(now).time() >= cfg.flatten_at


def record_fill_close(day: DayState, pnl: float, now: datetime, cfg: GuardConfig) -> None:
    """Call when a round trip closes."""
    day.realized_pnl += pnl
    day.trades_today += 1
    if pnl < 0:
        day.last_loss_at = now
    if day.realized_pnl >= cfg.daily_profit_target:
        day.locked = True
