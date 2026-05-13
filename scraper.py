"""
AmbitionBox Company Scraper - scraper.py
=========================================
Extracts 50 companies from ambitionbox.com using requests and BeautifulSoup.
Demonstrates professional web scraping with error handling.

Usage:
    pip install requests beautifulsoup4
    python scraper.py
"""

from __future__ import annotations

import csv
import re
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

# Optional pandas support: use for faster CSV write if installed
try:
    import pandas as pd
    _HAS_PANDAS = True
except Exception:  # pragma: no cover - optional dependency
    pd = None
    _HAS_PANDAS = False

# Configuration
BASE_URL = "https://www.ambitionbox.com"
LISTING_URL = f"{BASE_URL}/list-of-companies"
OUTPUT_PATH = Path("output") / "ambitionbox_companies.csv"
TARGET_COMPANIES = 50

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class CompanyRecord:
    """Data class for company information."""
    
    company_name: str = ""
    profile_url: str = ""
    overall_rating: str = ""
    total_reviews: str = ""
    industry: str = ""
    company_description: str = ""


def make_session() -> requests.Session:
    """Create and return a requests Session with appropriate headers."""
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


def fetch_html(session: requests.Session, url: str, retries: int = 3) -> str:
    """
    Fetch HTML from a URL with retry logic.
    
    Args:
        session: requests.Session object
        url: URL to fetch
        retries: Number of retries on failure
        
    Returns:
        HTML content as string
        
    Raises:
        RuntimeError: If all retries fail
    """
    last_error: Optional[Exception] = None
    
    for attempt in range(retries):
        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding
            return response.text
        except Exception as exc:
            last_error = exc
            if attempt + 1 < retries:
                wait = 2 + attempt
                print(f"  Retry {attempt + 1}/{retries}...", flush=True)
                time.sleep(wait)
    
    raise RuntimeError(f"Failed to fetch {url}") from last_error


def normalize_text(value: str) -> str:
    """Normalize whitespace in text."""
    return re.sub(r"\s+", " ", value or "").strip()


def extract_company_name_from_url(url: str) -> str:
    """Extract company name from URL like /reviews/tcs-reviews."""
    parsed = urlparse(url)
    path_parts = parsed.path.split('/')
    if path_parts and path_parts[-1]:
        # Extract the slug and remove '-reviews' suffix
        slug = path_parts[-1].replace('-reviews', '')
        # Convert to title case
        return ' '.join(word.capitalize() for word in slug.split('-'))
    return ""


def extract_listing_companies(html: str) -> list[dict[str, str]]:
    """
    Extract company listings from ambitionbox listing page.
    Looks for /reviews/ pattern which is the main company review pages.
    
    Args:
        html: HTML content of listing page
        
    Returns:
        List of dicts with 'company_name' and 'profile_url' keys
    """
    soup = BeautifulSoup(html, "html.parser")
    companies: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    
    # Find all links
    for link in soup.find_all("a", href=True):
        href = link.get("href", "").strip()
        
        if not href or href.startswith(('#', 'javascript:', 'mailto:')):
            continue
        
        # Skip documents
        if any(ext in href.lower() for ext in ['.pdf', '.doc', '.xlsx', '.docx', '.jpg', '.png']):
            continue
        
        # Look for company review pages pattern: /reviews/company-name-reviews
        if "/reviews/" not in href.lower():
            continue
        
        # Skip non-company URLs
        if any(skip in href.lower() for skip in ['/company/', '/salary', '/interview', '/benefits', '/photos', '/jobs']):
            continue
        
        # Build absolute URL
        profile_url = urljoin(BASE_URL, href.split("?")[0])
        
        # Extract company name from URL
        company_name = extract_company_name_from_url(profile_url)
        
        # Validate
        if not company_name or len(company_name) < 2 or len(company_name) > 200:
            continue
        
        # Avoid duplicates
        if profile_url in seen_urls:
            continue
        
        seen_urls.add(profile_url)
        companies.append({
            "company_name": company_name,
            "profile_url": profile_url
        })
    
    return companies


