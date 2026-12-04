# Strike

Local execution screen for catalyst-driven small-cap trading on IBKR.
Spec: Execution Tool Build Plan (Claude Doc) — https://claude.ai/artifact/1DcY55sKHfj4FJY1siK1rU

## Status

| Phase | What | State |
| --- | --- | --- |
| 0 | Guard engine (limits in code, tested on paper) | **built, tests pass** |
| 1 | Read-only montage (Massive + IBKR) | not started |
| 2 | Order ticket and hotkeys | not started |
| 3 | Trigger engine | not started |
| 4 | Scanner, news, alerts | not started |
| 5 | AI copilot | not started |
| 6 | Go live | not started |

No other phase starts until Phase 0 passes.

## Run the tests

```bash
pip install -e ".[dev]"
pytest
```

## Guards

Limits live in `config/guards.toml`. During 9:30–16:00 ET they can only get tighter.
Exits are always allowed (capped at the position). Entries are refused on: no stop,
stop on the wrong side, adding to a loser, price under $5, biotech/pharma, no borrow,
over $1,000 or 1,000 shares, 3 trades done, −$150 day, +$500 day (locked),
10-minute cooldown after a loss, after 15:45 ET. Flatten at 15:55 ET.
