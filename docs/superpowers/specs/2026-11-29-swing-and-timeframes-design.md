# Swing variants and 15-minute markets — design

2026-11-29. Approved approach: one new kind of variant ("swing") whose buy signal is picked from a list of chart
signals, plus a timeframe setting (1 hour or 15 minutes) on every variant, of either kind.

## Intent

The user trades Kalshi by hand on the 15-minute BTC up/down market. They watch Kraken charts (5, 15, 30 and 60-minute
candles) with Bollinger bands, the Ichimoku cloud and other indicators. When the indicators say the market is going one
way while the crowd prices that side cheaply, they buy it. Then they sell once it is worth dollars more, without waiting
for the result. For example, $5 in can come out as $16–20.

They want tern to do this too: a second family of variants that buy low and sell high inside the period, alongside the
favorite-picking variants it has now. This is research. They will make many variants of both kinds, let them build paper
records side by side, add signals and features as they think of them, and take any variant of either kind live through
the same gate once its record is good enough.

They also want every variant, of either kind, to be able to trade the 15-minute markets as well as the hourly ones.
For example, a copy of base whose only change is its timeframe.

## Goals

- **Two kinds of variant.** *favorites* is today's rule, held to the result. *swing* buys on chart signals and sells on a
  price target, a stop, a signal flip or a time, or holds to the result if told to.
