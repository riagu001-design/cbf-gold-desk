"""1 Dec 2026 (Woody: "Loosen the rules"): looser versions of BRR4 and LORB for more setups a week.
Variants FIXED BEFORE TESTING; same pass test (year 1, year 2, final year and costs x2 all positive).
BRR4 base = live rules (D1+H4 bias agree, H1 close beyond 20 H1 highs/lows, level valid 12 H1 candles, M15 retest within
0.1 ATR closing back beyond, entries 06:00-20:00 London).
  B1 D1 bias only (H4 need not agree)        B2 H4 bias only (D1 need not agree)
  B3 level valid 24 H1 candles               B4 retest within 0.25 ATR
  B5 breakout of 10 H1 candles (not 20)      B6 B3+B4                 B7 B3+B4+B5      B8 B1+B3+B4
LORB base = live rules (range 07-08, entries 08-12, D1+H4 agree, range 0.5-3 M15 ATR).
  L1 entries until 16:00                     L2 D1 bias only          L3 range 0.3-4 ATR   L4 L1+L3
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ten, more_engines as M
from ten import TF, default_stop, st, COST, FIN, Y1, Y2
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'ten.py')).read()
g = {}; exec(src[src.index('def run('):src.index('def sig(')].replace('not (7 <= ld.hour < 20)', 'not (6 <= ld.hour < 20)'), ten.__dict__, g)
run6 = g['run']


def brr(bias='both', N=20, V=12, tol=0.1):
    def sig(name, i, m5, T, mem, last_sh, p1l, ld):
        ST, ET, H4 = T[60], T[15], T[240]; ks, ke = ST.lc[i], ET.lc[i]
        if i in ST.close_at and ks > 60:
            y = ST.b[ks]; hi = max(z['h'] for z in ST.b[ks - N:ks]); lo = min(z['l'] for z in ST.b[ks - N:ks])
            if y['c'] > hi: mem['b'] = (1, hi, ks)
            elif y['c'] < lo: mem['b'] = (-1, lo, ks)
        b = mem.get('b')
        if not b or i not in ET.close_at or ke < 60: return None
        sg, lvl, kb = b
        if ks - kb > V: mem.pop('b'); return None
        y = ET.b[ke]; A = ET.atr[ke]
        touched = (y['l'] <= lvl + tol * A) if sg > 0 else (y['h'] >= lvl - tol * A)
        if not (touched and ((y['c'] > lvl and y['c'] > y['o']) if sg > 0 else (y['c'] < lvl and y['c'] < y['o']))): return None
        d1, h4 = D1.bias(D1.lc[i]), H4.bias(H4.lc[i])
        ok = (d1 == sg and h4 == sg) if bias == 'both' else (d1 == sg) if bias == 'd1' else (h4 == sg)
        mem.pop('b')
        return (sg, y['c'], default_stop(sg, y['c'], ET.b[ke - 2:ke + 1], A), None) if ok else None
    return sig


def run_brr(kw, c, f):
    o = ten.sig; ten.sig = brr(**kw)
    try: return run6('X', m5, T, c, f)
    finally: ten.sig = o


src_m = open(os.path.join(H, 'more_engines.py')).read()


def run_lorb(end=12, d1only=False, lo_w=0.5, hi_w=3, c=COST, f=FIN):
    s = src_m[src_m.index('def make('):src_m.index('def run(')].replace('(8 * 60, 12 * 60)', f'(8 * 60, {end} * 60)')
    s = s.replace('0.5 * A <= w <= 3 * A', f'{lo_w} * A <= w <= {hi_w} * A')
    if d1only: s = s.replace('if not d or H4.bias(H4.lc[i]) != d: return None', 'if not d: return None')
    gg = dict(M.__dict__); exec(s, gg)
    o = ten.sig; ten.sig = gg['make']('LORB', X)
    try: return ten.run('LORB', m5, T, c, f)
    finally: ten.sig = o


def res(label, fn):
    t = fn(COST, FIN); a = st(t)
    y1 = st([x for x in t if x['ts'] < Y1])['R']; y2 = st([x for x in t if Y1 <= x['ts'] < Y2])['R']; fr = st([x for x in t if x['ts'] >= Y2])['R']
    x2 = st(fn(2 * COST, 2 * FIN))['R']; ok = y1 > 0 and y2 > 0 and fr > 0 and x2 > 0
    print(f"{label:34} | {a['n']:4} {a['n'] / 156:4.1f} {a['win']:4} {a['R']:6} {a['pf']:5} {a['dd']:5} | {y1:6} {y2:6} {fr:6} {x2:6} | {'YES' if ok else 'no'}", flush=True)


m5 = ten.load(); T = ten.build(m5); D1 = TF(m5, 1440); M.lc_for(D1, m5)
X = dict(m5=m5, T=T, D1=D1, M30=None, LOR=M.ranges(m5, 7, 0, 8, 0), NYR={})
print(f"Looser BRR4/LORB, OANDA XAU_USD {m5[0]['ts']:%Y-%m-%d} to {m5[-1]['ts']:%Y-%m-%d}; costs ${COST}/oz")
print(f"{'variant':34} | {'n':>4} {'/wk':>4} {'win%':>4} {'3y R':>6} {'PF':>5} {'DD':>5} | {'Y1':>6} {'Y2':>6} {'final':>6} {'x2cost':>6} | PASS")
for lab, kw in [('BRR4 live (06-20)', {}), ('B1 D1 bias only', dict(bias='d1')), ('B2 H4 bias only', dict(bias='h4')),
                ('B3 level valid 24h', dict(V=24)), ('B4 retest 0.25 ATR', dict(tol=0.25)), ('B5 10-candle breakout', dict(N=10)),
                ('B6 B3+B4', dict(V=24, tol=0.25)), ('B7 B3+B4+B5', dict(V=24, tol=0.25, N=10)), ('B8 B1+B3+B4', dict(bias='d1', V=24, tol=0.25))]:
    res(lab, lambda c, f, kw=kw: run_brr(kw, c, f))
for lab, kw in [('LORB live', {}), ('L1 entries to 16:00', dict(end=16)), ('L2 D1 bias only', dict(d1only=True)),
                ('L3 range 0.3-4 ATR', dict(lo_w=0.3, hi_w=4)), ('L4 L1+L3', dict(end=16, lo_w=0.3, hi_w=4))]:
    res(lab, lambda c, f, kw=kw: run_lorb(c=c, f=f, **kw))
