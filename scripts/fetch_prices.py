"""Fetch daily closing prices (in GBP) for every code in watchlist.txt into prices.json.
Runs on GitHub Actions. Standard library only. Prices are public data - no personal figures here."""
import json, re, sys, time, urllib.request, urllib.parse, datetime, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = os.path.join(ROOT, 'watchlist.txt')
OUT = os.path.join(ROOT, 'prices.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36',
      'Accept': 'application/json'}
HOSTS = ['https://query1.finance.yahoo.com', 'https://query2.finance.yahoo.com']
KEEP_DAYS = 800

def get_json(path):
    last = None
    for attempt in range(3):
        for h in HOSTS:
            try:
                req = urllib.request.Request(h + path, headers=UA)
                with urllib.request.urlopen(req, timeout=20) as r:
                    return json.loads(r.read().decode())
            except Exception as e:
                last = e
        time.sleep(2 + attempt * 3)
    raise RuntimeError(str(last))

def is_isin(c): return bool(re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}\d', c))

def resolve(code):
    if not is_isin(code):
        return code if '.' in code else code + '.L'
    j = get_json('/v1/finance/search?' + urllib.parse.urlencode({'q': code, 'quotesCount': 5, 'newsCount': 0}))
    qs = j.get('quotes') or []
    lse = [q for q in qs if q.get('exchange') == 'LSE'] or qs
    if not lse: raise RuntimeError('ISIN not found on Yahoo')
    return lse[0]['symbol']

def read_watchlist():
    items = []
    for line in open(WATCH, encoding='utf-8'):
        line = line.split('#', 1)[0].strip()
        if not line: continue
        parts = line.split()
        code = parts[0].upper()
        sym = parts[1] if len(parts) > 1 and ('.' in parts[1]) else None
        aliases = [p.upper() for p in parts[1:] if p != sym]
        items.append((code, sym, aliases))
    return items

def main():
    old = {}
    if os.path.exists(OUT):
        try: old = json.load(open(OUT)).get('prices', {})
        except Exception: old = {}
    prices, errors = {}, {}
    cutoff = (datetime.date.today() - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    for code, sym, aliases in read_watchlist():
        prev = old.get(code, {})
        try:
            sym = sym or prev.get('symbol') or resolve(code)
            rng = '1mo' if prev.get('h') else '2y'
            j = get_json(f'/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval=1d')
            res = (j.get('chart') or {}).get('result')
            if not res: raise RuntimeError(json.dumps(j.get('chart', {}).get('error'))[:200])
            r = res[0]; meta = r['meta']
            div = 100.0 if meta.get('currency') == 'GBp' else 1.0
            if meta.get('currency') not in ('GBp', 'GBP'):
                raise RuntimeError('price is in ' + str(meta.get('currency')) + ', not GBP')
            h = dict(prev.get('h', {}))
            closes = (r.get('indicators', {}).get('quote') or [{}])[0].get('close') or []
            for t, c in zip(r.get('timestamp') or [], closes):
                if c is None: continue
                d = datetime.datetime.utcfromtimestamp(t + 3600).date().isoformat()
                h[d] = round(c / div, 6)
            rmp, rmt = meta.get('regularMarketPrice'), meta.get('regularMarketTime')
            if rmp and rmt:
                h[datetime.datetime.utcfromtimestamp(rmt + 3600).date().isoformat()] = round(rmp / div, 6)
            h = {d: p for d, p in sorted(h.items()) if d >= cutoff}
            if not h: raise RuntimeError('no prices returned')
            ld = max(h)
            prices[code] = {'symbol': sym, 'name': meta.get('longName') or meta.get('shortName') or code,
                            'aliases': aliases, 'last': {'d': ld, 'p': h[ld]}, 'h': h}
            print(f'OK   {code:14} {sym:14} {ld}  £{h[ld]:.4f}  ({len(h)} days)')
        except Exception as e:
            errors[code] = str(e)[:300]
            if prev: prices[code] = prev          # keep yesterday's data rather than lose it
            print(f'FAIL {code:14} {e}')
        time.sleep(0.7)
    json.dump({'updated': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'prices': prices, 'errors': errors},
              open(OUT, 'w'), separators=(',', ':'))
    print(f'\n{len(prices)} priced, {len(errors)} errors')
    if not prices: sys.exit(1)

if __name__ == '__main__':
    main()
