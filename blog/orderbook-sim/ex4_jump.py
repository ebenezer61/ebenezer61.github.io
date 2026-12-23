# 最小撮合模擬 — pure Python, standard library only.
#
# A continuous double auction (連續競價), like Taiwan's intraday
# tick-by-tick trading: orders arrive one by one and match immediately
# under price-time priority (價格優先、時間優先).
#
# Run:  python3 orderbook_sim.py            # 30 seconds of simulated market
#       python3 orderbook_sim.py 60         # 60 seconds
#       python3 orderbook_sim.py --selftest # check the matching rules
#
# Prices are integer ticks (1 tick = 0.01) so there is no float error.

import random
import sys
import time
from collections import deque


class Order:
    __slots__ = ("id", "side", "price", "qty", "owner")

    def __init__(self, oid, side, price, qty, owner):
        self.id = oid        # increasing id = arrival time (time priority)
        self.side = side      # "buy" or "sell"
        self.price = price    # limit price in ticks, None = market order
        self.qty = qty        # remaining quantity
        self.owner = owner


class OrderBook:
    """Price levels: dict price -> FIFO queue of orders."""

    def __init__(self):
        self.bids = {}   # buy orders resting in the book
        self.asks = {}   # sell orders resting in the book
        self.next_id = 1
        self.trades = []  # (price, qty, taker_side, maker, taker) for every fill

    def best_bid(self):
        return max(self.bids) if self.bids else None

    def best_ask(self):
        return min(self.asks) if self.asks else None

    def submit(self, side, price, qty, owner):
        """Send an order in. Returns the list of fills it got.

        Matching rule: while the order crosses the opposite best price,
        trade against the oldest order at that price, at *that* price
        (the resting maker's price). Whatever is left rests in the book
        (limit order) or is cancelled (market order).
        """
        order = Order(self.next_id, side, price, qty, owner)
        self.next_id += 1
        fills = []
        opposite = self.asks if side == "buy" else self.bids

        while order.qty > 0 and opposite:
            best = min(opposite) if side == "buy" else max(opposite)
            if price is not None:
                if side == "buy" and best > price:
                    break  # cheapest ask is above my limit: no trade
                if side == "sell" and best < price:
                    break  # highest bid is below my limit: no trade
            queue = opposite[best]
            maker = queue[0]  # oldest order at this price (time priority)
            traded = min(order.qty, maker.qty)
            order.qty -= traded
            maker.qty -= traded
            fills.append((best, traded))
            self.trades.append((best, traded, side, maker.owner, owner))
            if maker.qty == 0:
                queue.popleft()
                if not queue:
                    del opposite[best]

        if order.qty > 0 and price is not None:
            book = self.bids if side == "buy" else self.asks
            book.setdefault(price, deque()).append(order)
        return fills

    def cancel_owner(self, owner):
        """Cancel every resting order of one owner (market makers requote)."""
        for book in (self.bids, self.asks):
            for price in list(book):
                queue = deque(o for o in book[price] if o.owner != owner)
                if queue:
                    book[price] = queue
                else:
                    del book[price]

    def levels(self, side, n=8):
        """Top n price levels as [(price, total_qty), ...], best first."""
        book = self.bids if side == "buy" else self.asks
        prices = sorted(book, reverse=(side == "buy"))[:n]
        return [(p, sum(o.qty for o in book[p])) for p in prices]


# ---------------------------------------------------------------- agents
# Three kinds of traders generate the order flow. Prices emerge from
# their interaction; nobody is told what the "right" price path is.

