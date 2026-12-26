"""Writes a page of recent HDB resale prices for each town, a list of towns and the sitemap.

Usage: python3 tools/towns.py <site folder>

Reads sales.csv and data.json from the site folder, so run it after refresh.py.
"""
import csv, html, json, re, sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median

SITE = 'https://overpricedornot.thetiredtoffee.com'
TYPES = ['1 ROOM', '2 ROOM', '3 ROOM', '4 ROOM', '5 ROOM', 'EXECUTIVE', 'MULTI-GENERATION']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
PAGES = ['', 'about/', 'towns/', 'terms/', 'privacy/']


def town_name(t):
    if t == 'KALLANG/WHAMPOA':
        return 'Kallang/Whampoa'
    return ' '.join(w.capitalize() for w in t.split())


def street_name(s):
    return ' '.join(w.capitalize() for w in s.split())


def type_name(t):
    return {'EXECUTIVE': 'Executive', 'MULTI-GENERATION': 'Multi-Generation'}.get(t, t.title().replace(' Room', '-Room'))


def slug(t):
    return re.sub(r'[^a-z]+', '-', t.lower()).strip('-')


def money(n):
    return f'S${n:,.0f}'


def month_name(m, short=False):
    y, mo = m.split('-')
    name = MONTHS[int(mo) - 1]
    return f'{name[:3] if short else name} {y}'


def page(path, title, description, body, current=None, data=None):
    e = html.escape
    ld = f'\n  <script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>' if data else ''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}" />
  <link rel="canonical" href="{SITE}/{path}" />
  <meta name="author" content="Mohamed Hambali" />
  <meta property="og:title" content="{e(title)}" />
  <meta property="og:description" content="{e(description)}" />
  <meta property="og:type" content="website" />
  <meta property="og:url" content="{SITE}/{path}" />
  <meta property="og:site_name" content="Overpriced or Not" />
  <meta property="og:image" content="{SITE}/og-image.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="Is this flat overpriced? Compare the asking price with recent HDB resale prices nearby." />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="theme-color" content="#FFFFFF" />
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
  <link rel="apple-touch-icon" href="/icon-512.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Overpass:wght@100..900&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/style.css" />
  <script src="/theme.js"></script>{ld}
</head>
<body>
  <header class="top">
    <a class="name" href="/">Overpriced or Not</a>
    <nav class="nav" aria-label="Main"><a href="/#guide">Guide</a><a href="/about/">About</a><button type="button" id="theme" aria-pressed="false">Lights Off</button></nav>
  </header>
  <main class="text towns">
{body}
  </main>
  <footer class="foot"><div>
    <nav aria-label="Footer"><a href="/towns/"{' aria-current="page"' if current == 'towns' else ''}>Towns</a><a href="/terms/">Terms</a><a href="/privacy/">Privacy</a><a href="mailto:contact@thetiredtoffee.com">Contact</a></nav>
    <span class="copy"><span class="me">© {date.today().year} Mohamed Hambali</span><span class="mb"><span class="sep" aria-hidden="true">·</span><a class="by" href="https://thetiredtoffee.com/">Made By <b>thetiredtoffee</b></a></span></span>
  </div></footer>
  <script src="/fx.js"></script>
