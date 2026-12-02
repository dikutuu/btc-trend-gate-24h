# btc-trend-gate-24h

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/dikutuu/btc-trend-gate-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/dikutuu/btc-trend-gate-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

An EMA trend-gate bot for cbBTC on 1-minute bars: it holds a full position only while the trend is up — entering after 4 consecutive closes above EMA90 + 60 bps and exiting after 4 consecutive closes below EMA90 − 80 bps — so it rides up days like buy-and-hold while sitting in cash through down days. A $5 fallback buy late in the window guarantees the race's minimum-trade guardrail. Python 3.13 standard library only, speaking the agent-fun/bars-replay/v1 protocol (hello, batch, orders, bar) over NDJSON stdin/stdout.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=sdmgxney&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
