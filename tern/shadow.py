"""Shadow records: variants of the rule, run forward on paper side by side.

Each variant was written down before it saw any data, and each keeps its own record with real fees,
so after a few weeks the comparison is out of sample. Nothing here touches the live book; live trades the
variant live.variant names, and that variant's record here is its gate.

The built-in variants are listed once, in TABLE below. The screen's variants box, its help, `tern report` and
the gate all read that table; README.md repeats it for people, and a test fails if it falls behind. The ones
made on the screen are in variants.py: a Shadow runs both.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
from collections import deque

from . import swing as swingmod
from .book import afford, latest, limited, taker_fee
from .config import SERIES, Config, coin, timeframe_of
from .indicators import label as signal_label
from .strategy import due_slot, signals
from .variants import LIMITS, VariantSet, as_rule, describe, full

# name, (band_lo, band_hi, entries per strike per hour, slots, max spread, coins, max vol), what it does.
# max vol is the coin's realized volatility over the last hour (vol() below, bp a minute); above it a slot is skipped.
# None takes the value under strategy in config.json (coins: strategy.series) / no cap. The description is what
# people see; the comment is why the variant exists. A new variant's hours start when the engine
# restarts with it, so say that date in its description.
TABLE = [
    ("base", (None, None, None, None, None, None, None), "the rule: favorites at 75-95¢, every slot"),
    ("band90", (0.90, None, None, None, None, None, None), "only favorites at 90-95¢"),
    # added 2026-11-14 after two hours lost on strikes bought at every slot: later slots skip a strike already held
    ("cap1", (None, None, 1, None, None, None, None), "one entry per strike per hour (from 2026-11-15)"),
    # the band where the 67-day study found the bias (favorites ~2 points under)
    ("band80", (0.80, 0.90, None, None, None, None, None), "only favorites at 80-90¢ (from 2026-11-16)"),
    # less time left for the price to cross the strike
    ("late", (None, None, None, (15, 10), None, None, None), "only the 15m and 10m slots (from 2026-11-16)"),
    # pays less to get in
    ("tight1", (None, None, None, None, 0.01, None, None), "only strikes with a 1¢ spread (from 2026-11-16)"),
    # the cheapest slice: with band80 and band90 it splits the band in three
    ("band75", (None, 0.80, None, None, None, None, None), "only favorites at 75-80¢ (from 2026-11-16)"),
    # the other half of late
    ("early", (None, None, None, (25, 20), None, None, None), "only the 25m and 20m slots (from 2026-11-16)"),
    # Only BTC was tested on 67 days, so this is the first look at the others. Its dollars are up to
    # six times base's: compare it by cents a contract and t, not P&L.
    ("multi", (None, None, None, None, None, tuple(SERIES), None),
     "every coin at once, each its own budget; judge by ¢/ct (from 2026-11-16)"),
    # added 2026-11-19 after the worst day (-$93, five hours lost to sharp late moves). 7.6 bp/min is the
    # 75th percentile of base's entry slots 11-09..11-18, set from that data alone, not from P&L and not from
    # 11-19. Before 11-19 calm slots made more (+3.1 vs +1.2 ¢/ct), but on 11-19 they lost more.
    ("calm", (None, None, None, None, None, None, 7.6),
     "skips slots after a wild hour: rv60 over 7.6 bp/min (from 2026-11-20)"),
]
VARIANTS = {name: p for name, p, _ in TABLE}
# What each built-in variant does, in plain words: its description until one is written for it (n, or the app).
ABOUT = {
    "base": "The rule tern was built on. At 25, 20, 15 and 10 minutes before each hourly close it buys the favorite side "
            "(YES or NO, whichever costs more) of every BTC strike priced 75-95¢ with a spread of 2¢ or less, at the ask, "
            "and holds it to the result. Its size and budget are the desk's: 5 contracts a strike, $60 an hour.",
    "band90": "Base, but only the surest favorites, 90-95¢. A win pays 5-10¢ a contract; a loss costs 90¢ or more.",
    "cap1": "Base, but it buys a strike at most once an hour: a later slot skips a strike it already holds and looks at "
            "the others. Added 2026-11-15, after hours lost on strikes bought at every slot.",
    "band80": "Base, but only favorites at 80-90¢, the middle of base's band.",
    "late": "Base, but only at the 15 and 10-minute slots, when there is less time left for the price to cross the strike.",
    "tight1": "Base, but only strikes with a 1¢ spread, so it pays the least over the mid to get in.",
    "band75": "Base, but only favorites at 75-80¢: the cheapest slice, paying the most when it wins and losing the most "
              "often. With band80 and band90 it splits base's band in three.",
    "early": "Base, but only at the 25 and 20-minute slots: the other half of late.",
    "multi": "Base on every coin at once, BTC, ETH, SOL and XRP, each coin's hour with its own $60 budget. It can put four "
             "times base's money in, so compare it by ¢ a contract rather than dollars.",
    "calm": "Base, but it skips a slot when the coin has moved hard over the last hour: one-minute volatility over 7.6 bp a "
            "minute. Added 2026-11-20, after a day when sharp late moves cost five hours.",
}
ORDER = list(VARIANTS)
DESC = {name: desc for name, _, desc in TABLE}
# Retired: they no longer trade, their settled rows stay in shadow-settled.jsonl, `tern report` lists them.
RETIRED = {
    "stop20": "sold at 20¢ under entry; retired 2026-11-16: -$191 in 165 hours, t -3.0",
    "arb": "cross-strike pair under $1; retired 2026-11-16: never fired in 165 hours",
}


def own_set(dir: str) -> VariantSet:
    """The variants made on the screen, from the folder that holds them (runtime/). One saved before variants held
    their size gets the one in the folder's config.json."""
    guessed = False
    try:
        with open(os.path.join(dir, "config.json")) as fh:
            cfg = Config.from_dict(json.load(fh))
    except FileNotFoundError:
        cfg = Config()
    except (OSError, ValueError, TypeError, AttributeError):
        cfg, guessed = Config(), True
    return VariantSet(dir, (*VARIANTS, *RETIRED), sizes_of(cfg), guessed)


