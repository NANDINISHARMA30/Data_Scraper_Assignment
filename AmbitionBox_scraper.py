"""
AmbitionBox Company Scraper
============================
Scrapes company data from ambitionbox.com/list-of-companies
across the first 5 pages (50 companies) and saves to CSV.

Usage:
    pip install cloudscraper beautifulsoup4
    python ambitionbox_scraper.py

Output:
    companies.csv
"""

from __future__ import annotations

import csv
import time
import random
import logging
from dataclasses import dataclass, fields, astuple
from typing import Optional

import cloudscraper
from bs4 import BeautifulSoup

# ── Configuration ──────────────────────────────────────────────────────────────

BASE_URL    = "https://www.ambitionbox.com"
LIST_URL    = "https://www.ambitionbox.com/list-of-companies?page={page}"
PAGES       = 5          # number of listing pages to scrape
OUTPUT_FILE = "companies.csv"
MIN_DELAY   = 2.0        # seconds between requests (be polite)
MAX_DELAY   = 4.0

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ── Data model ─────────────────────────────────────────────────────────────────

@dataclass
class Company:
    name:             str  = ""
    profile_url:      str  = ""
    overall_rating:   str  = ""
    total_reviews:    str  = ""
    industry:         str  = ""
    description:      str  = ""
    # Key sub-ratings
    salary_benefits:  str  = ""
    job_security:     str  = ""
    work_life_balance:str  = ""
    skill_development:str  = ""
    company_culture:  str  = ""
    work_satisfaction:str  = ""


# ── HTTP session ───────────────────────────────────────────────────────────────

def make_session() -> cloudscraper.CloudScraper:
    """Return a cloudscraper session that mimics a real browser."""
    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    scraper.headers.update({
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": BASE_URL,
    })
    return scraper


def get_soup(session: cloudscraper.CloudScraper, url: str) -> Optional[BeautifulSoup]:
    """Fetch a URL and return a BeautifulSoup object, or None on failure."""
    try:
        response = session.get(url, timeout=20)
        response.raise_for_status()
        return BeautifulSoup(response.text, "html.parser")
    except Exception as exc:
        log.warning("Failed to fetch %s — %s", url, exc)
        return None


def polite_delay() -> None:
    """Sleep a random amount between requests."""
    time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))


# ── Listing page ───────────────────────────────────────────────────────────────

def scrape_listing_page(session: cloudscraper.CloudScraper, page: int) -> list[tuple[str, str]]:
    """
    Return a list of (company_name, profile_url) tuples from one listing page.
    AmbitionBox renders company cards with data-* attributes or anchor tags —
    we try multiple selectors so the script survives minor HTML changes.
    """
    url  = LIST_URL.format(page=page)
    log  .info("Scraping listing page %d → %s", page, url)
    soup = get_soup(session, url)
    if soup is None:
        return []

    results: list[tuple[str, str]] = []

    # Selector 1 — company card links (most common structure)
    cards = soup.select("a.company-name, a[data-company-name], .companyCardWrapper a[href]")

    # Selector 2 — fallback: any anchor whose href contains /reviews
    if not cards:
        cards = [a for a in soup.find_all("a", href=True)
                 if "/reviews" in a["href"] and a.get_text(strip=True)]

    seen: set[str] = set()
    for anchor in cards:
        href = anchor.get("href", "")
        if not href:
            continue
        full_url = href if href.startswith("http") else BASE_URL + href
        name     = (
            anchor.get("data-company-name")
            or anchor.get_text(strip=True)
            or ""
        )
        if full_url not in seen and name:
            seen.add(full_url)
            results.append((name, full_url))

    log.info("  Found %d companies on page %d", len(results), page)
    return results


# ── Company profile page ───────────────────────────────────────────────────────

def _text(tag) -> str:
    """Safely get stripped text from a BS4 tag."""
    return tag.get_text(strip=True) if tag else ""


