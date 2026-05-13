# BeautifulSoup and Requests Assignment

This assignment demonstrates how to fetch a web page with `requests` and parse it with `BeautifulSoup`.

## What it does

The script:

- downloads a page from a user-provided URL
- extracts the page title
- lists headings (`h1`, `h2`, `h3`)
- collects links and normalizes them to absolute URLs
- counts paragraph tags

## Files

- `main.py` - the scraper and command-line interface
- `requirements.txt` - Python dependencies

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py https://example.com
```

Optional:

```bash
python main.py https://example.com --max-links 5
```

## Notes

- The script includes basic error handling for network failures.
- It uses a browser-like User-Agent header to reduce the chance of being blocked by simple filters.
- Results are printed in a clean report format so it looks professional for submission.
