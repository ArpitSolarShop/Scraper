"""
High-Throughput Google Maps Feed Click-Through Phone Scraper
============================================================
Iterates through Google Maps search feeds across Varanasi accommodation zones.
Clicks each place card directly to open the detail panel and extract:
- Verified Contact Phone Number (`button[data-item-id^="phone:tel:"]`)
- Full Street Address / Location (`button[data-item-id="address"]`)
- Guest Rating & Category

Only records with a non-empty, verified contact phone number are saved.
"""

import os
import re
import sys
import time
import argparse
import pandas as pd
from playwright.sync_api import sync_playwright

SEARCH_QUERIES = [
    # Worker A queries (0 to 14): Ghats, Temple Corridors, Central Varanasi
    "hotels in Assi Ghat Varanasi",
    "hotels in Dashashwamedh Varanasi",
    "hotels in Godowlia Varanasi",
    "hotels near Kashi Vishwanath Varanasi",
    "guest houses near Ghats Varanasi",
    "hotels in Chowk Varanasi",
    "hotels in Shivala Varanasi",
    "hotels in Lanka Varanasi",
    "hotels in Bhelupur Varanasi",
    "hotels in Luxa Varanasi",
    "hotels in Chetganj Varanasi",
    "homestays in Varanasi",
    "guest houses in Assi Varanasi",
    "dharamshala in Varanasi",
    "hostels in Varanasi",

    # Worker B queries (15 to 29): Transit Hubs, Cantt, Sarnath, Northern/Outer Corridors
    "hotels in Cantonment Varanasi",
    "hotels near Varanasi Junction railway station",
    "hotels near Banaras railway station Manduadih",
    "hotels in Sigra Varanasi",
    "hotels in Maldahiya Varanasi",
    "hotels in Lahurabir Varanasi",
    "hotels in Sarnath Varanasi",
    "hotels near Varanasi Airport Babatpur",
    "hotels in Pandeypur Varanasi",
    "hotels in Orderly Bazar Varanasi",
    "hotels in Shivpur Varanasi",
    "hotels in Rohaniya Varanasi",
    "resorts in Varanasi",
    "boutique hotels in Varanasi",
    "hotels in Ramnagar Varanasi"
]

COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]


def clean_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip()
    # Remove unwanted leading text like 'phone:tel:'
    phone = phone.replace("phone:tel:", "").strip()
    # Normalize phone: keep digits and plus
    digits = re.sub(r'[^\d+]', '', phone)
    if len(digits) >= 8:
        return digits
    return ""


def clean_address(addr_raw):
    if not addr_raw:
        return ""
    addr = str(addr_raw).strip()
    # Remove icon artifacts like \ue0c8
    addr = re.sub(r'[\ue000-\uf8ff]', '', addr).strip()
    # Remove leading 'Address: ' if present
    addr = re.sub(r'^Address:\s*', '', addr).strip()
    return addr


def extract_pincode(addr):
    match = re.search(r'\b(22\d{4})\b', addr)
    return match.group(1) if match else ""


