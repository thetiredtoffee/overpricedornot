"""Checks places.csv against the latest sources, then adds what has opened and takes out what has closed.

Usage: python3 tools/places.py [--from <folder with the downloads>]

Needs pyarrow, to read the Overture Maps release (new every month). A place is added only when two sources agree on it,
or when it is on a government list. It is taken out only when none of the sources has it any more.
In places.csv, `keep` in the code column marks a row that I placed by hand, which the script never removes. Rows of
kind `skip` are names that I looked at and left out, so they don't come back.
Hospitals can be added but not removed. Polytechnics, ITE and universities are never touched.
"""
import csv, json, re, statistics, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq

from nearby import metres, middle, title
from refresh import download, get, need, read

FILE = Path(__file__).with_name('places.csv')
BUCKET = 'overturemaps-us-west-2'
LAYERS = {'place': ('places', ['names', 'taxonomy', 'confidence', 'addresses', 'bbox', 'operating_status']),
          'building': ('buildings', ['names', 'class', 'subtype', 'bbox']),
          'land_use': ('base', ['names', 'class', 'subtype', 'bbox']),
          'infrastructure': ('base', ['names', 'class', 'source_tags', 'bbox'])}
SETS = {'hdb.geojson': 'd_16b157c52ed637edd6ba1232e026258d', 'bus.geojson': 'd_3f172c6feb3f4f92a2f47d93eed2908a',
        'schools.csv': 'd_688b934f82c1059ed0a6993d2a829089', 'nehr.csv': 'd_2864c425e22ddb89969585820629adf8',
        'phpc.csv': 'd_d7865f18a9f49f7120f1fb6b3581bcd4', 'tobacco.csv': 'd_c5822c4f3e210a3b0625e49b3faaac09'}

# Supermarkets sell cigarettes, so the licence list has nearly every branch. The licence is in the company's name.
CHAINS = {'NTUC FAIRPRICE': 'FairPrice', 'SHENG SIONG': 'Sheng Siong', 'COLD STORAGE': 'Cold Storage', 'PRIME SUPERMARKET': 'Prime Supermarket',
          'U STARS': 'U Stars', 'FORTUNE SUPERMARKET': 'Fortune Supermarket', 'ANG MO SUPER': 'Ang Mo Supermarket', 'HAO MART': 'HAO Mart'}
BRANDS = {'GIANT': 'Giant', 'CS FRESH': 'CS Fresh', 'JASON': 'Jasons'}
ROADS = {'AVE': 'AVENUE', 'ST': 'STREET', 'RD': 'ROAD', 'DR': 'DRIVE', 'JLN': 'JALAN', 'LOR': 'LORONG', 'CRES': 'CRESCENT', 'UPP': 'UPPER',
         'BT': 'BUKIT', 'CL': 'CLOSE', 'NTH': 'NORTH', 'STH': 'SOUTH', 'CTRL': 'CENTRAL', 'PK': 'PARK'}
WORSHIP = [('mosque', r'masjid|mosque'), ('gurdwara', r'gurdwara|sikh temple'), ('synagogue', 'synagogue'),
           ('temple', r'temple|buddhis|vihara|kovil|mandir|monastery'), ('church', r'church|chapel|cathedral|assembly of god')]
NOT_WORSHIP = re.compile(r'columbarium|kindergarten|school|student|hostel|office|car ?park|residence|convent|block |annex|surau|association|society', re.I)
NOT_GP = re.compile(r'polyclinic|dental|dentist|tcm|aesthetic|specialist|ortho|eye|skin|derma|heart|cardi|surgical|colorectal|fertility|women|ivf|vet|'
                    r'animal|hospital|physio|chiro|psych|paed|pediatric|child|kidney|dialysis|cancer|onco|ent |ear|urolog|gastro|endosc|laborator|'
                    r'diagnost|radiolog|imaging|pain|spine|neuro|vein|nursing|home|spa|slimming|beauty|foot|podiat|hearing|sinus|gynae|obstet|'
                    r'plastic|cosmetic|lasik|vision|optic|massage|wellness|screening|laser|breast|dorm', re.I)
GP = {'doctors_office', 'family_practice', 'outpatient_care_facility', 'health_care', 'medical_service_organization', 'public_health_clinic'}
FILLER = {'pte', 'ltd', 'llp', 'the', 'and', 'of', 'at', 'singapore', 'centre', 'center', 'clinic', 'clinics', 'medical', 'family', 'surgery',
          'practice', 'group', 'dr', 'healthcare', 'health', 'general', 'shopping', 'mall', 'school', 'operating'}


