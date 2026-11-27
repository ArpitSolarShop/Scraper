"""
Mass Google Maps Hotel Scraper for Varanasi (Playwright)
========================================================
Automates Google Maps across 35+ granular micro-locations, ghats,
transit hubs, and accommodation categories across Varanasi.
Extracts: Hotel Name, Star Rating, Category, Price Range, Location,
and deduplicates against hotels_master.csv in real time.

Usage:
  ./venv/bin/python mass_scrape_google_maps.py
"""

import os
import re
import time
import urllib.parse
import pandas as pd
from playwright.sync_api import sync_playwright
from fuzzywuzzy import fuzz

MASTER_CSV = "hotels_master.csv"
COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

SEARCH_QUERIES = [
    # Prominent Ghats & Riverfront
    ("hotels in Assi Ghat Varanasi", "Assi Ghat, Varanasi"),
    ("hotels in Dashashwamedh Ghat Varanasi", "Dashashwamedh Ghat, Varanasi"),
    ("hotels near Kashi Vishwanath temple Varanasi", "Kashi Vishwanath Corridor, Varanasi"),
    ("hotels in Godowlia Varanasi", "Godowlia, Varanasi"),
    ("hotels in Chowk Varanasi", "Chowk, Varanasi"),
    ("hotels in Manikarnika Varanasi", "Manikarnika, Varanasi"),
    ("hotels in Shivala Varanasi", "Shivala, Varanasi"),
    ("hotels in Sonarpura Varanasi", "Sonarpura, Varanasi"),
    ("hotels in Kedar Ghat Varanasi", "Kedar Ghat, Varanasi"),
    ("hotels in Harishchandra Ghat Varanasi", "Harishchandra Ghat, Varanasi"),
    ("hotels in Panchganga Ghat Varanasi", "Panchganga Ghat, Varanasi"),
    ("hotels in Rajghat Varanasi", "Rajghat, Varanasi"),

    # Central & Transit Nodes
    ("hotels in Cantt Varanasi", "Cantonment, Varanasi"),
    ("hotels in Cantonment Varanasi", "Cantonment, Varanasi"),
    ("hotels near Varanasi Junction railway station", "Varanasi Junction / Cantt, Varanasi"),
    ("hotels near Banaras railway station Manduadih", "Manduadih / Banaras Station, Varanasi"),
    ("hotels in Sigra Varanasi", "Sigra, Varanasi"),
    ("hotels in Mahmoorganj Varanasi", "Mahmoorganj, Varanasi"),
    ("hotels in Rathyatra Varanasi", "Rathyatra, Varanasi"),
    ("hotels in Maldahiya Varanasi", "Maldahiya, Varanasi"),
    ("hotels in Lahurabir Varanasi", "Lahurabir, Varanasi"),
    ("hotels in Chetganj Varanasi", "Chetganj, Varanasi"),

    # Southern & University Area
    ("hotels in Lanka Varanasi", "Lanka, Varanasi"),
    ("hotels near BHU Varanasi", "BHU / Lanka, Varanasi"),
    ("hotels in Bhelupur Varanasi", "Bhelupur, Varanasi"),
    ("hotels in Durgakund Varanasi", "Durgakund, Varanasi"),
    ("hotels in Ramnagar Varanasi", "Ramnagar, Varanasi"),
    ("hotels in Rohaniya Varanasi", "Rohaniya, Varanasi"),

    # Northern & Heritage Suburbs
    ("hotels in Sarnath Varanasi", "Sarnath, Varanasi"),
    ("hotels in Shivpur Varanasi", "Shivpur, Varanasi"),
    ("hotels in Orderly Bazar Varanasi", "Orderly Bazar, Varanasi"),
    ("hotels in Nadesar Varanasi", "Nadesar, Varanasi"),
    ("hotels in Pandeypur Varanasi", "Pandeypur, Varanasi"),
    ("hotels near Varanasi Airport Babatpur", "Babatpur / Airport, Varanasi"),

    # Categories & Alternative Stays
    ("guest houses in Varanasi", "Varanasi"),
    ("guest house near Assi Ghat Varanasi", "Assi Ghat, Varanasi"),
    ("homestays in Varanasi", "Varanasi"),
    ("homestay near Ghats Varanasi", "Ghats, Varanasi"),
    ("dharamshala in Varanasi", "Varanasi"),
    ("dharamshala in Godowlia Varanasi", "Godowlia, Varanasi"),
    ("ashrams in Varanasi", "Varanasi"),
    ("hostels in Varanasi", "Varanasi"),
    ("budget hotels in Varanasi", "Varanasi"),
    ("luxury 5 star hotels in Varanasi", "Varanasi"),
    ("resorts in Varanasi", "Varanasi"),
    ("lodges in Varanasi", "Varanasi"),
]


