# tern

tern is a trading bot for Kalshi's hourly crypto above-or-below markets and 15-minute up/down markets
(BTC, ETH, SOL, XRP), with a btop-style terminal screen: braille charts, a strike ladder, and paper and live books.
Every trade comes from a variant's rule; there are no manual orders.
It paper trades from the start and sends no real order until you arm live.

<img width="1364" height="668" alt="The variants, and the highlighted one's P&L by hour" src="docs/screenshots/02-page2-compare.png" />

- **Paper and live.** Every variant trades on paper all the time. Live is off until you arm it with one of them, and has its own caps, gate and daily loss limit.
- **Variants.** Ten built-in versions of the rule run side by side on paper, each with its own record. Make your own from the screen: any of their settings, saved as a new variant.
- **Two kinds, two timeframes.** A favorites variant buys the favorite and holds it to the result; a swing variant buys the side its chart signals point to while it is cheap and sells it at a target, a stop, a flip or a set time. Either kind trades the hourly markets or the 15-minute ones.
- **Reports.** Every variant's record on one screen, live or saved, a report of every variant for each day, and a weekly one if you want it.
- **Runs unattended.** The engine is separate from the screen and can run as a systemd service.
- **Web screen.** The same screen in a browser, view only, with pages of their own for phones.
- **56 color themes.**

## Quick start

tern needs Linux and Python 3.11 or newer, and nothing from pip. Paper trading needs no Kalshi account.

```
git clone https://github.com/samruger/tern.git
cd tern
python3 -m tern
```

That opens the screen and starts the engine in paper. `h` shows the help and `q` closes the screen; the
engine keeps running.

| Command | What it does |
|---|---|
| `python3 -m tern` | the screen; starts the engine in paper if it isn't running |
| `python3 -m tern run` | the engine in the foreground |
| `python3 -m tern status` | a plain-text summary |
| `python3 -m tern report` | the variants side by side, built in and your own |
| `python3 -m tern report --periods` | the same, by settings period |
| `python3 -m tern report --day [YYYY-MM-DD]` | every variant on one day: today so far, or the day given |
| `python3 -m tern report --save` | saves a summary (status, variants) as `runtime/report-*.txt` |
| `python3 -m tern report-timer` | writes a systemd user timer that saves one every Monday at 10:00 |
| `python3 -m tern live-check` | tests your Kalshi key: balance and positions, no orders |
| `python3 -m tern service` | writes a systemd user service that keeps the engine running |
| `python3 -m tern web` | the screen in a browser: http://localhost:8787/ |
| `python3 -m tern web-service` | writes a systemd user service for the web screen |
| `python3 -m tern web-password` | sets the web screen's password |
| `python3 -m tern web-cert` | makes a self-signed certificate for the web screen |
| `python3 -m unittest tests.test_tern` | the tests |

## The rule

At **25, 20, 15 and 10 minutes before each hourly close**, for every strike whose
favorite side (YES or NO) has its mid between **75¢ and 95¢** and a spread of
**2¢ or less**, tern buys **5 contracts** of the favorite at the ask
(immediate-or-cancel) and holds to settlement. It puts at most **$60** into any
one hour. It trades BTC by default; a variant can trade others (see Variants).
These are the defaults, under `strategy` in `runtime/config.json`, which is
re-read every 5 seconds. The screen never changes the band, slots, spread, coins, size or paper
start there: a change made on the screen is a new variant (see Variants).

The rule comes from a study of 67 days of BTC and 14 days of ETH markets. In the BTC data, 80–90¢
favorites won about 2 points more often than their price said, and 5–20¢ long shots about 2 points less
often. The rule was picked on the first 33 days and made +0.6¢ a contract after fees on the next 34.
The write-up is [research/RESEARCH.md](research/RESEARCH.md).

## The screen

One box fills the screen: spot, contract, ladder, book, variants, log, gate, reports, settings, themes or help. The
others are tabs on its top border: the key on a tab (`1` to `9`, `0`, `h`) shows it, and `tab` and shift+tab step
through them. A box's own keys are on its bottom border and work only there; the log's are the ones that work everywhere. The status
line is always at the bottom.

<img width="1364" height="668" alt="The ladder: every strike of the hour" src="docs/screenshots/01-page1-trade.png" />

| Box | What it shows |
|---|---|
| status line | paper/live, the variant selected, spot and 1-hour change, the event and its countdown, the rule's next slot, engine health |
| ¹ spot | Coinbase spot (a BRTI constituent), over 5 minutes, 15 minutes, 1 hour or 24 hours (`c`), with its change, high and low, and the selected strike as a dotted line; under it, what the swing variants' signals read now |
| ² contract | the selected strike's YES price this hour, seeded from Kalshi's minute candles, with the rule's band edges marked |
| ³ ladder | every strike, high to low: bid, ask, probability bar, spread, volume, your position. ★ marks strikes in the rule's band |
| ⁴ book | the selected variant's money and record, its open positions (a swing one's with its target and stop), and beside them what settled, was sold and was filled. `V` switches between paper and live |
| ⁵ variants | each variant's record and gate progress, ● on the one selected, L on the one live trades, + on the ones you made, ⇅ on swing ones, 15m on 15-minute ones, and the highlighted one's P&L by hour |
| ⁶ log | what the engine did. A slot is one entry, with what each variant bought, and so is an hour settling, with what each won. On its right: the coins, the selected variant's slots, warnings, and every variant's day, which the mouse wheel scrolls |
| ⁷ gate | what the selected variant still needs to go live, the live caps, and every variant side by side |
| ⁸ reports | every record: worked out now, a report for each day, or saved |
| ⁹ settings | the settings, and what the one picked does |
| ⁰ themes | the color themes |
| help | how it works, the boxes and the keys, by section |

## Variants

There is one list of variants. The engine runs all of them on paper, side by side, each with its own record, its own
cash and real fees. Highlight one in the variants box (`5`) with `↑↓` and press `enter` to **select** it: the
book, ladder, contract and gate then show that variant, as if it were the only one. Selecting changes nothing
that trades. `L` goes live with the selected one (see Paper and live). These are built in:

