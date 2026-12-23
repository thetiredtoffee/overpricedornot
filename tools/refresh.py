"""Rebuilds the site's data from HDB's open data on data.gov.sg.

Usage: python3 tools/refresh.py <site folder> [--from <folder with resale.csv and blocks.csv>]

Writes sales.csv (the last 12 months), blocks.csv (what is known about blocks and
flat types with no sale in that time) and data.json (dates). If anything looks wrong,
it stops with an error and leaves the files that are already there alone.
"""
import csv, io, json, sys, time, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

RESALE = 'd_8b84c4ee58e3cfc0ece0d773c8ca6abc'
BLOCKS = 'd_17f5382f26140b1fdae0ba2ef6239d2f'
API = 'https://api-open.data.gov.sg/v1/public/api/datasets/%s/poll-download'
TOWNS = {'AMK': 'ANG MO KIO', 'BB': 'BUKIT BATOK', 'BD': 'BEDOK', 'BH': 'BISHAN', 'BM': 'BUKIT MERAH', 'BP': 'BUKIT PANJANG',
         'BT': 'BUKIT TIMAH', 'CCK': 'CHOA CHU KANG', 'CL': 'CLEMENTI', 'CT': 'CENTRAL AREA', 'GL': 'GEYLANG', 'HG': 'HOUGANG',
         'JE': 'JURONG EAST', 'JW': 'JURONG WEST', 'KWN': 'KALLANG/WHAMPOA', 'MP': 'MARINE PARADE', 'PG': 'PUNGGOL', 'PRC': 'PASIR RIS',
         'QT': 'QUEENSTOWN', 'SB': 'SEMBAWANG', 'SGN': 'SERANGOON', 'SK': 'SENGKANG', 'TAP': 'TAMPINES', 'TP': 'TOA PAYOH',
         'WL': 'WOODLANDS', 'YS': 'YISHUN', 'TG': 'TENGAH'}
TYPES = {'1room_sold': '1 ROOM', '2room_sold': '2 ROOM', '3room_sold': '3 ROOM', '4room_sold': '4 ROOM', '5room_sold': '5 ROOM',
         'exec_sold': 'EXECUTIVE', 'multigen_sold': 'MULTI-GENERATION'}
SGT = timezone(timedelta(hours=8))


def need(ok, why):
    if not ok:
        raise SystemExit('Stopped, nothing changed: ' + why)


def get(url, tries=5):
    # data.gov.sg refuses Python's default name, so the script gives its own
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sales-update/1.0'}), timeout=90) as r:
                return r.read()
        except OSError as e:
            if i == tries - 1:
                raise SystemExit(f'Stopped, nothing changed: Download failed ({e})')
            time.sleep(10 * (i + 1))


def download(dataset):
    for _ in range(10):
        d = json.loads(get(API % dataset)).get('data') or {}
        if d.get('url'):
            return get(d['url']).decode('utf-8-sig')
        time.sleep(10)
    need(False, 'data.gov.sg did not give a download link')


def read(text, columns):
    rows = csv.DictReader(io.StringIO(text))
    missing = set(columns) - set(rows.fieldnames or [])
    need(not missing, f'columns are missing: {sorted(missing)}')
    return list(rows)


months = lambda m: int(m[:4]) * 12 + int(m[5:7])
common = lambda a: Counter(a).most_common(1)[0][0]
num = lambda s: f'{float(s):g}'


