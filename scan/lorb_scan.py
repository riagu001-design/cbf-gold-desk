#!/usr/bin/env python3
"""LONDON OPENING RANGE BREAKOUT (LORB), sent to Telegram as TESTED from 1 Dec 2026 (Woody: "why wait 4 hours to get a
single setup" -> "Yes do that": more tested engines beside BRR4). Research: backtest/research_2026-11-28/more_engines.py,
rules fixed before testing, OANDA XAU_USD Nov 2023 - Nov 2026: the only one of six new engines to pass (year 1 +20.8R,
year 2 +13.9R, final year +0.3R, costs doubled +24.0R); 3 years 231 trades, 41% wins, +35.0R, PF 1.25, max drawdown
19.8R, longest losing run 9. Buys +25.9R, sells +9.1R. Its edge has shrunk each year (2024 +20.5R, 2025 +9.7R, 2026 +4.8R),
so it is reviewed after 20 live trades like the others.
Rules:
  D1 BIAS + H4 DIRECTION  daily and 4H EMA20 above EMA50 with the close above EMA50 = buys only (both below = sells only).
  RANGE        the high and low of 07:00-08:00 London (5m candles).
  ENTRY        08:00-12:00 London: the first M15 close above the range high (buys) / below the range low (sells) in the
               bias direction. Market order at that close. One try per day; the day is skipped if the range is under 0.5
               or over 3 M15 ATR.
  LOOSENED 1 Dec 2026 (Woody: "Loosen the rules"; loosen.py variant L4): entries until 16:00 (was 12:00), range
               0.3-4 M15 ATR (was 0.5-3). Test: 323 trades (2.1 a week, was 1.5), +39.6R, PF 1.20, year 1 +12.1R, year 2
               +16.6R, final year +10.8R (was +0.3R), costs doubled +24.7R, max drawdown 11.4R.
  STOP         the other side of the range.  TARGET  2R.  Out Friday 21:00.
Sized at the 0.01 lot minimum. Runs every 5 minutes from loop.sh. Never places orders."""
import csv, json, os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from auto_scan import candles, atr, ldn, L
from ema_scan import mark
from brain_link import propose, finish
from brr4_scan import bias
G = '/home/user/gold-desk'; ST, LOG = f'{G}/lorb_state.json', f'{G}/lorb_log.csv'
FIELDS = ['opened', 'side', 'entry', 'stop', 'target', 'risk', 'closed', 'exit', 'usd_001', 'R', 'how', 'brain']
RR = 2.0


def rows():
    if not os.path.exists(LOG):
        with open(LOG, 'w', newline='') as f: csv.writer(f).writerow(FIELDS)
    return list(csv.DictReader(open(LOG, newline='')))


def save(rs):
    with open(LOG, 'w', newline='') as f: w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rs)


def london_range(day):
    """(high, low, n) of the 5m candles that start 07:00-08:00 London on this London date."""
    xs = [x for x in candles('5m', 1) if ldn(x['t']).date() == day and ldn(x['t']).hour == 7]
    return (max(x['h'] for x in xs), min(x['l'] for x in xs), len(xs)) if xs else (None, None, 0)


