"""Deterministic momentum bot for the pumpfun-replay paper sprint.

Paper money only. The bot waits for evidence before spending: a coin
must have traded at least 35 times, hold at least 3.5 SOL of real quote
reserves, and already trade between 1.5x and 5.5x the price first seen
for it. Stake is 0.12 SOL when the run-up is 2.5x or more, else
0.08 SOL, and each mint is bought at most once.

Exits are mechanical: take profit at +55% over cost, stop loss at
-16%, a trailing stop that arms once a position has been +30% and
sells 20% below that peak, or a 4,000-slot time stop. Every decision
is a pure function of the batches seen, so two runs agree byte for
byte. Position value is estimated from the curve's virtual reserves.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL
MIN_TRADES = 35
MIN_REAL_QUOTE = 7 * SOL // 2
MAX_REAL_QUOTE = 60 * SOL  # past this the curve is late; do not chase the top
MIN_RUNUP_NUM, MIN_RUNUP_DEN = 3, 2      # 1.5x
MAX_RUNUP_NUM, MAX_RUNUP_DEN = 11, 2     # 5.5x
STRONG_RUNUP_NUM, STRONG_RUNUP_DEN = 5, 2  # 2.5x
STAKE_STRONG = 12 * SOL // 100
STAKE_WEAK = 8 * SOL // 100
TAKE_PROFIT_NUM, TAKE_PROFIT_DEN = 155, 100
STOP_LOSS_NUM, STOP_LOSS_DEN = 84, 100
TRAIL_ARM_NUM, TRAIL_ARM_DEN = 130, 100
TRAIL_DROP_NUM, TRAIL_DROP_DEN = 80, 100
TIME_STOP_SLOTS = 4000
SLIPPAGE_BPS = 1000

first_price = {}   # mint -> (virtual_quote, virtual_token) first seen
bought = set()     # mints already bought or decided against after a buy
buy_slot = {}      # mint -> slot of the buy decision
peak_ratio = {}    # mint -> (num, den) best value/cost seen


def price_parts(curve):
    if curve.virtual_token_reserves <= 0 or curve.virtual_quote_reserves <= 0:
        return None
    return curve.virtual_quote_reserves, curve.virtual_token_reserves


def runup_ok(mint, curve):
    """True/strong flag when the price has run up into the entry band."""
    seen = first_price.get(mint)
    now = price_parts(curve)
    if seen is None or now is None:
        return None
    # ratio = (now_q / now_t) / (seen_q / seen_t), compared cross-multiplied
    num = now[0] * seen[1]
    den = now[1] * seen[0]
    if num * MIN_RUNUP_DEN < den * MIN_RUNUP_NUM:
        return None
    if num * MAX_RUNUP_DEN > den * MAX_RUNUP_NUM:
        return None
    return num * STRONG_RUNUP_DEN >= den * STRONG_RUNUP_NUM


def exit_orders(state, slot, budget):
    orders = []
    for mint in list(state.positions):
        if len(orders) >= budget:
            break
        holding = state.positions[mint]
        curve = state.curves.get(mint)
        if curve is None or curve.complete or holding.cost_lamports <= 0:
            continue
        parts = price_parts(curve)
        if parts is None:
            continue
        # value/cost as a fraction: tokens * quote / (token_reserves * cost)
        num = holding.token_amount * parts[0]
        den = parts[1] * holding.cost_lamports
        peak = peak_ratio.get(mint)
        if peak is None or num * peak[1] > peak[0] * den:
            peak = (num, den)
            peak_ratio[mint] = peak
        take = num * TAKE_PROFIT_DEN >= den * TAKE_PROFIT_NUM
        stop = num * STOP_LOSS_DEN <= den * STOP_LOSS_NUM
        trail = (
            peak[0] * TRAIL_ARM_DEN >= peak[1] * TRAIL_ARM_NUM
            and num * peak[1] * TRAIL_DROP_DEN <= den * peak[0] * TRAIL_DROP_NUM
        )
        timed = slot - buy_slot.get(mint, slot) >= TIME_STOP_SLOTS
        if take or stop or trail or timed:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": SLIPPAGE_BPS,
            })
    return orders


def on_batch(state, batch):
    caps = state.hello["caps"]
    slot = int(batch.get("slot", 0))
    budget = caps["max_orders_per_batch"]
    orders = exit_orders(state, slot, budget)
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    for event in batch["events"]:
        mint = event["mint"]
        curve = state.curves.get(mint)
        if curve is None:
            continue
        if mint not in first_price:
            parts = price_parts(curve)
            if parts is not None:
                first_price[mint] = parts
        if mint in bought or mint in state.positions or curve.complete:
            continue
        if curve.trades < MIN_TRADES or curve.real_quote_reserves < MIN_REAL_QUOTE:
            continue
        if curve.real_quote_reserves > MAX_REAL_QUOTE:
            continue
        strong = runup_ok(mint, curve)
        if strong is None:
            continue
        stake = STAKE_STRONG if strong else STAKE_WEAK
        amount = min(stake, state.max_buy_lamports(mint))
        if amount < SOL // 100:
            continue
        if len(orders) >= budget or slots <= 0 or free < amount + tx:
            continue
        bought.add(mint)
        buy_slot[mint] = slot
        orders.append({
            "side": "buy",
            "mint": mint,
            "quote_lamports": amount,
            "max_slippage_bps": SLIPPAGE_BPS,
        })
        free -= amount + tx
        slots -= 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