def parse_company_detail(
    html: str,
    company_name: str,
    profile_url: str
) -> CompanyRecord:
    """
    Parse company information from profile page.
    
    Args:
        html: HTML content of company profile page
        company_name: Company name from listing
        profile_url: URL of the profile page
        
    Returns:
        CompanyRecord with extracted information
    """
    try:
        soup = BeautifulSoup(html, "html.parser")
        text = normalize_text(soup.get_text(" "))
    except Exception as exc:
        return CompanyRecord(
            company_name=company_name,
            profile_url=profile_url,
        )
    
    # Extract rating (usually shown as "X.X out of 5" or "X.X / 5")
    overall_rating = ""
    total_reviews = ""
    
    rating_patterns = [
        r"(\d+\.\d+|\d+)\s*(?:out of|/)\s*5",
        r"(\d+\.\d+|\d+)\s*rating",
    ]
    
    for pattern in rating_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            overall_rating = match.group(1)
            break
    
    # Extract review count (e.g., "1.2k reviews", "100 reviews")
    review_match = re.search(
        r"(\d+(?:\.\d+)?[kK]?)\s+(?:reviews?|ratings?)",
        text,
        re.IGNORECASE
    )
    if review_match:
        total_reviews = review_match.group(1)
    
    # Extract industry
    industry = ""
    industry_match = re.search(
        r"(?:industry|sector)\s*[:\-]?\s*([^\n]+?)(?:\n|$)",
        text,
        re.IGNORECASE
    )
    if industry_match:
        industry = normalize_text(industry_match.group(1))[:100]
    
    # Extract company description from meta or first paragraph
    company_description = ""
    
    # Try meta description first
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content"):
        company_description = normalize_text(meta_desc["content"])[:300]
    
    # Try to find description in page text
    if not company_description:
        desc_match = re.search(
            r"(?:about|overview)\s*[:\-]?\s*(.{50,300}?)(?:\.|$|\n\n)",
            text,
            re.IGNORECASE
        )
        if desc_match:
            company_description = normalize_text(desc_match.group(1))[:300]
    
    return CompanyRecord(
        company_name=company_name,
        profile_url=profile_url,
        overall_rating=overall_rating,
        total_reviews=total_reviews,
        industry=industry,
        company_description=company_description,
    )


def write_csv(rows: list[CompanyRecord], output_path: Path) -> None:
    """Write company records to CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(CompanyRecord()).keys())
    # Convert records to list of dicts
    dict_rows = [asdict(r) for r in rows]

    # If pandas is available, use it for a simpler, robust write
    if _HAS_PANDAS:
        try:
            df = pd.DataFrame(dict_rows)
            df.to_csv(output_path, index=False, encoding="utf-8")
            return
        except Exception:
            # Fall back to csv writer on any pandas failure
            pass

    # Fallback using standard csv module
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in dict_rows:
            writer.writerow(row)


def main() -> None:
    """Main scraper function - extracts 50 companies from AmbitionBox."""
    print("=" * 70)
    print("AmbitionBox Company Scraper (BeautifulSoup + Requests)")
    print("=" * 70)
    print(f"\nTarget: Extract {TARGET_COMPANIES} companies")
    print(f"Base URL: {LISTING_URL}\n")
    
    session = make_session()
    all_companies: list[dict[str, str]] = []
    
    # Scrape multiple pages if needed
    page_num = 1
    while len(all_companies) < TARGET_COMPANIES:
        page_url = LISTING_URL if page_num == 1 else f"{LISTING_URL}?page={page_num}"
        
        print(f"Fetching page {page_num}: {page_url}")
        
        try:
            html = fetch_html(session, page_url)
        except RuntimeError as exc:
            print(f"Error: {exc}")
            if page_num == 1:
                print("\nTip: If blocked by Cloudflare, open ambitionbox.com in your browser first")
            break
        
        page_companies = extract_listing_companies(html)
        print(f"  Found {len(page_companies)} companies on this page")
        
        if not page_companies:
            if page_num == 1:
                print("  No companies extracted. Site structure may have changed.")
            break
        
        all_companies.extend(page_companies)
        page_num += 1
        
        time.sleep(1.0)  # Polite delay
    
    # Limit to target
    companies_to_scrape = all_companies[:TARGET_COMPANIES]
    
    print(f"\nTotal companies found: {len(all_companies)}")
    print(f"Will scrape: {len(companies_to_scrape)} companies\n")
    
    if not companies_to_scrape:
        print("[ERROR] No companies to scrape")
        sys.exit(1)
    
    # Scrape company profiles
    print("Scraping company profiles...\n")
    rows: list[CompanyRecord] = []
    
    for idx, company in enumerate(companies_to_scrape, 1):
        try:
            profile_html = fetch_html(session, company["profile_url"])
            record = parse_company_detail(
                profile_html,
                company["company_name"],
                company["profile_url"]
            )
            rows.append(record)
            
            rating = record.overall_rating or "n/a"
            reviews = record.total_reviews or "n/a"
            company_name = company["company_name"][:45]
            print(f"  [{idx:2d}] {company_name:45s} | Rating: {rating:5s} | Reviews: {reviews:8s}")
            
        except Exception as exc:
            print(f"  [{idx:2d}] Error: {company['company_name'][:40]} - {exc}")
            rows.append(CompanyRecord(
                company_name=company["company_name"],
                profile_url=company["profile_url"],
            ))
        
        time.sleep(0.8)  # Polite delay between requests
    
    # Save to CSV
    write_csv(rows, OUTPUT_PATH)
    
    filled = sum(1 for r in rows if r.overall_rating)
    print(f"\n{'='*70}")
    print(f"✓ Done! Extracted {len(rows)} company records")
    print(f"✓ Saved to: {OUTPUT_PATH}")
    print(f"✓ Records with ratings: {filled}/{len(rows)}")
    print(f"{'='*70}")


if __name__ == "__main__":
    main()