def append_to_master(new_hotels):
    """Safely append new hotels into hotels_master.csv with fuzzy dedup."""
    if not new_hotels:
        return 0

    new_df = pd.DataFrame(new_hotels)
    for col in COLS:
        if col not in new_df.columns:
            new_df[col] = ""

    if os.path.exists(MASTER_CSV):
        existing = pd.read_csv(MASTER_CSV)
        for col in COLS:
            if col not in existing.columns:
                existing[col] = ""

        existing_names = existing["Hotel Name"].astype(str).str.lower().str.strip().tolist()
        to_add = []

        for _, row in new_df.iterrows():
            name = str(row["Hotel Name"]).lower().strip()
            # fuzzy check
            match_idx = -1
            for idx, en in enumerate(existing_names):
                if fuzz.token_sort_ratio(name, en) >= 85:
                    match_idx = idx
                    break

            if match_idx >= 0:
                # Merge fields if existing lacks them
                # Rating
                if not str(existing.at[match_idx, "Rating"]).strip() and str(row["Rating"]).strip():
                    existing.at[match_idx, "Rating"] = row["Rating"]
                # Price Range
                if not str(existing.at[match_idx, "Price Range"]).strip() and str(row["Price Range"]).strip():
                    existing.at[match_idx, "Price Range"] = row["Price Range"]
                # Category
                if (not str(existing.at[match_idx, "Category"]).strip() or existing.at[match_idx, "Category"] == "N/A") and str(row["Category"]).strip():
                    existing.at[match_idx, "Category"] = row["Category"]
            else:
                to_add.append(row)
                existing_names.append(name)

        if to_add:
            add_df = pd.DataFrame(to_add)[COLS]
            updated = pd.concat([existing, add_df], ignore_index=True)
            updated.to_csv(MASTER_CSV, index=False)
            print(f"  → Appended {len(to_add)} NEW hotels. Master total: {len(updated)}")
            return len(to_add)
        else:
            existing.to_csv(MASTER_CSV, index=False)
            return 0
    else:
        new_df[COLS].to_csv(MASTER_CSV, index=False)
        print(f"  → Created {MASTER_CSV} with {len(new_df)} hotels")
        return len(new_df)


