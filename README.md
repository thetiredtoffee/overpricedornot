# Overpriced or Not

Is this HDB resale flat overpriced? Type in the block and the asking price, and see how it compares with what similar flats nearby really sold for.

**Try it: [overpricedornot.thetiredtoffee.com](https://overpricedornot.thetiredtoffee.com)**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/desktop-dark.png">
  <img src="docs/desktop-light.png" alt="The price checker showing a 4-room flat at 619 Woodlands Drive 52, asking S$588,000, which is S$55,000 above similar flats">
</picture>

## What I built

Asking prices are easy to find, but it's hard to tell if one is fair. So I made one page that answers that question.

- **One form, one answer.** Type a block and street, or a postal code, and the asking price. The answer is a plain yes or no, with the amount.
- **The sales behind it.** Every dot on the line is a real sale. Compare with the same block, 500 m or 1 km, and drag the ring to try another price.
- **What's around it.** Stations, bus stops, schools, campuses, markets, supermarkets, food centres, clinics, hospitals, malls, parks and places of worship, from 500 m to 5 km away.
- **Room for what records can't show.** Put your own price on the renovation, the view and any repairs.
- **Every block.** More than 10,500 blocks with flats that HDB sold to owners are in the search. If a block has no recent sale, a yellow note says what was used instead.
- **Fresh data for free.** The sales update themselves every day and the nearby places every month, and the site costs nothing to run.

![On a phone: The form, the answer for a block with no recent sale, and what's nearby](docs/phone.png)

A short guide opens on the first visit:

![The guide, with three steps: Enter the flat, read the price line, and add what records can't show](docs/guide.png)

It's free, with no accounts, ads or tracking. The comparison runs in the browser, so what you type stays on your device.

## How it works

1. It finds sales of the same flat type from about the last 12 months. It looks in the same block first, then within 500 m, then within 1 km, and stops once it has at least 5. You can switch between them.
2. Each sale is adjusted to your flat's size and floor.
3. The middle 80% of those prices is the usual range. An asking price is "above" if it's over that range and more than 5% over the middle price. "Below" works the same way.

If a block has no recent sale, the page says so and uses the nearest match. If none of that flat type has been resold in the block since 2017, the size and lease year are estimates, and the page says that too.

## How accurate is it?

I tested it on 13,798 sales from June to November 2026, using only the sales from the 12 months before each one. The typical miss was 3.4%, and 90% were within 10%. An older version widened to the same street and then the whole town, which got 89%. The records don't show renovation, view, facing or condition, so treat it as a guide and not a valuation.

## Data

GitHub Actions runs the scripts below: Sales every day, and places on the 1st of each month. If anything looks wrong, a script stops and the last good copy stays up.

`tools/refresh.py` downloads two files from data.gov.sg, checks them and rebuilds what the site needs. It uses only Python's standard library.

- `public/sales.csv`: Sales from about the last 12 months.
- `public/blocks.csv`: Blocks and flat types with no sale in that time.
- `public/data.json`: The date the data was last checked.

`tools/nearby.py` does the same for locations.

- `public/postal.csv`: The postal code and location of each block. HDB's map uses its own street codes, so the script works out each street by matching block numbers.
- `public/nearby.csv`: The places around the blocks, one per line.
- `tools/places.csv`: Malls, supermarkets, clinics, hospitals, places of worship, school and campus locations and bus stop names. I checked this list by hand in December 2026.

`tools/places.py` checks that list against government lists and the latest Overture Maps release. It adds a mall, place of worship or hospital only if two sources have it, and removes a place only when none of them do. If too much would change at once, it stops and changes nothing. New polytechnics, universities and Don Don Donki branches still have to be added by hand. It needs `pyarrow`.

Contains information from [HDB resale flat prices](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view) and [HDB property information](https://data.gov.sg/datasets/d_17f5382f26140b1fdae0ba2ef6239d2f/view), made available under the [Singapore Open Data Licence version 1.0](https://data.gov.sg/open-data-licence). Not affiliated with or endorsed by HDB.

The locations contain information from these datasets, under the same licence:

- [HDB existing buildings](https://data.gov.sg/datasets/d_16b157c52ed637edd6ba1232e026258d/view)
- [LTA MRT station exits](https://data.gov.sg/datasets/d_b39d3a0871985372d7e1637193335da5/view)
- [LTA bus stops](https://data.gov.sg/datasets/d_3f172c6feb3f4f92a2f47d93eed2908a/view)
- [NEA hawker centres](https://data.gov.sg/datasets/d_4a086da0a5553be1d89383cd90d07ecd/view)
- [MOH CHAS clinics](https://data.gov.sg/datasets/d_548c33ea2d99e29ec63a7cc9edcccedc/view)
- [MOH Public Health Preparedness Clinics](https://data.gov.sg/datasets/d_d7865f18a9f49f7120f1fb6b3581bcd4/view)
- [MOH institutions on the National Electronic Health Record](https://data.gov.sg/datasets/d_2864c425e22ddb89969585820629adf8/view)
- [HSA licensed tobacco retailers](https://data.gov.sg/datasets/d_c5822c4f3e210a3b0625e49b3faaac09/view)
- [MOE general information of schools](https://data.gov.sg/datasets/d_688b934f82c1059ed0a6993d2a829089/view)
- [SLA national map polygons](https://data.gov.sg/datasets/d_29f066d67df3eae91df8a42f443863c8/view)
- [URA Master Plan 2025 land use](https://data.gov.sg/datasets/d_a8c3546b26712e35021f3a681d0353ae/view)

`tools/places.csv` and `public/nearby.csv` also contain data from © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, [Overture Maps Foundation](https://docs.overturemaps.org/attribution/) and Esri Community Maps contributors, so those two files are available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

## Run it yourself

Plain HTML, CSS and JavaScript, with no build step.

```
python3 tools/refresh.py public
python3 tools/nearby.py public
python3 -m http.server -d public
```

Then open http://localhost:8000.

## Licence

The code is under the [MIT licence](LICENSE). The data isn't mine, so it stays under the licences listed in [Data](#data).

Made by [thetiredtoffee](https://thetiredtoffee.com).
