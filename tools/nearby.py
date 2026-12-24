"""Rebuilds the locations: postal.csv (every HDB block) and nearby.csv (stations, schools, shops, parks and so on).

Usage: python3 tools/nearby.py <site folder> [--from <folder with the downloads>]

Run refresh.py first, because this checks every block that it lists. Malls, places of worship, school outlines
and bus stop names come from tools/places.csv, which was checked by hand. The rest is downloaded each time.
"""
import csv, json, math, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from refresh import SGT, download, need, read

SETS = {'hdb.geojson': 'd_16b157c52ed637edd6ba1232e026258d', 'mrt.geojson': 'd_b39d3a0871985372d7e1637193335da5',
        'bus.geojson': 'd_3f172c6feb3f4f92a2f47d93eed2908a', 'hawker.geojson': 'd_4a086da0a5553be1d89383cd90d07ecd',
        'markets.csv': 'd_68a42f09f350881996d83f9cd73ab02f', 'schools.csv': 'd_688b934f82c1059ed0a6993d2a829089',
        'natpoly.geojson': 'd_29f066d67df3eae91df8a42f443863c8'}
SHORT = {'BT': 'BUKIT', 'UPP': 'UPPER', 'TG': 'TANJONG', 'KG': 'KAMPONG', 'NTH': 'NORTH', 'STH': 'SOUTH', 'ST.': 'ST', "C'WEALTH": 'COMMONWEALTH'}
# LTA lists its newest stations by number. Marina South is in the file but has not opened.
STATIONS = {'CC9': 'Paya Lebar MRT', 'CC30': 'Keppel MRT', 'CC31': 'Cantonment MRT', 'CC32': 'Prince Edward Road MRT', 'DT4': 'Hume MRT',
            'DT18': 'Telok Ayer MRT', 'DT36': 'Xilin MRT', 'DT37 / TE31': 'Sungei Bedok MRT', 'NE18': 'Punggol Coast MRT', 'TE30': 'Bedok South MRT'}
CLOSED = {'MARINA SOUTH MRT STATION'}
OPENS = {'DT36': '2026-12-26', 'DT37 / TE31': '2026-12-26', 'TE30': '2026-12-26'}
# The market list and the hawker centre map give different postal codes for these
SAME = {'430013': '430014', '560160': '560162', '500002': '500003', '730020': '730021', '641221': '642221', '320091': '320092', '760104': '760105'}
# Names in the park layer that are not the name of a park, or that can't be visited as one
NOT_PARKS = re.compile(r"^(N'HOOD |NEIGHBOURHOOD )?PARK$|^(OPEN SPACE|PROMENADE|CIRCLE GREEN|CONNAUGHT DRIVE|EMPRESS PLACE|OLD UPPER ALJUNIED ROAD|"
                       r"BETING BRONOK|DRAGONFLY ISLAND|NIBONG ISLAND|LEARNING FOREST|OCBC ARBORETUM|GALLOP VALLEY|THE CANYON|NATIVE PLANT CENTRE|"
                       r"PASIR PANJANG NURSERY|SATAY BY THE BAY|GREENWAY SOUTH|PULAU .*|SISTERS.*|KETAM .*|CGS.*|MSS .*|PCN .*|HAIG WALK.*|"
                       r"MINGXIN .*|RAILWAY CORRIDOR.*|.*INTERIM PARK.*|.*FITNESS CORNER|.*FERRY TER.*|.*BOARDWALK \(.*|MANDAI BOARDWALK|"
                       r"ARMENIAN STREET.*|CANNING RISE.*|FARQUHAR.*|JUBILEE PARK.*|THE FOOTHILLS.*|XTREME .*|LABRADOR NATURE PARK)$")
PARTS = [(r'^EAST COAST PARK AREA.*', 'EAST COAST PARK'), (r'^(GARDENS BY THE BAY|SINGAPORE BOTANIC GARDENS) \(.*', r'\1'),
         (r'^BISHAN - ANG MO KIO PARK.*', 'BISHAN-ANG MO KIO PARK'), (r'^(JLG:.*|JAPANESE GARDEN)$', 'JURONG LAKE GARDENS'),
         (r'^(SUNGEI BULOH) .*', r'\1 WETLAND RESERVE'), (r'^SIGLAP LINEAR PK.*', 'SIGLAP LINEAR PARK'), (r'^(KRANJI RESERVOIR PARK) .$', r'\1'),
         (r'^(PUNGGOL WATERWAY)$', r'\1 PARK'), (r'^HOOVER PARK .*', 'HOOVER PARK'), (r'^VILLA VERDE PARK.*', 'VILLA VERDE PARK'),
         (r'NEIGHBURHOOD 1', 'NEIGHBOURHOOD 1'), (r"N'HOOD", 'NEIGHBOURHOOD'), (r'\bN2\b', 'NEIGHBOURHOOD 2'), (r'\bRD\b', 'ROAD'), (r'\s*@\s*', ' @ ')]
