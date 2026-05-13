"""Professional web scraping assignment using requests and BeautifulSoup.

This script fetches a web page, extracts a few useful pieces of information,
and prints a clean report to the console.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


@dataclass
class PageReport:
    """Structured result for a scraped page."""

    url: str
    title: str
    headings: List[str]
    links: List[str]
    paragraph_count: int


def fetch_html(url: str, timeout: int = 15) -> str:
    """Download HTML content from a URL."""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.text


def parse_page(html: str, base_url: str) -> PageReport:
    """Extract key information from the page HTML."""

    soup = BeautifulSoup(html, "html.parser")

    title = soup.title.get_text(strip=True) if soup.title else "No title found"
    headings = [
        heading.get_text(" ", strip=True)
        for heading in soup.find_all(["h1", "h2", "h3"])
        if heading.get_text(strip=True)
    ]
    links = []
    for anchor in soup.find_all("a", href=True):
        absolute_url = urljoin(base_url, anchor["href"])
        if absolute_url not in links:
            links.append(absolute_url)

    paragraph_count = len(soup.find_all("p"))

    return PageReport(
        url=base_url,
        title=title,
        headings=headings,
        links=links,
        paragraph_count=paragraph_count,
    )


def print_report(report: PageReport, max_links: int = 10) -> None:
    """Print a clean, human-readable summary."""

    print("=" * 72)
    print("WEB SCRAPING REPORT")
    print("=" * 72)
    print(f"URL: {report.url}")
    print(f"Title: {report.title}")
    print(f"Paragraphs: {report.paragraph_count}")

    print("\nHeadings")
    print("-" * 72)
    if report.headings:
        for index, heading in enumerate(report.headings, start=1):
            print(f"{index}. {heading}")
    else:
        print("No headings found.")

    print("\nLinks")
    print("-" * 72)
    if report.links:
        for index, link in enumerate(report.links[:max_links], start=1):
            print(f"{index}. {link}")
        remaining = len(report.links) - max_links
        if remaining > 0:
            print(f"... and {remaining} more link(s)")
    else:
        print("No links found.")


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line parser."""

    parser = argparse.ArgumentParser(
        description="Scrape a web page using requests and BeautifulSoup."
    )
    parser.add_argument(
        "url",
        help="The web page URL to analyze, for example https://example.com",
    )
    parser.add_argument(
        "--max-links",
        type=int,
        default=10,
        help="Maximum number of links to display in the report.",
    )
    return parser


def main() -> int:
    """Program entry point."""

    parser = build_parser()
    args = parser.parse_args()

    try:
        html = fetch_html(args.url)
        report = parse_page(html, args.url)
        print_report(report, max_links=args.max_links)
        return 0
    except requests.RequestException as exc:
        print(f"Error fetching page: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