- **A timeframe on every variant:** 1 hour (today's KX…D above/below ladders) or 15 minutes (KX…15M up/down).
- **Signals picked from a list** in the variant editor. A new mix of signals is just a new variant.
- Swing variants get everything favorites variants have: their own record, cash, limits, gate, the log, book, variants
  box, reports, daily reports, the phone pages and editor, and live through `L` and the gate.
- Swing sells aim for dollars, not cents: targets are prices like 70¢, not "a cent above fees".
- Data for later study: the quotes of every market traded, the Kraken candles, and the signal readings behind each buy.

## Non-goals

- Resting (maker) orders, or market making. The saved quotes show only the best bid and ask, not trades, so paper can't
  tell whether a resting order would have filled. Every order stays immediate-or-cancel at the quote.
- A backtester screen. The data is saved so one can be built later.
- DOGE. Kalshi has a 15-minute DOGE market but no hourly one, and tern has never traded it. It can be added later as one
  entry in the coin table.
- Changing the built-in favorites variants, their settings or their records.

## Anti-goals (a failure even if it works)

- Any change to how existing variants trade, or to their records, hours or gate progress.
- A sell that could open a new position: a sell is never larger than what the variant holds.
- Paper fills better than the book showed: buys at the ask, sells at the bid, no more than the size quoted, real fees
  both ways.
- A swing variant going live without passing the gate on its own record.
- A failed or missing signal feed causing a buy. With no fresh candles a swing variant buys nothing, but its exits still
  run on price and time.

## How it works today (what this builds on)

- `config.SERIES` maps the hourly series (KXBTCD, KXETHD, KXSOLD, KXXRPD) to Coinbase spot products. The engine keeps
  one current event per series (`events[series]`), refetches its markets every 2 s, records quotes into
  `runtime/ticks/<series>-<day>.csv.gz` (`Recorder.snap`), and settles closed events from Kalshi's results.
- A variant's rule (`variants.FIELDS`) is band, slots, spread, coins (series keys), cap, max vol, size, limits, paper
  start and grow. Built-in ones live in `shadow.TABLE`; your own ones live in `runtime/variants.json`. No variant changes
  once saved, and no two share settings (`twin`).
- `Shadow.step` runs every variant on paper at its slots. Open rows sit in `shadow.json`; settled rows are appended to
  `shadow-settled.jsonl` and aggregated per variant per event (`agg`). Hours (`hour_of(event)`) drive the gate's days,
  `t`, and the P&L curve. The retired `stop20` closed rows before settlement (`exit`, `out`, `out_ts`), so the record
  format already allows an early exit.
- Live (`_auto_book`, `_exec`) sends IOC taker orders. `_exec` already nets an order against what is held: a sell of YES
  (or a buy of YES against held NO) closes a position.
- Kalshi's `KXBTC15M` (also ETH, SOL, XRP) has one market per 15 minutes. Its `floor_strike` is the target price, it
  settles Up when BRTI's average at the close is at least that, and it uses the same quadratic fee. To the engine it
  looks like a one-strike ladder.
- Kraken's public OHLC endpoint gives 720 candles at intervals of 1, 5, 15, 30 and 60 minutes.

## The design

### 1. Timeframe (both kinds)

- `config.SERIES` becomes a coin table: each coin (BTC, ETH, SOL, XRP) has its hourly series, its 15-minute series, its
  Coinbase product and its Kraken pair. The existing hourly names, keys and records are unchanged.
- New rule field **`timeframe`**: `"1h"` or `"15m"`. A variant's `series` (coins) holds the series of its timeframe
  (`KXBTCD` or `KXBTC15M`). Changing the timeframe in the editor maps the coins across and resets the slots to that
  timeframe's choices (below).
- **Slots on 15 minutes:** the choices are 12, 10, 8, 5, 3, 2 and 1 minutes before the close (1 hour keeps 30, 25, 20,
  15, 10, 5). When the editor switches a draft to 15m, its slots default to 10, 5 and 3. *(My call: a 15-minute market
  has no 25-minute slot, and these spread over the period like base's do over the hour.)*
- "most an hour" reads as "most a period" on a 15m variant. It is the $ cap for one event either way.
- The engine fetches the events of every series some running variant trades (`_wanted`), 15-minute ones included, and
  records their quotes the same way, so 15-minute ticks files start on their own.
- **Hours on the record:** a 15-minute event counts toward the clock hour it ends in (the one ending :15–:00 belongs to
  the hour that closes at the next :00). So "hours", the gate's days, `t` and the curve keep their meaning: a 15m
  variant that trades all day has 24 hours a day, not 96. `hour_of` gets this from the event's close.
- Built-in variants are all `1h` and stay so. A 15m base is made the usual way: `e` on base, change the timeframe,
  save it as a new variant.

### 2. Signals (`tern/candles.py`, `tern/indicators.py`)

- **`candles.py`:** a thread that keeps Kraken OHLC for each (coin, interval) that some running swing variant uses. The
  1- and 5-minute candles are fetched every 20 s, the 15-, 30- and 60-minute ones every 60 s, and nothing is fetched
  for a pair no variant needs. A series counts as fresh while its last candle is no older than two intervals. All
  1-minute candles fetched are appended to `runtime/candles/<pair>-<day>.csv.gz` for later study. *(My call: Kraken
  because those are the charts the user reads.)*
- **`indicators.py`:** pure functions over closed candles (the one still forming is left out, so readings don't flicker).
  Ichimoku's cloud is the standard one: the spans placed 26 periods ahead, read at the latest closed candle.
  Each **signal** is an indicator on one timeframe with a fixed reading of **up**, **down** or nothing:

  | signal | up when | down when |
  |---|---|---|
  | bollinger bounce (20, 2σ) | the last close is below the lower band | above the upper band |
  | bollinger breakout (20, 2σ) | above the upper band | below the lower band |
  | ichimoku (9, 26, 52) | price above the cloud and tenkan above kijun | below the cloud and tenkan below kijun |
  | rsi reversal (14) | RSI under 30 | over 70 |
  | rsi trend (14) | RSI over 55 | under 45 |
  | macd (12, 26, 9) | histogram above 0 and rising | below 0 and falling |
  | ema trend (9 / 21) | EMA 9 above EMA 21 | below |

  Each one is offered on 5, 15, 30 and 60-minute candles, for example "bollinger bounce 15m". Bollinger and RSI come in
  both readings because the user bets against the crowd and both are common ways to read those indicators. *(My call:
  the period lengths are each indicator's usual defaults.)*
- New signals are added as one function plus one row in a table (`indicators.SIGNALS`). The editor's list, the
  validation, the log and the phone all read that table.

### 3. Swing variants (`tern/swing.py`)

Rule fields, on top of timeframe, coins, limits, paper start and grow, which work as they do now. Swing sizes by
`stake` and `entries`, not by contracts a strike and most a period. Grow scales `stake` as it scales favorites'
contracts:

| field | meaning | range, default |
|---|---|---|
| `kind` | `fav` or `swing` | existing variants: `fav` |
| `signals` | the signals it reads | at least one, from `indicators.SIGNALS` |
| `agree` | how many must say the same way, and more of them than say the other way | 1 to the number picked, default all |
| `max_price` | the most it pays for the side it buys | 5–60¢, default 40¢ |
| `min_price` | the least, to skip lottery tickets | 1–50¢, default 10¢ |
| `stake` | $ a buy; contracts = stake ÷ ask, whole, at least 1 | $1–$500, default $5 |
| `entries` | most buys in one market in one period | 1–6, default 1 |
| `buy_until` | stops buying this many minutes before the close | 1–50 (15m: 1–12), default 5 (15m: 3) |
| `target` | sells when the bid reaches this | 20–99¢, default 70¢ |
| `stop` | sells when the bid falls to this (off: never) | off, 1–50¢, default off |
| `flip` | sells when its signals now agree the other way | on/off, default off |
| `sell_by` | sells whatever is left this many minutes before the close (off: holds it to the result) | off, 1–30 (15m: 1–10), default 1 |

The favorites fields (band, slots, spread, cap, max vol, contracts) belong to `fav` variants only, and the swing fields
to `swing` only. A rule holds the fields of its kind, and `twin`, `describe`, `why_bad` and `check` judge each kind by
its own fields.

**Buying** (paper and live use the same decision function): on each fresh snapshot of a market in its coins and
timeframe, while more than `buy_until` minutes are left and it holds nothing in that market, a swing variant reads its
signals. If at least `agree` say the same direction, and more say that way than the other, it buys that side: YES for
up, NO for down.
- On 15m that is the period's one market.
- On 1h it picks the strike whose side's ask is at most `max_price`, at least `min_price` and closest to `max_price`.
  That is the cheapest-to-move side still in range. *(My call.)*
- The ask must be within [`min_price`, `max_price`]. Contracts = stake ÷ ask, limited by the size quoted, its cash, its
  limits and `entries`.
- A variant holds at most one open position per event (on 1h, one strike at a time), and makes at most `entries` buys
  in that event. *(My call: it mirrors the 15-minute market, which has one contract.)*
- With stale or missing candles it reads no signals, so it buys nothing, and `flip` does not fire. Target, stop and time
  still do.

**Selling:** on each fresh snapshot, every open swing row checks, in this order:
- **target:** bid ≥ `target`
- **stop:** bid ≤ `stop`
- **flip:** signals agree the other way
- **time:** ≤ `sell_by` minutes left

The first that holds sells at the bid, no more than the bid size; anything left over is tried again on the next
snapshot. A row with no bid sells nothing and is tried again. A row still open at the close settles like any other.

**The record:** a sale closes the row through the same path `stop20` used: `pnl = n × (bid − cost) − fee in − fee out`,
`exit` = `target`/`stop`/`flip`/`time`, plus `out` and `out_ts`. A partial sale splits the row. Each buy also stores
`why`: its signal readings and the spot price. Everything that reads records (summary, gate, reports, daily reports,
the log's TODAY, the phone) keeps working unchanged. "won" means P&L above zero.

**Cadence:** the engine's step is 1 s, and each series' markets are refetched every 2 s. Swing decisions run once per
fresh snapshot, as favorites do now.

### 4. Live

- `L` works for either kind and either timeframe, judged by the same gate on that variant's own record.
- Live favorites on 15m use `_auto_book` as now: it loops over the variant's series, which are now the 15m ones.
- Live swing uses the same decision function as paper. A buy goes through `_exec` like any entry. A sell is an `_exec`
  of the opposite sign for no more than live holds of that ticker from this variant's buys (kept in the engine's saved
  state with entry price, target and stop), so it only ever closes. If a sell fails or fills short, it is tried again
  on the next snapshot. If it never fills, the position settles at the close like any live position.
- Exits keep running while live is on, even if `L` moves live to another variant: a position opened by a swing variant
  is still sold by that variant's target, stop, flip and time. When live turns off (by `L` or the daily loss kill), no
  orders are sent and open positions ride to the result, as now. *(My call: off means no orders, as it always has.)*
- Limits, the daily loss kill, reconcile-with-Kalshi and lost-reply handling stay as they are and cover swing orders
  too.

### 5. Screens

- **Variant editor (`e`):** two new rows at the top, KIND (favorites/swing) and TIMEFRAME (1 hour/15 minutes). The rows
  below follow the kind. SIGNALS is a pick-many list like coins, grouped by indicator, with each timeframe as a column.
  Then must agree, BUY (max price, min price, a buy $, entries, stop buying), SELL (target, stop, sell on flip, sell
  by), then SIZE, LIMITS and PAPER as now. Each row has an about text, as now.
- **Variants box:** a column or tag for kind and timeframe (for example `15m` and `⇅` for swing). The description line
  comes from `describe()` and covers the new fields.
- **Log:** swing buys and sells get lines in the same compact format as slots. For example, `paper: swing bounce bought
  BTC 15m UP 14 at 35¢ (bollinger bounce 15m ↑, rsi reversal 5m ↑)` and `sold 14 at 71¢ +$4.83 (target)`.
- **Book:** open swing positions show their target and stop next to the mark.
- **Spot box:** a line with every signal's current reading for the coin shown (↑ ↓ ·), so the user can watch what the
  variants see.
- **Ladder/contract boxes:** they show the selected variant's timeframe, so a 15m variant shows its one market. *(My
  call: the smallest change that lets them watch a 15m variant.)*
- **Phone:** the variant pages and the editor get the same rows (the phone's editor reads `RULE_SETTINGS`), and the log
  and book show the same lines.
- Help, README (with a Changes row) and the about texts describe both kinds and the timeframe. Per the docs rule, they
  say what each is and how it works, with no commentary on whether it makes money.

### 6. Starter variants

So swing data starts on day one, the first engine start with this code adds four of your own variants to
`variants.json`, once, as if made on the screen. They can be edited into new ones or deleted like any other. *(My call:
the user can tune the numbers by making copies. A name
already taken gets the usual numbered key, e.g. bounce-2.)*

| name | kind, timeframe | signals | buy | sell |
|---|---|---|---|---|
| bounce | swing 15m BTC | bollinger bounce 15m, rsi reversal 5m (2 of 2) | 10–40¢, $5 | target 70¢, stop 15¢, sell by 1m |
| cloud | swing 15m BTC | ichimoku 30m, ema trend 15m (2 of 2) | 10–45¢, $5 | target 75¢, sell by 2m |
| trend | swing 15m BTC | macd 15m, ema trend 60m, ichimoku 60m (2 of 3) | 10–40¢, $5 | target 70¢, stop 20¢, flip on, sell by 1m |
| base15 | favorites 15m BTC | base's band, spread and size | slots 10 5 3 | held to the result |

## Constraints

- **The CPU (Celeron N4020).** Indicators run on at most a few hundred candles per (pair, interval) per minute. That's
  cheap, but it is computed once per fresh candle set, not every step.
- **Kraken's public rate limit.** At most 4 coins × 5 intervals, polled every 20–60 s, and only the pairs in use.
- **Kalshi.** Up to 8 series refetched every 2 s is about 4 requests a second, inside the public limits. Series no
  running variant trades are not fetched.
- **The gate is one set of thresholds** (settings box) for both kinds and both timeframes, as now. A sold swing
  entry counts as a settled entry.
- **Records and settings never change once written.** Existing variants load as `kind: fav, timeframe: 1h`, filled in
  on load the way sizes and limits were before, so their settings (and twins) compare equal to what they were.
- Tests run under `python3 -m unittest`, with no network. Kraken and Kalshi are faked as the current tests do.

## Left to the builder

- Module and function names beyond those above, the state layout for live swing positions, and how the editor draws
  the signal grid.
- The exact log wording, within the format above.
- How the spot box's signal line is laid out at 100 columns.
