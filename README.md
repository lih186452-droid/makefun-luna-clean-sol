![make.fun bounty](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998.svg)
![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/lih186452-droid/makefun-luna-clean-sol/rank.svg)
![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/lih186452-droid/makefun-luna-clean-sol/reward.svg)

[make.fun bounty](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998)

# Hourly Solana dip buyer

The bot looks for laggards starting to recover. It checks how many symbols gained over the last three hours and normally opens positions only when that fraction rises or reaches 40%. It uses whatever history is available at startup.

Every eight hours it ranks up to four picks by short returns, distance below a short EMA and the fraction of recent declines followed by a flat or rising close. It skips steep drops. Breadth sets a 30–90% allocation budget. Recent volatility and smaller weights for FARTCOIN, POPCAT and WIF can reduce exposure further. Orders use available cash without anticipating sale proceeds.

Hourly exits cover a 5% loss or gain, a failed recovery after ten hours and a 24-hour holding limit. At 10% drawdown the target budget falls by 60%. At 16% the bot requests liquidation. Next-open fills can overshoot those thresholds.

From hour 48, fewer than eight fills trigger small sales or purchases. This fallback can bypass the normal dip and breadth filters. Rejections do not count. New positions stop at hour 66. The full dev replay keeps that same cutoff, so it spends much of the second half in cash.

## Run

Use Node 22.18+ and Python 3.10+. No packages are required.

```sh
node main.ts < replay.ndjson
python3 backtest.py
python3 backtest.py ../u-luna-dev-clean-hourly-solana-7ff27998-kit/dataset
```

The first command takes an agent-fun/bars-replay/v1 stream and prints one reply per batch. The other commands run the same test with the default or explicit dataset path.

## Dev replay

Each run starts with 10,000 USDC and empty history. The simulator charges 15 basis points per next-open fill and marks remaining holdings at the final close. Equal-weight buy-and-hold buys all seven symbols at the second bar’s open. The simulator omits pool depth and price impact. These are local estimates.

| Start bar | Bot % | Buy and hold % | Excess (pp) | Fills | Max drawdown % |
|---|---:|---:|---:|---:|---:|
| Full 136 bars | -0.040 | -8.444 | 8.404 | 28 | 2.912 |
| 0 | -0.145 | -6.608 | 6.463 | 23 | 2.912 |
| 8 | -0.467 | -2.946 | 2.478 | 25 | 3.339 |
| 16 | 0.586 | -5.739 | 6.325 | 16 | 0.751 |
| 24 | 1.121 | 4.115 | -2.995 | 21 | 0.910 |
| 32 | -2.067 | 0.103 | -2.170 | 23 | 2.307 |
| 40 | -1.429 | -0.981 | -0.448 | 30 | 2.560 |
| 48 | -2.634 | -4.825 | 2.191 | 28 | 2.634 |
| 56 | -2.380 | -4.098 | 1.718 | 33 | 3.221 |
| 64 | -1.700 | -2.848 | 1.148 | 26 | 2.771 |

Across nine overlapping 72-hour windows the bot beat buy-and-hold six times (66.7%). Mean returns were -1.013% versus -2.647%. Mean excess was 1.634 percentage points and median excess was 1.718.

Moving from four-hour to eight-hour rebalancing raised median excess from 1.140 points and reduced worst drawdown from 4.783%, though wins fell from seven to six. The bot lost money in seven windows and lagged both rising benchmarks. These same windows informed the revision, so they offer limited evidence about a future rally.
