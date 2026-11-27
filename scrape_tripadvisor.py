"""
TripAdvisor Hotel Scraper (Playwright)
======================================
Uses Playwright to scrape hotel listings from TripAdvisor
for Varanasi hotels — extracts names, locations, ratings,
and navigates to detail pages for phone numbers.

Usage:
  python scrape_tripadvisor.py
"""

import re
import time
import pandas as pd
from playwright.sync_api import sync_playwright


def scrape_tripadvisor(max_pages=3):
    """
    Scrape TripAdvisor's Varanasi hotel listing pages.
    TripAdvisor is heavily JavaScript-rendered, so Playwright is required.
    """
    hotels = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
            locale="en-US",
        )
        page = context.new_page()

        base_url = "https://www.tripadvisor.in/Hotels-g297691-Varanasi_Varanasi_District_Uttar_Pradesh-Hotels.html"

        for page_num in range(max_pages):
            if page_num == 0:
                url = base_url
            else:
                # TripAdvisor pagination: offset by 30 per page
                offset = page_num * 30
                url = base_url.replace("-Hotels.html", f"-oa{offset}-Hotels.html")

            print(f"\n[TripAdvisor] Page {page_num + 1}: {url}")

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(4)

                # Scroll to load lazy content
                for _ in range(3):
                    page.evaluate("window.scrollBy(0, 800)")
                    time.sleep(1)

                # Extract hotel cards — TripAdvisor uses various layouts
                # Try multiple selectors for compatibility
                cards = page.locator(
                    '[data-automation="hotel-card-title"], '
                    'div[data-automation*="hotel"], '
                    'div.listing_title, '
                    'span.listing_title a, '
                    'div[class*="property-card"]'
                )

                card_count = cards.count()
                print(f"  → Found {card_count} hotel cards")

                if card_count == 0:
                    # Fallback: try to get hotel names from any link
                    links = page.locator('a[href*="Hotel_Review"]')
                    link_count = links.count()
                    print(f"  → Fallback: Found {link_count} hotel links")

                    seen = set()
                    for i in range(min(link_count, 50)):
                        try:
                            link = links.nth(i)
                            name = link.inner_text().strip()
                            href = link.get_attribute("href") or ""

                            # Filter out non-hotel links
                            if not name or len(name) < 3 or len(name) > 100:
                                continue
                            if name.lower() in seen:
                                continue
                            if any(skip in name.lower() for skip in [
                                "review", "write", "see all", "show", "more",
                                "filter", "sort", "compare", "map"
                            ]):
                                continue

                            seen.add(name.lower())

                            hotels.append({
                                "Hotel Name": name,
                                "Contact Number": "N/A",
                                "Location": "Varanasi",
                                "Rating": "",
                                "Reviews": "",
                                "Source": "TripAdvisor",
                            })

                            print(f"    {len(hotels)}. {name}")

                        except Exception:
                            continue
                else:
                    for i in range(card_count):
                        try:
                            card = cards.nth(i)
                            name = card.inner_text().strip()

                            if not name or len(name) < 3:
                                continue

                            # Try to get rating from nearby elements
                            rating = ""
                            try:
                                parent = card.locator("xpath=ancestor::div[contains(@class,'card')]").first
                                rating_el = parent.locator('[class*="rating"], svg[aria-label*="bubbles"]')
                                if rating_el.count() > 0:
                                    rating_text = rating_el.first.get_attribute("aria-label") or ""
                                    rating_match = re.search(r'([\d.]+)', rating_text)
                                    if rating_match:
                                        rating = rating_match.group(1)
                            except Exception:
                                pass

                            hotels.append({
                                "Hotel Name": name,
                                "Contact Number": "N/A",
                                "Location": "Varanasi",
                                "Rating": rating,
                                "Reviews": "",
                                "Source": "TripAdvisor",
                            })

                            print(f"    {len(hotels)}. {name} ({rating})")

                        except Exception as e:
                            continue

            except Exception as e:
                print(f"  → ERROR: {e}")
                continue

        # Phase 2: Try to get phone numbers from detail pages
        print(f"\n[TripAdvisor] Enriching phone numbers for {len(hotels)} hotels...")
        enriched_count = 0

        for hotel in hotels[:30]:  # Limit to avoid getting blocked
            name = hotel["Hotel Name"]
            try:
                # Search for the hotel on TripAdvisor
                search_url = f"https://www.tripadvisor.in/Search?q={name.replace(' ', '+')}+Varanasi"
                page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
                time.sleep(2)

                # Click the first hotel result
                first_result = page.locator('a[href*="Hotel_Review"]').first
                if first_result.count() > 0:
                    first_result.click()
                    time.sleep(3)

                    # Look for phone number on the detail page
                    body_text = page.inner_text("body")
                    phone_patterns = [
                        r'\+91[\-\s]?\d{10}',
                        r'0542[\-\s]?\d{6,7}',
                        r'(?<!\d)\d{10}(?!\d)',
                    ]
                    for pat in phone_patterns:
                        match = re.search(pat, body_text)
                        if match:
                            hotel["Contact Number"] = match.group().strip()
                            enriched_count += 1
                            print(f"  ✓ {name}: {hotel['Contact Number']}")
                            break

            except Exception:
                pass

            time.sleep(1)

        print(f"  → Enriched {enriched_count} hotels with phone numbers")
        browser.close()

    return hotels


