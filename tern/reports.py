"""The reports: what `tern report` prints and the screen's reports box (8) shows.

Live reports are worked out from the records each time: the variants side by side, by settings period, and today so
far. Daily ones are report-day-<date>.txt, one for each day with settled entries, written by the engine once the day
is over (daily()). Saved ones are the runtime folder's other report-*.txt, shown as written; save() makes one (s on the
screen, tern report --save, the weekly timer). Reading a report changes nothing: no record or setting is written.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import threading
import time
from dataclasses import dataclass

from . import config as cfgmod
from . import names as namesmod
from .shadow import DESC, ORDER, RETIRED, Shadow, desc_of, hour_of, run_of, table
from .variants import describe

SAVED = re.compile(r"^report-([^/\0]+)\.txt$")       # a saved report's file name in the runtime folder
SAVED_AT = re.compile(r"^\d{4}-(\d\d-\d\d)-(\d\d)(\d\d)-(.+)$")   # what save() puts in it: day, time, which report
SAVED_MAX = 1_000_000                               # bytes of one that are shown
DAY = re.compile(r"^report-day-(\d{4}-\d\d-\d\d)\.txt$")   # a day's report, written by the engine
DAY_WAIT = 6 * 3600                                 # a day's report waits for its open entries to settle, this long at most


def _config(runtime: str) -> cfgmod.Config:
    """config.json, or the defaults. Unlike cfgmod.load, a missing file is not written."""
    return cfgmod.load(runtime) if os.path.exists(os.path.join(runtime, "config.json")) else cfgmod.Config()


# ---------------------------------------------------------------- the live ones

def desk(runtime: str) -> list[str]:
    """The variants side by side: built in, your own, deleted and retired."""
    sh = Shadow(runtime)
    cfg = _config(runtime)
    live = cfg.live.variant if cfg.live.enabled else None
    runs = sh.runs()
    lost = sorted(sh.own.used() - set(shadow_names(sh)) - set(runs))   # records of variants variants.json no longer has
    shown = {k: "{} to {}".format(*run_of(k)) for k in runs}
    w = max(len(n) for n in shadow_names(sh) + lost + list(shown.values()))
    out = table(sh.summary(), w)
    own = {n: (f"({sh.own.title(n)}) " if sh.own.title(n) != n else "") + desc_of(n, sh.own) for n in sh.own.active()}
    out += [""] + [f"{n}: {d}" + (" · off" if n in sh.own.off else "") + ("  ← live" if n == live else "") for n, d in {**DESC, **own}.items()]
    gone = [r for r in sh.summary(sh.own.deleted()) if r["entries"] or r["open"]] if sh.own.deleted() else []
    if gone:
        out += ["", "deleted, kept for the record:"] + table(gone, w)[1:]
    if lost:
        out += ["", "not in variants.json any more, kept for the record:"] + table(sh.summary(lost), w)[1:]
    if runs:                                 # R: a variant's record from before it started over
        out += ["", "earlier runs (started over with R), kept for the record:"] + \
            table([{**r, "name": shown[r["name"]]} for r in sh.summary(runs)], w)[1:]
    old = [r for r in sh.summary(list(RETIRED)) if r["entries"]]
    if old:
        out += ["", "retired, kept for the record:"] + table(old, w)[1:] + [f"{n}: {d}" for n, d in RETIRED.items()]
    return out + ["", "t is by hour and shows after 10 hours."]


def periods(runtime: str) -> list[str]:
    """The variants, one table per settings period."""
    cfg = _config(runtime)
    log = namesmod.SettingsLog(os.path.join(runtime, "settings-log.jsonl"))
    return [f"settings {log.sv}"] + _periods(Shadow(runtime, cfg.taker_fee), log.lines(), log.sv)


def _periods(sh, lines: list[dict], sv_now: int) -> list[str]:
    """One table of the variants per settings period, each headed with when it ran and what changed."""
    day = lambda ts: dt.datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")
    starts: dict[int, float] = {}
    why: dict[int, list[str]] = {}
    for ln in lines:
        sv = ln.get("sv")
        if isinstance(sv, int):
            starts.setdefault(sv, ln.get("ts") or 0)
            if ln.get("key") in namesmod.RECORD_KEYS:
                why.setdefault(sv, []).append(f"{namesmod.label(ln['key'])} {namesmod.show(ln['key'], ln.get('from'))}"
                                              f" → {namesmod.show(ln['key'], ln.get('to'))}")
            elif ln.get("key") == "note":            # a change of tern's own that makes records differently from here
                why.setdefault(sv, []).append(str(ln.get("to")))
    versions = sorted({v for n in shadow_names(sh) + sh.runs() for v in sh.versions(n)} | {sv_now})
    out = []
    for sv in versions:
        later = [starts[v] for v in starts if v > sv]
        when = (f"{day(starts[sv])} to {day(min(later)) if later else 'now'}" if sv in starts else
                "before settings were logged" if sv == 0 else "")
        made = any(ln.get("key") == "created" for ln in lines)
        head = f"settings {sv}" + (f", {when}" if when else "") + (": " + ", ".join(why[sv]) if why.get(sv) else
                                                                     (": as created" if made else ": the settings in use when logging began")
                                                                     if sv == 1 else "")
        rows = [r for r in sh.summary(sh.order() + sh.own.deleted() + sh.runs(), sv=sv) if r["entries"] or r["open"]]
        out += ["", head] + (["  " + l for l in table(rows)] if rows else ["  no entries yet"])
    rows = [r for r in sh.summary(sh.order() + sh.own.deleted() + sh.runs()) if r["entries"] or r["open"]]
    if len(versions) > 1 and rows:
        out += ["", "all settings together"] + ["  " + l for l in table(rows)]
    out += _own_lines(sh, rows)
    return out


def _own_lines(sh, rows: list[dict]) -> list[str]:
    """Your own variants: each one's settings, what it was made from, and whether it was deleted."""
    have = {r["name"] for r in rows}
    own = [(k, v) for k, v in sh.own.all.items() if not v["deleted"] or k in have]
    return ["", "your own variants:"] + [
        f"  {k}" + (f" ({v['title']})" if v["title"] != k else "") + f": {describe(v['rule'])}" +
        (f", from {v['from']}" if v["from"] else "") + (f", was in {v['was']}" if v["was"] else "") +
        (" · deleted" if v["deleted"] else "") for k, v in own] if own else []