def scrape_company_profile(session: cloudscraper.CloudScraper,
                           name: str, url: str) -> Company:
    """
    Visit a company profile page and extract all required fields.
    Uses multiple CSS selector fallbacks to handle layout variation.
    """
    log.info("  Scraping profile: %s", name)
    company = Company(name=name, profile_url=url)

    soup = get_soup(session, url)
    if soup is None:
        return company

    # ── Company name (from page, more reliable than listing) ─────────────────
    for sel in ["h1.company-name", "h1[class*='name']", "h1"]:
        tag = soup.select_one(sel)
        if tag:
            company.name = _text(tag) or name
            break

    # ── Overall rating ────────────────────────────────────────────────────────
    for sel in [
        ".rating-heading",
        "span[class*='ratingText']",
        "div[class*='rating'] span:first-child",
        ".companyRatingWrapper span",
    ]:
        tag = soup.select_one(sel)
        if tag:
            company.overall_rating = _text(tag)
            break

    # ── Total reviews ─────────────────────────────────────────────────────────
    for sel in [
        "a[href*='/reviews'] span",
        "[class*='reviewCount']",
        "span[class*='review']",
    ]:
        tag = soup.select_one(sel)
        if tag:
            txt = _text(tag).replace("Reviews", "").replace("reviews", "").strip()
            if txt:
                company.total_reviews = txt
                break

    # ── Industry ──────────────────────────────────────────────────────────────
    for sel in [
        "a[href*='/companies-in-']",
        "span[class*='industry']",
        "[class*='industryName']",
        "a[class*='industry']",
    ]:
        tags = soup.select(sel)
        if tags:
            company.industry = ", ".join(_text(t) for t in tags if _text(t))
            break

    # ── Description / About ───────────────────────────────────────────────────
    for sel in [
        "p[class*='aboutDesc']",
        "[class*='description'] p",
        "div[class*='about'] p",
        "section[class*='about'] p",
    ]:
        tag = soup.select_one(sel)
        if tag:
            company.description = _text(tag)
            break

    # ── Sub-ratings ───────────────────────────────────────────────────────────
    # AmbitionBox shows key ratings as labelled items; we map labels → fields.
    label_to_field = {
        "salary": "salary_benefits",
        "job security": "job_security",
        "work-life": "work_life_balance",
        "skill": "skill_development",
        "culture": "company_culture",
        "work satisfaction": "work_satisfaction",
        "promotions": "skill_development",   # alternate label
    }

    # Try structured rating containers first
    rating_items = soup.select(
        "[class*='ratingItem'], [class*='ratingBreakdown'] li, "
        "[class*='subRating'], [class*='rating-breakdown'] .item"
    )

    for item in rating_items:
        label_tag = item.select_one("[class*='label'], [class*='name'], span:first-child")
        value_tag = item.select_one("[class*='value'], [class*='rating'], span:last-child")
        if not label_tag or not value_tag:
            continue
        label = _text(label_tag).lower()
        value = _text(value_tag)
        for keyword, field_name in label_to_field.items():
            if keyword in label:
                setattr(company, field_name, value)
                break

    return company


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    session = make_session()

    # Step 1 — collect company links from listing pages
    all_companies: list[tuple[str, str]] = []
    for page in range(1, PAGES + 1):
        entries = scrape_listing_page(session, page)
        all_companies.extend(entries)
        polite_delay()

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_companies: list[tuple[str, str]] = []
    for entry in all_companies:
        if entry[1] not in seen:
            seen.add(entry[1])
            unique_companies.append(entry)

    log.info("Total unique companies found: %d", len(unique_companies))

    # Step 2 — visit each profile page
    results: list[Company] = []
    for i, (name, url) in enumerate(unique_companies, start=1):
        log.info("[%d/%d] %s", i, len(unique_companies), name)
        company = scrape_company_profile(session, name, url)
        results.append(company)
        polite_delay()

    # Step 3 — write CSV
    column_names = [f.name for f in fields(Company)]
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(column_names)
        for company in results:
            writer.writerow(astuple(company))

    log.info("Saved %d companies to %s", len(results), OUTPUT_FILE)
    print(f"\n✅  Done! {len(results)} companies saved to '{OUTPUT_FILE}'")


if __name__ == "__main__":
    main()