def run_scraper(start_idx=0, end_idx=None, scrolls=6, max_clicks_per_query=45, output_file="hotels_with_phones.csv"):
    if end_idx is None or end_idx > len(SEARCH_QUERIES):
        end_idx = len(SEARCH_QUERIES)

    queries = SEARCH_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  GOOGLE MAPS PHONE SCRAPER (Worker {start_idx}-{end_idx})", flush=True)
    print(f"  Target output: {output_file}", flush=True)
    print(f"  Total queries: {len(queries)}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    seen_names = set()

    if os.path.exists(output_file):
        try:
            prev_df = pd.read_csv(output_file)
            for _, r in prev_df.iterrows():
                p = clean_phone(r.get("Contact Number", ""))
                n = str(r.get("Hotel Name", "")).lower().strip()
                if p: seen_phones.add(p)
                if n: seen_names.add(n)
            print(f"Resuming with {len(prev_df)} existing records in {output_file}", flush=True)
        except Exception:
            pass

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 900},
            locale="en-IN"
        )
        page = context.new_page()

        total_extracted = 0

        for q_idx, query in enumerate(queries, 1):
            print(f"\n[{q_idx}/{len(queries)}] Searching: '{query}'", flush=True)
            search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(3)

                # Scroll the feed
                feed = page.locator('div[role="feed"]')
                if feed.count() > 0:
                    for s in range(scrolls):
                        feed.evaluate('el => el.scrollBy(0, 1800)')
                        time.sleep(1.2)

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Feed loaded with {link_count} place cards. Clicking cards for contact details...", flush=True)

                query_saved = 0
                to_process = min(link_count, max_clicks_per_query)

                for i in range(to_process):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()

                        if not name or len(name) < 3:
                            continue

                        # Filter non-accommodations
                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir", "sweet shop"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "residency", "stay", "guest", "resort", "lodge"]):
                            continue

                        # Click card to open detail panel
                        link.click(timeout=3000)
                        time.sleep(1.2)

                        # Extract phone
                        phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                        phone = ""
                        if phone_btn.count() > 0:
                            phone = phone_btn.first.get_attribute("data-item-id") or ""
                            phone = clean_phone(phone)
                        else:
                            # Fallback check aria-label on buttons
                            p_btns = page.locator('button[aria-label*="Phone:" i], button[aria-label*="phone" i]')
                            if p_btns.count() > 0:
                                phone = clean_phone(p_btns.first.get_attribute("aria-label") or "")

                        # STRICT CONSTRAINT: Ignore if no contact phone number
                        if not phone or len(phone) < 8:
                            continue

                        if phone in seen_phones:
                            continue

                        # Extract Address / Location
                        addr_btn = page.locator('button[data-item-id="address"]')
                        addr = ""
                        if addr_btn.count() > 0:
                            addr = clean_address(addr_btn.first.inner_text())
                        if not addr:
                            # Fallback aria-label
                            a_btns = page.locator('button[aria-label*="Address:" i]')
                            if a_btns.count() > 0:
                                addr = clean_address(a_btns.first.get_attribute("aria-label") or "")
                        if not addr:
                            addr = f"{query.replace('hotels in ', '').replace('hotels near ', '').title()}, Varanasi"

                        pincode = extract_pincode(addr)

                        # Extract Rating
                        rating = ""
                        rating_match = re.search(r'\b([1-5]\.\d)\b', link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]').inner_text() if link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]').count() > 0 else "")
                        if rating_match:
                            rating = rating_match.group(1)

                        # Extract Category
                        category = "Hotel"
                        lower_name = name.lower()
                        if "resort" in lower_name: category = "Resort"
                        elif "guest house" in lower_name: category = "Guest House"
                        elif "hostel" in lower_name: category = "Hostel"
                        elif "homestay" in lower_name: category = "Homestay"
                        elif "dharamshala" in lower_name or "ashram" in lower_name: category = "Dharamshala"
                        elif "lodge" in lower_name: category = "Lodge"
                        elif "palace" in lower_name or "haveli" in lower_name: category = "Heritage Hotel"
                        elif "villa" in lower_name: category = "Villa"
                        elif "apartment" in lower_name: category = "Service Apartment"

                        # Price
                        price = ""
                        price_match = re.search(r'(₹[\d,]+)', link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]').inner_text() if link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]').count() > 0 else "")
                        if price_match:
                            price = price_match.group(1)

                        row = {
                            "Hotel Name": name,
                            "Contact Number": phone,
                            "Location": addr,
                            "Pin Code": pincode,
                            "Category": category,
                            "Rating": rating,
                            "Price Range": price,
                            "Source": "Google Maps (Verified Details)"
                        }

                        # Save record immediately
                        row_df = pd.DataFrame([row])[COLS]
                        if not os.path.exists(output_file):
                            row_df.to_csv(output_file, index=False)
                        else:
                            row_df.to_csv(output_file, mode="a", header=False, index=False)

                        seen_phones.add(phone)
                        seen_names.add(name.lower())
                        query_saved += 1
                        total_extracted += 1

                        print(f"    [+] Saved ({total_extracted}): {name[:30]} | {phone} | {addr[:35]}...", flush=True)

                    except Exception as e:
                        continue

                print(f"  --> Extracted {query_saved} verified hotels with phones for '{query}'", flush=True)

            except Exception as e:
                print(f"  Error loading query '{query}': {e}", flush=True)
                continue

            time.sleep(1.5)

        browser.close()

    print("\n" + "=" * 65, flush=True)
    print(f"  WORKER FINISHED! Total extracted: {total_extracted}", flush=True)
    print("=" * 65, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--scrolls", type=int, default=6)
    parser.add_argument("--max-clicks", type=int, default=45)
    parser.add_argument("--output", type=str, default="hotels_with_phones.csv")
    args = parser.parse_args()

    run_scraper(
        start_idx=args.start,
        end_idx=args.end,
        scrolls=args.scrolls,
        max_clicks_per_query=args.max_clicks,
        output_file=args.output
    )