SPELL = {'Macpherson': 'MacPherson', 'Macritchie': 'MacRitchie', 'Harbourfront': 'HarbourFront', 'Hortpark': 'HortPark', 'Brontonsaur': 'Brontosaur'}


def metres(a, b):
    return math.hypot((a[0] - b[0]) * 110574, (a[1] - b[1]) * 111290)


def rings(shape):
    polygons = shape['coordinates'] if shape['type'] == 'MultiPolygon' else [shape['coordinates']]
    return [[(p[1], p[0]) for p in polygon[0]] for polygon in polygons]


def middle(shape):
    points = [p for r in rings(shape) for p in r]
    return tuple((min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in (0, 1))


def outline(ring, gap=120):
    """Points along an edge, never more than about `gap` metres apart."""
    out, since = [ring[0]], 0
    for a, b in zip(ring, ring[1:]):
        length = metres(a, b)
        steps = int((since + length) // gap)
        for i in range(1, steps + 1):
            t = (i * gap - since) / length
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        since = since + length - steps * gap
    return out


def title(s):
    small = {'of', 'the', 'at', 'by', 'and'}
    s = ' '.join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(s.lower().split()))
    s = re.sub(r'[-(][a-z]', lambda m: m[0].upper(), s)
    return re.sub('Macpherson|Macritchie|Harbourfront|Hortpark|Brontonsaur', lambda m: SPELL[m[0]], s)


def streets(buildings, wanted):
    """HDB's map gives streets as codes such as YIA06H. Pair each code with the street that has the same blocks and first letters."""
    codes, names, using = defaultdict(set), defaultdict(set), defaultdict(set)
    for f in buildings:
        codes[f['properties']['ST_COD']].add(f['properties']['BLK_NO'])
    for block, street in wanted:
        names[street].add(block)
        using[block].add(street)
    start = {}
    for s in names:
        words = [SHORT.get(w, w) for w in s.split()]
        kept = [w for w in words if w not in ('JLN', 'JALAN', 'LOR', 'LORONG') and not w[0].isdigit()] or words
        start[s] = {kept[0][:2]} | ({s.split()[1][:2]} if s.startswith('KG ') else set())
    pairs = []
    for code, blocks in codes.items():
        for s in {s for b in blocks for s in using[b]}:
            if code[:2] in start[s]:
                both = len(blocks & names[s])
                pairs.append((both / len(blocks | names[s]) + both / min(len(blocks), len(names[s])), both, code, s))
    found = {}
    for *_, code, s in sorted(pairs, reverse=True):
        if code not in found and s not in found.values():
            found[code] = s
    return found


def postal(buildings, listed, everything):
    """One row for each block in the sales: Block, street, postal code, latitude, longitude."""
    code = streets(buildings, everything)
    rows = {}
    for f in buildings:
        p = f['properties']
        key = (p['BLK_NO'], code.get(p['ST_COD']))
        if key in listed:
            need(re.fullmatch(r'\d{6}', p['POSTAL_COD'] or ''), f'a block has no postal code: {key}')
            rows[key] = (p['POSTAL_COD'], *middle(f['geometry']))
    lost = sorted(listed - set(rows))
    need(len(lost) <= len(listed) * .005, f'{len(lost)} blocks have no location, such as {lost[:5]}')
    if lost:
        print('No location:', lost)
    return rows


def nearby(raw, today):
    """Rows of kind, points, name."""
    rows = []
    exits = defaultdict(list)
    for f in raw['mrt.geojson']:
        n = f['properties']['STATION_NA']
        if n in CLOSED or OPENS.get(n, '') > today:
            continue
        name = STATIONS.get(n) or title(n.replace(' STATION', '')).replace(' Mrt', ' MRT').replace(' Lrt', ' LRT').replace('One-North', 'one-north')
        need(name.endswith(('MRT', 'LRT')), f'a station without a name: {n}')
        exits[name].append(f['geometry']['coordinates'][1::-1])
    rows += [('station', sorted(p), n) for n, p in exits.items()]

    checked = list(csv.DictReader(open(Path(__file__).with_name('places.csv'), encoding='utf-8'), restkey='rest'))
    for r in checked:
        r['name'] = ','.join([r['name'], *r.get('rest', [])])
        r['points'] = [tuple(map(float, p.split())) for p in r['points'].split(';') if p]
    stops = {r['code']: r['name'] for r in checked if r['kind'] == 'bus'}
    for f in raw['bus.geojson']:
        n, at = f['properties']['BUS_STOP_NUM'], f['geometry']['coordinates'][1::-1]
        # Cross-border buses have stops in Johor Bahru
        if at[0] > 1.455 and at[1] < 103.79:
            continue
        rows.append(('bus', [at], f'{stops[n]} ({n})' if n in stops else f'Stop {n}'))

    sites = {r['code']: r for r in checked if r['kind'] == 'school'}
    for s in raw['schools.csv']:
        site, level = sites.get(s['postal_code'].zfill(6)), s['mainlevel_code']
        if not site:
            print('School without a location:', s['school_name'], s['postal_code'])
            continue
        if 'PRIMARY' in level or '(P1' in level:
            rows.append(('primary', site['points'], site['name']))
        if level != 'PRIMARY':
            rows.append(('secondary', site['points'], site['name']))

    stalls = {r['location_of_centre'][-7:-1]: int(r['no_of_mkt_produce_stalls']) for r in raw['markets.csv']}
    for f in raw['hawker.geojson']:
        p = f['properties']
        # Bukit Timah Market is being rebuilt, and its interim centre is in the list too
        if not p['STATUS'].startswith(('Existing', 'Interim')) or p['NAME'] == 'Bukit Timah Market':
            continue
        inside = re.search(r'Blk.*\((.+)\)$', p['NAME'])
        name = inside[1] if inside else p['NAME']
        at, code = [f['geometry']['coordinates'][1::-1]], p['ADDRESSPOSTALCODE']
        count = stalls.get(SAME.get(code, code))
        if count and count > 5 or count is None and 'Market' in name and 'Market Street' not in name:
            rows.append(('market', at, name))
        if p['NUMBER_OF_COOKED_FOOD_STALLS']:
            rows.append(('food', at, name))

    parks = defaultdict(list)
    for f in raw['natpoly.geojson']:
        p = f['properties']
        name = re.sub(r'\s+', ' ', p['NAME'] or '').strip().upper()
        if not p['FOLDERPATH'].endswith('Parks_NaturalReserve') or NOT_PARKS.match(name):
            continue
        for old, new in PARTS:
            name = re.sub(old, new, name)
        parks[title(name)] += [q for ring in rings(f['geometry']) for q in outline(ring)]
    rows += [('park', p, n) for n, p in parks.items()]
    return rows + [(r['kind'], r['points'], r['name']) for r in checked if r['kind'] not in ('bus', 'school')]


def main():
    site = Path(sys.argv[1])
    if '--from' in sys.argv:
        folder = Path(sys.argv[sys.argv.index('--from') + 1])
        text = {f: (folder / f).read_text('utf-8-sig') for f in SETS}
    else:
        text = {f: download(d) for f, d in SETS.items()}
    raw = {f: json.loads(t)['features'] if f.endswith('geojson') else read(t, []) for f, t in text.items()}

    sales = list(csv.DictReader(open(site / 'sales.csv')))
    listed = {(r['block'], r['street']) for f in ('sales.csv', 'blocks.csv') for r in csv.DictReader(open(site / f))}
    blocks = postal(raw['hdb.geojson'], listed, listed)
    places = nearby(raw, datetime.now(SGT).strftime('%Y-%m-%d'))

    for y, x in [p[1:] for p in blocks.values()] + [q for _, points, _ in places for q in points]:
        need(1.15 < y < 1.48 and 103.6 < x < 104.1, f'a place outside Singapore: {y}, {x}')
    count = defaultdict(int)
    for kind, points, name in places:
        need(points and name and '\n' not in name, f'a place without a name or location: {kind} {name}')
        count[kind] += 1
    old = site / 'nearby.csv'
    if old.exists():
        before = defaultdict(int)
        for line in old.read_text('utf-8').splitlines()[1:]:
            before[line.split(',')[0]] += 1
        for kind, n in before.items():
            need(count[kind] >= n * .95, f'{kind} went from {n} to {count[kind]}')

    spot = lambda p: f'{p[0]:.5f} {p[1]:.5f}'
    files = {'postal.csv': 'block,street,postal,lat,lon\n' + ''.join(
                 f'{b},{s},{p},{y:.5f},{x:.5f}\n' for (b, s), (p, y, x) in sorted(blocks.items(), key=lambda r: (r[0][1], r[0][0]))),
             'nearby.csv': 'kind,points,name\n' + ''.join(
                 f"{kind},{';'.join(map(spot, points))},{name}\n" for kind, points, name in sorted(places, key=lambda r: (r[0], r[2], r[1])))}
    for name, body in files.items():
        tmp = site / (name + '.new')
        tmp.write_text(body, 'utf-8')
        tmp.replace(site / name)
    print(f'{len(blocks)} blocks,', ', '.join(f'{n} {k}' for k, n in sorted(count.items())))


if __name__ == '__main__':
    main()