def build(resale, blocks, today):
    now = today.year * 12 + today.month
    need(len(resale) > 200_000, f'only {len(resale)} sales in the file')
    need(len(blocks) > 12_000, f'only {len(blocks)} blocks in the file')
    sales = []
    for r in resale:
        try:
            s = dict(month=r['month'], t=months(r['month']), town=r['town'], type=r['flat_type'].replace('MULTI GENERATION', 'MULTI-GENERATION'),
                     block=r['block'], street=r['street_name'], storey=int(r['storey_range'][:2]), top=int(r['storey_range'][-2:]),
                     sqm=num(r['floor_area_sqm']), lease=int(r['lease_commence_date']), price=round(float(r['resale_price'])))
        except ValueError as e:
            need(False, f'a sale could not be read ({e})')
        need(50_000 < s['price'] < 5_000_000 and 20 < float(s['sqm']) < 400 and 1960 < s['lease'] <= today.year and s['town'] in TOWNS.values(),
             f'a sale looks wrong: {r}')
        need(not any(',' in str(v) or '\n' in str(v) for v in s.values()), 'a comma inside a value')
        sales.append(s)
    last = max(s['t'] for s in sales)
    need(now - 2 <= last <= now, 'the newest sale is not from the last two months')
    recent = sorted((s for s in sales if s['t'] >= last - 12), key=lambda s: -s['t'])
    need(12_000 < len(recent) < 60_000, f'{len(recent)} sales in the last 12 months')
    need(len({s['town'] for s in recent}) >= 26, 'a town has no sales')

    # Blocks and flat types with no recent sale. Use the last sale if there was one, or else a stand-in:
    # The usual size of that flat type nearby, and the year after the block was finished.
    seen = {(s['block'], s['street'], s['type']) for s in recent}
    past, tops, towns, street, town = defaultdict(list), {}, {}, defaultdict(list), defaultdict(list)
    for s in sales:
        b = (s['block'], s['street'])
        past[(*b, s['type'])].append(s)
        tops[b] = max(tops.get(b, 0), s['top'])
        towns[b] = s['town']
    for s in recent:
        street[(s['street'], s['type'])].append(s)
        town[(s['town'], s['type'])].append(s)
    lease = {}
    for (b, st, _), v in past.items():
        lease[(b, st)] = v[-1]['lease']
    old, early = defaultdict(list), defaultdict(list)
    for (_, st), y in lease.items():
        old[st].append(y)
    for p in blocks:
        if int(p['year_completed']) < 1966 and (p['blk_no'], p['street']) in lease:
            early[p['bldg_contract_town']].append(lease[(p['blk_no'], p['street'])])
    extra = []
    for p in blocks:
        b, st = p['blk_no'], p['street']
        have = {t for c, t in TYPES.items() if int(p[c] or 0)} if p['residential'] == 'Y' else set()
        if not have:
            continue
        code = p['bldg_contract_town']
        need(code in TOWNS, f'a new town code: {code}')
        need(',' not in b + st, 'a comma inside a block or street')
        tn, year = towns.get((b, st), TOWNS[code]), int(p['year_completed'])
        for t in sorted(have | {k[2] for k in ((b, st, x) for x in TYPES.values()) if k in past}):
            if (b, st, t) in seen:
                continue
            sold = past.get((b, st, t))
            if sold:
                extra.append((tn, t, b, st, tops[(b, st)], sold[-1]['month'], common([s['sqm'] for s in sold]), sold[-1]['lease']))
                continue
            # HDB leases start in 1966 at the earliest, so an older block takes the usual year on its street or for such blocks in its town
            begun = lease.get((b, st)) or (year + 1 if year >= 1966 else common(old[st] or early[code] or ['']))
            pool = street[(st, t)] + town[(tn, t)]
            near = lambda v: [s for s in v if begun and abs(s['lease'] - begun) <= 7]
            pick = near(street[(st, t)]) or near(pool) or pool
            extra.append((tn, t, b, st, max(tops.get((b, st), 0), int(p['max_floor_lvl'])), '', common([s['sqm'] for s in pick]) if pick else '', begun))
    need(2_000 < len(extra) < 12_000, f'{len(extra)} blocks and types without a recent sale')
    a = 'month,town,type,block,street,storey,sqm,lease,price\n' + ''.join(
        f"{s['month']},{s['town']},{s['type']},{s['block']},{s['street']},{s['storey']},{s['sqm']},{s['lease']},{s['price']}\n" for s in recent)
    b = 'town,type,block,street,top,last,sqm,lease\n' + ''.join(','.join(map(str, e)) + '\n' for e in sorted(extra, key=lambda e: (e[3], e[2], e[1])))
    return a, b, len(recent)


def main():
    site = Path(sys.argv[1])
    today = datetime.now(SGT)
    if '--from' in sys.argv:
        src = Path(sys.argv[sys.argv.index('--from') + 1])
        texts = [(src / f).read_text('utf-8-sig') for f in ('resale.csv', 'blocks.csv')]
    else:
        texts = [download(RESALE), download(BLOCKS)]
    resale = read(texts[0], ['month', 'town', 'flat_type', 'block', 'street_name', 'storey_range', 'floor_area_sqm', 'lease_commence_date', 'resale_price'])
    blocks = read(texts[1], ['blk_no', 'street', 'max_floor_lvl', 'year_completed', 'residential', 'bldg_contract_town', *TYPES])
    a, b, count = build(resale, blocks, today)
    info = site / 'data.json'
    before = json.loads(info.read_text()) if info.exists() else {}
    if before:
        need(len(resale) >= before['all'] * .98, f"the file shrank from {before['all']} to {len(resale)} sales")
    # The date is when we last checked with HDB, so it moves even on days with no new sales
    files = {'sales.csv': a, 'blocks.csv': b, 'data.json': json.dumps({'checked': today.strftime('%Y-%m-%d'), 'sales': count, 'all': len(resale)}) + '\n'}
    for name, text in files.items():
        tmp = site / (name + '.new')
        tmp.write_text(text)
        tmp.replace(site / name)
    print(f'{count} sales in the last 12 months, {b.count(chr(10)) - 1} blocks and types without one')


if __name__ == '__main__':
    main()