def words(name):
    name = re.sub(r"['’.]", '', name.lower()).replace('saint', 'st')
    every = re.findall(r'[^\W_]+', name)
    return {w for w in every if w not in FILLER} or set(every)


def alike(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(len(a), len(b)) >= .7 or ''.join(sorted(a)) == ''.join(sorted(b))


def chain(name):
    # Cold Storage runs four brands under one licence and sometimes turns a shop from one into another
    brand = name.split(' (')[0]
    return 'Cold Storage' if brand in BRANDS.values() else brand


class Grid:
    """Finds the things within a few hundred metres without going through all of them."""
    def __init__(self, things=()):
        self.cells = defaultdict(list)
        for t in things:
            self.add(t)

    def add(self, thing):
        y, x = thing['at']
        self.cells[int(y / .003), int(x / .003)].append(thing)

    def near(self, at, reach):
        y, x = int(at[0] / .003), int(at[1] / .003)
        return [t for i in (-1, 0, 1) for j in (-1, 0, 1) for t in self.cells[y + i, x + j] if metres(at, t['at']) <= reach]


def overture():
    page = get(f'https://{BUCKET}.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/').decode()
    releases = re.findall(r'<Prefix>release/(\d{4}-\d\d-\d\d\.\d+)/', page)
    need(releases, 'no Overture release found')
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2')
    box = ((pc.field('bbox', 'xmin') > 103.59) & (pc.field('bbox', 'xmax') < 104.1) & (pc.field('bbox', 'ymin') > 1.15)
           & (pc.field('bbox', 'ymax') < 1.48) & pc.field('names', 'primary').is_valid())

    def layer(kind):
        theme, columns = LAYERS[kind]
        return ds.dataset(f'{BUCKET}/release/{max(releases)}/theme={theme}/type={kind}/', filesystem=s3).to_table(filter=box, columns=columns)
    print('Overture', max(releases))
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(LAYERS, pool.map(layer, LAYERS)))


def tidy(layers):
    """Overture's businesses, and the named buildings and sites, which mostly come from OpenStreetMap."""
    shops, sites = [], []
    for kind in ('place', 'building', 'land_use'):
        for r in layers[kind].to_pylist():
            b = r['bbox']
            thing = {'name': re.sub(r'\s+', ' ', r['names']['primary']).strip(), 'at': ((b['ymin'] + b['ymax']) / 2, (b['xmin'] + b['xmax']) / 2)}
            if kind == 'place':
                if r['operating_status'] in (None, 'open'):
                    codes = [re.sub(r'\D', '', a.get('postcode') or '') for a in r['addresses'] or []]
                    shops.append(thing | {'type': (r['taxonomy'] or {}).get('primary') or '', 'sure': r['confidence'], 'postal': codes})
            else:
                sites.append(thing | {'type': r['class'], 'group': r['subtype']})
    return shops, sites


def supermarkets(licences, blocks, shops, malls):
    """Every branch on the licence list, with its postal code."""
    at = defaultdict(list)
    for s in shops:
        for code in s['postal']:
            at[code].append(s)
    for r in licences:
        licensee = next((c for c in CHAINS if r['CompanyLicenseeName'].startswith(c)), None)
        address = re.sub(r'\s*,\s*', ', ', r['RetailOutletAddress'].upper())
        code = re.search(r'\((\d{6})\)', address)
        if not licensee or not code:
            continue
        code, brand = code[1], CHAINS[licensee]
        if brand == 'Cold Storage':
            said = ' '.join([address] + [s['name'].upper() for s in at[code] if s['sure'] > .6])
            brand = next((b for k, b in BRANDS.items() if k in said), brand)
        spots = [s['at'] for s in at[code] if s['sure'] > .6]
        spot = blocks.get(code) or (spots and tuple(statistics.median(p[i] for p in spots) for i in (0, 1)))
        if not spot:
            print('No location:', address)
            continue
        inside = [m['name'] for m in malls.near(spot, 250) if re.sub(r'\W', '', m['name']).upper() in re.sub(r'\W', '', address)]
        inside = inside or [m['name'] for m in malls.near(spot, 45) if code not in blocks]
        where = re.search(r'(?:^|, )(\d+[A-Z]?), ([^,]+)', address)
        if not inside and not where:
            print('No block number:', address)
            continue
        where = inside[0] if inside else ('Blk ' if code in blocks else '') + where[1] + ' ' + title(' '.join(ROADS.get(w, w) for w in where[2].split()))
        yield {'kind': 'supermarket', 'code': code, 'at': spot, 'name': f'{brand} ({where})'}


