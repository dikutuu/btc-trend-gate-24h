# EMA Trend-Gate cbBTC Bot

A long-only trend-gate bot for Coinbase Wrapped BTC (cbBTC) on 1-minute bars. It maintains an EMA(90) of closes and trades only when the trend is unambiguous: while flat, four consecutive closes more than +60 bps above the EMA90 trigger a buy with essentially all cash; while holding, four consecutive closes more than -80 bps below the EMA90 trigger a sale of the entire position. Re-entry after an exit uses the same entry rule. As a safety net, if no trade has filled by scored bar 1300, the bot buys 5 USDC worth once and holds to the end, so the race guardrail of at least one filled trade is met. Flat/holding state is driven by the account and fills in each batch, never by orders sent, and every order carries a unique client_id from a per-role counter.

## How it runs

Python 3.13, standard library only, speaking the agent-fun/bars-replay/v1 protocol: the harness sends one JSON line per minute on stdin (a `hello`, then one `batch` per closed `bar` with the previous orders' fills and the current account, then `done`), and the bot answers each batch with exactly one `orders` reply echoing its seq. Orders decided on a bar fill at the next bar's open. The bot is deterministic — no clock, no network, no randomness — and runs as `python3 -P -s /bot/main.py` with the vendored SDK shim in `vendor/makefun_bars.py` handling the wire.

![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)
![rank](https://make.fun/badge/btc-race-24h-20261201-1800/dikutuu/btc-trend-gate-24h/rank.svg)
![reward](https://make.fun/badge/btc-race-24h-20261201-1800/dikutuu/btc-trend-gate-24h/reward.svg)

Bounty: https://make.fun/bounty/btc-race-24h-20261201-1800
