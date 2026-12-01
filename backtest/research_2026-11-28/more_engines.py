"""1 Dec 2026 (Woody: "why wait 4 hours to get a single setup" -> "Yes do that"): new intraday engines to run beside BRR4.
Rules FIXED BEFORE TESTING (no tuning afterwards). Every engine: D1 and H4 EMA20/50 bias must agree with the trade
(same filter as BRR4); entries 07:00-20:00 London weekdays, one trade at a time, at most 3 a day, market order at the
close of the entry candle, stops/targets checked on 5m (stop first), Friday 21:00 exit, $0.40/oz + 0.02%/night.
Same pass test as before: positive in year 1, year 2, the final year, and over 3 years with costs doubled.

  LORB  London opening range breakout: range = 07:00-08:00 London (M5 highs/lows). 08:00-12:00 London, the first M15
        close beyond the range in the bias direction enters. Stop: the other side of the range; skip the day if the range
        is under 0.5 or over 3 M15 ATR. Target 2R. One try per day.
  NYRB  New York opening range breakout: range 13:30-14:30 London, entries 14:30-18:00 London, otherwise as LORB.
  PDB   Previous-day breakout: the first M15 close beyond the previous UTC day's high (buys) / low (sells) in the bias
        direction. Default stop (last 3 M15 candles + 0.3 ATR, at least 1 ATR); target 2R. One per day per side.
  PDR   Previous-day breakout and retest: after an M15 close beyond the previous day's high, an M15 candle comes back to
        it (within 0.1 ATR) and closes back beyond it in the trade direction (BRR4's retest, on the daily level). Default
        stop, 2R. Valid until the end of the London day.
  IBB   H1 inside-bar break: an H1 inside bar (high below and low above the previous H1 candle); within the next 4 H1
        candles an M15 close beyond the mother candle's high (buys) / low (sells). Default stop, 2R.
  BRR30 Breakout and retest on M30: an M30 close beyond the previous 20 M30 highs/lows sets the level for 12 M30 candles;
        M15 retest and close-back entry as BRR4. Default stop, 2R.
"""
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ten
from ten import TF, default_stop, st, COST, FIN, Y1, Y2, L

NAMES = ['LORB', 'NYRB', 'PDB', 'PDR', 'IBB', 'BRR30']


def ranges(m5, h0, m0, h1, m1):
    """London date -> (high, low) of 5m candles starting in [h0:m0, h1:m1) London time."""
    out = {}
    for x in m5:
        lt = x['ts'].astimezone(L); mins = lt.hour * 60 + lt.minute
        if h0 * 60 + m0 <= mins < h1 * 60 + m1:
            d = lt.date(); hi, lo = out.get(d, (x['h'], x['l']))
            out[d] = (max(hi, x['h']), min(lo, x['l']))
    return out