def main():
    print("=" * 60)
    print("  TRIPADVISOR HOTEL SCRAPER")
    print("  Using Playwright for JavaScript-heavy pages")
    print("=" * 60)

    hotels = scrape_tripadvisor(max_pages=2)

    if not hotels:
        print("\n✗ No hotels found. TripAdvisor may have changed its layout.")
        return

    df = pd.DataFrame(hotels)

    # Dedup
    df["_key"] = df["Hotel Name"].str.lower().str.strip()
    df = df.drop_duplicates(subset=["_key"], keep="first").drop(columns=["_key"])

    has_phone = (df["Contact Number"] != "N/A").sum()
    print(f"\n{'=' * 60}")
    print(f"  RESULTS: {len(df)} hotels, {has_phone} with phone numbers")
    print(f"{'=' * 60}")
    print(f"\n{df.to_string(index=False)}")

    # Append to master CSV
    append_to_master(df)


def append_to_master(new_df):
    """Append new hotels to hotels_master.csv, skipping duplicates."""
    import os
    from fuzzywuzzy import fuzz

    MASTER = "hotels_master.csv"
    COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

    col_map = {"Reviews": "Rating"}
    new_df = new_df.rename(columns=col_map)

    for col in COLS:
        if col not in new_df.columns:
            new_df[col] = ""

    if os.path.exists(MASTER):
        existing = pd.read_csv(MASTER)
        existing_names = existing["Hotel Name"].str.lower().str.strip().tolist()

        new_hotels = []
        for _, row in new_df.iterrows():
            name = str(row["Hotel Name"]).lower().strip()
            is_dup = any(fuzz.token_sort_ratio(name, en) >= 85 for en in existing_names)
            if not is_dup:
                new_hotels.append(row)

        if new_hotels:
            new_rows = pd.DataFrame(new_hotels)[COLS]
            combined = pd.concat([existing, new_rows], ignore_index=True)
            combined.to_csv(MASTER, index=False)
            print(f"\n✓ Added {len(new_hotels)} NEW hotels to {MASTER} (total: {len(combined)})")
        else:
            print(f"\n✓ No new hotels to add. {MASTER} already has all {len(existing)} hotels.")
    else:
        new_df[COLS].to_csv(MASTER, index=False)
        print(f"\n✓ Created {MASTER} with {len(new_df)} hotels")


if __name__ == "__main__":
    main()

