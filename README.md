# Overpriced or Not

Is this HDB resale flat overpriced? Type in the block and the asking price, and see how it compares with what similar flats nearby really sold for.

**Try it: [overpricedornot.thetiredtoffee.com](https://overpricedornot.thetiredtoffee.com)**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/desktop-dark.png">
  <img src="docs/desktop-light.png" alt="The price checker showing a 4-room flat at 619 Woodlands Drive 52, asking S$588,000, which is S$55,000 above similar flats">
</picture>

## What I built

Asking prices are easy to find, but it's hard to tell if one is fair. So I made one page that answers that question.

- **One form, one answer.** Type a block, street and asking price. The answer is a plain yes or no, with the amount.
- **The sales behind it.** Every dot on the line is a real sale nearby. Drag the ring to try another price.
- **Room for what records can't show.** Put your own price on the renovation, the view and any repairs.
- **Every block.** More than 10,500 blocks with flats that HDB sold to owners are in the search. If a block has no recent sale, a yellow note says what was used instead.
- **Fresh data for free.** The sales update themselves every day, and the site costs nothing to run.

![On a phone: The form, the answer with its price line, and the yellow note for a block that has not been resold](docs/phone.png)

A short guide opens on the first visit:

![The guide, with three steps: Enter the flat, read the price line, and add what records can't show](docs/guide.png)

It's free, with no accounts, ads or tracking. The comparison runs in the browser, so what you type stays on your device.

## How it works

1. It finds sales of the same flat type from about the last 12 months. It looks in the same block first, then the same street, then the same town, and stops once it has at least 5.
2. Each sale is adjusted to your flat's size and floor.
3. The middle 80% of those prices is the usual range. An asking price is "above" if it's over that range and more than 5% over the middle price. "Below" works the same way.

If a block has no recent sale, the page says so and uses the nearest match. If none of that flat type has been resold in the block since 2017, the size and lease year are estimates, and the page says that too.

## How accurate is it?

I tested it on 13,798 sales from June to November 2026, using only the sales from the 12 months before each one. The typical miss was 3.4%, and 89% were within 10%. The records don't show renovation, view, facing or condition, so treat it as a guide and not a valuation.

## Data

`tools/refresh.py` downloads two files from data.gov.sg, checks them and rebuilds what the site needs. It uses only Python's standard library. A GitHub Actions workflow runs it every day. If anything looks wrong, it stops and the last good copy stays up.

- `public/sales.csv`: Sales from about the last 12 months.
- `public/blocks.csv`: Blocks and flat types with no sale in that time.
- `public/data.json`: The date the data was last checked.

Contains information from [HDB resale flat prices](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view) and [HDB property information](https://data.gov.sg/datasets/d_17f5382f26140b1fdae0ba2ef6239d2f/view), made available under the [Singapore Open Data Licence version 1.0](https://data.gov.sg/open-data-licence). Not affiliated with or endorsed by HDB.

## Run it yourself

Plain HTML, CSS and JavaScript, with no build step.

```
python3 tools/refresh.py public
python3 -m http.server -d public
```

Then open http://localhost:8000.

Made by [thetiredtoffee](https://thetiredtoffee.com).
