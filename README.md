# Strike

Local execution screen for catalyst-driven small-cap trading on IBKR.
Spec: Execution Tool Build Plan (Claude Doc) — https://claude.ai/artifact/1DcY55sKHfj4FJY1siK1rU

## Status

| Phase | What | State |
| --- | --- | --- |
| 0 | Guard engine (limits in code, tested on paper) | **built, tests pass** |
| 1 | Read-only montage (Massive + IBKR) | **screen built on mock data**; Massive/IBKR feeds next |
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

## Run the screen locally

```bash
uvicorn strike.app:app --port 8700
```

Open http://localhost:8700. On a phone, use Add to Home Screen.

## Deploy (Hostinger VPS, every device)

Strike runs once on the VPS in Docker; every device opens https://srv1888690.hstgr.cloud.
One shared guard state, so the trade count and loss limit cover all devices.
Caddy serves HTTPS with a password; Strike has no public port. Other apps on the box are untouched.

In the Hostinger browser terminal (as root):

```bash
git clone https://github.com/ran832/strike /opt/strike && bash /opt/strike/deploy/install.sh
```

Update later: `bash /opt/strike/deploy/install.sh`
