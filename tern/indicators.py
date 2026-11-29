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
