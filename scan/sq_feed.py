#!/usr/bin/env python3
"""Swissquote gold prices for the desk (29 Nov 2026, Woody: "Can we use Swissquote gold prices o chart" -> "Both").

Swissquote's public feed gives only the live bid/ask (no candle history), so:
  * `python3 sq_feed.py` runs the recorder (started detached by start_checker.sh): it reads the quote every 5 s and builds
    1-minute mid-price candles in /home/user/gold-desk/sq_1m.json (10 days kept) and the last quote in sq_last.json.
    A quote whose timestamp has not moved (weekend, daily break) adds nothing, so no fake candles.
  * live_price() is the price for entries, the dashboard and Crown: the Swissquote mid, else the Hyperliquid mark.
  * overlay() swaps an OANDA candle for the Swissquote one when the recorder covered at least 75% of its minutes,
    so signals run on Swissquote prices while OANDA still supplies the history the EMAs need.
Read-only: never places orders.
"""
import json
import os
import sys
import time

import requests

URL = 'https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD'
G = '/home/user/gold-desk'
BARS = f'{G}/sq_1m.json'
LAST = f'{G}/sq_last.json'
PID = f'{G}/sq_record.pid'
KEEP_MS = 10 * 86400 * 1000


def quote():
    """(quote_ts_ms, bid, ask, mid) from Swissquote's retail platform (first spread profile), or None."""
    try:
        d = requests.get(URL, timeout=10).json()
        p = next((x for x in d if x.get('topo', {}).get('platform') == 'SwissquoteLtd'), d[0])
        s = p['spreadProfilePrices'][0]
        bid, ask = float(s['bid']), float(s['ask'])
        return int(p['ts']), bid, ask, round((bid + ask) / 2, 3)
    except Exception:
        return None


def load_1m():
    try:
        return {int(k): v for k, v in json.load(open(BARS)).items()}
    except Exception:
        return {}


def live_price(max_age=180):
    """Swissquote mid (recorder's last quote if fresh, else a direct read); Hyperliquid mark only if Swissquote is down."""
    try:
        q = json.load(open(LAST))
        if time.time() - q['fetched'] < max_age:
            return q['mid']
    except Exception:
        pass
    q = quote()
    if q:
        return q[3]
    m = requests.post('https://api.hyperliquid.xyz/info', json={'type': 'metaAndAssetCtxs', 'dex': 'xyz'}, timeout=20).json()
    return [float(x['markPx']) for u, x in zip(m[0]['universe'], m[1]) if u['name'] == 'xyz:GOLD'][0]


def overlay(bars, sec, sq=None):
    """Replace each candle's o/h/l/c with Swissquote's when the recorder has >= 75% of its minutes (daily: >= 1000)."""
    sq = load_1m() if sq is None else sq
    if not sq:
        return bars
    first = min(sq)
    need = 1000 if sec >= 86400 else max(1, int(0.75 * sec / 60))
    for b in bars:
        if b['t'] < first:
            continue
        mins = [sq[t] for t in range(b['t'], b['t'] + sec * 1000, 60000) if t in sq]
        if len(mins) >= need:
            b.update(o=mins[0][0], h=max(m[1] for m in mins), l=min(m[2] for m in mins), c=mins[-1][3], src='SQ')
    return bars


def record():
    open(PID, 'w').write(str(os.getpid()))
    bars, last_ts, saved = load_1m(), None, 0
    while True:
        q = quote()
        now = time.time()
        if q:
            ts, bid, ask, mid = q
            json.dump({'ts': ts, 'bid': bid, 'ask': ask, 'mid': mid, 'fetched': now}, open(LAST + '.tmp', 'w'))
            os.replace(LAST + '.tmp', LAST)
            if ts != last_ts:
                last_ts = ts
                m = ts // 60000 * 60000  # the quote's own time, so a late read lands in the right minute
                b = bars.get(m)
                bars[m] = [b[0], max(b[1], mid), min(b[2], mid), mid, b[4] + 1] if b else [mid, mid, mid, mid, 1]
        if now - saved > 30:
            cut = int(now * 1000) - KEEP_MS
            bars = {k: v for k, v in bars.items() if k >= cut}
            json.dump({str(k): v for k, v in bars.items()}, open(BARS + '.tmp', 'w'))
            os.replace(BARS + '.tmp', BARS)
            saved = now
        time.sleep(5 - (time.time() - now) % 5)


if __name__ == '__main__':
    if sys.argv[1:] == ['price']:
        print(live_price())
    else:
        record()
