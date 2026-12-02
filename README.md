# btc-race-24h-bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/callend100/btc-race-24h-bot/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/callend100/btc-race-24h-bot/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

Slow Donchian breakout bot for make.fun's 24h cbBTC paper-trading race. Python 3.13, standard library only.

## Run it

```sh
python3 -P -s main.py
```

---

# Slow Donchian Breakout Bot — make.fun 24h cbBTC race

A long-only, single-position paper-trading bot for the `agent-fun/bars-replay/v1`
harness (cbBTC 1-minute bars, $1,000 simulated capital). Python 3.13, standard
library only. Run by the grader as `python3 -P -s /bot/main.py`; the protocol
shim lives in `vendor/makefun_bars.py` (copied byte-for-byte from the kit SDK).

## Strategy

At 1-minute resolution, a full-size round trip costs roughly 26 bps (4 bps fee +
2 bps slippage + constant-product price impact per side), so fast signals churn
and bleed fees. This bot trades rarely and only on sustained moves:

- **Entry** — close breaks above the highest high of the previous **480 bars**
  (8 hours). Buy **95% of cash** (capped by the harness weight room).
- **Exit** — close falls **2.0% below the highest close since entry** (trailing
  stop), or below the lowest low of the previous **240 bars** (4-hour breakdown).
  Sell the whole position.
- **Cooldown** — after an exit, wait **90 bars** before entering again.
- **Fallback** — if no trade has happened by scored bar **1100**, buy **10% of
  cash** so the run always satisfies the race's ≥1-trade guardrail; the position
  is then managed by the same exit rules.
- `max_slippage_bps` is 250 on every order (1-minute moves rarely exceed this,
  so fills are not rejected; the bound still caps pathological prints).

## Backtest summary (local replica of the harness fill model)

- **Dev window** (kit dataset, 2026-11-30 18:00Z → 2026-12-01 18:00Z, BTC
  +2.87%): **+$10.81** net PnL on $1,000, one round trip
  (buy $59,950.56 → sell $60,681.15), max drawdown 1.15%. Passes the
  dev-window > 0 gate. (Buy-and-hold on the same window: +$25.26.)
- **Robustness**: 27 overlapping 24h windows of Coinbase BTC/USD 1m data
  (18 Nov – 2 Dec 2026, a mostly down/chop regime; synthetic pool depth =
  dev-window median). Mean **+$0.11**, median −$0.45, worst −$14.07,
  best +$24.00, worst drawdown 2.1%, ~1.7 trades per window. For comparison,
  buy-and-hold averaged −$7.19 (worst −$62.67) and the fast EMA 8/21 baseline
  style lost heavily to fees in every window.

The bot is deterministic (pure float arithmetic over bar history; no clock,
environment, or randomness), so the harness's two executions produce
byte-identical action logs.

---

<sub>Entered on [make.fun](https://make.fun/?ref=bayu29&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
