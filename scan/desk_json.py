#!/usr/bin/env python3
"""Write the live desk state for the dashboard: /home/user/gold-desk/crown/desk.json
Rows (one table, column `kind` tells them apart):
  status  - checker running?, last scan line and time, rules version, trading hours
  best    - what the desk is looking for now: side, WATCH or VALID, dip level, estimated stop/target, why no trade
  level   - key levels (prior-day high/low, 1H swings)
  trade   - every setup in the live log with its result
  account - balance, P/L, wins/losses, today's numbers
  event   - today's high-impact US news (London time) with its blackout start
Prices: Swissquote (recorded) over OANDA broker candles since 29 Nov 2026. Times are ISO UTC."""
import csv
import datetime as dt
import json
import os
import subprocess

import auto_scan as a

G = '/home/user/gold-desk'
OUT = f'{G}/crown/desk.json'
START = 194.74  # balance at the 30 Oct weekly report


def iso(x):
    return x.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def ldn_to_utc(s):  # '2026-11-05 08:20' London -> ISO UTC
    return iso(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=a.L))


def main():
    now = dt.datetime.now(a.L)
    rows = []
    m5, m15, h1, h4, d1 = a.candles('5m', 4), a.candles('15m', 5), a.candles('1h', 15), a.candles('4h', 40), a.candles('1d', 6)
    import sq_feed  # 29 Nov 2026 (Woody): Swissquote price; it falls back to the Hyperliquid mark itself
    mark = sq_feed.live_price()

    # status
    try:  # 1 Dec 2026 (Woody: "Desk information are not fresh"): the latest line of each live engine, not only the last log line
        ll = open(f'{G}/scan_loop.log').read().strip().splitlines()[-40:]
        pick = [next((l for l in reversed(ll) if f': {e_} ' in l), None) for e_ in ('BRR4', 'LORB', 'D20')]
        last = ' · '.join(l for l in pick if l) or (ll[-1] if ll else '')
    except (OSError, IndexError):
        last = ''
    running = subprocess.run(['bash', '/home/user/cbf-gold-desk/scan/checker_ok.sh'], capture_output=True, text=True).stdout.strip() == 'RUNNING'
    mins = now.hour * 60 + now.minute
    hours = not (now.weekday() == 5 or (now.weekday() == 6 and mins < 1380) or (now.weekday() == 4 and mins >= 1200) or 1320 <= mins < 1380 or mins < 360)
    import engines_status as es
    rows.append(dict(kind='status', id='checker', status='running' if running else 'stopped', note=last, at=iso(now),
                     side=None, entry=mark, stop=None, target=None, result=None,
                     strategy='Live to Telegram (tested, 0.01 lot): BRR4 breakout and retest (D1/H4/H1/M15), LORB London opening range breakout and D20 daily 20-day breakout. '
                              'Paper: London breakout retest. Dropped 28 Nov: trend pullback. Prices: Swissquote.',
                     last='in hours' if hours else 'outside hours'))

    # 29 Nov 2026 (Woody: "the pullback is not the priority"): the desk shows the tested engines, BRR4 and D20
    br, dd, lo_ = es.brr4(now, mark), es.d20(mark), es.lorb(now, mark)
    pdh, pdl = d1[-1]['h'], d1[-1]['l']
    lv = [(pdh, 'last broker day high'), (pdl, 'last broker day low')] + br['levels'] + dd['levels'] + lo_['levels']
    if dd['open']:
        lv.append((dd['lo10'] if dd['open']['side'] == 'BUY' else dd['hi10'], 'D20 10-day exit level'))
    for p_, why in sorted(set((round(x, 1), w) for x, w in lv)):
        rows.append(dict(kind='level', id=f'L{p_:.1f}{why[:4]}', side='resistance' if p_ > mark else 'support', entry=p_, note=why,
                         status=None, stop=None, target=None, result=None, strategy=None, last=None, at=iso(now)))
    chk = br['checks'] + [('ok' if lo_['open'] else 'wait', 'LORB London range breakout: ' + lo_['summary']),
                          ('ok' if dd['open'] else 'wait', 'D20 daily breakout: ' + dd['summary'])]
    try:
        bl = [l for l in open(f'{G}/scan_loop.log').read().splitlines() if ': BRR4 ' in l][-1]
    except (OSError, IndexError):
        bl = ''
    best = dict(kind='best', id='best', side=br['side'], status={'OPEN': 'VALID', 'WAIT': 'WATCH'}.get(br['status'], br['status']),
                entry=br['entry'], stop=br['stop'], target=br['target'], result=None, at=iso(now),
                strategy='BRR4 breakout and retest (D1 bias, H4 direction, H1 setup, M15 entry) · tested, 0.01 lot',
                note='\n'.join(f'{a_}|{t_}' for a_, t_ in chk),
                last=br['summary'] + '. LORB: ' + lo_['summary'] + '. D20: ' + dd['summary'] + (f'. Engine log {bl}' if bl else ''))
    if bl and 'SETUP' in bl:
        tl = now.replace(hour=int(bl[:2]), minute=int(bl[3:5]), second=0, microsecond=0)
        if 0 <= (now - tl).total_seconds() <= 900: best['status'] = 'VALID'
    for code, o_, note_ in (('BRR4', br['open'], 'BRR4 breakout and retest, tested, 0.01 lot'), ('LORB', lo_['open'], 'LORB London opening range breakout, tested, 0.01 lot'), ('D20', dd['open'], 'D20 daily breakout, tested, 0.01 lot')):
        if o_:
            rows.append(dict(kind='trade', id=code + o_['opened'], side=o_['side'], entry=o_['entry'], stop=o_['stop'], target=o_.get('target'),
                             status='Open', result=round((mark - o_['entry']) * (1 if o_['side'] == 'BUY' else -1), 2), note=note_, strategy=code,
                             last='open', at=ldn_to_utc(o_['opened'])))
    rows.append(best)

    # trades and account: every engine log (BRR4, D20, and the dropped pullback's history), 0.01 lot dollars
    today = now.strftime('%Y-%m-%d')
    for r in es.trades():
        if not r.get('closed'):
            continue  # open trades are listed above with their live result
        how = r.get('how') or ''
        status = 'Target hit' if 'TARGET' in how else 'Stop hit' if 'STOP' in how else 'Time exit' if 'FRIDAY' in how else how.title()
        rows.append(dict(kind='trade', id=f"{r['engine']}{r['opened']}", side=r['side'], entry=float(r['entry']), stop=float(r['stop']),
                         target=float(r['target']) if r.get('target') else None, status=status, result=float(r['usd_001']),
                         note=r['engine_name'], strategy=r['engine'], last=f"{how} {float(r['R']):+.2f}R", at=ldn_to_utc(r['opened'])))
    ac = es.account(now)
    rows.append(dict(kind='account', id='account', entry=ac['balance'], result=ac['pl'], stop=ac['wins'], target=ac['losses'],
                     status=f"{ac['today_n']} signals today", note=f"{round(100 * ac['wins'] / ac['closed']) if ac['closed'] else 0}% wins over {ac['closed']} closed (all engines)",
                     side=None, strategy=f"today {ac['today_pl']:+.2f}",
                     last=f"tested engines: {ac['tested_n']} signals, {ac['tested_closed']} closed, {ac['tested_R']:+.2f}R (review after 20)", at=iso(now)))

    # news
    try:
        n = json.load(open(f'{G}/news_today.json'))
        ev = n['events'] if n.get('date') == today else []
    except (OSError, ValueError, KeyError):
        ev = []
    for t, name in ev:
        at = dt.datetime.strptime(f'{today} {t}', '%Y-%m-%d %H:%M').replace(tzinfo=a.L)
        rows.append(dict(kind='event', id='E' + t.replace(':', ''), strategy=name, note=iso(at), last=iso(at - dt.timedelta(minutes=15)),
                         status='high impact', side=None, entry=None, stop=None, target=None, result=None, at=iso(now)))
    try:  # Crown's latest spoken briefing, for the dashboard's read-aloud button
        brief = json.load(open(f'{G}/crown/crown_vars.json'))
        try:  # Crown's latest briefing recorded in Ian's voice (ElevenLabs), uploaded to the dashboard: url + when
            v = json.load(open(f'{G}/crown/voice.json'))
        except (OSError, ValueError):
            v = {}
        rows.append(dict(kind='brief', id='brief', note=brief.get('desk_brief', ''), at=brief.get('at', iso(now)), side=None, entry=None, stop=None,
                         target=None, result=None, status=v.get('at'), strategy='Ian', last=v.get('url')))
    except (OSError, ValueError):
        pass
    # CrownBearer Neural Brain: learning review, then the decision status (score, verdicts, registry, recommendations)
    try:
        import sys; sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'brain'))
        import learn, core
        learn.review(); bs = core.status()
        # 29 Nov 2026: the live engines are BRR4 and D20 (tested, grade T, score 90, 0.01 lot); the pullback is dropped
        nw = bs.get('now') or {}
        bsd = br['side'] or ('BUY' if nw.get('bias') == 'UP' else 'SELL')
        nw['scores'] = [dict(strategy=c_, side=sd, score=90, expected_R=r_, band='SEND') for c_, r_ in (('BRR4', 0.11), ('LORB', 0.12), ('D20', 0.46)) for sd in ('BUY', 'SELL')]
        nw['best'] = dict(strategy='BRR4', side=bsd, score=90, expected_R=0.11, band='SEND')
        nw['support'] = {'BUY': [], 'SELL': []}; nw['conflict'] = False  # 25 Nov: the page reads support.BUY and support.SELL
        nw['explain'] = ('Live engines (tested on 3 years of broker prices, sent to Telegram at 0.01 lot): BRR4 breakout and retest '
                         '(loosened 1 Dec: D1 bias only, +40.8R over 372 trades, PF 1.18, final year +17.2R), LORB London opening range breakout (loosened 1 Dec: entries to 16:00, +39.6R over 323 trades, PF 1.20, final year +10.8R) '
                         'and D20 daily 20-day breakout (+11.5R over 25 trades, PF 1.88). '
                         f"BRR4 now: {br['summary']}. LORB now: {lo_['summary']}. D20 now: {dd['summary']}. The brain still blocks news windows, the daily loss limit and duplicates. "
                         'Paper only: London breakout retest. Dropped: trend pullback (lost 60R on 3 years of broker prices).')
        bs['now'] = nw
        rows.append(dict(kind='brain', id='brain', status='operational: BRR4, LORB and D20 tested engines (LORB added 1 Dec, Woody)', at=iso(now), side=None,
                         entry=None, stop=None, target=None, result=None, strategy='CrownBearer Neural Brain', note='', last='', brain=bs))
    except Exception as ex:
        rows.append(dict(kind='brain', id='brain', status=f'error {type(ex).__name__}: {ex}', at=iso(now), side=None, entry=None, stop=None,
                         target=None, result=None, strategy='CrownBearer Neural Brain', note='', last='', brain={}))
    # 23 Nov 2026: every row carries every field (the dashboard's file reader keeps only the fields it sees in the first
    # row, so the brain field, present only in the last row, was dropped and the brain panel showed dashes)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    rows = [{k: r.get(k) for k in keys} for r in rows]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(rows, open(OUT, 'w'), indent=0)
    print(f'{len(rows)} rows -> {OUT}; best {best["status"]} {best["side"]} {best["entry"]}; why: {best["last"]}')


if __name__ == '__main__':
    main()
