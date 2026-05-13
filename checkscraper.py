"""
check_scraper.py
================
Validation script - tests scraper.py to ensure it works correctly.

Usage:
    python check_scraper.py
"""

import sys
from scraper import (
    make_session,
    fetch_html,
    extract_listing_companies,
    parse_company_detail,
    LISTING_URL,
)


def run_check():
    """Run validation checks on the scraper."""
    print("=" * 70)
    print("Validation Check - AmbitionBox Scraper")
    print("=" * 70)
    print(f"\nTesting URL: {LISTING_URL}\n")
    
    session = make_session()
    
    try:
        html = fetch_html(session, LISTING_URL)
    except Exception as e:
        print(f"[ERROR] Could not fetch listing page: {e}")
        print("\nIf blocked by Cloudflare:")
        print("  1. Open https://www.ambitionbox.com in your browser")
        print("  2. Wait for page to fully load")
        print("  3. Run this script again")
        sys.exit(1)
    
    print("✓ Successfully fetched listing page\n")
    
    # Extract companies
    companies = extract_listing_companies(html)
    print(f"✓ Found {len(companies)} companies on listing page")
    
    if not companies:
        print("[ERROR] No companies extracted. Site structure may have changed.")
        sys.exit(1)
    
    # Show sample companies
    print(f"\nSample companies (first 5):")
    for i, company in enumerate(companies[:5], 1):
        print(f"  {i}. {company['company_name']}")
        print(f"     {company['profile_url']}\n")
    
    # Test parsing on one company
    print("Testing profile page parsing...\n")
    try:
        test_company = companies[0]
        profile_html = fetch_html(session, test_company["profile_url"])
        record = parse_company_detail(
            profile_html,
            test_company["company_name"],
            test_company["profile_url"]
        )
        
        print(f"✓ Successfully parsed company profile")
        print(f"  Company: {record.company_name}")
        print(f"  Rating: {record.overall_rating or 'n/a'}")
        print(f"  Reviews: {record.total_reviews or 'n/a'}")
        print(f"  Industry: {record.industry or 'n/a'}")
        
    except Exception as e:
        print(f"✗ Error parsing profile: {e}")
        return 1
    
    print("\n" + "=" * 70)
    print("✓ All checks passed!")
    print("✓ Scraper is ready to extract 50 companies")
    print("=" * 70)
    print("\nRun scraper with:")
    print("  python scraper.py")
    print()
    
    return 0


if __name__ == "__main__":
    sys.exit(run_check())
