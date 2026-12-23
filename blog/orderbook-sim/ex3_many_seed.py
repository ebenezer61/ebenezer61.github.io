# ex3_many_seed.py — headless multi-seed comparison, no rendering, no sleep.
#
#   python3 ex3_many_seed.py            # 20 seeds x 60s x 3 modes
#
# Modes:
#   baseline  market makers and the value trader observe the true fair
#   noisy     they observe fair + Gaussian noise (their belief)
#   informed  noisy, plus an informed trader who sees fair jumps early
#
# The matching engine is imported from orderbook_sim.py; only the
# agent logic is repeated here, with a mode switch.

import random
import statistics
from collections import defaultdict

from ex2_unknown_fair import OrderBook

FPS = 5


def one_run(seed, mode, seconds=60):
    rng = random.Random(seed)
    book = OrderBook()
    fair = 10000
    jump_at, jump_size = None, 0
    spreads, track = [], []

    for tick in range(seconds * FPS):
        if mode == "informed" and jump_at is None and rng.random() < 0.004:
            jump_at = tick + 5
            jump_size = rng.choice([-40, -30, 30, 40])
        if jump_at is not None and tick == jump_at:
            fair += jump_size
            jump_at = None
        fair += rng.choice([-2, -1, 0, 0, 1, 2])

        # market makers
        for mm in ("mm1", "mm2"):
            if rng.random() < 0.5:
                book.cancel_owner(mm)
                half = rng.randint(2, 5)
                belief = fair if mode == "baseline" \
                    else fair + round(rng.gauss(0, 3))
                book.submit("buy", belief - half, rng.randint(5, 20), mm)
                book.submit("sell", belief + half, rng.randint(5, 20), mm)

        # noise traders
        for _ in range(rng.randint(1, 4)):
            side = rng.choice(["buy", "sell"])
            qty = rng.randint(1, 15)
            if rng.random() < 0.4:
                book.submit(side, None, qty, "noise")
            else:
                book.submit(side, fair + rng.randint(-8, 8), qty, "noise")

        # value trader
        belief = fair if mode == "baseline" \
            else fair + round(rng.gauss(0, 5))
        book.cancel_owner("value")  # drop leftovers: no self-trading
        ask, bid = book.best_ask(), book.best_bid()
        if ask is not None and ask < belief - 3:
            book.submit("buy", ask, rng.randint(5, 25), "value")
        if bid is not None and bid > belief + 3:
            book.submit("sell", bid, rng.randint(5, 25), "value")

        # informed trader: sees the coming jump 5 ticks early
        if jump_at is not None:
            side = "buy" if jump_size > 0 else "sell"
            book.submit(side, None, 10, "informed")

        bid, ask = book.best_bid(), book.best_ask()
        if bid is not None and ask is not None:
            spreads.append(ask - bid)
            track.append(abs((bid + ask) / 2 - fair))

    # PnL per owner: cash + inventory marked at the final fair value
    cash, inv = defaultdict(int), defaultdict(int)
    for price, qty, side, maker, taker in book.trades:
        buyer, seller = (taker, maker) if side == "buy" else (maker, taker)
        cash[buyer] -= price * qty
        inv[buyer] += qty
        cash[seller] += price * qty
        inv[seller] -= qty
    pnl = {o: (cash[o] + inv[o] * fair) / 100 for o in cash}
    pnl["mm"] = pnl.pop("mm1", 0) + pnl.pop("mm2", 0)

    return {
        "trades_per_sec": len(book.trades) / seconds,
        "spread": statistics.mean(spreads),
        "track": statistics.mean(track),
        "pnl": pnl,
    }


def main():
    seeds = range(20)
    for mode in ("baseline", "noisy", "informed"):
        rows = [one_run(seed, mode) for seed in seeds]
        print(f"{mode}:")
        for key, label in (("trades_per_sec", "trades/sec"),
                           ("spread", "avg spread (ticks)"),
                           ("track", "mean |mid-fair| (ticks)")):
            values = [r[key] for r in rows]
            print(f"  {label:26s} {statistics.mean(values):6.2f} "
                  f"+/- {statistics.pstdev(values):.2f}")
        for owner in ("mm", "noise", "value", "informed"):
            values = [r["pnl"].get(owner, 0) for r in rows]
            if any(values):
                print(f"  PnL {owner:22s} {statistics.mean(values):+6.2f} "
                      f"+/- {statistics.pstdev(values):.2f}")


if __name__ == "__main__":
    main()

