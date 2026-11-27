"""
Google Maps Hotel Scraper (Playwright)
======================================
Uses Playwright to search Google Maps for "hotels in Varanasi"
and extract hotel names, phone numbers, addresses, and ratings.

Usage:
  python scrape_google_maps.py

Note: This is for personal/research use. For production,
consider the Google Places API instead.
"""

import re
import time
import pandas as pd
from playwright.sync_api import sync_playwright


def scrape_google_maps(max_scrolls=15):
    """
    Open Google Maps, search for hotels in Varanasi,
    scroll through the results panel, and extract hotel data.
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

        print("[Google Maps] Navigating to Google Maps...")
        page.goto("https://www.google.com/maps", wait_until="networkidle", timeout=30000)
        time.sleep(2)

        # Search for hotels
        print("[Google Maps] Searching: hotels in Varanasi...")
        search_box = page.locator('input#searchboxinput')
        search_box.fill("hotels in Varanasi")
        search_box.press("Enter")
        time.sleep(5)  # Wait for results to load

        # Scroll through results panel to load more
        print(f"[Google Maps] Scrolling to load results ({max_scrolls} scrolls)...")
        results_panel = page.locator('div[role="feed"]')

        if results_panel.count() == 0:
            # Try alternative selector
            results_panel = page.locator('div[aria-label*="Results"]')

        for scroll_i in range(max_scrolls):
            try:
                results_panel.evaluate("el => el.scrollTop = el.scrollHeight")
                time.sleep(1.5)
            except Exception:
                break

        # Extract hotel listings
        print("[Google Maps] Extracting hotel data...")

        # Google Maps listings are in <a> elements with data-item-id
        listings = page.locator('a[href*="/maps/place/"]')
        count = listings.count()
        print(f"  → Found {count} listing links")

        seen_names = set()

        for i in range(min(count, 100)):  # cap at 100
            try:
                listing = listings.nth(i)
                aria_label = listing.get_attribute("aria-label") or ""

                if not aria_label or aria_label.lower() in seen_names:
                    continue
                seen_names.add(aria_label.lower())

                # Click into the listing to get details
                listing.click()
                time.sleep(2)

                # Extract details from the detail panel
                name = aria_label.strip()

                # Phone number
                phone = "N/A"
                phone_el = page.locator('button[data-tooltip="Copy phone number"]')
                if phone_el.count() > 0:
                    phone_text = phone_el.first.get_attribute("aria-label") or ""
                    phone_match = re.search(r'[\d\-\+\s\(\)]{10,}', phone_text)
                    if phone_match:
                        phone = phone_match.group().strip()

                # Alternative: try the phone icon row
                if phone == "N/A":
                    phone_rows = page.locator('[data-item-id*="phone"]')
                    if phone_rows.count() > 0:
                        phone_text = phone_rows.first.inner_text()
                        phone_match = re.search(r'[\d\-\+\s\(\)]{10,}', phone_text)
                        if phone_match:
                            phone = phone_match.group().strip()

                # Address
                address = "Varanasi"
                addr_el = page.locator('button[data-tooltip="Copy address"]')
                if addr_el.count() > 0:
                    address = addr_el.first.get_attribute("aria-label") or "Varanasi"
                    address = address.replace("Address: ", "").strip()

                # Rating
                rating = ""
                rating_el = page.locator('div.F7nice span[aria-hidden="true"]')
                if rating_el.count() > 0:
                    rating = rating_el.first.inner_text().strip()

                # Reviews count
                reviews = ""
                review_el = page.locator('span[aria-label*="reviews"]')
                if review_el.count() > 0:
                    reviews_text = review_el.first.get_attribute("aria-label") or ""
                    reviews_match = re.search(r'([\d,]+)\s*reviews', reviews_text)
                    if reviews_match:
                        reviews = reviews_match.group(1)

                hotels.append({
                    "Hotel Name": name,
                    "Contact Number": phone,
                    "Location": address,
                    "Rating": rating,
                    "Reviews": reviews,
                    "Source": "Google Maps",
                })

                print(f"  [{i+1}/{count}] {name} | {phone} | {rating}★")

                # Go back to results
                page.keyboard.press("Escape")
                time.sleep(1)

            except Exception as e:
                print(f"  [{i+1}] Error: {e}")
                continue

        browser.close()

    return hotels


def main():
    print("=" * 60)
    print("  GOOGLE MAPS HOTEL SCRAPER")
    print("  Using Playwright to search Google Maps")
    print("=" * 60)

    hotels = scrape_google_maps(max_scrolls=10)

    if not hotels:
        print("\n✗ No hotels found. Google Maps may have changed its layout.")
        return

    df = pd.DataFrame(hotels)

    # Dedup
    df["_key"] = df["Hotel Name"].str.lower().str.strip()
    df = df.drop_duplicates(subset=["_key"], keep="first").drop(columns=["_key"])

    has_phone = (df["Contact Number"] != "N/A").sum()
    print(f"\n{'=' * 60}")
    print(f"  RESULTS: {len(df)} hotels, {has_phone} with phone numbers")
    print(f"{'=' * 60}")
    print(f"\n{df.head(20).to_string(index=False)}")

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

