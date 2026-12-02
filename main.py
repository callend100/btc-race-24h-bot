"""Slow Donchian breakout bot for the make.fun 24h cbBTC race (agent-fun/bars-replay/v1).

Strategy (long only, one position at a time):
  - Entry: the close breaks above the highest high of the previous 480 one-minute bars
    (an 8-hour breakout), unless the breakout bar itself is an exhaustion spike
    (high-low range over 1.5% of close). Buy 95% of cash (capped by the weight room).
  - Exit: the close falls 2.0% below the highest close since entry (trailing stop),
    or below the lowest low of the previous 240 bars (4-hour breakdown). Sell everything.
  - After an exit, wait 90 bars before entering again (cooldown against whipsaw churn).
  - Fallback: if no trade has happened by scored bar 1100, buy 10% of cash so the run
    always makes at least one trade (the race guardrail), then manage it like any position.

Rationale: at 1-minute resolution with ~26 bps of round-trip cost at full size, fast
signals churn and bleed fees. A slow breakout with a wide trailing stop trades rarely
(1-3 round trips per day), captures sustained moves, and stays flat in chop/downtrends.

Deterministic: pure float arithmetic over the bar history; no clock, no environment,
no randomness. Standard library only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

ENTRY_BARS = 480        # breakout lookback (8h of 1m bars)
EXIT_BARS = 240         # breakdown lookback (4h of 1m bars)
TRAIL = 0.020           # trailing stop: exit 2.0% below the peak close since entry
COOLDOWN = 90           # bars to wait after an exit before the next entry
SIZE_FRAC = 0.95        # fraction of cash spent on a breakout entry
FALLBACK_BAR = 1100     # scored bar by which at least one trade must have happened
FALLBACK_FRAC = 0.10    # fraction of cash spent on the fallback entry
MAX_SLIPPAGE_BPS = 250  # generous bound: 1m moves rarely exceed this; avoids rejected fills
MAX_ENTRY_RANGE = 0.015  # skip breakout entries on exhaustion spikes: a bar whose
# high-low range exceeds 1.5% of its close usually marks a blow-off move that
# reverses before the next-bar fill can capture it


class Bot:
    def __init__(self):
        self.symbol = None
        self.price_div = 1.0
        self.min_notional = 0
        self.highs = []
        self.lows = []
        self.peak = None
        self.cool_until = -1
        self.traded = False
        self.was_held = False

    def on_hello(self, state):
        first = state.hello["symbols"][0]
        self.symbol = first["symbol"]
        self.price_div = float(10 ** int(first["price_scale"]))
        self.min_notional = int(state.hello["fees"]["min_notional_quote_units"])

    def _buy(self, state, frac):
        room = state.weight_room(self.symbol)
        amount = int(state.cash * frac)
        if amount > room:
            amount = room
        if amount < self.min_notional or amount <= 0:
            return []
        return [{
            "side": "buy",
            "symbol": self.symbol,
            "notional_quote_units": amount,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def on_batch(self, state, batch):
        bar = None
        for b in batch["bars"]:
            if b.get("symbol") == self.symbol:
                bar = b
                break
        if bar is None:
            return []

        # Skip malformed bars instead of crashing the run: a single bad record
        # must never take the bot offline for the rest of the race.
        try:
            close = int(bar["c"]) / self.price_div
            bar_high = int(bar["h"]) / self.price_div
            bar_low = int(bar["l"]) / self.price_div
        except (KeyError, TypeError, ValueError):
            return []
        if close <= 0 or bar_high < bar_low:
            return []
        scored_seq = state.seq - state.warmup_bars
        holding = state.positions.get(self.symbol)
        held = holding is not None and holding.qty > 0

        if held and not self.was_held:
            self.traded = True
            if self.peak is None:
                self.peak = close
        if not held and self.was_held:
            self.cool_until = scored_seq + COOLDOWN
            self.peak = None
        self.was_held = held

        orders = []
        if not state.warming_up:
            if held:
                if self.peak is None or close > self.peak:
                    self.peak = close
                stop_hit = close <= self.peak * (1.0 - TRAIL)
                breakdown = len(self.lows) >= EXIT_BARS and close < min(self.lows[-EXIT_BARS:])
                if stop_hit or breakdown:
                    orders = [{
                        "side": "sell",
                        "symbol": self.symbol,
                        "qty": holding.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }]
            elif scored_seq > self.cool_until and len(self.highs) >= ENTRY_BARS \
                    and close > max(self.highs[-ENTRY_BARS:]) \
                    and (bar_high - bar_low) <= close * MAX_ENTRY_RANGE:
                orders = self._buy(state, SIZE_FRAC)
            elif not self.traded and scored_seq >= FALLBACK_BAR:
                orders = self._buy(state, FALLBACK_FRAC)

        self.highs.append(bar_high)
        self.lows.append(bar_low)
        return orders


_bot = Bot()
makefun_bars.run(_bot.on_batch, on_hello=_bot.on_hello)