</body>
</html>
'''


SOURCE = ('<p class="note">Contains information from <a href="https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view">HDB resale flat prices</a>, '
          'accessed on {checked} from data.gov.sg and made available under the <a href="https://data.gov.sg/open-data-licence">Singapore Open Data Licence version 1.0</a>. '
          'Prices are what buyers paid, as registered with HDB. This is a guide, not a valuation.</p>')


def main(folder):
    site = Path(folder)
    checked = date.fromisoformat(json.loads((site / 'data.json').read_text())['checked'])
    checked_text = f'{checked.day} {MONTHS[checked.month - 1]} {checked.year}'
    sales = defaultdict(list)
    with open(site / 'sales.csv', newline='') as f:
        for r in csv.DictReader(f):
            r['price'] = int(r['price'])
            sales[r['town']].append(r)
    if len(sales) < 20:
        raise SystemExit('Stopped: Only %d towns in sales.csv' % len(sales))
    months = sorted({r['month'] for rs in sales.values() for r in rs})
    span = f'{month_name(months[0])} to {month_name(months[-1])}'
    towns = sorted(sales)
    rows = []
    out = site / 'towns'
    for t in towns:
        rs = sales[t]
        name = town_name(t)
        by_type = defaultdict(list)
        for r in rs:
            by_type[r['type']].append(r['price'])
        types = [k for k in TYPES if k in by_type]
        common = max(types, key=lambda k: len(by_type[k]))
        typical = median(by_type[common])
        four = median(by_type['4 ROOM']) if '4 ROOM' in by_type else None
        rows.append((t, name, len(rs), four))
        table = '\n'.join(
            f'        <tr><td>{type_name(k)}</td><td>{len(by_type[k]):,}</td><td>{money(median(by_type[k]))}</td><td>{money(min(by_type[k]))} to {money(max(by_type[k]))}</td></tr>'
            for k in types)
        latest = sorted(rs, key=lambda r: r['month'], reverse=True)[:15]
        recent = '\n'.join(
            f'        <tr><td>{html.escape(r["block"])} {html.escape(street_name(r["street"]))}</td><td>{type_name(r["type"])}</td>'
            f'<td>{int(r["storey"])} to {int(r["storey"]) + 2}</td><td>{r["sqm"]} sqm</td><td>{money(r["price"])}</td><td>{month_name(r["month"], True)}</td></tr>'
            for r in latest)
        top = max(rs, key=lambda r: r['price'])
        others = ' '.join(f'<a href="/towns/{slug(o)}/">{town_name(o)}</a>' for o in towns if o != t)
        body = f'''    <h1 class="page" aria-label="{html.escape(name.lower())} HDB resale prices">{' '.join(f'<span class="w">{html.escape(w)}</span>' for w in name.lower().split())}</h1>
    <p class="date">HDB resale prices, {span}</p>
    <p class="first">{len(rs):,} HDB flats were resold in {name} from {span}. The most common was the {type_name(common)}, at a median of {money(typical)}. The highest price was {money(top['price'])}, for a {type_name(top['type'])} at {html.escape(top['block'])} {html.escape(street_name(top['street']))}.</p>
    <p><a class="cta" href="/">Check A Flat In {name}</a></p>
    <h2>Prices By Flat Type</h2>
    <div class="wide"><table>
      <thead><tr><th>Flat Type</th><th>Sales</th><th>Median</th><th>Range</th></tr></thead>
      <tbody>
{table}
      </tbody>
    </table></div>
    <h2>Latest Sales</h2>
    <div class="wide"><table>
      <thead><tr><th>Block</th><th>Flat Type</th><th>Floor</th><th>Size</th><th>Price</th><th>Sold</th></tr></thead>
      <tbody>
{recent}
      </tbody>
    </table></div>
    <h2>Is The Asking Price Fair?</h2>
    <p>A town median mixes old and new blocks, high and low floors. To see whether one flat is overpriced, enter its block or postal code and asking price on the <a href="/">main page</a>. It compares the flat with sales in the same block, then within 500 m or 1 km.</p>
    <h2>Other Towns</h2>
    <p class="others">{others}</p>
    {SOURCE.format(checked=checked_text)}'''
        data = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Overpriced or Not', 'item': SITE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': 'Towns', 'item': SITE + '/towns/'},
            {'@type': 'ListItem', 'position': 3, 'name': name, 'item': f'{SITE}/towns/{slug(t)}/'}]}
        desc = f'{name} HDB resale prices from {span}: {len(rs):,} sales, median {type_name(common)} {money(typical)}, prices by flat type and the latest sales.'
        (out / slug(t)).mkdir(parents=True, exist_ok=True)
        (out / slug(t) / 'index.html').write_text(page(f'towns/{slug(t)}/', f'{name} HDB Resale Prices ({month_name(months[-1])}) · Overpriced or Not', desc, body, data=data))

    rows.sort(key=lambda r: -(r[3] or 0))
    table = '\n'.join(
        f'        <tr><td><a href="/towns/{slug(t)}/">{name}</a></td><td>{n:,}</td><td>{money(f) if f else "No sales"}</td></tr>' for t, name, n, f in rows)
    body = f'''    <h1 class="page" aria-label="HDB resale prices by town"><span class="w">towns</span></h1>
    <p class="date">HDB resale prices, {span}</p>
    <p class="first">How much HDB flats resold for in each town from {span}, from every sale registered with HDB. Pick a town for prices by flat type and the latest sales.</p>
    <div class="wide"><table>
      <thead><tr><th>Town</th><th>Sales</th><th>Median 4-Room</th></tr></thead>
      <tbody>
{table}
      </tbody>
    </table></div>
    <p>To see whether one flat's asking price is fair, use the <a href="/">price checker</a>.</p>
    {SOURCE.format(checked=checked_text)}'''
    (out / 'index.html').write_text(page('towns/', f'HDB Resale Prices By Town ({month_name(months[-1])}) · Overpriced or Not',
                                         f'HDB resale prices in all {len(towns)} towns from {span}: Number of sales and median 4-room price, with a page for each town.', body, 'towns'))

    urls = PAGES + [f'towns/{slug(t)}/' for t in towns]
    (site / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(
        f'  <url><loc>{SITE}/{u}</loc><lastmod>{checked.isoformat()}</lastmod></url>\n' for u in urls) + '</urlset>\n')


if __name__ == '__main__':
    main(sys.argv[1])
