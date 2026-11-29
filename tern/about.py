"""What each setting is, in words, with examples worked from the values on screen: the right side of the settings box and
of a variant's editor. Lines are (style, text): "text", "head", "note" (grey) or "fact" (a worked example)."""

from __future__ import annotations

from .book import taker_fee
from .config import coin
from .indicators import INDICATORS, SIGNALS

cents = lambda p: f"{p * 100:.0f}¢"


def usd(v: float) -> str:
    return f"${v:,.2f}".removesuffix(".00")


def few(n, one: str, more: str | None = None) -> str:
    return f"{n:,g} {one if n == 1 else more or one + 's'}"


def _clock(m, tf: str = "1h") -> str:
    if tf == "15m":
        return f"{m:g} min before"
    return f":{60 - m:02g}" if 0 < m < 60 else f"{m:g} min before"


def rule(key: str, r: dict, c: dict) -> list[tuple[str, str]]:
    """A variant's setting. r: the draft's values. c: coins' volatility now (vol), and whether the variant the draft starts
    from keeps to its limits on paper (limits) and its name (name)."""
    from .variants import full
    r = full(r)
    out = _rule(key, r, c)
    if r.get("grow") and key in ("contracts", "max_hour_cost", "max_risk", "max_order", "day_loss"):
        out.append(("note", "It grows with its purse: this is its size at its paper start, and on paper it moves with the purse."))
    return out


def _swing(key: str, r: dict, c: dict) -> list[tuple[str, str]]:
    """The kind, the timeframe and the swing settings."""
    T, F, N, H = "text", "fact", "note", "head"
    tf, lo, hi, tgt = r.get("timeframe", "1h"), r["min_price"], r["max_price"], r["target"]
    n = max(1, int(r["stake"] / max(hi, .01)))
    period = "15 minutes" if tf == "15m" else "hour"
    if key == "style":
        return [(T, "favorites buys the favorite side (the one over 50¢) at set minutes before the close and holds it to the result."),
                (T, "swing reads chart signals. When enough of them point up it buys YES, when they point down it buys NO, either "
                    "way only while that side is cheap (between its min and max price). It sells that side once its price has "
                    "risen to the target, or at a stop, a flip of its signals, or a set time before the close."),
                (N, "Changing it changes which settings the variant has: saved, it is a new variant with an empty record.")]
    if key == "timeframe":
        return [(T, "1 hour trades Kalshi's hourly above/below markets: a ladder of strikes for each coin, closing on the hour."),
                (T, "15 minutes trades the 15-minute up/down markets: one market a coin every quarter hour, which settles YES (up) "
                    "when the coin ends at or above the price it started the quarter at. Fees are worked out the same way."),
                (N, "Switching it moves the coins to that timeframe's markets and sets its slots and its stop buying to that "
                    "timeframe's defaults. A quarter hour counts toward the clock hour it ends in, so hours and days on the "
                    "gate mean the same on both.")]
    if key == "signals":
        out = [(T, "Each signal is one indicator on one candle size, from Kraken's charts, read as up, down or neither. Only "
                   "closed candles are read, so a signal doesn't change while a candle forms."), (H, "WHAT THEY READ")]
        out += [(F, f"{lab}: {what}") for _, lab, what in INDICATORS]
        out += [(N, "Each comes in 5, 15, 30 and 60-minute candles. With no fresh candles a variant reads nothing: it buys "
                    "nothing, and its exits other than a flip still run.")]
        return out
    if key == "agree":
        k = len(r["signals"])
        return [(T, "How many of its signals must point the same way before it buys, and more of them must point that way than "
                    "the other. A signal reading neither counts for neither side."),
                (T, "All of them is the strictest: fewer buys. One is the loosest: any signal can start a buy."),
                (H, "NOW"), (F, f"{r['agree']} of its {few(k, 'signal')} must agree.")]
    if key == "max_price":
        return [(T, "The most it pays a contract for the side it buys. Up buys YES, down buys NO, so this caps the price of "
                    "whichever side the signals point to. A side costing more is passed over until it is cheaper."),
                (T, "A cheaper side has further to rise to the target, and pays more if it does."),
                (H, "EXAMPLE"), (F, f"At {cents(hi)} a ${r['stake']:g} buy is {few(n, 'contract')}; sold at {cents(tgt)} that is "
                                    f"{usd(n * (tgt - hi))} before fees.")]
    if key == "min_price":
        return [(T, "The least it pays. A side cheaper than this is the market saying it is very unlikely, and is passed over."),
                (T, "Lower lets in long shots: many contracts for the stake, which mostly expire at nothing.")]
    if key == "stake":
        return [(T, "The dollars a buy spends. Contracts are the stake over the ask, whole ones, at least one, and never more than "
                    "the quote shows, its cash or its limits allow."),
                (H, "EXAMPLE"), (F, f"${r['stake']:g} at {cents(lo)} is {few(max(1, int(r['stake'] / max(lo, .01))), 'contract')}; "
                                    f"at {cents(hi)} it is {few(n, 'contract')}.")]
    if key == "entries":
        return [(T, f"The most buys it makes in one market in one {period}. It holds one position at a time there: after a sale it "
                    "can buy again, up to this many times."),
                (T, "1 buys once a market. More lets it buy again after taking a profit or a stop.")]
    if key == "buy_until":
        return [(T, "Minutes before the close it stops buying. Its exits keep running until the close."),
                (T, "Close to the close the outcome is nearly decided and prices jump: a late buy has little time to reach its target."),
                (N, "At most 12 on 15 minutes, 50 on 1 hour.")]
    if key == "target":
        fee = taker_fee(n, tgt)
        return [(T, "It sells once the side it holds can be sold for this much: the bid on YES, or for NO, 1 minus YES's ask. It "
                    "sells at that bid, as many as the bid shows; the rest are sold as more come."),
                (H, "EXAMPLE"), (F, f"{few(n, 'contract')} bought at {cents(hi)} and sold at {cents(tgt)}: "
                                    f"{usd(n * (tgt - hi))} before fees, and a fee on the sale of about {usd(fee)}.")]
    if key == "stop":
        return [(T, "It sells once the side's bid has fallen to this, to keep what is left. Off: it never sells at a loss on price, "
                    "only by flip or time, or it holds to the result."),
                (H, "NOW"), (F, (f"Bought at {cents(hi)}, it sells at {cents(r['stop'])}: {usd(n * (hi - r['stop']))} lost on "
                                 f"{few(n, 'contract')}, before fees.") if r["stop"] else "Off.")]
    if key == "flip":
        return [(T, "On: it sells once its signals agree the other way, the same test it buys by. Off: a flip doesn't sell."),
                (T, "Needs fresh candles: with none, a flip can't be seen.")]
    if key == "sell_by":
        return [(T, "Minutes before the close it sells whatever it still holds, at the bid."),
                (T, "Off: what is still held at the close is held to the result, and pays $1 a contract or nothing."),
                (N, "At most 10 on 15 minutes, 30 on 1 hour.")]
    return []


