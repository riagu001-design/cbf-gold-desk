#!/usr/bin/env python3
"""What the TESTED engines see right now, for the dashboard (desk_json.py) and Crown (crown_brief.py).

29 Nov 2026 (Woody: "Check the desk and update all information accordingly, since the pullback is not the priority"):
the desk shows the two engines that send to Telegram, BRR4 (D1/H4/H1/M15 breakout and retest) and D20 (daily 20-day
breakout), instead of the dropped trend pullback. Reads the same candles and state files the engines use; changes nothing.
"""
import csv
import datetime as dt
import json
import os

import auto_scan as a
from brr4_scan import bias as ema_bias

G = '/home/user/gold-desk'
START = 194.74  # balance at the 30 Oct weekly report
LOGS = [('BRR4', 'Breakout and retest (D1/H4/H1/M15)', 'brr4_log.csv', True), ('D20', 'Daily 20-day breakout', 'd20_log.csv', True),
        ('LORB', 'London opening range breakout', 'lorb_log.csv', True),
        ('PB', 'Trend pullback (dropped 28 Nov)', 'pb_log.csv', False)]


def _state(name):
    try:
        return json.load(open(f'{G}/{name}'))
    except (OSError, ValueError):
        return {}


def _rows(name):
    p = f'{G}/{name}'
    return list(csv.DictReader(open(p, newline=''))) if os.path.exists(p) else []


def word(d):
    return {1: 'bullish', -1: 'bearish', 0: 'mixed'}[d]


def brr4(now, mark):
    """BRR4 read (loosened 1 Dec 2026: D1 bias only, H4 shown for information): D1 bias, the H1 breakout level it is watching, the M15 retest trigger, the entry window."""
    st = _state('brr4_state.json')
    d1, h4, h1, m15 = a.candles('1d', 120), a.candles('4h', 40), a.candles('1h', 20), a.candles('15m', 5)
    bd, b4 = ema_bias(d1), ema_bias(h4)
    dirn = bd
    hi20, lo20 = max(x['h'] for x in h1[-20:]), min(x['l'] for x in h1[-20:])
    A = a.atr(m15)
    s, pos = st.get('setup'), st.get('open')
    win = now.weekday() < 5 and 6 <= now.hour < 20
    side = s['side'] if s else 'BUY' if dirn > 0 else 'SELL' if dirn < 0 else None
    chk = [('ok' if bd else 'no', f'D1 bias {word(bd)} (daily EMA20/50 and close)'),
           ('ok' if b4 == bd and b4 else 'wait', f'H4 direction {word(b4)} (for information; since 1 Dec only D1 must agree)'),
           ('ok' if s else 'wait', f"H1 setup: {s['side'].lower()} breakout level {s['level']:.1f}, valid {s['left']} more H1 candles" if s else
            (f'H1 setup: waiting for an H1 close above the 20-candle high {hi20:.1f}' if dirn > 0 else
             f'H1 setup: waiting for an H1 close below the 20-candle low {lo20:.1f}' if dirn < 0 else 'H1 setup: none until D1 has a bias')),
           ('wait', f"M15 entry: a 15m candle comes back to {s['level']:.1f} (within {0.25 * A:.1f}) and closes back {'above' if s['side'] == 'BUY' else 'below'} it, "
                    f"{'bullish' if s['side'] == 'BUY' else 'bearish'}" if s else 'M15 entry: a retest of the H1 level that holds'),
           ('ok' if win else 'wait', 'Entry window open (06:00-20:00 London weekdays)' if win else 'Outside the entry window: entries 06:00-20:00 London weekdays')]
    entry = stop = target = None
    if s:
        sg = 1 if s['side'] == 'BUY' else -1
        ext = min(b['l'] for b in m15[-3:]) if sg > 0 else max(b['h'] for b in m15[-3:])
        entry = s['level']; stop = ext - sg * 0.3 * A
        if sg * (entry - stop) < A: stop = entry - sg * A
        target = entry + sg * 2 * abs(entry - stop)
    if pos:
        status, summary = 'OPEN', f"{pos['side']} open from {pos['entry']:.1f}, stop {pos['stop']:.1f}, target {pos['target']:.1f}"
    elif not dirn:
        status, summary = 'BLOCKED', f'D1 bias {word(bd)}: no setup until the daily trend is clear'
    elif s:
        status, summary = 'WATCH', f"Watching the {s['side'].lower()} retest of {s['level']:.1f}" + ('' if win else ' (entries resume 06:00 London on a weekday)')
    else:
        status, summary = 'WAIT', f"D1 {word(dirn)}: waiting for an H1 close {'above' if dirn > 0 else 'below'} {hi20 if dirn > 0 else lo20:.1f}"
    return dict(engine='BRR4', side=pos['side'] if pos else side, status=status, summary=summary, checks=chk, open=pos,
                entry=round(pos['entry'] if pos else entry, 1) if (pos or entry) else None,
                stop=round(pos['stop'] if pos else stop, 1) if (pos or stop) else None,
                target=round(pos['target'] if pos else target, 1) if (pos or target) else None,
                levels=[(hi20, 'H1 20-candle high (BRR4 buy breakout)'), (lo20, 'H1 20-candle low (BRR4 sell breakout)')]
                + ([(s['level'], f"BRR4 {s['side'].lower()} retest level")] if s else []),
                d1=bd, h4=b4)