def titles(runtime: str, sh) -> dict[str, str]:
    """Record key -> the name the screens show, where they differ (r renames a variant; its record keeps the key)."""
    shown = {**namesmod.Names(runtime).variants, **{k: sh.own.title(k) for k in sh.own.all}}
    return {k: v for k, v in shown.items() if v != k}


def day(sh, date: dt.date, now: float | None = None, names: dict | None = None) -> list[str]:
    """Every variant on one day: the hours that closed between that day's local midnights, best first, with each one's
    record as the day ended. Today's is so far, with what is still open. names: titles()."""
    start = dt.datetime.combine(date, dt.time()).timestamp()
    end = dt.datetime.combine(date + dt.timedelta(days=1), dt.time()).timestamp()
    runs = set(sh.runs())
    rows = []
    for name, events in sh.agg.items():
        on = [(e, a) for e, a in events.items() if start <= sh.closes.get(e, 0.0) < end]
        if not on:
            continue
        pnl, n, entries, wins = (sum(a[i] for _, a in on) for i in range(4))
        record = sum(a[0] for e, a in events.items() if sh.closes.get(e, 0.0) < end)
        shown = "{} to {}".format(*run_of(name)) if name in runs else name
        shown += f" ({(names or {})[name]})" if name in (names or {}) else ""
        rows.append({"name": shown, "key": name, "hours": len({hour_of(e) for e, _ in on}), "entries": entries,
                     "wins": wins, "pnl": pnl, "contracts": n, "record": record})
    rows.sort(key=lambda r: -r["pnl"])
    today = now is not None and start <= now < end
    head = f"{date:%A %Y-%m-%d}" + (f", so far at {dt.datetime.fromtimestamp(now):%H:%M}" if today else "") + \
        ": the hours that closed that day, best first"
    if not rows:
        return [head, "", "no entries settled" + (" yet" if today else "")]
    w = max([8, 3] + [len(r["name"]) for r in rows])
    def line(name: str, r: dict) -> str:
        pc = f"{r['pnl'] / r['contracts'] * 100:+.2f}" if r["contracts"] else "-"
        win = f"{r['wins'] / r['entries']:.0%}" if r["entries"] else "-"
        return f"{name:<{w}} {r['hours']:>5} {r['entries']:>7} {r['wins']:>4} {r['pnl']:>+9.2f} {pc:>10} {win:>5}"
    out = [head, "", f"{'variant':<{w}} {'hours':>5} {'entries':>7} {'won':>4} {'P&L':>9} {'¢/contract':>10} {'win':>5} {'record':>10}"]
    out += [line(r["name"], r) + f" {r['record']:>+10.2f}" for r in rows]
    tot = {k: sum(r[k] for r in rows) for k in ("entries", "wins", "pnl", "contracts")}
    tot["hours"] = len({hour_of(e) for r in rows for e in sh.agg[r["key"]] if start <= sh.closes.get(e, 0.0) < end})
    out += ["", line("all", tot)]
    up = sum(r["pnl"] > 0 for r in rows)
    out += ["", f"{len(rows)} variant{'s' * (len(rows) != 1)} settled entries; {up} made money, {len(rows) - up} did not.",
            f"best {rows[0]['name']} {rows[0]['pnl']:+.2f} · worst {rows[-1]['name']} {rows[-1]['pnl']:+.2f}"]
    if today:
        held = sum(1 for r in sh.rows if r.get("close", 0.0) < end)
        out += [f"{held} entr{'y' if held == 1 else 'ies'} still open this day."] if held else []
    gone = [r["name"] for r in rows if r["key"] in RETIRED or r["key"] in sh.own.deleted()]
    if gone:
        out += [f"deleted or retired, kept for the record: {', '.join(gone)}"]
    out += ["", "won: entries that made money. record: the variant's P&L from its first entry to the end of this day."]
    return out


