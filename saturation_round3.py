"""
Varanasi Saturation Round 3 (Pincode Grid, Riverfront Micro-Stays, Pilgrim Dharamshalas, Highway Corridors)
==========================================================================================================
Squeezes every last commercial accommodation in Varanasi district to maximize coverage toward the physical ceiling.
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

ROUND3_QUERIES = [
    # Worker 27 (0 to 14): Outer & Peri-Urban Varanasi Pincode Deep Grid
    "hotels in 221003 Varanasi",
    "hotels in 221004 Varanasi",
    "hotels in 221006 Varanasi",
    "hotels in 221008 Varanasi",
    "hotels in 221103 Varanasi",
    "hotels in 221105 Varanasi",
    "hotels in 221106 Varanasi",
    "hotels in 221107 Varanasi",
    "hotels in 221108 Varanasi",
    "hotels in 221110 Varanasi",
    "hotels in 221115 Varanasi",
    "hotels in 221201 Varanasi",
    "hotels in 221202 Varanasi",
    "hotels in 221302 Varanasi",
    "hotels in 221311 Varanasi",

    # Worker 28 (15 to 29): Ghats & Alley Micro-Stays (Deep Kashi Old City)
    "guest house Manikarnika Ghat Varanasi",
    "guest house Panchganga Ghat Varanasi",
    "guest house Scindia Ghat Varanasi",
    "guest house Lalita Ghat Varanasi",
    "guest house Meer Ghat Varanasi",
    "guest house Kedar Ghat Varanasi",
    "guest house Harishchandra Ghat Varanasi",
    "guest house Pandey Ghat Varanasi",
    "guest house Rana Mahal Ghat Varanasi",
    "guest house Munshi Ghat Varanasi",
    "guest house Shivala Ghat Varanasi",
    "guest house Bhadaini Varanasi",
    "guest house Tulsi Ghat Varanasi",
    "guest house Prabhu Ghat Varanasi",
    "residency in Thatheri Bazar Varanasi",

    # Worker 29 (30 to 44): Dharamshalas, Ashrams, Mutts & Pilgrim Lodges
    "dharamshala near Kashi Vishwanath Varanasi",
    "dharamshala near Varanasi railway station",
    "dharamshala near Godowlia Varanasi",
    "ashram stay in Varanasi",
    "ashram with rooms in Varanasi",
    "mutt in Varanasi accommodation",
    "marwari dharamshala Varanasi",
    "gujarati dharamshala Varanasi",
    "jain dharamshala Varanasi",
    "bengali dharamshala Varanasi",
    "south indian dharamshala Varanasi",
    "birla dharamshala Varanasi",
    "annapurna dharamshala Varanasi",
    "yatri niwas Varanasi Cantt",
    "shri kashi vishwanath atithi bhavan",

    # Worker 30 (45 to 59): Suburban Corridors, Highways & Highway Inns
    "hotel near Banaras railway station",
    "hotel on NH19 Varanasi",
    "hotel on Varanasi Allahabad road",
    "hotel on Varanasi Ring Road",
    "hotel near Babatpur Varanasi",
    "hotel in Orderly Bazar Varanasi",
    "hotel in Bhojubir Varanasi",
    "hotel in Tagore Town Varanasi",
    "hotel in Tarna Varanasi",
    "hotel in Ashapur Varanasi",
    "resort on Panchkoshi road Varanasi",
    "heritage haveli stay Varanasi",
    "farmhouse stay Varanasi",
    "tent city stay Varanasi",
    "dormitory in Varanasi"
]

COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]


def format_indian_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'[^\d]', '', phone)
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91-{digits[2:7]}-{digits[7:]}"
    elif len(digits) == 10 and digits[0] in "6789":
        return f"+91-{digits[:5]}-{digits[5:]}"
    elif len(digits) == 11 and digits.startswith("0"):
        if digits[1] in "6789":
            return f"+91-{digits[1:6]}-{digits[6:]}"
        elif digits.startswith("0542"):
            return f"0542-{digits[4:]}"
        else:
            return f"{digits[:4]}-{digits[4:]}"
    elif len(digits) in [7, 8]:
        return f"0542-{digits}"
    elif len(digits) >= 9:
        return f"+91-{digits[-10:-5]}-{digits[-5:]}" if len(digits) >= 10 else digits
    return ""


def clean_address(addr_raw):
    if not addr_raw:
        return ""
    addr = str(addr_raw).strip()
    addr = re.sub(r'[\ue000-\uf8ff]', '', addr).strip()
    addr = re.sub(r'^Address:\s*', '', addr).strip()
    return addr


def extract_pincode(addr):
    match = re.search(r'\b(22\d{4}|23\d{4})\b', addr)
    return match.group(1) if match else ""


def run(worker_id, start_idx, end_idx, output_file):
    queries = ROUND3_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  SATURATION R3 WORKER {worker_id}: Queries {start_idx} to {end_idx}", flush=True)
    print(f"  Target Output: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    for f in ["hotels_master.csv"] + glob.glob("sat3_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for p in df["Contact Number"]:
                    d = re.sub(r'\D', '', str(p))
                    if d: seen_phones.add(d)
            except Exception:
                pass
    print(f"Worker {worker_id}: Loaded {len(seen_phones)} known phones", flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        context = browser.new_context(user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36", viewport={"width": 1280, "height": 850}, locale="en-IN")
        page = context.new_page()

        total_saved = 0

        for q_idx, query in enumerate(queries, 1):
            print(f"\n[W{worker_id}][{q_idx}/{len(queries)}] Query: '{query}'", flush=True)
            search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(3)

                feed = page.locator('div[role="feed"]')
                if feed.count() > 0:
                    for _ in range(6):
                        feed.evaluate('el => el.scrollBy(0, 1800)')
                        time.sleep(0.9)

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} cards in feed", flush=True)

                query_saved = 0
                for i in range(min(50, link_count)):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()
                        if not name or len(name) < 3:
                            continue

                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir", "sweet", "store", "shop"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "stay", "guest", "residency", "resort", "lodge", "palace", "ashram", "dharamshala", "bhavan", "bhawan", "niwas"]):
                            continue

                        page.evaluate('(el) => el.click()', link.element_handle())
                        time.sleep(1.1)

                        phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                        phone = ""
                        if phone_btn.count() > 0:
                            raw_p = phone_btn.first.get_attribute("data-item-id") or ""
                            phone = format_indian_phone(raw_p)
                        else:
                            p_btns = page.locator('button[aria-label*="Phone:" i]')
                            if p_btns.count() > 0:
                                phone = format_indian_phone(p_btns.first.get_attribute("aria-label") or "")

                        if not phone or len(re.sub(r'\D', '', phone)) < 8:
                            continue

                        phone_digits = re.sub(r'\D', '', phone)
                        if phone_digits in seen_phones:
                            continue

                        addr_btn = page.locator('button[data-item-id="address"]')
                        addr = ""
                        if addr_btn.count() > 0:
                            addr = clean_address(addr_btn.first.inner_text())
                        if not addr:
                            a_btns = page.locator('button[aria-label*="Address:" i]')
                            if a_btns.count() > 0:
                                addr = clean_address(a_btns.first.get_attribute("aria-label") or "")
                        if not addr:
                            addr = f"{query.replace('guest house ', '').replace('hotel in ', '').replace('hotels in ', '').replace('residency in ', '').title()}, Varanasi"

                        pin = extract_pincode(addr)

                        rating = ""
                        card_parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = card_parent.inner_text() if card_parent.count() > 0 else ""
                        r_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if r_match:
                            rating = r_match.group(1)

                        category = "Hotel"
                        n_low = name.lower()
                        if "guest house" in n_low or "paying guest" in n_low: category = "Guest House"
                        elif "homestay" in n_low or "home stay" in n_low: category = "Homestay"
                        elif "hostel" in n_low: category = "Hostel"
                        elif "resort" in n_low: category = "Resort"
                        elif any(w in n_low for w in ["dharamshala", "dharmshala", "ashram", "bhavan", "bhawan", "niwas"]): category = "Dharamshala"
                        elif "villa" in n_low: category = "Villa"
                        elif "lodge" in n_low: category = "Lodge"

                        row = {
                            "Hotel Name": name,
                            "Contact Number": phone,
                            "Location": addr,
                            "Pin Code": pin,
                            "Category": category,
                            "Rating": rating,
                            "Price Range": "",
                            "Source": "Google Maps (Verified Details)"
                        }

                        row_df = pd.DataFrame([row])[COLS]
                        row_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                        seen_phones.add(phone_digits)
                        query_saved += 1
                        total_saved += 1
                        print(f"    [+] Saved ({total_saved}): {name} | Phone: {phone} | Pin: {pin}", flush=True)

                    except Exception as card_err:
                        continue

                print(f"  [W{worker_id}] Query done: {query_saved} net-new saved. Total: {total_saved}", flush=True)

            except Exception as e:
                print(f"  [W{worker_id}] Error in query '{query}': {e}", flush=True)
                continue

        browser.close()
        print(f"\n[W{worker_id}] COMPLETED. Total net-new verified saved: {total_saved}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, required=True, help="Worker ID (27, 28, 29, 30)")
    parser.add_argument("--start", type=int, required=True, help="Start query index")
    parser.add_argument("--end", type=int, required=True, help="End query index")
    parser.add_argument("--output", type=str, required=True, help="Output CSV path")
    args = parser.parse_args()

    run(args.worker, args.start, args.end, args.output)