def run(seconds=30, seed=42):
    rng = random.Random(seed)
    book = OrderBook()
    fair = 10000  # latent fair value, 100.00, random-walks slowly
    fps = 5
    history = [] # t, last trade price) at every t
    jump_at, jump_size = None, 0  # a coming fair-value jump
    fear = 0.0 # market makers' fear: widens quotes after a shock
    halt_until = -1 # circuit breaker: no trading while tick < this

    print("\x1b[2J", end="")

    for tick in range(seconds * fps):
        start = time.monotonic()
        # -- Occasionally schedule a "fair jump."
        if jump_at is None and rng.random() < 0.004:
            # fat tail: mostly small jumps, occasionally a huge one
            size = rng.choices([30, 60, 120, 240],
                               weights=[60, 25, 10, 5])[0]
            jump_at = tick + 5
            jump_size = rng.choice([-1, 1]) * size
        if jump_at is not None and tick == jump_at:
            fair += jump_size
            fear = min(12, abs(jump_size) / 10)
            if abs(jump_size) >= 100:
                halt_until = tick + 25  # circuit breaker: halt 5s
            jump_at = None
        fear *= 0.98  # fear decays slowly
        if tick < halt_until:
            print("\x1b[H" + render(book, fair, tick / fps, history)
                  + "\n  *** CIRCUIT BREAKER: trading halted ***",
                  flush=True)
            time.sleep(max(0.0, 1 / fps - (time.monotonic() - start)))
            continue
        # --------------------
        fair += rng.choice([-2, -1, 0, 0, 1, 2])

        # market makers: quote both sides around fair value, requote often
        for mm in ("mm1", "mm2"):
            if rng.random() < 0.5:
                book.cancel_owner(mm)
                half = rng.randint(2, 5) + round(fear)
                belief = fair + round(rng.gauss(0, 3))  # noisy belief

                qty = rng.randint(5, 20)
                if fear > 6:
                    qty //= 3  # pull liquidity after a big shock
                book.submit("buy", belief - half, qty, mm)
                book.submit("sell", belief + half, qty, mm)

        # noise traders: random side, sometimes market, sometimes limit
        for _ in range(rng.randint(1, 4)):
            side = rng.choice(["buy", "sell"])
            qty = rng.randint(1, 15)
            if rng.random() < 0.4:
                book.submit(side, None, qty, "noise")  # market order
            else:
                offset = rng.randint(-8, 8)
                book.submit(side, fair + offset, qty, "noise")

        # value trader: buys when the ask is cheap vs fair, sells when rich
        belief = fair + round(rng.gauss(0, 5))  # noisier belief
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

        if book.trades:
            history.append((tick/fps, book.trades[-1][0]))
        print("\x1b[H" + render(book, fair, tick / fps, history), flush=True)
        time.sleep(max(0.0, 1 / fps - (time.monotonic() - start)))

    volume = sum(q for _, q, *_ in book.trades)
    last = f"{book.trades[-1][0] / 100:.2f}" if book.trades else "n/a"
    print(f"done: {len(book.trades)} trades, {volume} shares, "
          f"last price {last}")


def render(book, fair, elapsed, history):
    asks, bids = book.levels("sell"), book.levels("buy")
    peak = max([q for _, q in asks + bids] + [1])

    def bar(qty):  # scale bars to the deepest level shown
        return "█" * max(1, round(30 * qty / peak))

    lines = [f"  order book   t={elapsed:5.1f}s   fair={fair / 100:.2f}"]
    for price, qty in reversed(asks):
        lines.append(f"  \x1b[31m{price / 100:8.2f} {qty:4d} {bar(qty)}\x1b[0m")
    bid, ask = book.best_bid(), book.best_ask()
    if bid is not None and ask is not None:
        lines.append(f"  spread {(ask - bid) / 100:.2f}   "
                     f"mid {(bid + ask) / 200:.2f}")
    for price, qty in bids:
        lines.append(f"  \x1b[32m{price / 100:8.2f} {qty:4d} {bar(qty)}\x1b[0m")
    #lines.append("  price (mid) over time:")
    #lines.append("  " + sparkline(history[-60:]))
    recent = history[-8:]
    lines.append("  last trade price (oldest top, newest bottom):")
    for t, p in recent:
        lines.append(f"    t={t:5.1f}s  {p / 100:.2f}")
    if len(recent) >=2:
        change = (recent[-1][1] - recent[0][1]) / 100
        lines.append(f"  change over window: {change:+.2f}")
    lines.append("  recent trades:")
    for price, qty, side, *_ in book.trades[-6:]:
        arrow = "▲ buy " if side == "buy" else "▼ sell"
        lines.append(f"    {arrow} {qty:3d} @ {price / 100:.2f}")
    return "\x1b[K\n".join(lines) + "\x1b[K\x1b[J"

def selftest():
    book = OrderBook()
    # two asks at the same price: the earlier one fills first
    book.submit("sell", 10010, 5, "a")
    book.submit("sell", 10010, 5, "b")
    book.submit("sell", 10012, 10, "c")
    fills = book.submit("buy", 10012, 12, "me")  # sweeps two levels
    assert fills == [(10010, 5), (10010, 5), (10012, 2)], fills
    assert book.best_ask() == 10012
    # a limit buy below the ask rests instead of trading
    assert book.submit("buy", 10005, 3, "me") == []
    assert book.best_bid() == 10005
    # a market sell hits the resting bid at the bid's price
    assert book.submit("sell", None, 2, "x") == [(10005, 2)]
    # book is never crossed
    assert book.best_bid() < book.best_ask()
    print("selftest ok: price-time priority, partial fills, "
          "market orders, resting limits")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        secs = int(sys.argv[1]) if len(sys.argv) > 1 else 30
        seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
        run(secs, seed)

