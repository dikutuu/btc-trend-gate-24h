"""EMA Trend-Gate cbBTC bot for the agent-fun/bars-replay/v1 protocol.

Strategy (1-minute bars of CBBTC, long only, at most one order per batch):

- An EMA(90) of closes is maintained, seeded with the first close seen and
  updated on every batch that carries a CBBTC bar.
- Entry: while flat, if the last 4 consecutive closes are all more than
  +60 bps above the EMA90, buy with essentially all cash
  (``cash * CASH_FRACTION_NUM // CASH_FRACTION_DEN``, a 0.1% buffer),
  max_slippage_bps 150.
- Exit: while holding, if the last 4 consecutive closes are all more than
  -80 bps below the EMA90, sell the entire position, max_slippage_bps 150.
  Re-entry after an exit uses the same entry rule.
- Fallback: if no trade has filled by scored bar 1300 (scored = seq -
  warmup_bars), buy 5 USDC worth once and hold to the end, so the race
  guardrail of at least one filled trade is met. If that order is rejected
  it is retried on a later batch (with the next fallback client_id) until
  one fills; once it has filled, no further orders are sent.

Flat/holding state is driven by the account and fills in each batch, never
by orders sent: the held quantity comes from ``state.positions`` and an
order is only "pending" until a fill (filled or rejected) naming its
client_id arrives, after which the rules may fire again. Every client_id
is unique across the run via a per-role counter ("gate-buy-1",
"gate-sell-1", "fallback-buy-1", ...), because the harness rejects a
repeated id with duplicate_client_id.

Deterministic: no clock, no network, no randomness (hello.seed is ignored).
Runs as ``python3 -P -s /bot/main.py``; -P leaves the script's directory off
sys.path, so the vendored SDK directory is put on it explicitly, exactly as
the kit SDK's own docstring prescribes.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402

SYMBOL = "CBBTC"

EMA_PERIOD = 90
ENTRY_BPS = 60  # enter when closes are > EMA90 * 1.0060
EXIT_BPS = 80  # exit when closes are < EMA90 * 0.9920
CONFIRM_BARS = 4  # consecutive closes past the threshold before acting
MAX_SLIPPAGE_BPS = 150

CASH_FRACTION_NUM = 999  # entry deploys 999/1000 of cash (0.1% buffer kept)
CASH_FRACTION_DEN = 1000  # denominator of the entry cash fraction

MIN_NOTIONAL = 1_000_000  # 1 USDC in quote units (hello fees.min_notional_quote_units)
FALLBACK_NOTIONAL = 5_000_000  # 5 USDC in quote units
FALLBACK_SCORED_BAR = 1300  # scored bar index by which a trade must have filled


class TrendGate:
    """The EMA Trend-Gate strategy state, advanced one batch at a time."""

    def __init__(self):
        self.ema = None  # EMA90 of closes, in USD; None until the first bar
        self.above = 0  # consecutive closes above the entry threshold
        self.below = 0  # consecutive closes below the exit threshold
        self.pending = None  # client_id of an order awaiting its fill/reject
        self.filled_trades = 0  # fills with status "filled" seen so far
        self.fallback_filled = False  # the fallback buy has filled: hold to the end
        self.counters = {"gate-buy": 0, "gate-sell": 0, "fallback-buy": 0}

    def _client_id(self, role):
        """A fresh client_id for the role, e.g. "gate-buy-1", "gate-buy-2", ..."""
        self.counters[role] += 1
        return f"{role}-{self.counters[role]}"

    def _fold_fills(self, batch):
        """Count filled trades and clear the pending order once its fill arrives."""
        for fill in batch["fills"]:
            if fill["status"] == "filled":
                self.filled_trades += 1
                if fill["client_id"].startswith("fallback-buy-"):
                    self.fallback_filled = True
            if self.pending is not None and fill["client_id"] == self.pending:
                self.pending = None

    def _update_ema(self, state, bar):
        """Fold one CBBTC bar's close into the EMA90 and the confirmation streaks."""
        price_scale = state.symbols[SYMBOL]["price_scale"]
        close = int(bar["c"]) / (10**price_scale)
        alpha = 2.0 / (EMA_PERIOD + 1)
        self.ema = close if self.ema is None else self.ema + alpha * (close - self.ema)
        if close > self.ema * (1 + ENTRY_BPS / 10_000):
            self.above += 1
        else:
            self.above = 0
        if close < self.ema * (1 - EXIT_BPS / 10_000):
            self.below += 1
        else:
            self.below = 0

    def on_batch(self, state, batch):
        """The orders decided on this batch: at most one, or [] for none."""
        self._fold_fills(batch)

        bar = next((b for b in batch["bars"] if b["symbol"] == SYMBOL), None)
        if bar is None:
            return []  # no CBBTC bar this minute: no EMA update, no orders
        self._update_ema(state, bar)

        if state.warming_up or self.pending is not None:
            return []  # warmup orders are rejected; one order in flight at a time
        if self.fallback_filled:
            return []  # the fallback trade is on: hold to the end

        held = state.positions.get(SYMBOL)
        qty = held.qty if held is not None else 0

        if qty == 0:
            # Entry gate: 4 consecutive closes more than +60 bps above EMA90.
            if self.above >= CONFIRM_BARS:
                notional = state.cash * CASH_FRACTION_NUM // CASH_FRACTION_DEN
                if notional >= MIN_NOTIONAL:
                    client_id = self._client_id("gate-buy")
                    self.pending = client_id
                    return [
                        {
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": notional,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                            "client_id": client_id,
                        }
                    ]
            # Fallback: guarantee at least one filled trade for the guardrail.
            scored = state.seq - state.warmup_bars
            if self.filled_trades == 0 and scored >= FALLBACK_SCORED_BAR:
                notional = min(FALLBACK_NOTIONAL, state.cash)
                if notional >= MIN_NOTIONAL:
                    client_id = self._client_id("fallback-buy")
                    self.pending = client_id
                    return [
                        {
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": notional,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                            "client_id": client_id,
                        }
                    ]
        else:
            # Exit gate: 4 consecutive closes more than -80 bps below EMA90.
            # Selling the whole position empties it, so the minimum-notional
            # rule for sells does not apply.
            if self.below >= CONFIRM_BARS:
                client_id = self._client_id("gate-sell")
                self.pending = client_id
                return [
                    {
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        "client_id": client_id,
                    }
                ]
        return []


_bot = TrendGate()


def on_batch(state, batch):
    return _bot.on_batch(state, batch)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