def run_google_maps_mass_scraper(start_idx=0, end_idx=None, max_scrolls=12, target_file=MASTER_CSV):
    import argparse
    if end_idx is None:
        end_idx = len(SEARCH_QUERIES)

    queries_to_run = SEARCH_QUERIES[start_idx:end_idx]

    print("=" * 65, flush=True)
    print(f"  MASS GOOGLE MAPS HOTEL SCRAPER ({len(queries_to_run)} queries, range {start_idx}:{end_idx})", flush=True)
    print(f"  Target output: {target_file}", flush=True)
    print("=" * 65, flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
        page = context.new_page()

        total_scraped = 0
        total_queries = len(queries_to_run)

        for q_idx, (query, default_loc) in enumerate(queries_to_run):
            print(f"\n[{q_idx+1}/{total_queries}] Query: '{query}'", flush=True)
            encoded_query = urllib.parse.quote_plus(query)
            search_url = f"https://www.google.com/maps/search/{encoded_query}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(3)

                feed = page.locator('div[role="feed"]')
                if feed.count() == 0:
                    feed = page.locator('div[aria-label*="Results"]')

                if feed.count() > 0:
                    print(f"  Scrolling feed ({max_scrolls} scrolls)...", flush=True)
                    for s in range(max_scrolls):
                        try:
                            feed.evaluate("el => el.scrollTop = el.scrollHeight")
                            time.sleep(0.9)
                        except Exception:
                            break

                # Extract place listings
                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} place links on page", flush=True)

                query_hotels = []
                seen_in_query = set()

                for i in range(link_count):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()

                        if not name or len(name) < 3 or name.lower() in seen_in_query:
                            continue

                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir", "shop"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "residency", "stay", "guest"]):
                            continue

                        seen_in_query.add(name.lower())

                        parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = parent.inner_text() if parent.count() > 0 else ""

                        rating = ""
                        rating_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if rating_match:
                            rating = rating_match.group(1)

                        category = "Hotel"
                        cat_match = re.search(r'([1-5]-star hotel|guest house|hostel|resort|homestay|dharamshala|lodge)', card_text, re.IGNORECASE)
                        if cat_match:
                            category = cat_match.group(1).title()

                        price = ""
                        price_match = re.search(r'(₹[\d,]+)', card_text)
                        if price_match:
                            price = price_match.group(1)

                        query_hotels.append({
                            "Hotel Name": name,
                            "Contact Number": "N/A",
                            "Location": default_loc,
                            "Pin Code": "",
                            "Category": category,
                            "Rating": rating,
                            "Price Range": price,
                            "Source": "Google Maps"
                        })
                    except Exception:
                        continue

                new_added = append_to_master_custom(query_hotels, target_file)
                total_scraped += len(query_hotels)
                print(f"  → Found {len(query_hotels)} valid listings for '{query}' (+{new_added} unique)", flush=True)

            except Exception as e:
                print(f"  Error querying '{query}': {e}", flush=True)
                continue

            time.sleep(1.2)

        browser.close()

    print("\n" + "=" * 65, flush=True)
    print(f"  GOOGLE MAPS CRAWL CHUNK COMPLETE!", flush=True)
    print(f"  Total listings processed: {total_scraped}", flush=True)
    if os.path.exists(target_file):
        final_df = pd.read_csv(target_file)
        print(f"  Final count in {target_file}: {len(final_df)} hotels", flush=True)
    print("=" * 65, flush=True)


def append_to_master_custom(new_hotels, target_file):
    if not new_hotels:
        return 0

    new_df = pd.DataFrame(new_hotels)
    for col in COLS:
        if col not in new_df.columns:
            new_df[col] = ""

    if os.path.exists(target_file):
        existing = pd.read_csv(target_file)
        for col in COLS:
            if col not in existing.columns:
                existing[col] = ""

        existing_names = existing["Hotel Name"].astype(str).str.lower().str.strip().tolist()
        to_add = []

        for _, row in new_df.iterrows():
            name = str(row["Hotel Name"]).lower().strip()
            match_idx = -1
            for idx, en in enumerate(existing_names):
                if fuzz.token_sort_ratio(name, en) >= 85:
                    match_idx = idx
                    break

            if match_idx >= 0:
                if match_idx < len(existing):
                    if not str(existing.at[match_idx, "Rating"]).strip() and str(row["Rating"]).strip():
                        existing.at[match_idx, "Rating"] = row["Rating"]
                    if not str(existing.at[match_idx, "Price Range"]).strip() and str(row["Price Range"]).strip():
                        existing.at[match_idx, "Price Range"] = row["Price Range"]
                    if (not str(existing.at[match_idx, "Category"]).strip() or existing.at[match_idx, "Category"] == "N/A") and str(row["Category"]).strip():
                        existing.at[match_idx, "Category"] = row["Category"]
            else:
                to_add.append(row)
                existing_names.append(name)

        if to_add:
            add_df = pd.DataFrame(to_add)[COLS]
            updated = pd.concat([existing, add_df], ignore_index=True)
            updated.to_csv(target_file, index=False)
            print(f"  → Appended {len(to_add)} NEW hotels. Total in {target_file}: {len(updated)}", flush=True)
            return len(to_add)
        else:
            existing.to_csv(target_file, index=False)
            return 0
    else:
        new_df[COLS].to_csv(target_file, index=False)
        print(f"  → Created {target_file} with {len(new_df)} hotels", flush=True)
        return len(new_df)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=0, help="Start query index")
    parser.add_argument("--end", type=int, default=None, help="End query index")
    parser.add_argument("--scrolls", type=int, default=12, help="Scroll count per query")
    parser.add_argument("--output", type=str, default=MASTER_CSV, help="Target CSV file")
    args = parser.parse_args()

    run_google_maps_mass_scraper(
        start_idx=args.start,
        end_idx=args.end,
        max_scrolls=args.scrolls,
        target_file=args.output
    )