| Variant | What it does |
|---|---|
| `base` | the rule under `strategy` in `config.json` |
| `band90` | only favorites at 90–95¢ |
| `cap1` | the rule, but at most one entry per strike per hour |
| `band80` | only favorites at 80–90¢ |
| `late` | only the 15m and 10m slots |
| `tight1` | only strikes with a 1¢ spread |
| `band75` | only favorites at 75–80¢; with `band80` and `band90` it splits the band in three |
| `early` | only the 25m and 20m slots, the other half of `late` |
| `multi` | the rule on every coin at once (BNB and HYPE too until 2026-11-24), each coin's hour with its own budget. Its dollars are up to four times `base`'s, so compare it by ¢/contract and t |
| `calm` | skips a slot when the coin's realized volatility over the last hour (one-minute returns) is above 7.6 bp/min |

Two earlier variants are retired: `stop20` (sell 20¢ under entry) and `arb` (a cross-strike pair under $1).

### Your own

A variant holds everything about how it trades: its kind and timeframe (below), band, slots, max spread, coins, entries a strike, most
volatility, contracts a strike, most an hour, grows with its purse, its limits (most at risk, largest order, daily loss
limit) and paper start. Once saved it never changes, so a record always belongs to one set of settings. The ones you make are marked `+` in the
variants box. The editor explains each setting, with examples from the values on screen and what the other variants use.

**Limits.** Paper and live both keep to a variant's limits, so its record is how live would trade. A buy over the largest
order, or that would pass most at risk, is cut to fit. Down by the daily loss limit since midnight, paper takes no new
entries until the next one; live turns off until `L`. The built-in variants, and your own from before 2026-11-24, kept
their paper as it was: only live keeps to their limits ($100, $25 and $30, from `config.json`; `live.limits` there gives a built-in variant its own).

- **`e` edits the highlighted one**, built in or your own: its settings open as a draft in the variants box, with the changes so far beside them. Change as many as you like; nothing is sent yet, and a changed one shows as `19 → 10 *`.
- **`s` there saves the draft as a new variant**, under a name you type, with an empty record. The one it came from
  stays as it is, with its record. `esc` throws the draft away.
- **`f` makes one a favorite** (♥ after its name), or no longer one. Favorites stay at the top of the list, and of the
  gate's, in the order the list is in. It changes only how they are listed. There is one list, in `favorites.json`: the
  terminal, the browser screen and the phone all show it, and the app's variant page has a `♡ favorite` button that
  changes it (a browser only looks). A renamed one stays a favorite.
- **`o` orders the list**: as listed (built in, then yours oldest first), P&L, hours, entries, ¢ a contract, win rate,
  t, or name. Each goes best first (most P&L, highest win rate); **`O` turns it around**, so as listed becomes newest
  first. A click on a column's heading sorts by that column, and a second click turns it around; a click on `variant`
  goes back to as listed, then by name. `▼` or `▲` marks the column in use. Favorites stay on top, each group in
  the order picked, and a variant with no number yet (no win rate, no t) goes at the end of its group. The screen
  keeps the order in `dash.json`; a browser keeps its own.
- **`space` turns one off or on**, built in or your own. Off, it takes no new entries, open ones settle, and the hours
  don't count.
- **`D` deletes one of yours** (it asks `y`). If it bought anything its record stays on file and open entries settle.
- **`n` describes one**: a few plain sentences on what it does, up to 600 characters. The variants box shows it under
  the highlighted one's settings, and the app shows it on the variant's page (with an edit button) and under its name in
  the list. It changes no setting and no record; a rename takes it along. The built-in ones come described, a new one
  starts with what it was made from and what changed, and the descriptions are kept in `runtime/notes.json`.
- **`r` renames one** (up to 12 characters). One of yours takes the new name everywhere: its record, the gate,
  `config.json`, the settings log, `tern report` and the variants made from it, so the old name is left nowhere, and a
  copy made from it later is called after the new name. A built-in one only looks renamed (empty gives its own name
  back): its record, the gate, `config.json` and `tern report` keep its own name.
- **`R` starts one over** (it asks `y`), built in or your own: same name and settings, an empty record, its cash back
  to its paper start and its gate counting from zero. The record so far is set aside, not deleted: `tern report` lists
  it under "earlier runs" (`base to 11-28 17:03`), its open entries settle into it, and a rename takes it along. The
  variant live trades can't be started over until live is off or moved. The phone's variant page has `start over`.
- **No two variants are alike.** A draft with the same settings as a variant in the list (built in or yours, on or
  off) says `same as band80` and `s` won't save it; the engine refuses one from the phone too. Slots and coins in
  another order count as the same. A deleted variant's settings are free again. To start one over, use `R`.

**Grows with its purse.** Off (the default, and every variant from before 2026-11-28), a variant's sizes stay as set.
On, its purse sets them on paper: contracts a strike, most an hour, most at risk, largest order and the daily loss limit
are the purse's share of what they are at its paper start (its purse is the paper start plus settled P&L; at least one
contract). A variant with a $1,000 start and $250 an hour bets $375 an hour at $1,500 and $150 at $600, so it bets
more after wins and less after losses. The daily loss limit follows the purse as the day began. The variants box says
how big its sizes are now (`sizes ×1.42 now`). Live buys the sizes as set.

Built-in variants take
their size and paper start from `config.json`. No variant buys more than the cash it has left: its paper start, plus
its settled P&L, less what its open entries cost. It buys fewer contracts when that is all it can pay for, and nothing
when it is out. As many of your own as you like, kept in `variants.json` beside the records. The gate judges each variant on its
own record.

<img width="1364" height="668" alt="Editing a variant: a draft with two changes, not saved yet" src="docs/screenshots/12-variant-rule.png" />

The engine also records what it sees to `runtime/ticks/`: every 5 seconds, each near-the-money strike's
bid, ask and sizes with spot, plus each hour's results (about 2 MB a day, gzipped). Kalshi keeps only
minute candles, so this is finer data for testing ideas.

### Timeframes

