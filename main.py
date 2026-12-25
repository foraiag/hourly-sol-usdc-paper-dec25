"""Hourly washout dip-buyer for agent-fun/bars-replay/v1.

Strategy: every six hourly bars, rank the universe by its trailing
24-hour return. Names down more than 2% over that day are treated as
washed out and bought, worst first, up to five names. The book targets
80% gross exposure split equally across the selected names (never above
the harness per-name weight cap), with the remainder held as cash.
Names that stop qualifying are sold in full at the next rebalance.
Pure standard library, deterministic, no clock or network access.
"""

import json
import sys
from collections import deque

LOOKBACK_BARS = 24          # one day of hourly bars
DIP_THRESHOLD = -0.02       # down more than 2% on the day
MAX_NAMES = 5               # hold at most five washed-out names
TARGET_GROSS_BPS = 8000     # 80% invested, 20% cash
REBALANCE_EVERY = 6         # decide every six hourly bars
MAX_SLIPPAGE_BPS = 200      # tolerance from the latest close
MIN_TRADE_BPS = 50          # ignore drifts under 0.5% of equity


class DipBuyer:
    """Stateful strategy: price history plus the latest account view."""

    def __init__(self, hello):
        self.hello = hello
        self.symbols = {s["symbol"]: s for s in hello["symbols"]}
        self.quote_scale = hello["capital"]["quote_scale"]
        self.caps = hello["caps"]
        self.min_notional = int(hello["fees"]["min_notional_quote_units"])
        self.warmup_bars = int(hello.get("warmup_bars", 0))
        self.history = {name: deque(maxlen=LOOKBACK_BARS + 1)
                        for name in self.symbols}
        self.latest_close = {}
        self.cash = int(hello["capital"]["quote_units"])
        self.equity = self.cash
        self.positions = {}
        self.counter = 0

    def next_id(self):
        self.counter += 1
        return "o%d" % self.counter

    def value_of(self, symbol, qty):
        """Quote-unit value of qty at the latest close (0 if unknown)."""
        price = self.latest_close.get(symbol)
        if price is None or qty <= 0:
            return 0
        meta = self.symbols[symbol]
        scale = 10 ** (meta["qty_scale"] + meta["price_scale"])
        return qty * price * 10 ** self.quote_scale // scale

    def day_return(self, symbol):
        """Trailing 24h return, or None until a full day is known."""
        closes = self.history[symbol]
        if len(closes) <= LOOKBACK_BARS or closes[0] <= 0:
            return None
        return closes[-1] / closes[0] - 1.0

    def select_names(self):
        """Up to five names down >2% on the day, worst drop first."""
        dips = []
        for symbol in sorted(self.symbols):
            ret = self.day_return(symbol)
            if ret is not None and ret < DIP_THRESHOLD:
                dips.append((ret, symbol))
        dips.sort()
        return [symbol for _, symbol in dips[:MAX_NAMES]]

    def target_values(self, names):
        """Equal-weight quote-unit targets summing to <=80% of equity."""
        if not names or self.equity <= 0:
            return {}
        per_name_bps = min(TARGET_GROSS_BPS // len(names),
                           int(self.caps["max_weight_bps"]) - 100)
        if per_name_bps <= 0:
            return {}
        each = self.equity * per_name_bps // 10000
        return {symbol: each for symbol in names}

    def rebalance_orders(self):
        """Sell exits and trims first, then buy deficits with free cash.

        A sell's proceeds cannot fund a buy in the same reply, so buys
        are capped by the cash already on hand; any shortfall is topped
        up at the next rebalance once the sells have settled.
        """
        targets = self.target_values(self.select_names())
        drift_floor = max(self.min_notional,
                          self.equity * MIN_TRADE_BPS // 10000)
        orders = []
        for symbol in sorted(self.positions):
            qty = self.positions[symbol]
            held = self.value_of(symbol, qty)
            want = targets.get(symbol, 0)
            # Full exits always fire so stale names never linger in the
            # book; partial trims still respect the drift floor.
            if want > 0 and held - want < drift_floor:
                continue
            if want <= 0:
                sell_qty = qty
            else:
                sell_qty = qty * (held - want) // held
            if sell_qty > 0:
                orders.append({
                    "side": "sell",
                    "client_id": self.next_id(),
                    "symbol": symbol,
                    "qty": str(sell_qty),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
        cash_left = self.cash
        # targets keeps select_names order, so when cash is short the
        # worst washout is funded before milder dips.
        for symbol in targets:
            held = self.value_of(symbol, self.positions.get(symbol, 0))
            deficit = targets[symbol] - held
            spend = min(deficit, cash_left)
            if deficit < drift_floor or spend < self.min_notional:
                continue
            orders.append({
                "side": "buy",
                "client_id": self.next_id(),
                "symbol": symbol,
                "notional_quote_units": str(spend),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            cash_left -= spend
        return orders[: int(self.caps["max_orders_per_bar"])]

    def on_batch(self, batch):
        for bar in batch["bars"]:
            symbol = bar["symbol"]
            if symbol in self.history:
                close = int(bar["c"])
                self.history[symbol].append(close)
                self.latest_close[symbol] = close
        account = batch["account"]
        self.cash = int(account["cash_quote_units"])
        self.equity = int(account["equity_quote_units"])
        self.positions = {p["symbol"]: int(p["qty"])
                          for p in account["positions"]
                          if int(p["qty"]) > 0}
        seq = int(batch["seq"])
        if seq < self.warmup_bars:
            return []
        if (seq - self.warmup_bars) % REBALANCE_EVERY != 0:
            return []
        return self.rebalance_orders()


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = DipBuyer(msg)
        elif kind == "batch" and bot is not None:
            reply = {"type": "reply", "seq": msg["seq"],
                     "orders": bot.on_batch(msg)}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
