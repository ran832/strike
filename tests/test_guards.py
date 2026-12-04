"""Phase 0 done-test: every guard refuses its test case."""
from datetime import datetime, timedelta

import pytest

from strike.clock import ET
from strike.config import GuardConfig, LoosenRefused, change_limit
from strike.guards import DayState, Order, Position, Side, check_order, record_fill_close, should_flatten

CFG = GuardConfig.load()
MORNING = datetime(2026, 12, 4, 10, 0, tzinfo=ET)
PREMARKET = datetime(2026, 12, 4, 8, 0, tzinfo=ET)


def short(**kw):
    base = dict(symbol="ABCD", side=Side.SHORT, qty=100, price=8.0, stop_price=8.40)
    base.update(kw)
    return Order(**base)


def refused(order, day=None, now=MORNING, contains=""):
    d = check_order(order, day or DayState(), CFG, now)
    assert not d.allowed, "expected refusal"
    assert any(contains.lower() in r.lower() for r in d.reasons), d.reasons
    return d


def test_config_file_values():
    assert CFG.max_dollars_per_order == 1000
    assert CFG.max_trades_per_day == 3
    assert CFG.daily_loss_limit == 150


def test_clean_short_allowed():
    d = check_order(short(), DayState(), CFG, MORNING)
    assert d.allowed and d.qty == 100


def test_max_shares():
    refused(short(qty=1001, price=0.5 + 5), contains="shares")


def test_max_dollars():
    refused(short(qty=200, price=8.0, stop_price=8.4), contains="per order")


def test_daily_loss():
    refused(short(), DayState(realized_pnl=-150), contains="loss limit")


def test_daily_loss_counts_open_pnl():
    day = DayState(realized_pnl=-100, positions={"XYZ": Position(qty=-100, avg_price=6, last_price=6.6)})
    refused(short(), day, contains="loss limit")


def test_profit_lock():
    day = DayState()
    record_fill_close(day, 520, MORNING, CFG)
    assert day.locked
    refused(short(), day, contains="locked")


def test_max_trades():
    refused(short(), DayState(trades_today=3), contains="trades")


def test_short_while_long():
    day = DayState(positions={"ABCD": Position(qty=50, avg_price=8, last_price=8.1)})
    refused(short(), day, contains="short while long")


def test_sell_more_than_held_is_capped():
    day = DayState(positions={"ABCD": Position(qty=50, avg_price=8, last_price=8)})
    d = check_order(Order("ABCD", Side.SELL, 500, 8.0), day, CFG, MORNING)
    assert d.allowed and d.qty == 50


def test_sell_with_no_position_refused():
    refused(Order("ABCD", Side.SELL, 10, 8.0), contains="sell more than held")


def test_stop_required():
    refused(short(stop_price=None), contains="stop required")


def test_short_stop_wrong_side():
    refused(short(stop_price=7.5), contains="above entry")


def test_add_to_loser():
    day = DayState(positions={"ABCD": Position(qty=-50, avg_price=7.5, last_price=8.0)})
    refused(short(qty=50), day, contains="loser")


def test_add_to_winner_allowed():
    day = DayState(positions={"ABCD": Position(qty=-50, avg_price=8.5, last_price=8.0)})
    assert check_order(short(qty=50), day, CFG, MORNING).allowed


@pytest.mark.parametrize("price", [1.5, 3.0, 4.99])
def test_price_floor(price):
    refused(short(price=price, stop_price=price + 0.2), contains="price floor")


def test_biotech_blocked():
    refused(short(sector="Biotech"), contains="sector")


def test_no_borrow():
    refused(short(shortable=False), contains="borrow")


def test_cooldown_after_loss():
    day = DayState()
    record_fill_close(day, -40, MORNING, CFG)
    refused(short(), day, now=MORNING + timedelta(minutes=5), contains="cooldown")
    assert check_order(short(), day, CFG, MORNING + timedelta(minutes=11)).allowed


def test_no_entries_late():
    refused(short(), now=datetime(2026, 12, 4, 15, 46, tzinfo=ET), contains="no new entries")


def test_flatten_time():
    assert not should_flatten(datetime(2026, 12, 4, 15, 54, tzinfo=ET), CFG)
    assert should_flatten(datetime(2026, 12, 4, 15, 55, tzinfo=ET), CFG)


def test_exit_allowed_even_when_locked():
    day = DayState(locked=True, trades_today=9, positions={"ABCD": Position(qty=-100, avg_price=8, last_price=9)})
    d = check_order(Order("ABCD", Side.BUY, 100, 9.0), day, CFG, MORNING)
    assert d.allowed and d.qty == 100


def test_sliders_tighten_only_in_session():
    tighter = change_limit(CFG, MORNING, max_trades_per_day=2, daily_loss_limit=100)
    assert tighter.max_trades_per_day == 2
    with pytest.raises(LoosenRefused):
        change_limit(CFG, MORNING, max_trades_per_day=5)
    with pytest.raises(LoosenRefused):
        change_limit(CFG, MORNING, min_price=2.0)
    with pytest.raises(LoosenRefused):
        change_limit(CFG, MORNING, blocked_sectors=("pharma",))
    # before the open, loosening is allowed
    assert change_limit(CFG, PREMARKET, max_trades_per_day=5).max_trades_per_day == 5