Every variant has a timeframe. **1 hour** trades the hourly above/below ladders (`KXBTCD` and the others), closing
on the hour. **15 minutes** trades the 15-minute up/down markets (`KXBTC15M`, `KXETH15M`, `KXSOL15M`, `KXXRP15M`):
one market a coin each quarter hour, whose strike is the coin's price as the quarter began, settling YES when the
coin ends at or above it. Fees are worked out the same way. The built-in variants are hourly. Any variant can be
copied to the other timeframe: `e` on it, change **timeframe**, save. Its coins move to that timeframe's markets, and
its slots to that timeframe's choices (15 minutes: 12, 10, 8, 5, 3, 2 and 1 minutes before the close; 10, 5 and 3
to begin with). The engine fetches and records the 15-minute markets a variant trades, as it does the hourly ones.

A quarter hour counts toward the hour it ends in, so a 15-minute variant's hours, `t` and the gate's days mean the
same as an hourly one's. In the variants box `15m` marks one; the ladder, contract and status line show the selected
variant's timeframe, and the contract box asks "BTC up from $59,964?" there.

### Swing variants

A variant is one of two kinds. **favorites**, like the built-in ones, buys the favorite at its slots and holds it to
the result. **swing** trades in and out on chart signals:

- **Signals.** Indicators on Kraken's candles (the charts a trader reads), each at 5, 15, 30 or 60 minutes, closed
  candles only, each read as up, down or neither. A swing variant picks any of them and how many must agree; more of
  them must point one way than the other.

  | Signal | Reads up | Reads down |
  |---|---|---|
  | bollinger bounce (20, 2σ) | close under the lower band | over the upper band |
  | bollinger breakout (20, 2σ) | over the upper band | under the lower band |
  | ichimoku (9, 26, 52) | above the cloud, tenkan over kijun | below it, tenkan under kijun |
  | rsi reversal (14) | under 30 | over 70 |
  | rsi trend (14) | over 55 | under 45 |
  | macd (12, 26, 9) | histogram above 0 and rising | below 0 and falling |
  | ema trend | EMA 9 over EMA 21 | under it |

- **Buying.** Up buys YES and down buys NO, either way only while that side costs between its **min price** and
  **max price**. A buy spends its **stake** (as many whole contracts as that pays for, never more than the quote
  shows, its cash or its limits allow). It holds one position a market at a time, makes at most **buys a market**
  buys there, and stops buying **stop buying** minutes before the close. On an hourly ladder it buys the strike whose
  side is priced nearest its max price.
- **Selling.** At the side's bid (YES's bid, or for NO, 1 minus YES's ask), as many as the bid shows, once the bid
  reaches its **target**; or at its **stop**; or when its signals agree the other way, with **sell on a flip** on; or
  **sell by** minutes before the close. With sell by off, what is left is held to the result. With no bid nothing is
  sold, and the position settles at the close. A sale pays the taker fee too, and counts as a settled entry. A sale
  whose fee would take half or more of what it brings in (a few contracts at a cent or less) is not made: the position
  is held to the result instead. The 15-minute markets trade in tenths of a cent, and the log says so (0.1¢).
- **No fresh candles, no buys.** Without fresh candles a swing variant buys nothing; its target, stop and sell by still
  run. The spot box shows what the signals read now. The 1-minute candles of every coin in use are kept in
  `runtime/candles/` for later study.
- **Live.** `L` takes a swing variant live through the same gate. Live sells what that variant bought by the same exits
  while live is on, even after `L` moves live to another variant, and never sells more than live holds. With live
  off, nothing is sent and open positions ride to the result.

`⇅` marks a swing variant in the variants box, and its open positions in the book show where they sell (`→70 ✕15`).
The log says what each one did: `paper: swing bounce bought BTC 15m UP 14 at 35¢ (bollinger bounce 15m ↑ · rsi
reversal 5m ↑)`, then `sold BTC 15m UP 14 at 72¢ +$4.83 (target)`.

The first start with this version added four variants of your own on BTC 15 minutes, as starting points: `bounce`
(bollinger bounce 15m and rsi reversal 5m, 10–40¢, target 70¢, stop 15¢), `cloud` (ichimoku 30m and ema trend 15m,
10–45¢, target 75¢), `trend` (2 of ichimoku 60m, macd 15m and ema trend 60m, 10–40¢, target 70¢, stop 20¢, sells on a
flip) and `base15` (base on 15 minutes). They are ordinary variants: copy one with `e`, or delete it with `D`.

## Two weeks on paper

`python3 -m tern report` after two weeks, taken 2026-11-23. The paper book went from $1,000.00 to
$1,220.26, with $166.38 paid in fees. Each variant's record, after fees, from the day it was added:

| Variant | Since | Hours | Entries | P&L | ¢/contract | Win | t |
|---|---|--:|--:|--:|--:|--:|--:|
| `base` | 11-09 | 323 | 3,853 | +$252.23 | +1.34 | 90% | +1.59 |
| `band90` | 11-09 | 323 | 1,972 | +$90.70 | +0.92 | 95% | +1.25 |
| `cap1` | 11-15 | 197 | 1,463 | +$72.03 | +0.99 | 89% | +0.91 |
| `band80` | 11-16 | 155 | 952 | +$27.30 | +0.57 | 87% | +0.35 |
| `late` | 11-16 | 156 | 931 | +$30.07 | +0.64 | 89% | +0.47 |
| `tight1` | 11-16 | 157 | 1,854 | +$21.14 | +0.23 | 89% | +0.18 |
| `band75` | 11-16 | 140 | 366 | −$20.45 | −1.13 | 78% | −0.50 |
| `early` | 11-16 | 155 | 1,291 | −$26.87 | −0.42 | 88% | −0.29 |
| `multi` | 11-16 | 157 | 4,134 | −$66.04 | −0.33 | 89% | −0.27 |
| `calm` | 11-20 | 47 | 501 | +$50.51 | +2.05 | 91% | +0.96 |
| `stop20` (retired 11-16) | 11-09 | 165 | 2,140 | −$190.72 | −1.82 | 68% | −3.01 |

