"""Kraken candles for the swing variants' signals, fetched only for the coins and candle sizes some variant reads.

Kraken's public OHLC endpoint gives up to 720 candles at 1, 5, 15, 30 and 60 minutes. The last one it lists is still
forming; only closed ones are kept. A candle set is fresh while its last closed candle closed no more than two candle
lengths ago. Every coin in use also has its 1-minute candles kept in runtime/candles/<pair>-<day>.csv.gz for study.
"""

from __future__ import annotations

import gzip
import json
import os
import threading
import time

from . import net
from .config import KRAKEN

HOST = "api.kraken.com"
EVERY = {1: 60, 5: 20, 15: 60, 30: 60, 60: 60}       # seconds between fetches of one candle size


def kraken(pair: str, minutes: int, timeout: float = 8.0) -> list:
    """Kraken's candles, oldest first, as (ts, open, high, low, close); the forming one last."""
    status, raw = net.request(HOST, "GET", f"/0/public/OHLC?pair={pair}&interval={minutes}",
                              headers={"User-Agent": "tern/1"}, timeout=timeout)
    if status != 200:
        raise OSError(f"kraken HTTP {status}")
    d = json.loads(raw)
    if d.get("error"):
        raise OSError(f"kraken: {d['error'][0]}")
    rows = next(v for k, v in d["result"].items() if k != "last")
    return [(float(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows]


class Feed:
    """The candles some variant needs. poll() fetches what is due; the engine's thread calls it every second."""

    def __init__(self, fetch=None, folder: str | None = None):
        self.fetch = fetch or kraken
        self.folder = os.path.join(folder, "candles") if folder else None
        self.lock = threading.Lock()
        self.want: set = set()                   # (coin, minutes)
        self.have: dict = {}                     # (coin, minutes) -> closed candles
        self.at: dict = {}                       # (coin, minutes) -> when last fetched (tried)
        self.saved: dict = {}                    # pair -> the last 1-minute candle written
        self.errors = 0

    def wants(self, pairs: set) -> None:
        with self.lock:
            self.want = set(pairs)

    def get(self, coin: str, minutes: int) -> list:
        with self.lock:
            return list(self.have.get((coin, minutes), ()))

    def fresh(self, coin: str, minutes: int, now: float) -> bool:
        got = self.get(coin, minutes)
        return bool(got) and got[-1][0] + minutes * 60 >= now - 2 * minutes * 60

    def poll(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self.lock:
            want = set(self.want)
        coins = {c for c, _ in want}
        for coin, minutes in sorted(want | {(c, 1) for c in coins if self.folder}):
            pair = KRAKEN.get(coin)
            if pair is None or now - self.at.get((coin, minutes), -1e18) < EVERY.get(minutes, 60):
                continue
            self.at[coin, minutes] = now
            try:
                rows = self.fetch(pair, minutes)
            except Exception:                    # no candles this time: readings go stale and the variants buy nothing
                self.errors += 1
                continue
            closed = [r for r in rows if r[0] + minutes * 60 <= now]
            with self.lock:
                self.have[coin, minutes] = closed
            if minutes == 1 and self.folder:
                self._keep(pair, closed)

    def _kept(self, pair: str, days: list) -> float:
        """The last candle already in the files of these days (after a restart)."""
        last = 0.0
        for day in days:
            try:
                with gzip.open(os.path.join(self.folder, f"{pair}-{day}.csv.gz"), "rt") as fh:
                    for line in fh:
                        try:
                            last = max(last, float(line.split(",", 1)[0]))
                        except ValueError:
                            continue
            except (OSError, EOFError):
                continue
        return last

    def _keep(self, pair: str, rows: list) -> None:
        if pair not in self.saved:
            self.saved[pair] = self._kept(pair, sorted({time.strftime("%Y%m%d", time.gmtime(r[0])) for r in rows}))
        last = self.saved.get(pair, 0)
        new = [r for r in rows if r[0] > last]
        if not new:
            return
        os.makedirs(self.folder, exist_ok=True)
        by_day: dict = {}
        for r in new:
            by_day.setdefault(time.strftime("%Y%m%d", time.gmtime(r[0])), []).append(r)
        for day, rs in by_day.items():
            path = os.path.join(self.folder, f"{pair}-{day}.csv.gz")
            head = not os.path.exists(path)
            with gzip.open(path, "at") as fh:
                if head:
                    fh.write("ts,open,high,low,close\n")
                fh.writelines(",".join(f"{x:g}" for x in r) + "\n" for r in rs)
        self.saved[pair] = new[-1][0]

    def run(self) -> None:
        while True:
            try:
                self.poll()
            except Exception:
                pass
            time.sleep(1.0)

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="candles").start()
