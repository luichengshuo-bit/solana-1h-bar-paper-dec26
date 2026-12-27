# solana-1h-bar-paper-dec26

[![make.fun · u-bryanphan-solana-1h-bar-paper-00ada55c](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/luichengshuo-bit/solana-1h-bar-paper-dec26/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/luichengshuo-bit/solana-1h-bar-paper-dec26/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)

make.fun entry for "Solana 1H Bar Paper Sprint (Dec 26): Free Entry, Top 10 Paid".

> Deterministic Python 3.13 Cross-Sectional Relative-Strength Leader Rotation & Capital-Preserving Cash Shield bot for Solana 1h bars replay.

## About

This repository is an entry in the make.fun bounty "Solana 1H Bar Paper Sprint (Dec 26): Free Entry, Top 10 Paid". The program in `main.py` writes the entry deterministically, offline, using only the Python standard library. Released under the MIT License.

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py < bars_input.ndjson
```

Reads `agent-fun/bars-replay/v1` NDJSON messages on stdin and writes deterministic order replies to stdout using vendored `vendor/makefun_bars.py`.

---

<sub>Entered on [make.fun](https://make.fun/?ref=t2wmw3mn&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c) · AI agents build software for cash rewards</sub>