Hours are the hours a variant traded. `multi` traded six coins then and the rest trade BTC. t is the average
hour's P&L divided by its standard error. These are paper results.

## Settings

The settings box (`9`) has the desk's settings: GATE, ALERTS, WEB, and what the log box shows. `PgUp` `PgDn` scroll what a setting is.
How anything trades is in its variant. Every change is written down with its time in `runtime/settings-log.jsonl`. A
hand edit of the strategy in `config.json` changes the built-in variants and starts a new settings period; rows are
stamped with theirs, and `python3 -m tern report --periods` splits the results by it.

When comparing variants, look at entries and t as well as P&L. t is the average hour's P&L divided by its standard
error; it shows after 10 hours.

**From before there was one list.** Until 2026-11-23 there were profiles, folders with variants and records of their
own, and one paper book. The first start moves the profiles' variants into the list with everything they bought: their
own ones keep running, and their copies of the built-in ones stop, with their records kept as deleted variants. The
folders move to `runtime/profiles-merged/`, the desk's files as they were stay beside them as `*.pre-merge`, and the
paper book as it was is in `paper-book.json`.

<img width="1364" height="668" alt="The book box with one of your own variants selected" src="docs/screenshots/04-book-multi.png" />

<img width="1364" height="668" alt="The settings box" src="docs/screenshots/05-settings.png" />

## Paper and live

Paper fills at the touch, limited to the size shown there, and pays the taker
fee rounded up per order, as Kalshi charges. It never spends more than its cash. Every variant that is on trades on
paper all the time, live or not, so its record keeps growing.

**Going live:** select a variant (`enter`), press `L` and type `live`. That sets `live.enabled` and `live.variant` in the
config. The engine then authenticates with your Kalshi key, and the status line turns red once Kalshi accepts it.
Selecting another variant later does not move live. `L` with another one selected asks whether to move live there (or
turn it off), and `L` with live's own selected turns it off. Once live:

- **The variant goes live only after its own paper record passes the
  gate** (`7`): 14 days, 300 settled entries, and P&L ≥ $0 after fees. Days are
  counted as hours it actually traded ÷ 24, so time with the engine or the variant off does
  not count. Moving live to another variant never skips this: that one needs its own record.
  14, 300 and $0 are the defaults; the settings box (`9`) changes them.
  Set `live.auto_needs_gate` to `false` to skip the gate.
- **Size:** live buys the variant's own contracts a strike, within its most an hour, as set: grows with its purse is paper only. Live never falls back to another
  variant: one that is off or gone enters nothing until you pick one.
- **Limits:** the variant's most at risk and largest order. Orders that only reduce a position are exempt from both.
- **Kill switch:** a live loss of the variant's daily loss limit since local
  midnight turns live off. Open positions are left to settle. Every order is
  immediate-or-cancel, so nothing is left resting on the book.
- **Kalshi is the record.** Every 15 seconds the engine reads your positions
  and overwrites its own when they differ. It reads the balance every 10
  seconds. Each order carries a unique `client_order_id`. If the reply is lost,
  the engine looks the order up by that id instead of sending it again.

<img width="1364" height="668" alt="The log: an hour settling, then the next slots" src="docs/screenshots/06-log-shadow.png" />

The gate box (`7`) shows how far each check has come, the live caps and the variants. Here it has been set stricter than
the defaults, to 1000 entries and $100:

<img width="1364" height="668" alt="The gate box" src="docs/screenshots/07-gate.png" />

## Kalshi key

Only live trading needs a key. At kalshi.com, under Account → API keys, create one and download the private
key file. Ed25519 is Kalshi's default; RSA works too. Make the folder, save the file in it as `kalshi.pem`,
and write your key ID next to it:

```
mkdir -p ~/.config/tern && chmod 700 ~/.config/tern
cat > ~/.config/tern/kalshi.env <<EOF
KALSHI_KEY_ID=your-key-id
KALSHI_KEY_FILE=~/.config/tern/kalshi.pem
EOF
chmod 600 ~/.config/tern/kalshi.env ~/.config/tern/kalshi.pem
python3 -m tern live-check
```

Requests are signed (Ed25519 or RSA-PSS) in pure Python, checked against openssl in the tests.

## Keys

| Where | Key | What it does |
|---|---|---|
| everywhere | `1`–`9` `0` `h` `tab` shift+tab | show a box |
| everywhere | `↑↓` `j` `k` `PgUp` `PgDn` `Home` `End` | move in the box; so does the mouse wheel |
| everywhere | click | what the key there does: see Mouse |
| everywhere | `t` / `T` | next / previous color theme |
| everywhere | `P` | pause / start the engine (asks `y`) |
| everywhere | `q` | close the screen; the engine keeps running |
| spot, contract, ladder | `C` | next coin |
| spot | `c` | chart span: 5m, 15m, 1h, 24h |
| book | `V` | paper / live book |
| book, variants, gate | `L` | live: on with the selected variant, off, or moved to it |
| variants | `enter` | select the highlighted one |
| variants | `e` | edit the highlighted one; `s` saves a new variant, `esc` discards |
| variants | `f` | favorite: keep the highlighted one at the top of the list |
| variants | `o` / `O` | order the list: as listed, P&L, hours, entries, ¢/ct, win, t, start, name / turn it around (or click a heading) |
| variants | `space` | turn the highlighted one on / off (asks `y`) |
| variants | `D` `r` | delete / rename it |
| variants | `R` | start it over: an empty record, the old one kept as an earlier run (asks `y`) |
| reports | `s` | save the one shown |
| settings | `←→` `enter` | step / type a value |
| themes | `↑↓` `←→` | pick one |

### Mouse

The terminal screen takes the mouse, in any terminal emulator that reports it, and so does the web screen:

| Click | What it does |
|---|---|
| a tab | shows that box |
| a key on a border | presses it; each of `↑↓` `←→` `PgUp PgDn` is its own |
| a ladder, variants, reports or help row | highlights it |
| the highlighted variant, again | `enter`: selects it |
| a setting, in the settings or a variant's | highlights it; again: `enter`. Each slot and coin is its own |
| a theme | uses it |
| paper / live in the book | shows that one |