def d20(mark):
    """D20 read: the 20-day breakout levels, the 10-day exit, the 2-ATR stop a new signal would use."""
    st = _state('d20_state.json'); D = a.candles('1d', 60)
    hi20, lo20 = max(x['h'] for x in D[-20:]), min(x['l'] for x in D[-20:])
    lo10, hi10 = min(x['l'] for x in D[-10:]), max(x['h'] for x in D[-10:])
    A = a.atr(D, 20); p = st.get('open')
    if p:
        ex = lo10 if p['side'] == 'BUY' else hi10
        summary = f"{p['side']} open from {p['entry']:.1f}, stop {p['stop']:.1f}, exits on a daily close {'below' if p['side'] == 'BUY' else 'above'} {ex:.1f}"
    else:
        summary = (f'Flat: a daily close above {hi20:.1f} is a buy, below {lo20:.1f} a sell '
                   f'(stop 2 daily ATR, about {2 * A:.0f} dollars, so about {2 * A:.0f} dollars risk at 0.01 lot)')
    return dict(engine='D20', status='OPEN' if p else 'WAIT', summary=summary, open=p, hi20=hi20, lo20=lo20, lo10=lo10, hi10=hi10, atr=A,
                levels=[(hi20, 'D20 20-day high (daily close above = buy)'), (lo20, 'D20 20-day low (daily close below = sell)')])


def trades():
    """Every logged signal from the engine logs, newest last, each tagged with its engine."""
    out = []
    for code, name, f, live in LOGS:
        for r in _rows(f):
            out.append(dict(r, engine=code, engine_name=name, live=live))
    return sorted(out, key=lambda r: r['opened'])


def account(now):
    ts = trades(); closed = [r for r in ts if r.get('closed') and r.get('usd_001')]
    pl = sum(float(r['usd_001']) for r in closed)
    wins = sum(float(r['usd_001']) > 0 for r in closed); losses = sum(float(r['usd_001']) < 0 for r in closed)
    today = now.strftime('%Y-%m-%d')
    tt = [r for r in ts if r['opened'].startswith(today)]
    t_pl = sum(float(r['usd_001']) for r in tt if r.get('closed') and r.get('usd_001'))
    tested = [r for r in ts if r['live']]
    tested_closed = [r for r in tested if r.get('closed') and r.get('R')]
    return dict(balance=round(START + pl, 2), pl=round(pl, 2), wins=wins, losses=losses, closed=len(closed), today_n=len(tt), today_pl=round(t_pl, 2),
                n=len(ts), tested_n=len(tested), tested_closed=len(tested_closed), tested_R=round(sum(float(r['R']) for r in tested_closed), 2))


def lorb(now, mark):
    """LORB read (1 Dec 2026): today's 07:00-08:00 London range, the entry window 08:00-16:00 (from 1 Dec, loosened), the trigger, any open trade."""
    st = _state('lorb_state.json'); pos = st.get('open'); today = now.date()
    xs = [x for x in a.candles('5m', 1) if a.ldn(x['t']).date() == today and a.ldn(x['t']).hour == 7]
    hi, lo = (max(x['h'] for x in xs), min(x['l'] for x in xs)) if xs else (None, None)
    bd, b4 = ema_bias(a.candles('1d', 120)), ema_bias(a.candles('4h', 40)); dirn = bd if bd == b4 else 0
    mins = now.hour * 60 + now.minute; wk = now.weekday() < 5
    if pos:
        status, summary = 'OPEN', f"{pos['side']} open from {pos['entry']:.1f}, stop {pos['stop']:.1f}, target {pos['target']:.1f}"
    elif not wk:
        status, summary = 'WAIT', 'weekend: next 07:00-08:00 London range on Monday'
    elif st.get('done') == today.isoformat():
        status, summary = 'DONE', f"today's try is used ({st.get('why', 'done')}); next range 07:00-08:00 London tomorrow"
    elif mins < 8 * 60:
        status, summary = 'WAIT', ('building the 07:00-08:00 London range' + (f' ({lo:.1f}-{hi:.1f} so far)' if hi else '') +
                                   ('; with D1 and H4 ' + word(dirn) + (', a 15m close ' + ('above the range high' if dirn > 0 else 'below the range low') + ' between 08:00 and 16:00 is the entry' if dirn else ': no trade unless they agree') if True else ''))
    elif mins <= 16 * 60 and hi:
        status = 'WATCH' if dirn else 'BLOCKED'
        summary = (f'range {lo:.1f}-{hi:.1f}; ' + (f"waiting for a 15m close {'above ' + format(hi, '.1f') if dirn > 0 else 'below ' + format(lo, '.1f')} until 16:00 London" if dirn else 'D1 and H4 do not agree: no trade'))
    else:
        status, summary = 'DONE', 'no breakout by 16:00 London; next range tomorrow'
    lv = [(hi, 'LORB 07:00-08:00 range high'), (lo, 'LORB 07:00-08:00 range low')] if hi else []
    return dict(engine='LORB', status=status, summary=summary, open=pos, hi=hi, lo=lo, dir=dirn, levels=lv)
