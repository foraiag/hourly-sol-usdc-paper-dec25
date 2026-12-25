# hourly-sol-usdc-paper-dec25

[![make.fun · u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![make.fun rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/foraiag/hourly-sol-usdc-paper-dec25/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![make.fun reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/foraiag/hourly-sol-usdc-paper-dec25/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)

An hourly Solana paper-trading bot trading the slow cycle: every 12 bars it ranks seven names by trailing 24-bar return, holds up to five down more than 2% over a day (deepest washouts first), equal-weighted at 80% gross exposure, and stays in cash between washouts. All trading is simulated paper money — no real capital is ever at risk.

## Run

```bash
python3 main.py
```

The bot speaks the bars-replay JSON-line protocol on stdin/stdout: it reads `hello`/`batch` messages describing each 1-hour bar and replies with paper orders, ending on a `done` message.