def main():
    st = json.load(open(ST)) if os.path.exists(ST) else {}
    now = dt.datetime.now(L); tag = now.strftime('%H:%M'); wd = now.weekday(); px = mark(); today = now.date().isoformat()
    out = lambda why: (json.dump(st, open(ST, 'w'), indent=1), print(f'{tag} London, gold {px}: LORB {why}'))
    rs = rows(); pos = st.get('open')
    if pos:  # manage on closed 5m candles, stop first
        buy = pos['side'] == 'BUY'; sg = 1 if buy else -1; hit = None
        for x in [x for x in candles('5m', 2) if x['T'] + 1 > pos['checked_ms']]:
            if (x['l'] <= pos['stop']) if buy else (x['h'] >= pos['stop']): hit = ('STOP', pos['stop'], ldn(x['T'] + 1)); break
            if (x['h'] >= pos['target']) if buy else (x['l'] <= pos['target']): hit = ('TARGET 2R', pos['target'], ldn(x['T'] + 1)); break
            pos['checked_ms'] = x['T'] + 1
        if not hit and wd == 4 and now.hour >= 21: hit = ('FRIDAY 21:00', px, now)
        if hit:
            how, ex, xt = hit; pl = round(sg * (ex - pos['entry']), 2); R = round((pl - 0.4) / pos['risk'], 2)
            for r in rs:
                if r['opened'] == pos['opened'] and not r['closed']:
                    r.update(closed=xt.strftime('%Y-%m-%d %H:%M'), exit=f'{ex:.1f}', usd_001=f'{pl:+.2f}', R=f'{R:+.2f}', how=how)
            save(rs); st['open'] = None
            return out(f'{pos["side"]} closed ({how}) at {ex:.1f}: {R:+.2f}R; {finish(pos, ex, how, xt)}')
        st['open'] = pos
        return out(f'{pos["side"]} open from {pos["entry"]:.1f}, stop {pos["stop"]:.1f}, target {pos["target"]:.1f} ({sg * (px - pos["entry"]):+.2f} per oz)')
    if wd > 4: return out('weekend: next London range 07:00-08:00 on Monday')
    mins = now.hour * 60 + now.minute
    if st.get('done') == today: return out(f"today's try is used ({st.get('why', 'done')}); next range 07:00-08:00 London tomorrow")
    if mins < 8 * 60: return out('building the 07:00-08:00 London range; entries 08:00-16:00')
    m15 = candles('15m', 3); x = m15[-1]; xc = ldn(x['T'] + 1)  # last closed 15m candle and its close time
    if xc.date() != now.date() or not (8 * 60 < xc.hour * 60 + xc.minute <= 16 * 60):
        if mins > 16 * 60 + 5: st['done'] = today; st['why'] = 'no breakout by 16:00'
        return out('no breakout by 16:00 London; next range tomorrow' if mins > 16 * 60 + 5 else 'waiting for the first closed 15m candle after 08:00')
    if st.get('m15_last') == x['t']: return out('waiting for the next closed 15m candle')
    st['m15_last'] = x['t']
    hi, lo, n = london_range(now.date())
    if n < 6: st['done'] = today; st['why'] = f'only {n} 5m candles in the range'; return out(st['why'] + ': day skipped')
    A = atr(m15); w = hi - lo
    if not (0.3 * A <= w <= 4 * A):
        st['done'] = today; st['why'] = f'range {w:.1f} outside 0.3-4 M15 ATR ({A:.1f})'; return out(st['why'] + ': day skipped')
    d = bias(candles('1d', 120)); d4 = bias(candles('4h', 40)); dirn = d if d == d4 else 0
    if not dirn: return out(f'range {lo:.1f}-{hi:.1f}; D1 and H4 do not agree: no trade')
    if not ((x['c'] > hi) if dirn > 0 else (x['c'] < lo)):
        return out(f"range {lo:.1f}-{hi:.1f}, D1 and H4 {'bullish' if dirn > 0 else 'bearish'}: waiting for a 15m close {'above ' + format(hi, '.1f') if dirn > 0 else 'below ' + format(lo, '.1f')} until 16:00")
    buy = dirn > 0; sg = dirn; side = 'BUY' if buy else 'SELL'; e = x['c']
    stop = round(lo if buy else hi, 1); risk = round(abs(e - stop), 2); target = round(e + sg * RR * risk, 1)
    st['done'] = today; st['why'] = f'{side} sent'
    dec, r = propose('LORB', side, e, stop, 'the 2R target or the stop', target=target, grade='T',
                     note=(f'London opening range breakout · D1 and H4 {"bullish" if buy else "bearish"} · 07:00-08:00 range {lo:.1f}-{hi:.1f} · '
                           f'a 15m candle closed {"above" if buy else "below"} it. Stop at the other side of the range. '
                           f'Passed the 3-year broker test (+39.6R, PF 1.20, final year +10.8R); about 2 a week.'))
    opened = now.strftime('%Y-%m-%d %H:%M')
    rs.append(dict(opened=opened, side=side, entry=f'{e:.1f}', stop=f'{stop:.1f}', target=f'{target:.1f}', risk=f'{risk:.2f}', brain=dec.get('verdict'))); save(rs)
    st['open'] = dict(opened=opened, side=side, entry=e, stop=stop, target=target, risk=risk, brain_id=dec.get('id'), checked_ms=x['T'] + 1)
    return out(f'SETUP {side} {e:.1f} stop {stop:.1f} target {target:.1f}; {r}')


if __name__ == '__main__':
    main()