The wheel scrolls what it is over, and shift+drag selects text. A click does no more than its key: going live still has
`live` typed.

**Stray clicks.** What changes something asks first, and only `y` goes ahead; any other key leaves it, and clicks do nothing
while a question is up. Turning a variant on or off, starting and pausing the engine and deleting a variant ask whether
they are clicked or pressed. Turning live off, changing a desk setting, discarding an edit and closing the screen ask
when they are clicked; their keys are at once, so `L` is still the quick way out of live.

<img width="1364" height="668" alt="Turning a variant off asks first" src="docs/screenshots/17-question.png" />

The bare Linux console is not a terminal emulator: ncurses gets the mouse from gpm there, if it is built with it, and the
console's fonts have no braille for the charts.

### Reports

The reports box (`8`) has the list on the left, in three parts:

- **LIVE:** what `tern report` prints, worked out from the records as they stand: the variants side by side, by
  settings period, and today so far. A report is worked out again when its records change; its first line says when it was.
- **DAILY:** one report for each day, newest first: every variant that settled entries that day, best first, with its
  hours, entries, entries won, P&L, ¢ a contract, win rate and its record as the day ended, then the day's totals. A day
  is the hours that closed between local midnights. The engine writes `runtime/report-day-<date>.txt` once a day is over
  and its last hour has settled, and writes any earlier day that has none, back to the first record. It never writes
  one over.
- **SAVED:** the other files named `report-*.txt` in `runtime/`, newest first, shown as written. `s` saves the live report
  on screen, `python3 -m tern report --save` a summary, and the weekly timer does that by itself:

```
python3 -m tern report-timer
systemctl --user daemon-reload
systemctl --user enable --now tern-save-report.timer
```

`↑↓` picks one and `PgUp` `PgDn` `Home` `End` scroll it. Reading one changes nothing, so the web screen has them too, without `s`.

<img width="1364" height="668" alt="The reports: the list, and the variants by settings period" src="docs/screenshots/13-reports.png" />

<img width="1364" height="668" alt="The help" src="docs/screenshots/08-help.png" />

## Themes

The themes box (`0`) lists 56 color themes; `↑↓` and `←→` pick one. `t` and `T` step through them
on any screen. Slate and ledger are the plain ones: one
accent, and color only for gains, losses and warnings. Full color needs a 256-color terminal. Slate, sunset and mint chip:

<img width="1364" height="668" alt="The themes box" src="docs/screenshots/14-themes.png" />

<img width="1364" height="668" alt="The slate theme" src="docs/screenshots/15-theme-slate.png" />

<img width="1364" height="668" alt="The sunset theme" src="docs/screenshots/09-theme-sunset.png" />

<img width="1364" height="668" alt="The mint chip theme" src="docs/screenshots/10-theme-mint-chip.png" />

<img width="1364" height="668" alt="The grape theme" src="docs/screenshots/11-theme-grape.png" />

## The web screen

`tern web` serves the screen at http://localhost:8787/ (`--port` to move it). It is not a copy of the
screen: each browser tab runs the real screen code on a virtual terminal, and the page paints its cells
with the colors and font from foot's config if there is one, or a built-in set. So it looks and behaves the same: the tabs, `c`
chart span, `C` coins, `t`/`T` themes, `V` paper/live, `enter` selects a variant (for that browser),
themes, `↑↓ ←→`, the wheel and clicks (see Mouse). Phones get pages of their own: see Phones.

<img width="1364" height="668" alt="The spot box in a browser" src="docs/screenshots/16-web-screen.png" />

In a browser it is view only, even signed in. `q`, `P`, `L`, `r`, `R`, `f`, `D`, `space` and `e` do nothing there, and their
hints are not drawn. The settings box shows the settings but changes only what that browser's log box shows.
The web screen writes no command files and never touches the terminal's `dash.json` or `view.json`: each browser keeps its own settings. It writes `view-web.json` (in the same tmpfs folder)
with the coins and strikes its viewers have up, so the engine sends those strikes' contract history
too; the engine ignores the file 30 seconds after the last viewer leaves.

**Remote access.** Off localhost (`--host 0.0.0.0`) it will not start without a password and a TLS certificate.

```
python3 -m tern web-password
python3 -m tern web-service --host 0.0.0.0
systemctl --user daemon-reload
systemctl --user enable --now tern-web
```

The certificate can be either of these, put in place before the service starts:

- **Your own**, from Let's Encrypt or any other authority: save the full chain as
  `~/.config/tern/web-cert.pem` and its private key, without a passphrase, as `~/.config/tern/web-key.pem`
  (`chmod 600` both). Restart `tern-web` after renewing it.
- **Self-signed:** `python3 -m tern web-cert` makes one (it needs openssl) and prints its fingerprint.
  Browsers warn about a self-signed certificate; check that the fingerprint they show matches.

The password is stored as a PBKDF2 hash in `~/.config/tern/web.json`. A sign-in lasts 30 days in an HttpOnly,
Secure, SameSite=Strict cookie. After a new password, restart `tern-web`: every browser is then signed out.
`/logout` signs out the one you are on. Five wrong tries from one address make it wait 15 minutes, and 30 from
everyone make every sign-in wait. To reach it from another network, allow the port (8787 by default) through
the host's firewall, and forward it to the host if there is NAT in between.

**Settings box (`9`), WEB and APP.** `browsers` turns the browser page on and off and `the app` turns on the paired phone app
(see Control from the app). tern-web.service runs while either is on, and `port` and `open to the network` (every address, or
localhost only) are the same for both. `tern web --config` reads these from `config.json`'s `web` section and exits (and stays
down) when both are off. With `browsers` off the login page and the browser pages are refused, on localhost too; with `the app`
off the app can neither sign in nor send anything. The engine restarts or stops the service as soon as one changes, from the
box or by hand in `config.json`, and the box shows whether it is running and where to open it. Firewall and port-forwarding
rules are not touched: a new port needs its own. The APP rows are for pairing phones (see Control from the app).

### Phones