def daily(runtime: str, sh, now: float) -> list[str]:
    """Write the report of every finished day with settled entries that has none yet: once its open entries have
    settled, or DAY_WAIT after it ended. Returns the files written."""
    today = dt.date.fromtimestamp(now)
    have = {m[1] for m in map(DAY.match, os.listdir(runtime)) if m}
    days = {dt.date.fromtimestamp(c) for c in sh.closes.values() if c} - {today}
    out = []
    for d in sorted(x for x in days if x < today and f"{x}" not in have):
        end = dt.datetime.combine(d + dt.timedelta(days=1), dt.time()).timestamp()
        if now < end + DAY_WAIT and any(r.get("close", 0.0) < end for r in sh.rows):
            continue                                  # an hour of that day still settling
        name = f"report-day-{d}.txt"
        try:
            with open(os.path.join(runtime, name), "x", encoding="utf-8") as fh:
                fh.write("\n".join([f"{dt.datetime.fromtimestamp(now):%Y-%m-%d %H:%M} · the engine, after the day ended", "",
                                    *day(sh, d, names=titles(runtime, sh))]) + "\n")
        except FileExistsError:
            continue
        out.append(name)
    return out


def shadow_names(sh) -> list[str]:
    return list(ORDER) + list(RETIRED) + list(sh.own.all)


# ---------------------------------------------------------------- what there is to read

@dataclass
class Entry:
    id: str                 # desk, periods, today or saved:<file>
    label: str              # what the list calls it
    saved: bool = False     # a file
    daily: bool = False     # a day's, written by the engine


def index(runtime: str) -> list[Entry]:
    """Every report there is: the live ones, then the days', then the saved ones, newest first."""
    out = [Entry("desk", "variants"), Entry("periods", "by period"), Entry("today", "today so far")]
    try:
        names = os.listdir(runtime)
    except OSError:
        names = []
    days = sorted((m[1], n) for n in names if (m := DAY.match(n)))
    out += [Entry(f"saved:{n}", f"{dt.date.fromisoformat(d):%a %m-%d}", True, True) for d, n in reversed(days)]
    return out + [Entry(f"saved:{n}", SAVED_AT.sub(r"\1 \2:\3 \4", stem), True)
                  for stem, n in sorted(((SAVED.match(n)[1], n) for n in names if SAVED.match(n) and not DAY.match(n)), reverse=True)]


def command(rid: str) -> str:
    """What prints a live report."""
    return "tern report" + {"periods": " --periods", "today": " --day"}.get(rid, "")


