# Swing variants and 15-minute markets Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A second kind of variant (swing: buys on chart signals, sells on target/stop/flip/time) and a 1h/15m timeframe on every variant, with paper, live, screens, phone, reports and docs all covering both.

**Architecture:** Rules gain `style` (fav/swing), `timeframe` (1h/15m) and the swing fields. Every rule holds every
field (the other kind's at defaults), so the loader and `why_bad` stay whole-rule, and `settings_of`/`twin`/`describe`
read only the fields of the rule's style. Pure modules `indicators.py` (signals), `candles.py` (Kraken OHLC feed) and
`swing.py` (buy/sell decisions) are used by both `Shadow` (paper) and the engine (live).

**Tech Stack:** Python 3 stdlib, curses, the existing `net` HTTP helper; unittest.

**Spec:** `docs/superpowers/specs/2026-11-29-swing-and-timeframes-design.md`

## Global Constraints

- Existing variants load as `style: "fav"`, `timeframe: "1h"` plus swing defaults; their records, hours and gate are unchanged.
- No sell is ever larger than what the variant holds; paper buys at the ask, sells at the bid, no more than the size quoted, taker fee both ways.
- With stale or missing candles a swing variant buys nothing and `flip` does not fire; target, stop and time still sell.
- 15m slot choices: 12 10 8 5 3 2 1; default when a draft switches to 15m: 10 5 3. 1h keeps 30 25 20 15 10 5; switching back defaults to 25 20 15 10.
- Swing defaults: max price 40¢ (5–60), min price 10¢ (1–50), a buy $5 (1–500), entries 1 (1–6), stop buying 5 min (1h: 1–50; 15m: 1–12, default 3), target 70¢ (20–99), stop off (1–50), flip off, sell by 1 min (off; 1h: 1–30; 15m: 1–10).
- Signals: bollinger bounce/breakout (20, 2σ), ichimoku (9, 26, 52), rsi reversal (<30 / >70), rsi trend (>55 / <45), macd (12, 26, 9; histogram sign and direction), ema trend (9/21); each on 5, 15, 30, 60-minute Kraken candles; the forming candle is left out.
- A 15-minute event counts toward the clock hour it ends in.
- Docs and help say what things are and how they work; no commentary on whether anything makes money.
- README "## Changes" gets a row in the same commit as the change it describes.
- Tests: `python3 -m unittest discover -s tests -q`, no network.

## Review Focus

1. A swing row whose market vanishes (event closed with no bid): it must settle at the close like any row, never sell at a made-up price. Test in Task 5.
2. Bid size smaller than the row: partial sale, the rest stays open with its fee split pro rata, and the next snapshot sells more. Test in Task 5.
3. An old `variants.json` (no style/timeframe/swing fields) loads, compares and twins exactly as before, and is not rewritten with changed settings. Test in Task 2.
4. Switching a draft 1h→15m→1h: coins and slots map across and back without leaving a 1h coin or slot on a 15m rule. Test in Task 2.
5. Live swing sells after `L` moves live to another variant; nothing is sent after live turns off. Test in Task 7.

---

### Task 1: Coin table, 15-minute series and hours

**Files:** Modify `tern/config.py`, `tern/shadow.py` (`hour_of`), `tern/engine.py` (`_wanted`, `rec.snap` product lookup). Test: `tests/test_tern.py` (new class `Timeframes`).

**Interfaces — Produces:**
- `config.SERIES15 = {"KXBTC15M": "BTC-USD", "KXETH15M": "ETH-USD", "KXSOL15M": "SOL-USD", "KXXRP15M": "XRP-USD"}`
- `config.KRAKEN = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD"}`
- `config.product(series) -> str` (Coinbase product for either timeframe), `config.timeframe_of(series) -> "1h" | "15m"`, `config.series_for(series, tf) -> str` (the same coin's series in tf), `config.ALL_SERIES` (hourly then 15m).
- `config.coin()` handles 15m series.
- `shadow.hour_of(event)`: hourly unchanged; `KXBTC15M-26NOV291015` → `26NOV2911`, `…1000` → `26NOV2910`, `…2345` on the 30th of a month → next day's `00`.

- [ ] Test: `test_coin_table` (coin/product/series_for both ways), `test_a_quarter_counts_toward_the_hour_it_ends_in` (the mappings above, month and year rollover), `test_the_engine_fetches_the_15m_series_a_variant_trades` (a 15m own variant puts `KXBTC15M` in `_wanted()`).
- [ ] Run, see them fail; implement; run, pass; full suite; commit.

### Task 2: Rule fields — style, timeframe, swing settings

**Files:** Modify `tern/variants.py`, `tern/shadow.py` (`as_rule` callers, `params`, `running`, `all_minutes`, `all_coins`), `tern/about.py`, `tern/names.py` (`show` for the new fields). Test: `tests/test_tern.py` (class `Timeframes`, `SwingRules`).

**Interfaces — Produces:**
- `variants.FAV_FIELDS`, `variants.SWING_FIELDS`, `variants.COMMON` (timeframe, series, limits, paper start, grow) and `variants.FIELDS` = all, with `style` first.
- `RULE_SETTINGS` rows: `style` (kind "choice2": fav/swing, label "kind"), `timeframe` (kind "choice2": 1h/15m), then fav rows, then swing rows: `signals` (kind "signals"), `agree` (n), `max_price`, `min_price` (p), `stake` (usd), `entries` (n), `buy_until` (n), `target` (p), `stop` (kind "cap", in ¢ as p, off = None), `flip` (bool), `sell_by` (cap, minutes, off = None).
- `variants.rows_for(rule) -> list[Setting]`: the rows the editor shows for that rule's style.
- `variants.SWING_DEFAULTS: dict`, `variants.slot_choices(tf) -> tuple`, `variants.retimed(rule, tf) -> dict` (coins mapped, slots/buy_until/sell_by reset to tf defaults).
- `settings_of(rule)` uses `style`, `timeframe` and that style's fields only.
- `check()` judges coins/slots against the rule's timeframe, signals against `indicators.SIGNALS` ids, `agree` ≤ number of signals, `min_price < max_price`, `stop < target`.
- `describe(rule)`: fav as now with ` · 15m` when 15m; swing: `swing 15m · bollinger bounce 15m + rsi reversal 5m (2 of 2) · 10-40¢ · $5 a buy · sells at 70¢, stop 15¢, by 1m · BTC`.
- `shadow.style_of(name, own) -> str`; `running()` unchanged; `all_minutes` counts fav variants only.
- Old rules: `_loaded` fills `{"style": "fav", "timeframe": "1h", **SWING_DEFAULTS}` like `grow`, not counted in `unsized`, so `keep_filled` does not rewrite the file for them.

- [ ] Tests: `test_an_old_rule_loads_as_a_1h_favorites_rule_and_twins_as_before` (load a pre-change variants.json; `settings_of` equal for two rules differing only in swing defaults; file not rewritten), `test_retimed_maps_coins_and_slots_both_ways`, `test_check_swing_fields` (bad signal id, agree too big, min ≥ max, stop ≥ target, 15m slot 25 rejected), `test_describe_swing`.
- [ ] Fail; implement; pass; full suite (fix existing tests only where a row list or `FIELDS` order is asserted); commit.

### Task 3: Indicators and the Kraken candle feed

**Files:** Create `tern/indicators.py`, `tern/candles.py`. Test: `tests/test_tern.py` (class `Signals`).

**Interfaces — Produces:**
- `indicators.SIGNALS: dict[str, Signal]`, ids `"<name>@<minutes>"` for name in `bb_bounce bb_breakout ichimoku rsi_rev rsi_trend macd ema` and minutes in `5 15 30 60`; `Signal(id, name, label, minutes, fn)`, `label` like `"bollinger bounce 15m"`.
- `indicators.read(sig_id, closes: list[float], highs, lows) -> int | None` (+1 up, −1 down, 0 neither, None too few candles).
- `indicators.readings(feed, coin, ids, now) -> dict[str, int | None]`.
- `candles.Feed(fetch=None)` thread: `.want(coin, minutes)`, `.get(coin, minutes) -> list[(ts, o, h, l, c)]` closed candles only, `.fresh(coin, minutes, now) -> bool` (last closed candle ≤ 2 intervals old), `.start()`. Saves 1-minute candles to `runtime/candles/<pair>-<YYYYMMDD>.csv.gz` (append, de-duplicated by ts).

- [ ] Tests: each indicator on a crafted series gives the expected reading (falling series → bb_bounce +1, bb_breakout −1, rsi_rev +1, rsi_trend −1, ema −1, macd −1; ichimoku +1 on a long rise); too few candles → None; the forming candle is excluded; `fresh` false after two intervals; the feed never calls fetch for a pair nobody wants.
- [ ] Fail; implement; pass; commit.

### Task 4: Swing decisions

**Files:** Create `tern/swing.py`. Test: `tests/test_tern.py` (class `SwingDecisions`).

**Interfaces — Produces:**
- `swing.direction(readings: dict, ids: list, agree: int) -> int` (0 when readings missing or no side has `agree` and a majority).
- `swing.buy(markets: list[dict], d: int, rule: dict, tf: str) -> dict | None` → `{"ticker", "side", "delta_sign", "price" (YES price to send), "unit" (cost a contract), "size"}`; 15m: the one market; 1h: the side's ask in [min, max], closest to max.
- `swing.value(row, market) -> (price, size)`: what a held row sells for now (yes: yes bid / bid size; no: 1 − yes ask / ask size); `(None, 0)` without a quote.
- `swing.exit(row, market, d_now, rule, tau) -> str | None`: `"target"`, `"stop"`, `"flip"`, `"time"` in that order.

- [ ] Tests: 2 of 3 agreeing, 1 vs 1 → 0, None reading counts as nothing; buy picks NO for down; price outside [min,max] → None; 1h strike choice; exit order; no-bid row → value None.
- [ ] Fail; implement; pass; commit.

### Task 5: Swing on paper (Shadow)

**Files:** Modify `tern/shadow.py` (`step` skips swing; new `swing_step`; `_sell`), `tern/engine.py` (`_shadow` calls it; candle feed wiring; log lines). Test: `tests/test_tern.py` (class `SwingPaper`).

**Interfaces:**
- Consumes Tasks 2–4.
- Produces `Shadow.swing_step(event, close, markets, now, readings: dict[str, dict], sv=None, paper=None) -> list[str]` (readings keyed by coin). Rows gain `why` (signal → reading, and `spot`) on buy. A sale closes through `_close(r, pnl, exit=…, out=price, out_ts=now, fee_out=fee)` with `fee` = in + out; a partial sale splits the row (`n`, fee in pro rata).
- Engine: `self.candles = candles.Feed()`, wanting every (coin, minutes) running swing variants read; `_shadow` passes readings for each event's coin (None readings when not fresh).
- Log: `paper: swing <name> bought BTC 15m UP 14 at 35¢ (bollinger bounce 15m ↑ · rsi reversal 5m ↑)` and `paper: swing <name> sold BTC 15m UP 14 at 71¢ +$4.83 (target)`.

- [ ] Tests: buy at ask limited by ask size, stake, cash and limits; no buy with stale readings; one position per event and `entries` cap; target sale at bid with both fees in pnl; partial sale (bid size 5 of 14) leaves 9 open with 9/14 of the entry fee; no bid → no sale, settles at close normally; `buy_until` respected; the favorites step ignores swing variants; summary/gate/day report count the sold row as a settled entry.
- [ ] Fail; implement; pass; full suite; commit.

### Task 6: Favorites on 15 minutes (paper and live)

**Files:** Modify `tern/shadow.py` (`params` returns the rule's series; slots), `tern/engine.py` (`_auto_book` loops the variant's own series, events exist for them), `tern/about.py` (`_clock` per timeframe). Test: class `Timeframes`.

- [ ] Tests: a 15m fav variant buys the one 15m market at a 5-minute slot and not at 25; a 1h variant never trades a 15m event; live `_auto_book` with a 15m live variant orders on the 15m event (fake API).
- [ ] Fail; implement; pass; commit.

### Task 7: Swing live

**Files:** Modify `tern/engine.py` (`_swing_live`, state `swing_live` saved with the rest). Test: class `SwingLive` (fake Kalshi as existing live tests).

**Interfaces — Produces:** `Engine._swing_live(now)` run in `step` after `_auto`: for a swing live variant with the live rule on, buys through `_exec`; tracks `self.swing_live[ticker] = {"v", "side", "n", "cost", "event", "close"}`; every step while live is on, sells tracked positions whose exit fires, sized `min(tracked n, abs(book q))`, through `_exec` with the opposite sign; a short fill keeps the rest tracked; settled/voided tickers drop out.

- [ ] Tests: buy then target sale sends one closing order of the held size; a sale never exceeds book q; after `L` moves live elsewhere the tracked position still sells; with live off nothing is sent; state survives a restart.
- [ ] Fail; implement; pass; commit.

### Task 8: Starter variants

**Files:** Modify `tern/engine.py` (`_starters()` once, marked in `state.json` as `starters: 1`). Test: class `SwingPaper`.

- Rules per the spec table (bounce, cloud, trend: swing 15m BTC; base15: base's rule retimed to 15m with slots 10 5 3), added via `own.add`, logged once.
- [ ] Tests: first start adds four; second start adds none; a user's existing `bounce` makes `bounce-2`; deleted starters are not re-added.
- [ ] Fail; implement; pass; commit.

### Task 9: The screen

**Files:** Modify `tern/dash.py`. Test: classes `Timeframes`, `SwingScreen`.

- Editor: `set_rows()` uses `varmod.rows_for(draft rule)`; `choice2` rows step with ←→/space; switching `timeframe` applies `retimed` to the draft; `signals` row draws a grid (rows = indicators, columns 5 15 30 60) with ←→↑↓ moving and space toggling; about texts for every new field.
- Variants box: a `15m` tag and `⇅` for swing next to the name; describe line from `describe()`.
- Book: open swing rows show `→70¢ ✕15¢`.
- Spot box: one line `signals  bb↑15 rsi·5 …` for the coin shown (the readings in status).
- Ladder/contract: the selected variant's timeframe decides the event shown (`self.series` maps through `series_for`).
- Log: the new swing lines colored like slot lines (`log_spans`), and folded in the "paper" filter.
- Status (engine `_status`): `signals: {coin: {id: reading}}`, `events` for 15m series.
- [ ] Tests: editor shows swing rows for a swing variant and fav rows for base; ←→ on timeframe maps coins; the grid toggles a signal; variants box shows `15m` and `⇅`; spot box shows the signal line; nothing runs past a box at 100×30.
- [ ] Fail; implement; pass; commit.

### Task 10: Phone and web

**Files:** Modify `tern/phone.py`, `tern/phone.html`, `tern/web.py` if it validates commands. Test: class `SwingScreen` (phone JSON).

- `edit_page` rows from `rows_for`; `setting_row` gives `choices` for `choice2` and `signals` (with labels); phone.html draws `choice2` as a two-button pick and `signals` as chips grouped by indicator; draft switching timeframe re-asks the page for the retimed rows (send `retime` arg) or maps locally with the same rules.
- Variant pages show kind/timeframe; book rows target/stop; log lines through the same spans.
- [ ] Tests: edit page of a swing variant has the swing rows with choices; a 15m fav variant's slot choices are the 15m ones; variant JSON has style/timeframe.
- [ ] Fail; implement; pass; commit.

### Task 11: Help, about, README, Changes

**Files:** Modify `tern/dash.py` (HELP texts, keys), `tern/about.py`, `README.md`. Test: existing help tests plus one asserting the help names both kinds and the timeframe.

- [ ] Write; tests pass; commit with the Changes row.

### Task 12: Whole-branch review

- [ ] Read every diff since the spec commit against the spec and Global Constraints; check help, README, about texts, phone and screen say the same things; run the full suite; render every tab at 100×30 and 150×40 with swing and 15m variants; fix what's found; commit.
