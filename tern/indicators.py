"""The swing variants' signals: chart indicators on Kraken candles, each read as up, down or neither.

A signal is one indicator on one candle size, with a fixed reading: "bollinger bounce 15m" reads up when the last closed
15-minute candle closed under the lower Bollinger band. A swing variant picks signals from SIGNALS and how many must
agree. Readings use closed candles only, so they do not flicker while a candle forms.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

MINUTES = (5, 15, 30, 60)                       # candle sizes a signal may read
# name, label, what it reads: the editor, the log, the help and the phone all take them from here
INDICATORS = [
    ("bb_bounce", "bollinger bounce", "under the lower band (20, 2σ) reads up, over the upper band down"),
    ("bb_breakout", "bollinger breakout", "over the upper band (20, 2σ) reads up, under the lower band down"),
    ("ichimoku", "ichimoku", "above the cloud with tenkan over kijun (9, 26, 52) reads up, below with tenkan under down"),
    ("rsi_rev", "rsi reversal", "RSI (14) under 30 reads up, over 70 down"),
    ("rsi_trend", "rsi trend", "RSI (14) over 55 reads up, under 45 down"),
    ("macd", "macd", "MACD (12, 26, 9) histogram above 0 and rising reads up, below 0 and falling down"),
    ("ema", "ema trend", "EMA 9 over EMA 21 reads up, under it down"),
]


@dataclass(frozen=True)
class Signal:
    id: str                 # bb_bounce@15
    name: str               # bb_bounce
    label: str              # bollinger bounce 15m
    minutes: int
    what: str
    fn: Callable | None = None


SIGNALS: dict[str, Signal] = {f"{n}@{m}": Signal(f"{n}@{m}", n, f"{lab} {m}m", m, what)
                              for n, lab, what in INDICATORS for m in MINUTES}


def label(sig_id: str) -> str:
    s = SIGNALS.get(sig_id)
    return s.label if s else sig_id


def _mean(xs: list) -> float:
    return sum(xs) / len(xs)


def _ema(xs: list, n: int) -> list:
    k, e, out = 2 / (n + 1), xs[0], []
    for x in xs:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def _rsi(closes: list, n: int = 14) -> float | None:
    if len(closes) < n + 1:
        return None
    d = [b - a for a, b in zip(closes, closes[1:])]
    gain = _mean([max(x, 0) for x in d[:n]])
    loss = _mean([max(-x, 0) for x in d[:n]])
    for x in d[n:]:                              # Wilder's smoothing
        gain, loss = (gain * (n - 1) + max(x, 0)) / n, (loss * (n - 1) + max(-x, 0)) / n
    return 100.0 if loss == 0 else 100 - 100 / (1 + gain / loss)


def _sign(up: bool, down: bool) -> int:
    return 1 if up else -1 if down else 0


def _bollinger(c: list, breakout: bool) -> int | None:
    if len(c) < 20:
        return None
    w = c[-20:]
    m = _mean(w)
    sd = _mean([(x - m) ** 2 for x in w]) ** 0.5
    over, under = c[-1] > m + 2 * sd, c[-1] < m - 2 * sd
    return _sign(over, under) if breakout else _sign(under, over)


def _ichimoku(h: list, l: list, c: list) -> int | None:
    if len(c) < 78:                              # 52 for span B, placed 26 ahead
        return None
    mid = lambda n, end: (max(h[end - n + 1:end + 1]) + min(l[end - n + 1:end + 1])) / 2
    i, j = len(c) - 1, len(c) - 1 - 26
    tenkan, kijun = mid(9, i), mid(26, i)
    a, b = (mid(9, j) + mid(26, j)) / 2, mid(52, j)
    return _sign(c[-1] > max(a, b) and tenkan > kijun, c[-1] < min(a, b) and tenkan < kijun)


def _macd(c: list) -> int | None:
    if len(c) < 35:
        return None
    line = [a - b for a, b in zip(_ema(c, 12), _ema(c, 26))]
    hist = [a - b for a, b in zip(line, _ema(line, 9))]
    return _sign(hist[-1] > 0 and hist[-1] > hist[-2], hist[-1] < 0 and hist[-1] < hist[-2])


def _ema_trend(c: list) -> int | None:
    if len(c) < 21:
        return None
    fast, slow = _ema(c, 9)[-1], _ema(c, 21)[-1]
    return _sign(fast > slow, fast < slow)


def read(sig_id: str, candles: list) -> int | None:
    """One signal on closed candles, oldest first, each (ts, open, high, low, close): +1 up, -1 down, 0 neither,
    None too few candles (or no such signal)."""
    s = SIGNALS.get(sig_id)
    if s is None or not candles:
        return None
    h, l, c = [x[2] for x in candles], [x[3] for x in candles], [x[4] for x in candles]
    if s.name in ("bb_bounce", "bb_breakout"):
        return _bollinger(c, s.name == "bb_breakout")
    if s.name == "ichimoku":
        return _ichimoku(h, l, c)
    if s.name in ("rsi_rev", "rsi_trend"):
        r = _rsi(c)
        if r is None:
            return None
        return _sign(r < 30, r > 70) if s.name == "rsi_rev" else _sign(r > 55, r < 45)
    if s.name == "macd":
        return _macd(c)
    if s.name == "ema":
        return _ema_trend(c)
    return None


def readings(feed, coin: str, ids, now: float) -> dict:
    """Each signal's reading for a coin now; None for one whose candles are not fresh."""
    out = {}
    memo = feed.__dict__.setdefault("memo", {})      # worked out once a candle: (coin, signal) -> (its last candle, reading)
    for sid in ids:
        s = SIGNALS.get(sid)
        if not s or not feed.fresh(coin, s.minutes, now):
            out[sid] = None
            continue
        got = feed.get(coin, s.minutes)
        last = got[-1][0] if got else None
        if memo.get((coin, sid), (None,))[0] != last:
            memo[coin, sid] = (last, read(sid, got))
        out[sid] = memo[coin, sid][1]
    return out


def wanted(rules) -> set:
    """(coin, minutes) the signals of these rules read."""
    from .config import coin
    return {(coin(series), SIGNALS[sid].minutes) for r in rules for series in r["series"] for sid in r["signals"] if sid in SIGNALS}
