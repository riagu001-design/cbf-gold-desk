"""30 Nov 2026 (Woody: "bring it down to 15 or 5"): faster versions of the breakout and retest (BRR4).
Same rules as BRR4 (D1 and H4 EMA20/50 bias must agree; a close beyond the previous 20 setup candles sets the level;
an entry candle comes back to the level within 0.1 entry ATR and closes back beyond it in the trade direction; stop
beyond the last 3 entry candles plus 0.3 ATR, at least 1 ATR; 2R target; 07:00-20:00 London weekdays, 3 a day,
Friday 21:00 exit), only the setup and entry timeframes change. Level valid for 12 setup candles.
Fixed before testing; the same pass test as before: positive in year 1, year 2, the held-back final year, and with
costs doubled. OANDA XAU_USD 5m, Nov 2023 - Nov 2026."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ten, four_tf as F
from ten import TF, default_stop, st, COST, FIN, Y1, Y2

VARIANTS = [('H1 setup / M15 entry (live BRR4)', 60, 15), ('H1 setup / M5 entry', 60, 5),
            ('M15 setup / M15 entry', 15, 15), ('M15 setup / M5 entry', 15, 5), ('M5 setup / M5 entry', 5, 5)]


def make_sig(S, E):
    def sig(name, i, m5, T, mem, last_sh, p1l, ld):
        ST, ET = T[S], T[E]; ks, ke = ST.lc[i], ET.lc[i]
        if i in ST.close_at and ks > 60:
            y = ST.b[ks]; hi = max(z['h'] for z in ST.b[ks - 20:ks]); lo = min(z['l'] for z in ST.b[ks - 20:ks])
            if y['c'] > hi: mem['b'] = (1, hi, ks)
            elif y['c'] < lo: mem['b'] = (-1, lo, ks)
        b = mem.get('b')
        if not b or i not in ET.close_at or ke < 60: return None
        sg, lvl, kb = b
        if ks - kb > 12: mem.pop('b'); return None
        if S == E and ke == kb: return None  # the breakout candle itself is not the retest
        y = ET.b[ke]; A = ET.atr[ke]
        touched = (y['l'] <= lvl + 0.1 * A) if sg > 0 else (y['h'] >= lvl - 0.1 * A)
        if touched and ((y['c'] > lvl and y['c'] > y['o']) if sg > 0 else (y['c'] < lvl and y['c'] < y['o'])):
            mem.pop('b'); return sg, y['c'], default_stop(sg, y['c'], ET.b[ke - 2:ke + 1], A), None
        return None
    return sig


def run(S, E, m5, T, D1, cost=COST, fin=FIN):
    orig, s_fn = ten.sig, make_sig(S, E)
    def filt(nm, i, m5_, T_, mem, last_sh, p1l, ld):
        s = s_fn(nm, i, m5_, T_, mem, last_sh, p1l, ld)
        if s and not (D1.bias(D1.lc[i]) == s[0] and T_[240].bias(T_[240].lc[i]) == s[0]): return None
        return s
    ten.sig = filt
    try: return ten.run('X', m5, T, cost, fin)
    finally: ten.sig = orig


if __name__ == '__main__':
    m5 = ten.load(); T = ten.build(m5); D1 = TF(m5, 1440); lc, k = [], -1
    for i in range(len(m5)):
        if i in D1.close_at: k = D1.close_at[i]
        lc.append(k)
    D1.lc = lc
    print(f"BRR faster variants, OANDA XAU_USD {m5[0]['ts']:%Y-%m-%d} to {m5[-1]['ts']:%Y-%m-%d}; costs ${COST}/oz")
    print(f"{'variant':34} | {'n':>4} {'/wk':>4} {'win%':>4} {'3y R':>6} {'PF':>5} {'DD':>5} | {'Y1':>6} {'Y2':>6} {'final':>6} {'x2cost':>6} | PASS")
    for label, S, E in VARIANTS:
        t = run(S, E, m5, T, D1); a = st(t)
        y1 = st([x for x in t if x['ts'] < Y1])['R']; y2 = st([x for x in t if Y1 <= x['ts'] < Y2])['R']; f = st([x for x in t if x['ts'] >= Y2])['R']
        x2 = st(run(S, E, m5, T, D1, 2 * COST, 2 * FIN))['R']
        ok = y1 > 0 and y2 > 0 and f > 0 and x2 > 0
        print(f"{label:34} | {a['n']:4} {a['n'] / 156:4.1f} {a['win']:4} {a['R']:6} {a['pf']:5} {a['dd']:5} | {y1:6} {y2:6} {f:6} {x2:6} | {'YES' if ok else 'no'}", flush=True)
