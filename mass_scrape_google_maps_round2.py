"""
Google Maps Scraper - Round 2 (Pushing to 1000+ Hotels)
======================================================
Targets additional micro-localities, ghats, twin city hubs (Mughalsarai / DDU),
and specialty stays (villas, B&B, heritage, dharamshala) across Varanasi.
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

ROUND2_QUERIES = [
    # Skipped from previous run
    ("hotels in Godowlia Varanasi", "Godowlia, Varanasi"),
    ("hotels in Rohaniya Varanasi", "Rohaniya, Varanasi"),
    ("hotels in Sarnath Varanasi", "Sarnath, Varanasi"),
    ("hotels near Varanasi Airport Babatpur", "Babatpur / Airport, Varanasi"),
    ("hostels in Varanasi", "Varanasi"),
    ("hotels in Lanka Varanasi", "Lanka, Varanasi"),
    ("lodges in Varanasi", "Varanasi"),

    # Banaras & Kashi general names
    ("hotels in Kashi", "Kashi, Varanasi"),
    ("hotels in Banaras", "Banaras, Varanasi"),
    ("guest houses in Banaras", "Banaras, Varanasi"),
    ("homestays in Kashi", "Kashi, Varanasi"),

    # Specific Ghats & Temples
    ("hotels near Sankat Mochan Varanasi", "Sankat Mochan / Durgakund, Varanasi"),
    ("hotels in Tulsi Ghat Varanasi", "Tulsi Ghat, Varanasi"),
    ("hotels in Assi Varanasi", "Assi, Varanasi"),
    ("guest houses near Ghats Varanasi", "Ghats, Varanasi"),
    ("homestays near Kashi Vishwanath Varanasi", "Kashi Vishwanath Corridor, Varanasi"),
    ("dharamshala near Kashi Vishwanath Varanasi", "Kashi Vishwanath, Varanasi"),
    ("dharamshala near Varanasi Junction", "Cantt / Railway Station, Varanasi"),
    ("ashram near Assi Ghat Varanasi", "Assi Ghat, Varanasi"),

    # Southern Suburbs & Mughalsarai (Twin station)
    ("hotels in Sunderpur Varanasi", "Sunderpur, Varanasi"),
    ("hotels in Naria Varanasi", "Naria, Varanasi"),
    ("hotels in Manduadih Varanasi", "Manduadih, Varanasi"),
    ("hotels in Mughalsarai", "Mughalsarai / DDU Nagar, Varanasi"),
    ("hotels in Pt Deen Dayal Upadhyaya Nagar", "Pt Deen Dayal Upadhyaya Nagar, Varanasi"),

    # Northern & Outer Hubs
    ("hotels in Shivpurwa Varanasi", "Shivpurwa, Varanasi"),
    ("hotels in Chaukaghat Varanasi", "Chaukaghat, Varanasi"),
    ("hotels in Pandeypur Varanasi", "Pandeypur, Varanasi"),
    ("hotels in Orderly Bazar Varanasi", "Orderly Bazar, Varanasi"),
    ("hotels near Varanasi city railway station", "Varanasi City Station, Varanasi"),

    # Specialty Stays
    ("boutique hotels in Varanasi", "Varanasi"),
    ("heritage hotels in Varanasi", "Varanasi"),
    ("bed and breakfast in Varanasi", "Varanasi"),
    ("service apartments in Varanasi", "Varanasi"),
    ("resorts near Varanasi", "Varanasi"),
    ("villas in Varanasi", "Varanasi"),
]


def append_to_master(new_hotels):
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
            updated.to_csv(MASTER_CSV, index=False)
            print(f"  → Added {len(to_add)} NEW hotels. Master total: {len(updated)}", flush=True)
            return len(to_add)
        else:
            existing.to_csv(MASTER_CSV, index=False)
            return 0
    else:
        new_df[COLS].to_csv(MASTER_CSV, index=False)
        print(f"  → Created {MASTER_CSV} with {len(new_df)} hotels", flush=True)
        return len(new_df)


def run_round2(start_idx=0, end_idx=None, max_scrolls=12, output_file=None):
    if end_idx is None:
        end_idx = len(ROUND2_QUERIES)

    queries = ROUND2_QUERIES[start_idx:end_idx]
    target = output_file or MASTER_CSV

    print("=" * 65, flush=True)
    print(f"  ROUND 2 GOOGLE MAPS SCRAPER ({len(queries)} queries)", flush=True)
    print("=" * 65, flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
        page = context.new_page()

        for q_idx, (query, default_loc) in enumerate(queries):
            print(f"\n[{q_idx+1}/{len(queries)}] Query: '{query}'", flush=True)
            search_url = f"https://www.google.com/maps/search/{urllib.parse.quote_plus(query)}"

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
                        cat_match = re.search(r'([1-5]-star hotel|guest house|hostel|resort|homestay|dharamshala|lodge|villa|apartment)', card_text, re.IGNORECASE)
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

                added = append_to_master(query_hotels, target_file=target)
                print(f"  → Found {len(query_hotels)} listings (+{added} unique)", flush=True)

            except Exception as e:
                print(f"  Error on '{query}': {e}", flush=True)
                continue

            time.sleep(1.0)

        browser.close()


def append_to_master(new_hotels, target_file=MASTER_CSV):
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
            print(f"  → Added {len(to_add)} NEW hotels. Total in {target_file}: {len(updated)}", flush=True)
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
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--scrolls", type=int, default=11)
    parser.add_argument("--output", type=str, default=MASTER_CSV)
    args = parser.parse_args()

    run_round2(start_idx=args.start, end_idx=args.end, max_scrolls=args.scrolls, output_file=args.output)