def clinics(shops, listed, vaccine, blocks):
    """Clinics in Overture that are also on MOH's health record list, and those on MOH's vaccination list."""
    for s in shops:
        if s['type'] in GP and s['sure'] >= .8 and re.search('clinic|medical|surgery|family', s['name'], re.I) and frozenset(words(s['name'])) in listed:
            yield {'kind': 'clinic', 'code': '', 'at': s['at'], 'name': s['name']}
    for r in vaccine:
        code = re.search(r'(\d{6})\s*$', r['address'])
        if code and code[1] in blocks:
            yield {'kind': 'clinic', 'code': '', 'at': blocks[code[1]], 'name': r['name'].strip()}


def on_both(shops, sites):
    """Malls, places of worship, polyclinics and hospitals that are both a business in Overture and a named building or site."""
    for s in shops:
        if s['sure'] < .8:
            continue
        pair = [b for b in sites.near(s['at'], 200) if alike(b['name'], s['name'])]
        worship = [b for b in pair if b['group'] == 'religious']
        if s['type'] == 'shopping_mall':
            pair, kind = [b for b in pair if b['type'] in ('retail', 'commercial')], 'mall'
        elif 'place_of_worship' in s['type']:
            pair, kind = worship, next((k for k, w in WORSHIP if re.search(w, s['name'], re.I) and not NOT_WORSHIP.search(s['name'])), None)
        elif re.search(' Polyclinic$', s['name']):
            kind = 'polyclinic'
        elif re.search(' Hospital$', s['name']):
            pair, kind = [b for b in pair if b['group'] == 'medical'], 'community' if 'Community' in s['name'] else 'hospital'
        else:
            continue
        if pair and kind:
            yield {'kind': kind, 'code': '', 'at': pair[0]['at'], 'name': s['name']}


def load():
    rows = []
    for line in FILE.read_text('utf-8').splitlines()[1:]:
        kind, code, points, name = line.split(',', 3)
        first = points.split(';')[0].split()
        rows.append({'kind': kind, 'code': code, 'points': points, 'name': name, 'at': tuple(map(float, first)) if first else None})
    return rows


