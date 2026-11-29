"""The swing variants' decisions: which side to buy, and when to sell it. Paper (shadow.Shadow.swing_step) and live
(engine._swing_live) both use these, so a live variant trades as its paper record did.

Up buys YES, down buys NO: either way it buys the side its signals point to while that side is cheap, and sells that
side once its bid has risen to the target, or at its stop, a flip of its signals, or its sell-by time.
"""

from __future__ import annotations

from .kalshi import quote


def cents(p: float) -> str:
    """A price as the log says it: 35¢, or with its tenth on a market that trades in tenths (0.1¢)."""
    c = round(p * 100, 1)
    return f"{c:.0f}¢" if c == int(c) else f"{c:.1f}¢"


def worth_selling(n: float, price: float, fee: float) -> bool:
    """Whether a sale is worth its fee: not when the fee would take half or more of what it brings in (a few contracts at
    a cent or less). Then holding costs nothing, is worth about the same, and keeps the chance at $1."""
    return fee <= 0.5 * n * price + 1e-9


def direction(readings: dict, ids: list, agree: int) -> int:
    """+1 when at least `agree` of the signals read up and more read up than down; -1 the other way; else 0.
    A signal with no reading (None) counts for neither."""
    up = sum(1 for s in ids if readings.get(s) == 1)
    down = sum(1 for s in ids if readings.get(s) == -1)
    if up >= agree and up > down:
        return 1
    if down >= agree and down > up:
        return -1
    return 0


def buy(markets: list, d: int, rule: dict) -> dict | None:
    """The side to buy for direction d: YES at the ask for up, NO (at 1 minus YES's bid) for down, its price within the
    rule's min and max; on a ladder the strike whose price is nearest the max. None when nothing fits."""
    if d == 0:
        return None
    best = None
    for m in markets:
        if m.get("status") not in (None, "active", "open"):
            continue
        bid, ask, bs, az = quote(m)
        if d > 0:
            if ask is None:
                continue
            s = {"ticker": m["ticker"], "side": "yes", "delta_sign": 1, "price": ask, "unit": ask, "size": az}
        else:
            if bid is None:
                continue
            s = {"ticker": m["ticker"], "side": "no", "delta_sign": -1, "price": bid, "unit": 1 - bid, "size": bs}
        if not rule["min_price"] - 1e-9 <= s["unit"] <= rule["max_price"] + 1e-9 or s["size"] < 1:
            continue
        if best is None or s["unit"] > best["unit"]:
            best = s
    return best


def value(row: dict, market: dict | None) -> tuple[float | None, float]:
    """What a held row sells for now and how many the quote takes: YES at its bid, NO at 1 minus YES's ask."""
    if market is None:
        return None, 0.0
    bid, ask, bs, az = quote(market)
    if row["side"] == "yes":
        return (bid, bs) if bid is not None else (None, 0.0)
    return (1 - ask, az) if ask is not None else (None, 0.0)


def exit(row: dict, market: dict | None, d_now: int, rule: dict, tau: float) -> str | None:
    """Why a held row sells now: target, stop, flip or time, in that order; None to keep it. Nothing sells without a
    bid to sell into: a row that can't be sold is held, and settles at the close like any other."""
    v, n = value(row, market)
    if v is None or n < 1:
        return None
    if v >= rule["target"] - 1e-9:
        return "target"
    if rule["stop"] is not None and v <= rule["stop"] + 1e-9:
        return "stop"
    held = 1 if row["side"] == "yes" else -1
    if rule["flip"] and d_now == -held:
        return "flip"
    if rule["sell_by"] is not None and tau <= rule["sell_by"] * 60:
        return "time"
    return None