def make(name, X):
    T, D1, M30, LOR, NYR = X['T'], X['D1'], X['M30'], X['LOR'], X['NYR']

    def sig(_n, i, m5, T_, mem, last_sh, p1l, ld):
        H4, H1, M15 = T[240], T[60], T[15]
        k1, k15, kd = H1.lc[i], M15.lc[i], D1.lc[i]
        new15, new1 = i in M15.close_at, i in H1.close_at
        if k15 < 60 or kd < 60: return None
        d = D1.bias(kd)
        if not d or H4.bias(H4.lc[i]) != d: return None
        y = M15.b[k15]; A = M15.atr[k15]; day = ld.date(); mins = ld.hour * 60 + ld.minute
        if name in ('LORB', 'NYRB'):
            rg, (a, b) = (LOR, (8 * 60, 12 * 60)) if name == 'LORB' else (NYR, (14 * 60 + 30, 18 * 60))
            if not new15 or not (a < mins <= b) or day not in rg or mem.get('day') == day: return None
            hi, lo = rg[day]; w = hi - lo
            if not (0.5 * A <= w <= 3 * A): mem['day'] = day; return None
            if d > 0 and y['c'] > hi: mem['day'] = day; return 1, y['c'], lo, None
            if d < 0 and y['c'] < lo: mem['day'] = day; return -1, y['c'], hi, None
            return None
        if name in ('PDB', 'PDR'):
            if not new15: return None
            pd = D1.b[kd]  # last closed UTC day
            lvl = pd['h'] if d > 0 else pd['l']
            if name == 'PDB':
                if mem.get('day') == (day, d): return None
                if (y['c'] > lvl) if d > 0 else (y['c'] < lvl):
                    mem['day'] = (day, d); return d, y['c'], default_stop(d, y['c'], M15.b[k15 - 2:k15 + 1], A), None
                return None
            s = mem.get('pdr')
            if s and s[2] != day: s = None; mem.pop('pdr', None)
            if not s:
                if mem.get('done') != (day, d) and ((y['c'] > lvl) if d > 0 else (y['c'] < lvl)): mem['pdr'] = (d, lvl, day, k15)
                return None
            sg, lv, _, kb = s
            if k15 == kb or sg != d: return None
            touched = (y['l'] <= lv + 0.1 * A) if sg > 0 else (y['h'] >= lv - 0.1 * A)
            if touched and ((y['c'] > lv and y['c'] > y['o']) if sg > 0 else (y['c'] < lv and y['c'] < y['o'])):
                mem.pop('pdr'); mem['done'] = (day, d); return sg, y['c'], default_stop(sg, y['c'], M15.b[k15 - 2:k15 + 1], A), None
            return None
        if name == 'IBB':
            if new1 and k1 > 60:
                c, p = H1.b[k1], H1.b[k1 - 1]
                if c['h'] < p['h'] and c['l'] > p['l']: mem['ib'] = (p['h'], p['l'], k1)
            z = mem.get('ib')
            if not z or not new15: return None
            hi, lo, kb = z
            if k1 - kb > 4: mem.pop('ib'); return None
            if (d > 0 and y['c'] > hi) or (d < 0 and y['c'] < lo):
                mem.pop('ib'); return d, y['c'], default_stop(d, y['c'], M15.b[k15 - 2:k15 + 1], A), None
            return None
        if name == 'BRR30':
            k30 = M30.lc[i]
            if i in M30.close_at and k30 > 60:
                c = M30.b[k30]; hi20 = max(z['h'] for z in M30.b[k30 - 20:k30]); lo20 = min(z['l'] for z in M30.b[k30 - 20:k30])
                if d > 0 and c['c'] > hi20: mem['b'] = (1, hi20, k30)
                elif d < 0 and c['c'] < lo20: mem['b'] = (-1, lo20, k30)
            b = mem.get('b')
            if not b or not new15: return None
            sg, lvl, kb = b
            if k30 - kb > 12 or sg != d: mem.pop('b'); return None
            if k30 == kb and M30.b[kb]['i_last'] == i: return None
            touched = (y['l'] <= lvl + 0.1 * A) if sg > 0 else (y['h'] >= lvl - 0.1 * A)
            if touched and ((y['c'] > lvl and y['c'] > y['o']) if sg > 0 else (y['c'] < lvl and y['c'] < y['o'])):
                mem.pop('b'); return sg, y['c'], default_stop(sg, y['c'], M15.b[k15 - 2:k15 + 1], A), None
        return None
    return sig


def run(name, X, cost=COST, fin=FIN):
    orig = ten.sig; ten.sig = make(name, X)
    try: return ten.run(name, X['m5'], X['T'], cost, fin)
    finally: ten.sig = orig


def lc_for(tf, m5):
    lc, k = [], -1
    for i in range(len(m5)):
        if i in tf.close_at: k = tf.close_at[i]
        lc.append(k)
    tf.lc = lc


if __name__ == '__main__':
    m5 = ten.load(); T = ten.build(m5); D1 = TF(m5, 1440); M30 = TF(m5, 30); lc_for(D1, m5); lc_for(M30, m5)
    X = dict(m5=m5, T=T, D1=D1, M30=M30, LOR=ranges(m5, 7, 0, 8, 0), NYR=ranges(m5, 13, 30, 14, 30))
    print(f"New intraday engines with the D1+H4 filter, OANDA XAU_USD {m5[0]['ts']:%Y-%m-%d} to {m5[-1]['ts']:%Y-%m-%d}; costs ${COST}/oz")
    print(f"{'engine':6} | {'n':>4} {'/wk':>4} {'win%':>4} {'3y R':>6} {'PF':>5} {'DD':>5} | {'Y1':>6} {'Y2':>6} {'final':>6} {'x2cost':>6} | PASS")
    for nm in NAMES:
        t = run(nm, X); a = st(t)
        y1 = st([x for x in t if x['ts'] < Y1])['R']; y2 = st([x for x in t if Y1 <= x['ts'] < Y2])['R']; f = st([x for x in t if x['ts'] >= Y2])['R']
        x2 = st(run(nm, X, 2 * COST, 2 * FIN))['R']
        ok = y1 > 0 and y2 > 0 and f > 0 and x2 > 0
        print(f"{nm:6} | {a['n']:4} {a['n'] / 156:4.1f} {a['win']:4} {a['R']:6} {a['pf']:5} {a['dd']:5} | {y1:6} {y2:6} {f:6} {x2:6} | {'YES' if ok else 'no'}", flush=True)
