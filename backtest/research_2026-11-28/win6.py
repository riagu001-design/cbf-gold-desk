"""1 Dec 2026 (Woody: "Change it entries to open at 6:00"): BRR4 and LORB with entries from 06:00 London instead of
07:00 (BRR4) / 08:00 (LORB). Same rules otherwise; LORB's range moves to 06:00-07:00 with entries 07:00-12:00 (A) or keeps
the 07:00-08:00 range (no change possible before 08:00). Same pass test."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datetime as dt, ten, brr_fast as B, more_engines as M
from ten import TF, st, COST, FIN, Y1, Y2, L
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ten.py')).read()
def make_run(h0):
    g = {}; code = src[src.index('def run('):src.index('def sig(')].replace('not (7 <= ld.hour < 20)', f'not ({h0} <= ld.hour < 20)')
    exec(code, ten.__dict__, g); return g['run']
def res(label, fn):
    t = fn(COST, FIN); a = st(t)
    y1 = st([x for x in t if x['ts'] < Y1])['R']; y2 = st([x for x in t if Y1 <= x['ts'] < Y2])['R']; f = st([x for x in t if x['ts'] >= Y2])['R']
    x2 = st(fn(2 * COST, 2 * FIN))['R']; ok = y1 > 0 and y2 > 0 and f > 0 and x2 > 0
    print(f"{label:38} | {a['n']:4} {a['n'] / 156:4.1f} {a['win']:4} {a['R']:6} {a['pf']:5} {a['dd']:5} | {y1:6} {y2:6} {f:6} {x2:6} | {'YES' if ok else 'no'}", flush=True)
m5 = ten.load(); T = ten.build(m5); D1 = TF(m5, 1440); M30 = TF(m5, 30); M.lc_for(D1, m5); M.lc_for(M30, m5)
print(f"{'variant':38} | {'n':>4} {'/wk':>4} {'win%':>4} {'3y R':>6} {'PF':>5} {'DD':>5} | {'Y1':>6} {'Y2':>6} {'final':>6} {'x2cost':>6} | PASS")
orig_run = ten.run
for h0, lab in ((7, 'BRR4 entries 07:00-20:00 (live now)'), (6, 'BRR4 entries 06:00-20:00')):
    def fn(c, f, h0=h0):
        ten.run = make_run(h0)
        try: return B.run(60, 15, m5, T, D1, c, f)
        finally: ten.run = orig_run
    res(lab, fn)
X = dict(m5=m5, T=T, D1=D1, M30=M30, LOR=M.ranges(m5, 7, 0, 8, 0), NYR=M.ranges(m5, 13, 30, 14, 30))
res('LORB range 07-08, entries 08-12 (live)', lambda c, f: M.run('LORB', X, c, f))
X6 = dict(X, LOR=M.ranges(m5, 6, 0, 7, 0))
src_m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'more_engines.py')).read()
def lorb6(c, f):
    g = dict(M.__dict__); exec(src_m[src_m.index('def make('):src_m.index('def run(')].replace('(8 * 60, 12 * 60)', '(7 * 60, 12 * 60)'), g)
    orig = ten.sig; ten.sig = g['make']('LORB', X6); ten.run = make_run(6)
    try: return orig_run('LORB', m5, T, c, f) if False else ten.run('LORB', m5, T, c, f)
    finally: ten.sig = orig; ten.run = orig_run
res('LORB range 06-07, entries 07-12', lorb6)