def save(runtime: str, rid: str, now: float | None = None) -> str:
    """Keep a live report as it is now; returns its file's name in the runtime folder."""
    label = next((e.label for e in index(runtime) if e.id == rid and not e.saved), None)
    if label is None:
        raise LookupError(f"no report {rid!r}")
    return save_text(runtime, label, command(rid), lines(runtime, rid), now)


def save_text(runtime: str, label: str, source: str, text: list[str], now: float | None = None) -> str:
    """Write report-<day>-<time>-<label>.txt, never over one that is there; returns its name."""
    at = dt.datetime.fromtimestamp(time.time() if now is None else now)
    taken: set[str] = set()
    while True:
        tail = namesmod.slug(label, taken)
        name = f"report-{at:%Y-%m-%d-%H%M}-{tail}.txt"
        path = os.path.join(runtime, name)
        try:
            fh = open(path, "x", encoding="utf-8")
        except FileExistsError:
            taken.add(tail)
            continue
        try:
            with fh:
                fh.write("\n".join([f"{at:%Y-%m-%d %H:%M} · {source}", "", *text]) + "\n")
        except OSError:
            os.remove(path)                           # no half of a report is left behind
            raise
        return name


def lines(runtime: str, rid: str) -> list[str]:
    """A report's lines. LookupError for an id there is no such report of."""
    kind, _, arg = rid.partition(":")
    if rid == "desk":
        return desk(runtime)
    if rid == "periods":
        return periods(runtime)
    if rid == "today":
        now = time.time()
        sh = Shadow(runtime, _config(runtime).taker_fee)
        return day(sh, dt.date.fromtimestamp(now), now, titles(runtime, sh))
    if kind == "saved" and SAVED.match(arg):
        with open(os.path.join(runtime, arg), encoding="utf-8", errors="replace") as fh:
            text = fh.read(SAVED_MAX)
        return ["".join(c for c in l.expandtabs() if c.isprintable()) for l in text.splitlines()]
    raise LookupError(f"no report {rid!r}")


FILES = ("config.json", "names.json", "variants.json", "settings-log.jsonl", "shadow.json", "shadow-settled.jsonl")


def _stamp(runtime: str, rid: str) -> tuple:
    """Changes when a file the report is made from does."""
    kind, _, arg = rid.partition(":")
    paths = [os.path.join(runtime, arg)] if kind == "saved" else [os.path.join(runtime, f) for f in FILES]
    out = []
    for p in paths:
        try:
            s = os.stat(p)
            out.append((p, s.st_mtime_ns, s.st_size))
        except OSError:
            out.append((p, 0, 0))
    return tuple(out)


@dataclass
class Report:
    lines: list[str]
    at: float               # when it was worked out


class Feed:
    """Reports for a screen that must not wait: each is worked out on a thread, kept, and worked out again
    once one of its files changes. The web's viewers share one."""
    KEEP = 64

    def __init__(self, check: float = 1.0):
        self.check = check                            # seconds between looks at a report's files
        self.lock = threading.Lock()
        self.have: dict[tuple, tuple[tuple, Report]] = {}
        self.looked: dict[tuple, float] = {}
        self.busy: set[tuple] = set()

    def get(self, runtime: str, rid: str) -> Report | None:
        """The report as last worked out (None: not yet)."""
        key = (runtime, rid)
        with self.lock:
            old = self.have.get(key)
            if key in self.busy or old and time.time() - self.looked.get(key, 0) < self.check:
                return old[1] if old else None
            self.looked[key] = time.time()
            stamp = _stamp(runtime, rid)
            if old and old[0] == stamp:
                return old[1]
            self.busy.add(key)
        threading.Thread(target=self._work, args=(key, stamp), daemon=True).start()
        return old[1] if old else None

    def _work(self, key: tuple, stamp: tuple) -> None:
        try:
            got = lines(*key)
        except Exception as ex:                       # a broken file must not stop the screen
            got = ["this report could not be read:", str(ex) or type(ex).__name__]
            stamp = ()                                # tried again at the next look
        with self.lock:
            self.have.pop(key, None)
            self.have[key] = (stamp, Report(got, time.time()))
            while len(self.have) > self.KEEP:
                k = next(iter(self.have))
                self.have.pop(k); self.looked.pop(k, None)
            self.busy.discard(key)


FEED = Feed()