def _rule(key: str, r: dict, c: dict) -> list[tuple[str, str]]:
    T, F, N, H = "text", "fact", "note", "head"
    if key in ("style", "timeframe", *[k for k in ("signals", "agree", "max_price", "min_price", "stake", "entries",
                                                   "buy_until", "target", "stop", "flip", "sell_by")]):
        return _swing(key, r, c)
    k, hour, slots, coins = r["contracts"], r["max_hour_cost"], sorted(r["minutes"], reverse=True), r["series"]
    p = min(0.99, max(0.01, (r["band_lo"] + r["band_hi"]) / 2))          # a price in the middle of the band
    buy = k * p
    fee = taker_fee(k, p)
    if key == "band_lo":
        return [(T, "Every strike has a favorite: the side, YES or NO, that costs more than 50¢. Its mid is halfway between "
                    "its bid and its ask. At each slot the rule looks at every favorite, and buys none whose mid is under this."),
                (T, "Lower lets in more strikes. They are cheaper, so they pay more when they win, and they lose more often. "
                    "Higher keeps only the surer, dearer ones."),
                (H, "EXAMPLE"), (F, f"With {cents(r['band_lo'])}: a favorite at {cents(r['band_lo'])} can be bought, one at "
                                    f"{cents(r['band_lo'] - .01)} can't. A contract bought at {cents(r['band_lo'])} makes "
                                    f"{cents(1 - r['band_lo'])} if it wins and loses {cents(r['band_lo'])} if not, before the fee.")]
    if key == "band_hi":
        return [(T, "A favorite at this mid or over is not bought: so near certain that a win pays only a few cents."),
                (T, "Higher lets in surer strikes that pay little. One loss there takes many wins to earn back."),
                (H, "EXAMPLE"), (F, f"At {cents(r['band_hi'] - .01)} a contract makes {cents(1.01 - r['band_hi'])} if it wins and loses "
                                    f"{cents(r['band_hi'] - .01)} if not: one loss undoes {(r['band_hi'] - .01) / max(.01, 1.01 - r['band_hi']):.0f} wins.")]
    if key == "minutes":
        return [(T, f"The minutes before the {'15-minute' if r.get('timeframe') == '15m' else 'hourly'} close at which it looks at the market and buys. It does nothing between them. "
                    "At a slot it buys every favorite that fits: in the band, tight enough, with money left to spend."),
                (T, "At an early slot there is more time for the price to move, either way. At a late one the hour is nearly "
                    "decided, and favorites cost more."),
                (H, "NOW"), (F, f"{few(len(slots), 'slot')} a {'quarter hour' if r.get('timeframe') == '15m' else 'hour'}, at " +
                                " ".join(_clock(m, r.get("timeframe", "1h")) for m in slots) +
                                f". A strike in the band all that time can be bought {few(len(slots) if not r['cap'] else min(len(slots), r['cap']), 'time')}.")]
    if key == "max_spread":
        return [(T, "The spread is the gap between a strike's bid and ask. It buys at the ask, so it pays about half the spread "
                    "over the mid. Strikes with a wider gap than this are passed over."),
                (T, "Tight spreads are on the busy strikes near the coin's price. A wider limit lets in thinner ones, where each "
                    "buy costs more than the price on the chart."),
                (H, "EXAMPLE"), (F, f"At a {cents(r['max_spread'])} spread it pays about {r['max_spread'] * 50:.1f}¢ over the mid: "
                                    f"{usd(k * r['max_spread'] / 2)} on {few(k, 'contract')}.")]
    if key == "series":
        return [(T, "The coins it trades. Each has its own hourly market, its own strikes and its own budget (most an hour)."),
                (T, "More coins means more entries and more money in the market at once. They often move together, so it "
                    "is not as spread out as it looks."),
                (H, "NOW"), (F, f"{few(len(coins), 'coin')}, up to {usd(hour)} each an hour: {usd(hour * len(coins))} an hour in all. "
                                f"Its most at risk, {usd(r['max_risk'])}, holds over all of them together.")]
    if key == "cap":
        n = len(slots) if not r["cap"] else min(len(slots), r["cap"])
        return [(T, "A strike is one price level, such as \"BTC above $60,500\". The rule looks again at every slot it has on, and a "
                    "strike that is still in the band can be bought again at each one. This is the most times it may buy "
                    "the same strike in one hour."),
                (T, "Off: once at every slot. 1: only at the first slot it fits, and later slots buy other strikes. Every buy on a "
                    "strike wins or loses together, so more of them puts more money on one outcome."),
                (H, "EXAMPLE"), (F, f"{coin(coins[0])} has a favorite at {cents(p)} at all of {' '.join(f'{m:g}' for m in slots)} minutes. "
                                    f"It is bought {few(n, 'time')}: {few(n * k, 'contract')} for {usd(n * buy)}, which makes {usd(n * k * (1 - p))} or loses "
                                    f"{usd(n * buy)} together."),
                (N, f"With entries a strike at 1 that is {few(k, 'contract')} for {usd(buy)}.")]
    if key == "max_vol":
        vols = {s: v for s, v in (c.get("vol") or {}).items() if s in coins}
        px = c.get("price")
        out = [(T, "Volatility is how hard the coin is moving: the usual size of its one-minute moves over the last hour, in "
                   "basis points (bp). 1 bp is 0.01%. At each slot, a coin over this is skipped for that slot. So is one "
                   "without a full hour of prices to measure."),
               (T, "In a wild hour a favorite can turn in a minute. Lower skips more of those slots, and more of the calm ones "
                   "with them. Off never skips. The built-in calm skips over 7.6."),
               (H, "NOW"), (F, " · ".join(f"{coin(s)} {v:.1f}" + (" (skipped)" if r["max_vol"] and v > r["max_vol"] else "")
                                          for s, v in vols.items() if v is not None) + " bp a minute"
                            if any(v is not None for v in vols.values()) else "No coin has a full hour of prices yet.")]
        if px:
            out.append((F, f"10 bp on {coin(coins[0])} at {usd(px)} is a move of {usd(px * 0.001)} in a minute."))
        gaps = [coin(s) for s, v in vols.items() if v is None]
        if gaps and len(gaps) < len(vols):
            out.append((N, f"{' '.join(gaps)}: a gap in the last hour's prices" + (", skipped until it has passed." if r["max_vol"] else ".")))
        return out
    if key == "contracts":
        return [(T, "How many contracts it buys of one favorite at one slot. A contract pays $1 if it wins and nothing if it loses, "
                    "so its price is what it costs. Live buys the same number."),
                (T, "Twice the contracts is twice the money, won or lost, as long as the market has them: it never buys more than the "
                    "quote shows, and fewer when a limit, the hour's budget or its cash leaves less room."),
                (H, "EXAMPLE"), (F, f"{few(k, 'contract')} at {cents(p)} cost {usd(buy)} and {usd(fee)} in fees: "
                                    f"+{usd(k - buy - fee)} if it wins, -{usd(buy + fee)} if it loses."),
                (F, f"Won {p + fee / max(k, 1e-9):.0%} of the time, that comes out even.")]
    if key == "max_hour_cost":
        return [(T, "The most it may spend on one coin in one hour, over all its slots and strikes, fees included. When it is "
                    "used up the rest of that hour's favorites are passed over. The next hour starts fresh."),
                (T, "Every coin has its own. It fills from the first slot on, so a low one leaves nothing for the late slots."),
                (H, "EXAMPLE"), (F, f"{usd(hour)} is about {few(int(hour / max(buy + fee, .01)), 'buy')} of {few(k, 'contract')} at {cents(p)}. "
                                    f"{few(len(coins), 'coin')}: up to {usd(hour * len(coins))} an hour.")]
    who = [(N, "Paper and live both keep to it." if c.get("limits", True) else
            f"Saved as a new variant, paper and live both keep to it. {c.get('name')} was there before limits were part of variants: "
            "live keeps to this one, and its paper goes on as it was.")]
    if key == "max_risk":
        reach = hour * len(coins)
        return [(T, "The most money it may have in open bets at one time, over all its coins: what it would lose if every one of them "
                    "lost. Close to it, it buys fewer contracts. At it, it buys none until something settles."),
                (H, "EXAMPLE"), (F, f"{usd(r['max_risk'])} is {few(int(r['max_risk'] / max(buy, .01)), 'open buy')} of {few(k, 'contract')} at {cents(p)}."),
                (F, f"Its hourly budgets reach {usd(reach)} ({few(len(coins), 'coin')} × {usd(hour)}), so " +
                    (f"this stops it first, at {usd(r['max_risk'])}." if r["max_risk"] < reach else "they stop it first, in one hour."))] + who
    if key == "max_order":
        return [(T, "The most one buy may cost. A bigger one is cut to as many contracts as fit."),
                (H, "EXAMPLE"), (F, f"{few(k, 'contract')} at {cents(p)} cost {usd(buy)}: " +
                                    ("they fit." if buy <= r["max_order"] + 1e-9 else f"cut to {few(int(r['max_order'] / p), 'contract')}.")),
                (F, f"The dearest in its band, at {cents(r['band_hi'] - .01)}, cost {usd(k * (r['band_hi'] - .01))}.")] + who
    if key == "day_loss":
        return [(T, "How far it may fall since midnight, settled and open bets together, before it stops. On paper it takes no new "
                    "entries until the next midnight. Live turns off, and stays off until you press L. Open bets settle either way."),
                (H, "EXAMPLE"), (F, f"{usd(r['day_loss'])} is {few(max(1, round(r['day_loss'] / max(buy + fee, .01))), 'lost buy')} of {few(k, 'contract')} at {cents(p)}.")] + who
    if key == "grow":
        start, up, down = r["paper_capital"], r["paper_capital"] * 1.5, r["paper_capital"] * 0.6
        at = lambda purse: (f"at a {usd(purse)} purse it buys {few(max(1, int(k * purse / start)), 'contract')} a strike, may spend "
                            f"{usd(hour * purse / start)} on a coin's hour and lose {usd(r['day_loss'] * purse / start)} a day")
        return [(T, "Off, its sizes stay as set, whatever it has won or lost. On, its purse sets them: its paper start plus what has "
                    "settled since. Contracts a strike, most an hour, most at risk, largest order and the daily loss limit are all "
                    "the purse's share of what they are at its paper start, at least one contract."),
                (T, "After wins it bets more, so wins build on wins. After losses it bets less, so a bad run costs less than it would at "
                    "full size and the purse is much harder to empty. It wins or loses money faster; it doesn't make a better rule."),
                (T, "The daily loss limit is set by the purse as the day began. Paper only: live buys the sizes as set."),
                (H, "EXAMPLE"), (F, f"Its paper start is {usd(start)}: {at(up)}; {at(down)}.")]
    if key == "paper_capital":
        return [(T, "The cash its paper record starts with. Wins add to it and losses take from it, and it never buys more than it has "
                    "left, so a small start can run out."),
                (T, "Live doesn't use it: live spends your Kalshi balance."),
                (H, "EXAMPLE"), (F, f"{usd(r['paper_capital'])} pays for {few(int(r['paper_capital'] / max(buy + fee, .01)), 'buy')} of {few(k, 'contract')} at "
                                    f"{cents(p)}, and its hourly budgets can spend {usd(hour * len(coins))} an hour.")]
    return []