def main():
    if '--from' in sys.argv:
        folder = Path(sys.argv[sys.argv.index('--from') + 1])
        text = {f: (folder / f).read_text('utf-8-sig') for f in SETS}
        layers = {k: pq.read_table(folder / f'{k}.parquet') for k in LAYERS}
    else:
        text = {f: download(d) for f, d in SETS.items()}
        layers = overture()
    shops, sites = tidy(layers)
    listed_names = [re.sub(r'\(operating.*', '', r['Organization_Institution'], flags=re.I) for r in read(text['nehr.csv'], ['Organization_Institution'])]
    vaccine = read(text['phpc.csv'], ['name', 'address'])
    licences = read(text['tobacco.csv'], ['CompanyLicenseeName', 'RetailOutletAddress'])
    schools = {s['postal_code'].zfill(6): s['school_name'] for s in read(text['schools.csv'], ['school_name', 'postal_code'])}
    for what, size, least in (('businesses', shops, 100_000), ('buildings', sites, 20_000), ('clinics', listed_names, 3_500),
                              ('licences', licences, 3_500), ('schools', schools, 300)):
        need(len(size) >= least, f'only {len(size)} {what}')

    blocks = {f['properties']['POSTAL_COD']: middle(f['geometry']) for f in json.loads(text['hdb.geojson'])['features']}
    listed = {frozenset(words(n)) for n in listed_names}
    rows = load()
    before = Counter(r['kind'] for r in rows)
    malls = Grid(r for r in rows if r['kind'] == 'mall')
    branches = list(supermarkets(licences, blocks, shops, malls))
    shop_map, site_map = Grid(shops), Grid(sites)

    def still_there(r):
        kind = r['kind']
        if r['code'] == 'keep' or kind in ('skip', 'bus', 'tertiary', 'hospital', 'community', 'mental'):
            return True
        if kind == 'school':
            return r['code'] in schools
        if kind == 'supermarket' and any(r['code'] == b['code'] and chain(r['name']) == chain(b['name']) for b in branches):
            return True
        if kind == 'clinic' and (frozenset(words(r['name'])) in listed or any(alike(r['name'], v['name']) for v in vaccine)):
            return True
        name, reach = r['name'].split(' (')[0], 200 if kind == 'supermarket' else 300
        return any(alike(name, t['name']) or alike(r['name'], t['name']) or words(name) <= words(t['name'])
                   for t in shop_map.near(r['at'], reach) + site_map.near(r['at'], reach))

    gone = [r for r in rows if not still_there(r)]
    known = Grid(r for r in rows if r['at'] and r not in gone)
    new = []

    group = lambda kind: 'hospital' if kind == 'community' else kind

    def is_known(c):
        for r in known.near(c['at'], 500):
            kind = r['code'] if r['kind'] == 'skip' else r['kind']
            if group(kind) != group(c['kind']):
                continue
            if kind == 'supermarket':
                if chain(r['name']) == chain(c['name']) and (r['code'] == c['code'] or metres(r['at'], c['at']) < 120):
                    return True
            elif alike(r['name'], c['name']) or metres(r['at'], c['at']) < 120 and words(r['name']) & words(c['name']):
                return True
        return False

    # The map covers part of Johor. Nowhere here is far from a bus stop, except on the islands.
    stops = {f['properties']['BUS_STOP_NUM']: f['geometry']['coordinates'][1::-1] for f in json.loads(text['bus.geojson'])['features']}
    served = Grid({'at': at} for at in stops.values() if not (at[0] > 1.455 and at[1] < 103.79))
    for c in branches + list(clinics(shops, listed, vaccine, blocks)) + list(on_both(shops, site_map)):
        if not (c['kind'] == 'clinic' and NOT_GP.search(c['name'])) and served.near(c['at'], 800) and not is_known(c):
            c['points'] = f"{c['at'][0]:.5f} {c['at'][1]:.5f}"
            new.append(c)
            known.add(c)

    have = {r['code'] for r in rows if r['kind'] == 'school'}
    for code, name in schools.items():
        if code not in have:
            spots = [t['at'] for t in sites if t['group'] == 'education' and alike(t['name'], name)] or \
                    [s['at'] for s in shops if code in s['postal'] and alike(s['name'], name)]
            if spots:
                new.append({'kind': 'school', 'code': code, 'points': f'{spots[0][0]:.5f} {spots[0][1]:.5f}', 'name': title(name)})
            else:
                print('No location yet:', name, code)

    names = {}
    for r in layers['infrastructure'].to_pylist():
        tags = dict(r['source_tags'] or [])
        number = tags.get('asset_ref') or tags.get('ref') or ''
        if r['class'] == 'bus_stop' and re.fullmatch(r'\d{5}', number):
            names[number] = r['names']['primary'].strip()
    have = {r['code'] for r in rows if r['kind'] == 'bus'}
    new += [{'kind': 'bus', 'code': n, 'points': '', 'name': s} for n, s in names.items() if n in stops and n not in have]

    for sign, changed in (('-', gone), ('+', new)):
        for r in changed:
            print(sign, r['kind'], r['name'], r['code'])
    # A real month changes a few places. Many at once means that a source has changed its format or lost data.
    for kind, n in Counter(r['kind'] for r in gone).items():
        need(n <= max(3, before[kind] * .05), f'{n} of {before[kind]} would go from {kind}')
    for kind, n in Counter(r['kind'] for r in new).items():
        need(n <= max(5, before[kind] * .1), f'{n} new in {kind}, which had {before[kind]}')
    need(all('\n' not in r['name'] for r in new), 'a name runs over two lines')

    order = list(dict.fromkeys(r['kind'] for r in rows))
    kept = [r for r in rows if r not in gone] + new
    kept.sort(key=lambda r: (order.index(r['kind']) if r['kind'] in order else 99, r['code'] if r['kind'] == 'bus' else r['name']))
    FILE.write_text('kind,code,points,name\n' + ''.join(f"{r['kind']},{r['code']},{r['points']},{r['name']}\n" for r in kept), 'utf-8')
    print(f'{len(new)} added, {len(gone)} removed')


if __name__ == '__main__':
    main()
