# Monaco Business Directory

Monaco business directory.

## What this is

Python scraper that collects structured data from **Monaco Business Directory**. Pages are fetched, parsed, and written to a JSON/CSV dataset.

## Script

- `product_page.py` — entry point.

Run:

```bash
python product_page.py
```

You may need to `pip install` the libraries the script imports (requests / httpx / playwright / selenium / pandas / beautifulsoup4 — see the top of the script).

## Data

- `product_data.json` — scraped output (~0.0 MB).

## Status

Personal scraping project. Code is provided as-is.

## Notes

- This project was written for educational purposes.
- Respect the target site's `robots.txt` and terms of service before re-running.
