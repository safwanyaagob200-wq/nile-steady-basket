[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/safwanyaagob200-wq/nile-steady-basket/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/safwanyaagob200-wq/nile-steady-basket/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

# predicted.gg Paper-Trading Basket

A paper-only, low-turnover ETF basket for predicted.gg US equities. It uses a
fixed 12-ETF target allocation, buys once, holds, and trims only when the paper
account drops into a protected range. No real money is involved.

## Strategy rationale

The allocation is built around MPPM with `gamma = 10`, which places a strong
penalty on portfolio variance. Rather than levering into risk, the strategy keeps
a diversified 46% equity/ETF exposure and holds 54% cash. The 12 symbols span
large-cap US equity (SPY, QQQ, DIA, IWM), gold (GLD), sector and style ETFs
(XLV, XLP, XLU, SCHD, VTV, XLE), and international equity (EFA), so a single
factor or sector moving does not dominate the book.

Target notionals sum to 46,000 against a 100,000 paper account:

`SPY 12000, QQQ 7000, DIA 4000, IWM 3000, GLD 4000, XLV 3000, XLP 3000, XLU 2000, SCHD 2500, VTV 2500, XLE 1500, EFA 1500`

The design prioritizes low turnover: one basket buy when needed, then hold. It
does not chase daily moves or churn the book. If the account is below the full
100,000 paper starting equity, notionals are scaled proportionally so exposure
remains 46% of whatever equity exists. If the account is at or above 100,000,
the full 46,000 target is used.

## Drawdown guards

- **Buy guard:** no new buys when equity is below 96,000. This stops adding
  exposure after roughly a 4% drawdown.
- **Trim guard:** when equity falls below 94,000, the bot sells half of every
  position's quantity. This reduces risk before a deeper decline.

Guards are based on account equity, not isolated symbol price moves. Because
orders are market orders with day time-in-force and deterministic ids, replays
are idempotent: held symbols are skipped and existing client order ids are not
reused.

## Files

- `strategy.py` - pure basket/order logic, no network, no API keys.
- `bot.py` - stdlib-only CLI (`urllib`) for dry-run and live paper orders.
- `main.py` - copies repo-root `PREDICTED.json` to `/output/PREDICTED.json`.
- `test_strategy.py` - stdlib `unittest` coverage of the basket, ids, skip logic,
  drawdown guards, and trimming.

## Run

Run the unit tests:

```bash
python -m unittest -v test_strategy.py
```

Dry run (default): prints the planned orders as JSON and places nothing.

```bash
python bot.py --dry-run
```

Live paper orders (requires env vars):

```bash
CT_API_KEY=your_key COMMIT8=your_commit8 python bot.py --live
```

Trim mode (live):

```bash
CT_API_KEY=your_key COMMIT8=your_commit8 python bot.py --live --trim
```

Mirror the prediction file:

```bash
python main.py
```

`main.py` creates `/output` if needed, copies `PREDICTED.json` from the repo
root to `/output/PREDICTED.json` when present, prints a clear message when it is
absent, and exits 0 either way.

## Environment variables

- `CT_API_KEY` - predicted.gg API key used only for `--live` requests. Never
  commit it and never print it.
- `COMMIT8` - commit identifier embedded in deterministic order ids as
  `mf1.<commit8>.<n>`.

The `.gitignore` excludes `.env`, `__pycache__/`, `*.log`, and
`agent-secret.json`. Keep all secrets out of git and shells history where
possible.

## Paper only

This repository is paper trading only. It does not move real money and should
not be treated as investment advice. Test against the paper account before any
real-world use, and review the API's order semantics before enabling live mode.

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
