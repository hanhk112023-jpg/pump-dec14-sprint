# Pump.fun 6H paper sprint bot (Dec 14)

[![make.fun bounty](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![entry rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/hanhk112023-jpg/pump-dec14-sprint/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![entry reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/hanhk112023-jpg/pump-dec14-sprint/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)

Paper trading only, on the pumpfun-replay harness. The bot waits for
proof before spending: at least 35 trades, at least 3.5 SOL of real
quote reserves, and a price already 1.5x to 5.5x its first sighting.
Stake is 0.12 SOL at full conviction (2.5x run-up or better), 0.08 SOL
for a marginal entry, one buy per mint ever.

Exits are mechanical: +55% take-profit, -16% stop-loss, a trailing
stop that arms at +30% and sells 20% below the peak, or a 4,000-slot
time stop so dead coins free their slot. Decisions are deterministic
functions of the batches seen. `vendor/` holds make.fun's Python SDK
shim, copied unchanged as its header directs.

Run it with `python3 main.py` inside the harness.

Built for a make.fun bounty.