def sizes_of(cfg: Config) -> dict:
    """config.json's size, limits and paper start, as a variant may hold them (config.json may say anything)."""
    S, L = cfg.strategy, cfg.live
    return {f: max(0.0, min(1e9, v)) for f, v in (
        ("contracts", S.contracts), ("max_hour_cost", S.max_hour_cost), ("paper_capital", cfg.paper_capital),
        ("max_risk", L.capital_usd), ("max_order", L.max_order_usd), ("day_loss", L.max_daily_loss))}


def params(name: str, S, own: VariantSet | None = None) -> tuple:
    """(band_lo, band_hi, cap, slots, max_spread, coins, max_vol) for a variant on strategy S. One of own's is
    its own rule whatever S says. An unknown name is the rule as configured. A built-in variant's slots are a
    subset of S.minutes; a slot it skips still counts as taken."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    if mine is not None:
        return tuple(mine[f] for f in ("band_lo", "band_hi", "cap", "minutes", "max_spread", "series", "max_vol"))
    lo, hi, cap, slots, spread, coins, mvol = VARIANTS.get(name, (None,) * 7)
    mins = [m for m in S.minutes if slots is None or m in slots]
    return lo or S.band_lo, hi or S.band_hi, cap, mins, spread or S.max_spread, list(coins or S.series), mvol


def vol(minute, now: float, n: int = 60) -> float | None:
    """Realized volatility of the last n one-minute returns, in basis points a minute, from [minute_ts, close]
    rows oldest first (the spot feed's minute queue; the last row is the minute still running). None when
    the hour has gaps of more than two minutes: a variant with a max vol then skips, it can't tell."""
    rows = [r for r in minute if r[0] <= now][-(n + 1):]
    if len(rows) < n + 1 or rows[-1][0] - rows[0][0] > (n + 2) * 60:
        return None
    rets = [math.log(b[1] / a[1]) for a, b in zip(rows, rows[1:]) if a[1] > 0 and b[1] > 0]
    if len(rets) < n:
        return None
    return math.sqrt(sum(x * x for x in rets) / len(rets)) * 1e4

def too_wild(mvol: float | None, v: float | None) -> bool:
    return mvol is not None and (v is None or v > mvol)


def size_of(name: str, S, own: VariantSet | None = None) -> tuple[float, float]:
    """(contracts a strike, most an hour) for a variant: an own one's are its own, a built-in one's are S's."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    return (mine["contracts"], mine["max_hour_cost"]) if mine is not None else (S.contracts, S.max_hour_cost)


def limits_of(name: str, cfg: Config, own: VariantSet | None = None) -> tuple[float, float, float]:
    """(most at risk, largest order, daily loss limit) for a variant: an own one's are its own, a built-in one's config.json's
    (live.limits for that one, else the three for all)."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    if mine is not None:
        return tuple(mine[f] for f in LIMITS)
    L = cfg.live
    given = L.limits.get(name) if isinstance(L.limits, dict) else None
    given = given if isinstance(given, dict) else {}
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < math.inf
    return tuple(float(given[f]) if num(given.get(f)) else v for f, v in zip(LIMITS, (L.capital_usd, L.max_order_usd, L.max_daily_loss)))


def start_of(name: str, cfg: Config, own: VariantSet | None = None) -> float:
    """A variant's paper start."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    return mine["paper_capital"] if mine is not None else cfg.paper_capital


def rule_of(name: str, cfg: Config, own: VariantSet | None = None) -> dict:
    """Everything about how a variant trades (variants.FIELDS), built in or own."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    if mine is not None and mine.get("style") == "swing":
        return full(mine)
    S = cfg.strategy
    out = as_rule(params(name, S, own), *size_of(name, S, own), limits_of(name, cfg, own), start_of(name, cfg, own))
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    if mine is not None:
        out["grow"] = bool(mine.get("grow"))      # (built-in ones never grow)
        out["timeframe"] = mine.get("timeframe", "1h")
    return out


ARROW = {1: "↑", -1: "↓", 0: "·"}
SOLD = ("target", "stop", "flip", "time")           # a swing row's exits before the close


def style_of(name: str, own: VariantSet | None = None) -> str:
    """fav (the favorites rule, held to the result) or swing (signals in, target, stop, flip or time out)."""
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    return mine.get("style", "fav") if mine else "fav"


def desc_of(name: str, own: VariantSet | None = None) -> str:
    mine = own.rule(name) if own is not None and name not in VARIANTS else None
    return describe(mine, own.paper_limits(name)) if mine is not None else DESC.get(name, "")


def known(name, own: VariantSet | None = None) -> bool:
    return name in VARIANTS or own is not None and own.has(name)


def running(own: VariantSet | None = None) -> list[str]:
    """Every variant that is on: the built-in ones, then your own, oldest first."""
    return [n for n in [*ORDER, *(own.active() if own else [])] if own is None or n not in own.off]


def all_coins(S, own: VariantSet | None = None) -> list[str]:
    """Every series some variant trades: the engine fetches these and the shadow steps on them."""
    out: list[str] = []
    for name in running(own):
        out += [c for c in params(name, S, own)[5] if c not in out]
    return out


def all_minutes(S, own: VariantSet | None = None) -> list:
    """Every slot some variant enters at: the configured ones and own variants' others."""
    out = list(S.minutes)
    for name in [n for n in own.active() if n not in own.off and style_of(n, own) == "fav"] if own else []:
        out += [m for m in own.rule(name)["minutes"] if m not in out]
    return out


_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def hour_of(event: str) -> str:
    """The hour an event closes in, without its series: two coins in one hour are one hour. A 15-minute event
    (KXBTC15M-26NOV291015) counts toward the clock hour it ends in (26NOV2911), so a variant's hours mean the same on
    either timeframe."""
    code = event.split("-", 1)[-1]
    m = re.fullmatch(r"(\d\d)([A-Z]{3})(\d\d)(\d\d)(\d\d)", code)
    if not m or m[2] not in _MONTHS:
        return code
    if m[5] == "00":
        return code[:-2]
    import datetime as _dt
    t = _dt.datetime(2000 + int(m[1]), _MONTHS.index(m[2]) + 1, int(m[3]), int(m[4])) + _dt.timedelta(hours=1)
    return f"{t:%y}{_MONTHS[t.month - 1]}{t:%d%H}"


def event_of(ticker: str) -> str:
    return ticker.rsplit("-", 1)[0]


RUN = "~"          # an earlier run's key: the variant's, this, and when it was started over (R): base~20261128-1703


def run_of(key: str) -> tuple[str, str] | None:
    """(the variant, when it was started over as "11-28 17:03") of an earlier run's key; None for any other key."""
    name, sep, when = key.partition(RUN)
    if not sep or not name:
        return None
    m = re.fullmatch(r"\d{4}(\d\d)(\d\d)-(\d\d)(\d\d)(?:-\d+)?", when)
    return name, (f"{m[1]}-{m[2]} {m[3]}:{m[4]}" if m else when)


class Shadow:
    def __init__(self, runtime: str, fee_rate: float = 0.07):
        self.open_path = os.path.join(runtime, "shadow.json")
        self.done_path = os.path.join(runtime, "shadow-settled.jsonl")
        self.rate = fee_rate
        self.own = own_set(runtime)                # the variants made on the screen
        self.own.used = lambda: set(self.agg) | {r["v"] for r in self.rows if isinstance(r.get("v"), str)}
        self.rows: list[dict] = []                 # open entries
        self.slots: dict[str, list] = {}           # event -> slots taken
        self.days: dict[str, list] = {}            # variant -> [local date, its P&L as the day began, past its daily loss limit]
        self.buys: dict[str, dict] = {}            # event -> swing variant -> buys it has made there
        self.agg: dict[str, dict[str, list]] = {}  # variant -> event -> [pnl, contracts, entries, wins, stops]
        self.by_sv: dict[tuple, dict[str, list]] = {}   # (variant, settings version) -> event -> the same
        self.closes: dict[str, float] = {}         # event -> close time, to order the hours
        self.recent: dict[str, deque] = {}         # variant -> its last settled rows, for view()
        self.fees: dict[str, float] = {}           # variant -> entry fees paid on settled rows
        self.first: dict[str, float] = {}          # variant -> when its first settled row was bought
        self.dirty = False
        self.changes = 0                           # goes up whenever rows are added or settled: summaries cache on it
        self._today: tuple = (None, {})            # ((changes, day), variant -> today()) since then
        self._sums: tuple[int, dict] = (-1, {})    # (changes, (variant, settings version) -> its summary row) since then
        try:
            with open(self.open_path) as fh:
                d = json.load(fh)
            rows, slots = (d.get("rows"), d.get("slots")) if isinstance(d, dict) else (None, None)
            self.rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
            self.slots = slots if isinstance(slots, dict) else {}
            buys = d.get("buys") if isinstance(d, dict) else None
            self.buys = {e: {n: k for n, k in v.items() if isinstance(k, int)} for e, v in buys.items()
                         if isinstance(v, dict)} if isinstance(buys, dict) else {}
            days = d.get("days") if isinstance(d, dict) else None
            self.days = {k: v for k, v in days.items() if isinstance(v, list) and len(v) == 3 and isinstance(v[0], str) and
                         isinstance(v[1], (int, float)) and isinstance(v[2], bool)} if isinstance(days, dict) else {}
        except (OSError, ValueError):
            pass
        done = set()
        try:
            with open(self.done_path) as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                        self._count(r)
                        done.add(self._key(r))
                    except (json.JSONDecodeError, KeyError, TypeError):
                        continue
        except OSError:
            pass
        # A row is written to the settled file before shadow.json is saved without it. If the engine
        # died in between, the row is in both: the settled file wins, so it is not settled twice.
        n = len(self.rows)
        # retired variants (stop20, arb) had no open rows when they stopped; any left would not settle right.
        # One of your own may have, deleted or lost from variants.json: those settle like any other.
        self.rows = [r for r in self.rows if self._key(r) not in done and isinstance(r.get("v"), str) and r["v"] not in RETIRED]
        self.dirty = len(self.rows) != n

    @staticmethod
    def _key(r: dict) -> tuple:
        return (r.get("v"), r.get("ticker"), r.get("ticker2"), r.get("ts"), r.get("slot"), r.get("part"))

    # ------------------------------------------------------------ bookkeeping
    def _count(self, r: dict) -> None:
        self.changes += 1
        a = self.agg.setdefault(r["v"], {}).setdefault(r["event"], [0.0, 0.0, 0, 0, 0])
        b = self.by_sv.setdefault((r["v"], r.get("sv", 0)), {}).setdefault(r["event"], [0.0, 0.0, 0, 0, 0])
        for x in (a, b):
            x[0] += r["pnl"]; x[1] += r["n"]; x[2] += 1; x[3] += r["pnl"] > 0; x[4] += r.get("exit") == "stop"
        if r.get("close"):
            self.closes[r["event"]] = r["close"]
        self.recent.setdefault(r["v"], deque(maxlen=30)).append(r)
        self.fees[r["v"]] = self.fees.get(r["v"], 0.0) + (r.get("fee") or 0.0)
        ts = r.get("ts")
        if isinstance(ts, (int, float)) and not isinstance(ts, bool) and ts < self.first.get(r["v"], math.inf):
            self.first[r["v"]] = ts

    def _close(self, r: dict, pnl: float, **extra) -> None:
        self.changes += 1
        r.update(pnl=round(pnl, 4), **extra)
        self._count(r)
        with open(self.done_path, "a") as fh:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        self.dirty = True

    def save(self) -> None:
        if not self.dirty:
            return
        with open(self.open_path + ".tmp", "w") as fh:
            json.dump({"rows": self.rows, "slots": self.slots, "days": self.days, "buys": self.buys}, fh, separators=(",", ":"))
        os.replace(self.open_path + ".tmp", self.open_path)
        self.dirty = False

    def rekey(self, old: str, new: str) -> None:
        """A rename: the variant's record moves from key old to new, its settled rows on file too, so the old key is
        left nowhere. The settled file is rewritten first (a copy, then a swap), so a failure there changes nothing."""
        if old == new:
            return
        if old in self.agg:
            tmp = self.done_path + ".tmp"
            with open(self.done_path) as src, open(tmp, "w") as out:
                for line in src:
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        r = None
                    if isinstance(r, dict) and r.get("v") == old:
                        r["v"] = new
                        line = json.dumps(r, separators=(",", ":")) + "\n"
                    out.write(line)
                out.flush(); os.fsync(out.fileno())
            os.replace(tmp, self.done_path)
        for r in self.rows:
            if r.get("v") == old:
                r["v"] = new
        for d in (self.agg, self.recent, self.fees, self.days, self.first):
            if old in d:
                d[new] = d.pop(old)
        for r in self.recent.get(new, ()):
            r["v"] = new
        self.by_sv = {((new, sv) if v == old else (v, sv)): a for (v, sv), a in self.by_sv.items()}
        self.changes += 1
        self._today, self._sums = (None, {}), (-1, {})
        self.dirty = True
        self.save()

    def _fee(self, n: float, p: float) -> float:
        return taker_fee(n, p, self.rate)

    def keys(self) -> set[str]:
        """Every key with a record, settled or open."""
        return set(self.agg) | {r["v"] for r in self.rows if isinstance(r.get("v"), str)}

    def runs(self, name: str | None = None) -> list[str]:
        """The earlier runs' keys (of one variant, or all), oldest first. (The status asks for every variant each second:
        worked out again only when the records have changed.)"""
        if getattr(self, "_runs", (None,))[0] != self.changes:
            every = sorted((k for k in self.keys() if run_of(k)), key=lambda k: (k.split(RUN)[0], k.split(RUN, 1)[1]))
            self._runs = (self.changes, every)
        return [k for k in self._runs[1] if name is None or run_of(k)[0] == name]

    def began(self, name: str, made: float | None = None) -> float | None:
        """When a variant's record began: its start-over (R), else the earlier of when it was made and its first entry.
        None when nothing says."""
        runs = self.runs(name)
        if runs:
            try:
                return time.mktime(time.strptime(runs[-1].split(RUN, 1)[1][:13], "%Y%m%d-%H%M"))
            except ValueError:
                pass
        seen = [t for t in (self.first.get(name), made or None, *(r["ts"] for r in self.rows if r["v"] == name))
                if isinstance(t, (int, float)) and t > 0]
        return min(seen) if seen else None

    def start_over(self, name: str, now: float) -> str | None:
        """R: the variant's record so far, settled and open, moves to an earlier run's key, so it starts again with an
        empty one: cash back to its paper start, the gate from zero. Its open entries settle into that earlier run.
        Returns the run's key, or None when it has no record to set aside."""
        if not self.bought(name):
            return None
        stamp = time.strftime("%Y%m%d-%H%M", time.localtime(now))
        key, i, have = f"{name}{RUN}{stamp}", 2, self.keys()
        while key in have:
            key, i = f"{name}{RUN}{stamp}-{i}", i + 1
        self.rekey(name, key)
        return key

    def order(self) -> list[str]:
        """The variants there are: the built-in ones, then your own, oldest first (those turned off too)."""
        return ORDER + self.own.active()

    def bought(self, name: str) -> bool:
        """Whether a variant has any entry, open or settled: its rule is then kept when it is deleted."""
        return bool(self.agg.get(name)) or any(r["v"] == name for r in self.rows)

    def cash(self, name: str, start: float) -> float:
        """What a variant has left to spend, from its paper start: settled P&L in, open entries' cost and fees out."""
        return start + sum(a[0] for a in self.agg.get(name, {}).values()) - \
            sum(r["n"] * r["cost"] + r["fee"] for r in self.rows if r["v"] == name)

    def scale(self, name: str, start: float) -> float:
        """How much a variant's sizes and limits are multiplied by on paper: 1, or with grow on, its purse (paper start plus
        settled P&L) over its paper start. A purse at or under zero is 0: it buys nothing (and its cash says so too)."""
        rule = self.own.rule(name) if name not in VARIANTS else None
        if not rule or not rule.get("grow") or not start or start <= 0:
            return 1.0
        return max(0.0, start + sum(a[0] for a in self.agg.get(name, {}).values())) / start

    def today(self, name: str, now: float) -> list:
        """[P&L, entries, won] of a variant's hours that have settled since local midnight."""
        t = time.localtime(now)
        start = now - (t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec)
        key = (self.changes, t.tm_yday)
        if self._today[0] != key:
            self._today = (key, {})
        have = self._today[1]
        if name not in have:
            ev = [a for e, a in self.agg.get(name, {}).items() if self.closes.get(e, 0.0) > start]
            have[name] = [round(sum(a[0] for a in ev), 2), sum(a[2] for a in ev), sum(a[3] for a in ev)]
        return have[name]

    def stopped(self, name: str, now: float) -> bool:
        """Past its daily loss limit: no new entries until local midnight."""
        d = self.days.get(name)
        return bool(d and d[2] and d[0] == time.strftime("%Y-%m-%d", time.localtime(now)))

    def watch(self, mids: dict, now: float) -> list[tuple[str, float, float]]:
        """The daily loss limits, as live's is: since local midnight, settled and open bets together, on every variant
        whose paper keeps to its limits. Returns those that just passed theirs: (variant, down by, its limit)."""
        names = [n for n in running(self.own) if self.own.paper_limits(n)]
        if not names:
            return []
        today = time.strftime("%Y-%m-%d", time.localtime(now))
        open_: dict[str, float] = dict.fromkeys(names, 0.0)
        for r in self.rows:
            if r["v"] in open_:
                m = mids.get(r["ticker"])
                val = r["cost"] if m is None else (m if r["side"] == "yes" else 1 - m)
                open_[r["v"]] += r["n"] * (val - r["cost"]) - r["fee"]
        out = []
        for n in names:
            pnl = sum(a[0] for a in self.agg.get(n, {}).values()) + open_[n]
            rule = self.own.rule(n)
            d, limit = self.days.get(n), rule["day_loss"]
            if d is not None and rule.get("grow") and rule["paper_capital"] > 0:   # grows: as its purse was when the day began
                limit *= max(0.0, rule["paper_capital"] + d[1]) / rule["paper_capital"]
            if d is None or d[0] != today:
                self.days[n] = [today, round(pnl, 4), False]; self.dirty = True
            elif not d[2] and pnl < d[1] - limit:
                d[2] = True; self.dirty = True
                out.append((n, d[1] - pnl, limit))
        return out

    # ------------------------------------------------------------ each engine step
    def step(self, event: str, close: float, markets: list[dict], S, now: float, vol: float | None = None,
             sv: int | None = None, paper: float | None = None) -> list[str]:
        """Run every variant on one fresh snapshot of an hourly event; vol is the coin's vol() now.
        sv, when given, is the settings version each new row is stamped with. paper is the built-in variants' paper
        start (an own one has its own): none buys more than its cash(). Returns lines for the log."""
        done = self.slots.setdefault(event, [])
        self.closes[event] = close                 # settle() keeps an event's slots until it has closed
        slot = due_slot(close - now, all_minutes(S, self.own), set(done))
        if slot is None:
            return []
        done.append(slot); self.dirty = True; self.changes += 1
        series = event.split("-", 1)[0]
        bought: dict[str, list] = {}               # variant -> [strikes, contracts, what they cost]
        for name in running(self.own):
            if style_of(name, self.own) == "swing":   # (swing_step runs those)
                continue
            lo, hi, cap, mins, spread, coins, mvol = params(name, S, self.own)
            size, hour = size_of(name, S, self.own)
            mine_rule = self.own.rule(name) if name not in VARIANTS else None
            start = paper if mine_rule is None else mine_rule["paper_capital"]
            cash = math.inf if start is None else self.cash(name, start)
            if slot not in mins or series not in coins or too_wild(mvol, vol) or self.stopped(name, now):
                continue
            limits = mine_rule if self.own.paper_limits(name) else None
            k = self.scale(name, start) if mine_rule is not None else 1.0
            if k != 1.0:                           # grows with its purse: sizes and limits as its purse is now
                size, hour = max(1.0, float(int(size * k))), hour * k
                limits = limits and {**limits, "max_risk": limits["max_risk"] * k, "max_order": limits["max_order"] * k}
            at_risk = sum(r["n"] * r["cost"] for r in self.rows if r["v"] == name) if limits else 0.0
            mine = [r for r in self.rows if r["v"] == name and r["event"] == event]
            spent = sum(r["n"] * r["cost"] + r["fee"] for r in mine)
            held = {}
            for r in mine:
                held[r["ticker"]] = held.get(r["ticker"], 0) + 1
            for s in signals(markets, lo, hi, spread):
                if cap is not None and held.get(s["ticker"], 0) >= cap:
                    continue
                unit = s["price"] if s["delta_sign"] > 0 else 1 - s["price"]
                n = float(int(min(size, s["size"], max(0.0, (hour - spent) / max(unit, 1e-6)))))
                if limits:
                    n = limited(n, unit, at_risk, limits["max_risk"], limits["max_order"])
                if cash < math.inf:
                    n = afford(n, unit, s["price"], cash, self.rate)
                if n < 1:
                    continue
                fee = self._fee(n, s["price"])
                spent += n * unit + fee
                cash -= n * unit + fee
                at_risk += n * unit
                held[s["ticker"]] = held.get(s["ticker"], 0) + 1
                self.rows.append({"v": name, "ts": now, "event": event, "close": close, "ticker": s["ticker"],
                                  "side": s["side"], "n": n, "cost": unit, "fee": fee, "slot": slot, "pnl": None,
                                  **({} if sv is None else {"sv": sv})})
                b = bought.setdefault(name, [0, 0.0, 0.0])
                b[0] += 1; b[1] += n; b[2] += n * unit
        return [f"paper: {slot}m slot on {event} bought · " +
                " · ".join(f"{n} {k} ({c:g} for ${cost:,.2f})" for n, (k, c, cost) in bought.items())] if bought else []

    def swing_step(self, event: str, close: float, markets: list[dict], now: float, readings: dict,
                   sv: int | None = None, paper: float | None = None) -> list[str]:
        """The swing variants on one fresh snapshot of an event: what they hold there is sold when its exit says (target,
        stop, flip, time), whether or not the variant is still on; then each one on buys the side its signals point to.
        readings: coin -> signal -> +1, -1, 0 or None (not fresh). Returns lines for the log."""
        series = event.split("-", 1)[0]
        c, tf, tau = coin(series), timeframe_of(series), close - now
        self.closes[event] = close
        rd = readings.get(c) or {}
        by_ticker = {m["ticker"]: m for m in markets}
        out: list[str] = []
        for r in [r for r in self.rows if r["event"] == event and r.get("kind") == "swing"]:
            rule = self.own.rule(r["v"])
            if rule is None or r not in self.rows:
                continue
            why = swingmod.exit(r, by_ticker.get(r["ticker"]), swingmod.direction(rd, rule["signals"], rule["agree"]), rule, tau)
            if why:
                note = self._sell(r, by_ticker[r["ticker"]], why, now, f"{c} {tf}")
                if note:
                    out.append(note)
        for name in running(self.own):
            rule = self.own.rule(name) if name not in VARIANTS else None
            if not rule or rule.get("style") != "swing" or series not in rule["series"]:
                continue
            if tau <= rule["buy_until"] * 60 or self.stopped(name, now):
                continue
            if any(r["v"] == name and r["event"] == event for r in self.rows):
                continue                               # one position at a time
            if self.buys.get(event, {}).get(name, 0) >= rule["entries"]:
                continue
            d = swingmod.direction(rd, rule["signals"], rule["agree"])
            s = swingmod.buy(markets, d, rule)
            if s is None:
                continue
            start = rule["paper_capital"]
            k = self.scale(name, start)
            unit, stake = s["unit"], rule["stake"] * k
            n = float(int(min(stake / max(unit, 1e-6) + 1e-9, s["size"])))
            if self.own.paper_limits(name):
                at_risk = sum(r["n"] * r["cost"] for r in self.rows if r["v"] == name)
                n = limited(n, unit, at_risk, rule["max_risk"] * k, rule["max_order"] * k)
            n = afford(n, unit, s["price"], self.cash(name, start), self.rate)
            if n < 1:
                continue
            fee = self._fee(n, s["price"])
            self.rows.append({"v": name, "ts": now, "event": event, "close": close, "ticker": s["ticker"], "side": s["side"],
                              "n": n, "cost": unit, "fee": fee, "slot": None, "kind": "swing", "pnl": None,
                              "why": {sid: rd.get(sid) for sid in rule["signals"]}, **({} if sv is None else {"sv": sv})})
            self.buys.setdefault(event, {})[name] = self.buys.get(event, {}).get(name, 0) + 1
            self.dirty = True; self.changes += 1
            arrows = " · ".join(f"{signal_label(sid)} {ARROW.get(rd.get(sid), '·')}" for sid in rule["signals"])
            out.append(f"paper: swing {name} bought {c} {tf} {'UP' if s['side'] == 'yes' else 'DOWN'} {n:g} at "
                       f"{swingmod.cents(unit)} ({arrows})")
        for e in [e for e in self.buys if self.closes.get(e, now) < now - 3600]:
            del self.buys[e]                           # an hour after its close nothing can buy there again
        return out

    def _sell(self, r: dict, market: dict, why: str, now: float, where: str) -> str | None:
        """Sell a swing row at the side's bid, as many as the bid takes; the rest stays open, with its share of the
        entry fee. Returns the log line, or None when nothing could be sold."""
        v, size = swingmod.value(r, market)
        k = float(int(min(r["n"], size)))
        if v is None or k < 1:
            return None
        fee_out = self._fee(k, v)
        if not swingmod.worth_selling(k, v, fee_out):    # it would bring in less than the sale costs: hold it
            return None
        if k < r["n"]:                                 # a part: its own key, so a restart keeps the rest open
            part = {**r, "n": k, "fee": r["fee"] * k / r["n"], "part": r.get("parts", 0) + 1}
            r.update(n=r["n"] - k, fee=r["fee"] - part["fee"], parts=part["part"])
            self.dirty = True; self.changes += 1
        else:
            part = r
            self.rows.remove(r)
        fee_in = part["fee"]
        pnl = k * (v - part["cost"]) - fee_in - fee_out
        part["fee"] = fee_in + fee_out
        self._close(part, pnl, exit=why, out=round(v, 4), out_ts=now, fee_out=round(fee_out, 4))
        side = "UP" if r["side"] == "yes" else "DOWN"
        return (f"paper: swing {r['v']} sold {where} {side} {k:g} at {swingmod.cents(v)} "
                f"{'+' if pnl >= 0 else '-'}${abs(pnl):,.2f} ({why})")

    # ------------------------------------------------------------ settlement
    def pending(self, now: float) -> dict[str, float]:
        """Closed events that still have open rows: event -> close time."""
        return {r["event"]: r["close"] for r in self.rows if r["close"] < now}

    def needs(self, event: str) -> set[str]:
        return {r["ticker"] for r in self.rows if r["event"] == event}

    def settle(self, results: dict[str, bool], now: float | None = None) -> int:
        now = time.time() if now is None else now
        n = 0
        for r in list(self.rows):
            if r["ticker"] not in results:
                continue
            pay = float(results[r["ticker"]] if r["side"] == "yes" else not results[r["ticker"]])
            self.rows.remove(r)
            self._close(r, r["n"] * (pay - r["cost"]) - r["fee"])
            n += 1
        # Forget the slots of hours that are over. An hour still trading keeps its slots even with no
        # open rows: dropping them would let a slot that found nothing run a second time. An event
        # whose close is unknown (slots from before a restart) is kept until there are too many.
        keep = {r["event"] for r in self.rows} | {event_of(t) for t in results}
        for e in [e for e in self.slots if e not in keep]:
            if self.closes.get(e, now) < now or len(self.slots) > 60:
                del self.slots[e]
        return n

    def void(self, tickers: set[str]) -> int:
        """Close rows on voided strikes: the stake comes back, the entry fee stays paid."""
        n = 0
        for r in [r for r in self.rows if r["ticker"] in tickers]:
            self.rows.remove(r)
            self._close(r, -r["fee"], exit="void")
            n += 1
        return n

    # ------------------------------------------------------------ report
    def versions(self, name: str) -> list[int]:
        """The settings versions a variant has settled rows under (0: rows from before versions)."""
        return sorted(v for n, v in self.by_sv if n == name)

    def summary(self, names: list[str] | None = None, sv: int | None = None) -> list[dict]:
        """One record per variant. hours counts distinct closing hours; curve is the cumulative P&L
        after each of the last 240 of them, oldest first. With sv, only rows made under that settings version.
        The engine asks every second: a row is worked out again only when the records have changed."""
        if self._sums[0] != self.changes:
            self._sums = (self.changes, {})
        have, out = self._sums[1], []
        for name in names or self.order():
            if (name, sv) not in have:
                have[name, sv] = self._summarize(name, sv)
            r = have[name, sv]
            out.append({**r, "curve": list(r["curve"])})
        return out

    def _summarize(self, name: str, sv: int | None) -> dict:
        ev = self.agg.get(name, {}) if sv is None else self.by_sv.get((name, sv), {})
        by_hour: dict[str, float] = {}
        for e, a in ev.items():
            by_hour[hour_of(e)] = by_hour.get(hour_of(e), 0.0) + a[0]
        hours = list(by_hour.values())
        pnl, n = sum(hours), sum(a[1] for a in ev.values())
        entries, wins, stops = (sum(a[i] for a in ev.values()) for i in (2, 3, 4))
        t = None
        if len(hours) >= 10:
            m = pnl / len(hours)
            sd = math.sqrt(sum((x - m) ** 2 for x in hours) / (len(hours) - 1))
            t = m / (sd / math.sqrt(len(hours))) if sd else None
        when = {}
        for e in ev:
            when[hour_of(e)] = max(when.get(hour_of(e), 0.0), self.closes.get(e, 0.0))
        curve, run = [], 0.0
        for h in sorted(by_hour, key=lambda h: when[h]):
            run += by_hour[h]; curve.append(round(run, 2))
        return {"name": name, "entries": entries, "open": sum(1 for r in self.rows if r["v"] == name and (sv is None or r.get("sv", 0) == sv)),
                    "contracts": n, "pnl": pnl, "per_contract": pnl / n if n else None,
                    "win": wins / entries if entries else None, "stops": stops, "hours": len(hours), "t": t,
                    "curve": curve[-240:]}

    def view(self, name: str, rec: dict, mids: dict, strikes: dict, start: float) -> dict:
        """A variant's record shaped like a book, as the screen shows the selected one:
        open entries marked at the mid, the last settlements and fills, and equity on a paper start.
        rec is the variant's summary() row."""
        pos, open_cost, open_fee, mark = [], 0.0, 0.0, 0.0
        for r in sorted((r for r in self.rows if r["v"] == name), key=lambda r: (r["close"], r["ts"])):
            m = mids.get(r["ticker"])
            val = None if m is None else (m if r["side"] == "yes" else 1 - m)
            q = r["n"] if r["side"] == "yes" else -r["n"]
            open_cost += r["n"] * r["cost"]; open_fee += r["fee"]
            mark += r["n"] * (val if val is not None else r["cost"])
            pos.append({"t": r["ticker"], "q": q, "avg": r["cost"], "mark": val, "k": strikes.get(r["ticker"]),
                        "close": r["close"], "pnl": None if val is None else r["n"] * (val - r["cost"])})
            rule = self.own.rule(name) if r.get("kind") == "swing" else None
            if rule:                                   # where it sells
                pos[-1].update(target=rule["target"], stop=rule["stop"])
        cash = start + rec["pnl"] - open_cost - open_fee
        trades = []
        done = list(self.recent.get(name, ()))
        bought: dict = {}                              # a swing buy sold in parts is one fill: its parts share ts
        for r in done + [r for r in self.rows if r["v"] == name]:
            q = r["n"] if r["side"] == "yes" else -r["n"]
            fee_in = r["fee"] - (r.get("fee_out") or 0.0)    # a sold swing row's fee is both; its sale has the second
            key = (r["ticker"], r["ts"], r["side"]) if r.get("kind") == "swing" else None
            if key in bought:
                f = bought[key]
                f.update(delta=f["delta"] + q, fee=f["fee"] + fee_in, realized=f["realized"] - fee_in)
                continue
            trades.append({"kind": "fill", "ticker": r["ticker"], "delta": q, "ts": r["ts"], "fee": fee_in,
                           "price": r["cost"] if q > 0 else 1 - r["cost"], "realized": -fee_in})
            if key:
                bought[key] = trades[-1]
        for r in done:
            q = r["n"] if r["side"] == "yes" else -r["n"]
            void = r.get("exit") == "void"
            fee_in = r["fee"] - (r.get("fee_out") or 0.0)
            won = r["pnl"] + fee_in > 0
            trades.append({"kind": "settle", "ticker": r["ticker"], "delta": -q, "ts": r.get("out_ts") or r.get("close") or r["ts"],
                           "realized": r["pnl"] + fee_in,  # the entry fee shows on the fill, as in the book
                           "result": "void" if void else "sold" if r.get("exit") in SOLD else ("yes" if won == (q > 0) else "no")})
        trades.sort(key=lambda t: (t["ts"], t["kind"] == "settle"))
        curve = [round(start + c, 2) for c in rec.get("curve") or []]
        return {"cash": cash, "equity": cash + mark, "start": start, "realized": rec["pnl"],
                "fees": self.fees.get(name, 0.0) + open_fee, "at_risk": open_cost, "pos": pos,
                "trades": latest(trades), "curve": [[i, e] for i, e in enumerate(curve)], "hourly": True}


def table(rows: list[dict], width: int = 8) -> list[str]:
    """The records side by side under a header. width: at least this for the names (tables meant to line up)."""
    w = max([width] + [len(r["name"]) for r in rows])
    out = [f"{'variant':<{w}} {'hours':>5} {'entries':>7} {'open':>4} {'P&L':>9} {'¢/contract':>10} {'win':>5} {'t':>6}"]
    for r in rows:
        pc = f"{r['per_contract']*100:+.2f}" if r["per_contract"] is not None else "-"
        win = f"{r['win']:.0%}" if r["win"] is not None else "-"
        t = f"{r['t']:+.2f}" if r["t"] is not None else "-"
        out.append(f"{r['name']:<{w}} {r['hours']:>5} {r['entries']:>7} {r['open']:>4} {r['pnl']:>+9.2f} {pc:>10} {win:>5} {t:>6}")
    return out