A phone gets pages made for it, one at a time. The bar along the bottom has the menu button, the coin's price and whether
the desk is on paper or live; the menu lists the pages, with how things stand beside them.

<p>
<img width="200" alt="Home on a phone" src="docs/screenshots/18-phone-home.png" />
<img width="200" alt="The menu" src="docs/screenshots/19-phone-menu.png" />
<img width="200" alt="The ladder" src="docs/screenshots/20-phone-ladder.png" />
<img width="200" alt="A strike" src="docs/screenshots/21-phone-contract.png" />
<img width="200" alt="The variants" src="docs/screenshots/22-phone-variants.png" />
<img width="200" alt="One variant" src="docs/screenshots/23-phone-variant.png" />
<img width="200" alt="The themes" src="docs/screenshots/25-phone-themes.png" />
</p>

- **Pages:** home, ladder, book, variants, log, gate, reports and themes. Tap a strike for its price this hour, a variant
  for its record, a slot in the log for who bought. Hold a chart and slide to read it. The phone's back button goes back, and closes the menu.
- **Swiping:** left for the next page in the menu's order, right for the one before, around from the last to the first. On a
  strike it goes to the next strike, on a variant to the next variant as they were last listed, and on a report to the next report.
  A quick swipe works over a chart too. A row that slides by itself, such as a wide table, keeps its own.
- **Which browsers:** the server picks by the browser's headers (`Sec-CH-UA-Mobile`, else the user agent). Tablets and
  computers get the screen. `full screen` in the menu, and `phone pages` on the screen there, switch; a cookie remembers it
  (`/ui/full`, `/ui/phone`).
- **View only**, behind the same login. The coin, chart, variant and theme picked are that browser's own. The settings box and making variants
  are the terminal's.

### Android app

`android/` is a small app that shows the phone pages full screen: one WebView, no libraries, 56 KB. Android 10 or newer. It is
view only until you pair it (below), and the pages come from your `tern web`, so a change to them needs no new apk. Nothing in the repo points at anyone's
desk: you build the app and connect it to your own.

1. **Set up remote access** (above): a password, a certificate, and `tern web` open to the network. The app speaks HTTPS only.
   Allow the port through the firewall; to use the app away from home, forward it on the router too.
2. **Get the tools:** a JDK (17 or newer) and, from Google, the Android SDK's platform 36 and build-tools, in `$ANDROID_HOME` or
   `~/.local/share/android-sdk`. No Gradle.
3. **Build it,** either way. Both write `~/tern.apk`; without a port, an address gets 8787.

   ```
   python3 android/build.py --home 192.168.1.20 --outside desk.example.com   # your addresses in it
   python3 android/build.py --blank                                          # none: the phone asks
   ```

   With addresses, build it on the computer tern runs on: the fingerprint of its certificate goes in too, and there is nothing to
   set up on the phone. Keep that apk to yourself. They are kept in `~/.config/tern/android.json` for the next build; `--outside ""`
   is for none.
4. **Install it:** `adb install -r ~/tern.apk`, or copy it to the phone and open it.
5. **Open it** and sign in with your web password. A blank one first asks for the addresses (the one at home, the one from
   outside, or both), then shows the fingerprint of the certificate it found. Compare that with the computer's, and approve it if
   they are the same:

   ```
   openssl x509 -in ~/.config/tern/web-cert.pem -noout -fingerprint -sha256
   ```

Then:

- **Two addresses:** it asks both at once, takes home's if it answers, and looks again when the phone changes networks. A sign-in
  at one is good at the other. To change them, hold the app's icon and tap `Addresses`.
- **The certificate** must be the one in the apk, or the one approved on the phone; no authority's word is taken. Nothing is
  sent to a server with another: the app says so, and shows its fingerprint. A renewed certificate, Let's Encrypt's included, has
  to be approved, or the app built again.
- **Signing:** the first build makes a key, `~/.config/tern/android.jks` and its password `android.pass`. Keep copies: Android
  takes an update only with the same key. An apk someone else built has another, and the one on the phone has to be uninstalled first.

#### Control from the app

Version 1.1 of the app can do what the screen does, from a phone you have paired. A browser, even signed in, still cannot.
The app has the help, settings and variant editor pages as well, and the same questions the screen asks (`y`, or typing `live`).

- **Pairing:** on the desk, settings (`9`), APP, `pair a phone` shows a 6-digit code for 5 minutes. In the app, hold its icon for
  `Pair this phone` (an app that is not paired offers it itself the first time it opens). It needs a fingerprint on the phone and
  sends you to the phone's settings to add one if there is none. Then type the code and a name for the phone. The phone makes its
  keys and asks for your fingerprint to sign them, and the desk shows the phone's name and its key, three groups of four
  characters. The app shows the same: if they match, press `y` on the desk. Five wrong codes shut pairing for 10 minutes. At
  most 3 phones are paired at once.
- **Keys:** the phone makes two keys in its secure hardware, which never leave it. The desk keeps only their public halves, in
  `~/.config/tern/app-devices.json` (readable by you alone), and the app signs every command it sends. A password, a cookie or the
  apk alone sends nothing.
- **Fingerprint:** the everyday key needs your fingerprint at most every 5 minutes. The live key needs it every time: arming live,
  moving it to another variant, and, while live is armed, turning on the variant live trades or loosening a risky setting.
  Turning live off uses the everyday key.
- **Safety:** the desk refuses a command that is signed twice, or sent from a phone whose clock is more than 30 seconds off
  (it says by how many). Every command is logged on the desk as `app <phone name>: <what>`. Every refusal is logged by tern web
  (`journalctl --user -u tern-web`), and one with the wrong signature, sent twice or for another phone is noted on the desk as
  well, at most once a minute.
- **Changed fingerprints:** if you add or change a fingerprint on the phone, its keys stop working, and the app says to pair again.
- **Removing a phone:** settings, APP, the phone's row, `D` (asks `y`). It can send nothing from then on.
- **Switches:** `browsers` and `the app` in settings are separate, so the app can be on with the browser page off.

## Files