DESK = {
    "gate.min_days": [
        ("text", "Live trades a variant only after that variant's own paper record passes all three gate checks. This is the first: how "
                 "long it has traded. A day is 24 hours it actually traded. Hours with the engine or the variant off don't count."),
        ("text", "More days means more kinds of hours in the record: quiet ones, wild ones, nights and weekends.")],
    "gate.min_entries": [
        ("text", "The second check: how many of its entries have settled. One entry is one buy of one strike at one slot."),
        ("text", "Entries on the same strike, and on strikes of the same hour, mostly win or lose together, so a thousand of them say less "
                 "than a thousand separate bets would.")],
    "gate.min_pnl": [
        ("text", "The third check: what it has made on paper since its start, after fees. It can be below zero, which lets a variant that "
                 "has lost up to that much through."),
        ("text", "A variant with more contracts wins and loses more dollars for the same trading, so this is easier for it to reach.")],
    "alerts": [
        ("text", "A pop-up on this computer (notify-send) for what matters with the screen closed: live orders and settlements, live "
                 "turning itself off, errors, and the engine stopping."),
        ("text", "Paper trading never makes one. The same message comes at most once in 10 minutes.")],
    "web.enabled": [
        ("text", "The screen in a browser, for another computer or a phone. It shows everything here and changes nothing that trades: "
                 "no pausing, no live, no edits. Each browser keeps its own theme, coin and selected variant."),
        ("text", "It is a service of its own (tern-web), shared with the app: it stops when browsers and the app are both off.")],
    "web.app": [
        ("text", "The paired phone app, over the same service as the browser page. It shows what this screen shows and, signed by the "
                 "phone's own keys, does what this screen does. Pair a phone below, under APP.")],
    "web.port": [
        ("text", "The number after the colon in its address. Change it if something else on this computer uses it."),
        ("text", "The firewall and the router are not touched. Off this computer a new port needs its own rules there: "
                 "sudo ufw allow PORT/tcp, and the router's forward.")],
    "web.network": [
        ("text", "Off: only this computer can open it, at localhost. On: any computer that can reach this one can, and it needs the "
                 "password and HTTPS."),
        ("text", "It will not start on the network without a password (tern web-password) and a certificate (tern web-cert).")],
    "screen.log": [
        ("text", "Which of the engine's lines the log box shows. It only hides them here: runtime/tern.log always has every line."),
        ("head", "CHOICES"), ("fact", "everything: every line."),
        ("fact", "no shadow lines: without the hourly results of the variants."),
        ("fact", "live, warnings, commands: without those and the paper slots."),
        ("fact", "trades only: what was bought, on paper and live, and live's settlements.")],
}
