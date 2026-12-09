# BC Blue Book Explorer

A browser-only data and analytics tool for the BC Medical Services Plan "Blue Book", the yearly schedule of MSP payments of $25,000 or more. It covers 15 fiscal years, 2011/12 to 2025/26: 176,641 payment rows for 22,710 payees.

Open `index.html` from a web server (it fetches `data.json`, so it won't load from `file://`). For example:

```
python3 -m http.server 8000
```

## Views

- **Pivot table**: any field as rows and columns. Values can be total, count, unique payees, mean, median, percentiles, min, max or standard deviation. Shows values, % of row, column or total, or change from the previous column. Has heat-map shading, sorting and CSV copy.
- **Distribution**: histogram (linear or log scale) with percentile markers, a percentile table and an amount-to-percentile lookup.
- **Compare groups**: box plots by specialty, year, profession, amount band and more.
- **Trends**: one line per group across years, as actual values or indexed to the first year.
- **Records**: a sortable list with each payee's percentile within their specialty and year, and the source PDF page.
- **Payee history**: one practitioner or organization across all years.
- **About the data**: how each year reconciles with its printed total.

All views share one set of filters: fiscal year, category, profession, specialty, specialty basis, organization type, name and amount range.

## Data notes

- These are gross payments, not income.
- Only the 2025/26 schedule lists profession and specialty. For earlier years, specialty is inferred by matching the payee's exact name to the 2025/26 list. Practitioners who left before 2025/26 show as "Unknown".
- Payees are linked across years by name only, so two people with the same name are merged into one.
- Organization types come from keywords in the organization's name.
- Each year's extracted rows add up to its printed "Total Expenditures", except in years where the published schedule itself doesn't add up. The biggest gap is 2023/24, where the listed rows come to about $125M less than the printed total. See the "About the data" tab.

## Rebuilding `data.json`

Put the Blue Book PDFs in a folder (for example `pdfs/`), then:

```
pip install pdfplumber
python3 scripts/parse.py pdfs parsed.json   # extracts every row and reconciles it with the printed totals
python3 scripts/build.py parsed.json data.json
```

`parse.py` caches the extracted words for each PDF in `.cache/`; set `BB_CACHE` to put the cache somewhere else.

Source: Medical Services Commission, Financial Statement — Unaudited Schedule of Payments by the Medical Services Plan, fiscal years ending March 31, 2012–2026.

© Bryan Chow 2026