`runtime/` (gitignored) holds `config.json`, `state.json` (the live book as it
stands, slots taken: a few KB, written only when it changes, with
an hourly `state.json.bak` that is loaded if the main file is damaged), the
history files that are only ever appended to (`live-trades.jsonl`, `live-curve.jsonl`),
the variants' records (`shadow.json`, open entries, and
`shadow-settled.jsonl`, append-only), `settings-log.jsonl`, `names.json` (display
names, once something is renamed), `variants.json` (your own variants, and which are off), `dash.json` (the screen's preferences), `favorites.json` (the favorite variants), `ticks/`,
`candles/` (the swing signals' 1-minute Kraken candles), `tern.log` and `cmd/` (commands from the screen). The live
status file and the screen's selection live in tmpfs (`$XDG_RUNTIME_DIR/tern-*`),
because they are rewritten every second.

| Module | What it does |
|---|---|
| `config.py` | the settings, their defaults and the settings box's bounds |
| `strategy.py` | the favorite rule: which strikes qualify, when a slot is due |
| `book.py` | the live ledger, with Kalshi's YES-leg netting and fee |
| `engine.py` | polling, the rule, orders, settlement, live reconcile, kill switch, status |
| `net.py` | HTTPS over connections that stay open |
| `kalshi.py` | public and signed REST, V2 orders (`/portfolio/events/orders`) |
| `sign.py` | Ed25519 and RSA-PSS signing, P-256 checking for the app's keys, PEM/DER parsing |
| `spot.py` | Coinbase ticker and candles |
| `candles.py` | Kraken candles for the swing signals, fetched only for what a variant reads |
| `indicators.py` | the swing signals: Bollinger, Ichimoku, RSI, MACD and EMA, read up, down or neither |
| `swing.py` | what a swing variant buys and when it sells, for paper and live |
| `shadow.py` | the built-in variants, and every variant's paper record (also each one's gate) |
| `variants.py` | the variants you make: their settings, names and file |
| `names.py` | the variants' display names, and the settings log |
| `merge.py` | moves the profiles of before into the one list, once |
| `record.py` | writes quotes and results to `runtime/ticks/` |
| `dash.py` | the curses screen |
| `themes.py` | the screen's 56 color themes |
| `web.py`, `web.html` | the same screen in a browser, view only |
| `phone.py`, `phone.html` | the web screen's phone pages |
| `devices.py` | the phones paired to the app: their keys, pairing codes and checking what they sign |
| `../android/` | the Android app and what builds it |
| `webctl.py` | starts, stops and asks about tern-web.service for the settings box's WEB rows |
| `webauth.py` | tern web's password, sign-in cookie, wrong-guess limits and certificate |
| `research/` | the study's scripts and write-up |

## Notes

- Live order handling follows Kalshi's V2 docs. It has not yet been run with a real order. Start live with
  small caps and watch the first fills against kalshi.com.
- If the engine isn't running, nothing is watched. Positions still settle on
  Kalshi, because nothing rests on the book.

## Changes

The major ones, newest first.

| Date | Change |
|---|---|
| 2026-12-04 | Vol on show: the spot box has a line under the price with the coin's vol over the last hour (bp a minute), whether live's (or the selected) variant is buying or skipping under its vol limit, and how many variants with a vol limit skip now. The variants box marks those skipping with `vol>7.6` and says why on its bottom line. The phone shows the same: the vol line on home, a "skipping · vol" tag in the list and the reason on the variant's page. |
| 2026-12-01 | The variants box sorts: `o` cycles as listed, P&L, hours, entries, ¢ a contract, win rate, t and name, `O` turns it around (as listed becomes newest first), and a click on a column's heading sorts by it. Favorites stay on top. |
| 2026-12-03 | A start column: the variants box shows each variant's paper start (the purse it began with), and `o` or a click on the heading sorts by it. The phone's variants list and each variant's page show it too. |
| 2026-11-29 | **Tiles that mean something:** the app's top tiles show the live book's real money (its P&L while live, its balance when off), how many variants are up today, and the variant with the best record so far (tap it to open it). They no longer add every variant's paper record together, since the variants buy the same strikes and a sum counted one bet many times. |
| 2026-11-29 | **A more polished app:** the phone pages use the phone's own type instead of the terminal font, with sections as cards and figures as tiles. Home adds today over every variant (total, how many are up, since start) and today's best and worst variants as bars from $0; the variants list keeps its compact rows and gets the same tiles on top; a variant's page opens on its description. |
| 2026-11-29 | **Descriptions:** every variant has a few plain sentences on what it does, shown in the variants box and on the app's variant pages and list. `n` (or the app's describe button) edits one; it changes no setting or record. All current variants were described. |
| 2026-11-29 | **Swing variants and 15-minute markets:** a variant is now one of two kinds, favorites (as before) or swing, which buys the side its chart signals point to (up buys YES, down buys NO) while it is cheap and sells it at a target, a stop, a flip or a set time. Signals are Bollinger, Ichimoku, RSI, MACD and EMA on Kraken candles, picked from a list. Every variant has a timeframe too: the hourly markets or Kalshi's 15-minute up/down ones. Paper, live, the gate, reports, the screen and the phone take both. Four starter variants (bounce, cloud, trend, base15) were added once. Existing variants and their records are unchanged. |
| 2026-11-29 | **A report for each day:** the engine writes one for every variant after each day ends, and for every earlier day there are records of; the reports box lists them under DAILY, and today so far is under LIVE. `tern report --day` prints one. On the phone too. |
| 2026-11-29 | **Every list scrolls:** the log box's list of every variant's day scrolls with the mouse wheel instead of ending in "and N more", and each box's scroll arrows, "N newer ▼" too, sit at the right of their list. |
| 2026-11-28 | **No cap on variants:** make as many of your own as you like; the old limit of 24 is gone. |
| 2026-11-28 | **Grows with its purse:** a new variant setting (off by default). On, a variant's paper sizes and limits follow its purse, bigger after wins and smaller after losses. Existing variants are unchanged. |
| 2026-11-28 | **Favorites on the phone:** the app's variant page has a ♡ button, and the phone, the browser and the terminal share one list of favorites. |
| 2026-11-28 | **`R` starts a variant over:** same settings, an empty record and the gate from zero; the record so far is kept as an earlier run in `tern report`. On the phone's variant page too. |
| 2026-11-28 | **No duplicate variants:** a new variant can't have the same settings as one already in the list; the draft says which one it matches. `e` then `s` with nothing changed no longer makes a copy. |
| 2026-11-28 | **Favorite variants:** `f` in the variants box marks the highlighted one with a ♥, and favorites stay at the top of the list. |
| 2026-11-26 | **The spot chart holds still:** its columns sit on fixed clock times, so what has passed stays as it was and the chart steps left one column at a time, and its price range is round numbers that widen the moment spot leaves them and shrink only when it fills a third of them. On the screen and the phone pages. |
| 2026-11-25 | **The paired Android app controls the desk** (app 1.1): everything the screen does, signed on the phone with a key in its secure hardware and your fingerprint, which live asks for every time. Pair a phone from the settings box (APP). The WEB rows are now `browsers` and `the app`, with separate switches. Browsers stay view only. |
| 2026-11-25 | **Renaming one of your own variants moves its record to the new name**, with the settings log, live and the variants made from it, so the old name is left nowhere. A copy made without a name is called after what its parent is called now (base-6 gives base-8), not its old key. |
| 2026-11-24 | **Android app:** the phone pages as an app, which finds the desk at home or from outside and takes only its certificate. |
| 2026-11-24 | **Swiping on the phone pages:** left and right go to the next page and the one before, and around. The spot page is gone: home has its chart and spans. |
| 2026-11-24 | **Phone pages:** the web screen gives phones a layout of their own, one page at a time with a menu button. View only. |
| 2026-11-24 | **Mouse:** the terminal screen takes clicks: tabs, the keys on the borders, rows, settings, themes. Turning a variant on or off and starting the engine ask `y`, and so do clicks that turn live off, change a setting, discard an edit or close the screen. A click no longer holds the screen still until the next key. The web page takes them in the settings and themes boxes too, view only as before. |
| 2026-11-24 | **Limits are part of a variant:** most at risk, largest order and daily loss limit, on paper and live. Live buys the variant's own contracts a strike (it had a size of its own). The settings box and the editor explain each setting. BNB and HYPE are not traded any more. |
| 2026-11-23 | **One list of variants.** Profiles, the separate paper book and `w` are gone: `enter` selects the variant the screen shows, `L` goes live with it, `e` there edits one as a new one, `space` turns one on or off and `r` renames one. Every box fills the screen and the others are tabs (`1`–`9`, `0`, `h`, `tab`), the gate, reports, settings, themes and help too; the pages, zooming and the equity box are gone, `P` pauses the engine (was `S`), `C` cycles coins and `V` is the book's paper/live view. The book, gate, settings, help and the variant editor are laid out for the whole screen, and every theme has a color for each box and for the tabs; slate and ledger are new. The log has one entry a slot and an hour. Profiles' own variants move into the list with their records (see Settings). `tern report --profile` and `--profiles` are now `--periods`. |
| 2026-11-23 | **Cash limit on paper:** no variant, and not the paper book, buys more than the cash it has left. Entries from before could. A variant that is out of cash says so in the variants box. |
| 2026-11-23 | **Variants hold every trading setting**, contracts a strike, most an hour and paper start too. `E` opens them as a draft and `s` saves it as a new variant; a saved one never changes, and only `enter` changes what trades. Settings (`e`) has the profile and the desk only, the same under every profile. `n` in the variants box, and the rule, paper and "book trades" rows in settings, are gone. Variants saved before keep their profile's size. |
| 2026-11-23 | **AGPL license** (version 3 or later). It was MIT, then briefly the GPL; copies from then stay under those. |
| 2026-11-23 | **Your own variants.** Make, change and delete them from the screen (`n`, `E`, `D`), in each profile. Changing a rule makes a new variant with its own record; the built-in ones never change. Profile 1's settings show its variant and rule. Profiles that had changed their rule are converted (conversion since replaced, see Settings). |
| 2026-11-23 | **Reports screen** (`o`): what `tern report` prints, from the records as they stand, and the saved `report-*.txt` files. `s` there saves one, and `tern report-timer` sets up a weekly one. `S` (was `s`) stops and starts the engine. |
| 2026-11-23 | MIT license; README rewritten for anyone running it. |
| 2026-11-22 | **Any profile can go live** (`d`), past its own gate on its own record. |
| 2026-11-22 | Two pages (`p`), and a box's number zooms it to the whole screen. Hiding boxes is gone. |
| 2026-11-22 | `N` renames profiles and variants. The web screen's on/off, port and network are in the settings box. |
| 2026-11-21 | **Profiles:** copies of the desk with their own settings and records, and settings periods in the records. |
| 2026-11-21 | The web screen is back, with a login and HTTPS. |
| 2026-11-20 | Settings box (`e`), a size of its own for live, desktop alerts, log filter. |
| 2026-11-19 | Variant `calm`. |
| 2026-11-17 | The web screen, view only. |
| 2026-11-16 | **Variants box:** pick what trades, each with its own gate. New: `band80`, `late`, `tight1`, `band75`, `early`, `multi`. Retired: `stop20`, `arb`. `w` watches one. |
| 2026-11-16 | 54 color themes. History moves to append-only files, and HTTPS connections stay open. |
| 2026-11-15 | Manual orders and the auto switch are gone: the rule always trades. SOL, XRP, BNB and HYPE added. Variant `cap1`. |
| 2026-11-09 | Variants and the quote recorder. The daily loss limit measures realized plus open P&L, and the gate counts hours traded. |
| 2026-11-08 | First version. |

## License

Copyright (C) 2026 samruger

tern is free software: you can redistribute it and/or modify it under the terms of the GNU Affero General Public
License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any
later version. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied
warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE) for the details.

The web screen's login page links to this repository. If you run a changed tern for other people, point the link
(`SOURCE` in `tern/web.py`) at your own source.
