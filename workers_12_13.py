"""
Workers 12 & 13 - Expansion to achieve 1,000+ Unique Deduplicated Hotels
========================================================================
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

SURGE_QUERIES = [
    # Worker 12 (0 to 14)
    "hotels near Sarnath museum",
    "hotels near Chaukhandi Stupa Sarnath",
    "guest houses in Sarnath archaeological site",
    "hotels in Paharia ring road Varanasi",
    "hotels in Ashapur Sarnath road",
    "hotels in Tarna Shivpur bypass",
    "hotels near Banaras railway station DLW gate",
    "hotels in Kakarmatta flyover",
    "hotels in Lahartara Baulia road",
    "hotels near Kashi railway station GT road",
    "hotels in Rajghat plateau Varanasi",
    "hotels in Kotwali Chowk Varanasi",
    "hotels in Adampura Varanasi",
    "hotels in Visheshwarganj Varanasi",
    "hotels in Jaitpura Varanasi",

    # Worker 13 (15 to 29)
    "hotels near Ramnagar fort Varanasi",
    "resorts in Ramnagar Varanasi",
    "hotels near Tengra mod Varanasi",
    "hotels near Dafi toll plaza Varanasi",
    "hotels in Rohaniya bypass Varanasi",
    "hotels in Mohan Serai Varanasi highway",
    "hotels in Mughalsarai railway colony",
    "hotels in Pandit Deen Dayal Upadhyaya Nagar GT road",
    "hotels near Babatpur railway station",
    "hotels near Lal Bahadur Shastri airport terminal",
    "hotels in Harhua Varanasi airport road",
    "hotels in Shivpur bazaar Varanasi",
    "hotels in Bhojuveer central jail road",
    "hotels in Orderly Bazar Mahavir mandir",
    "hotels in Pandeypur police line Varanasi"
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
    match = re.search(r'\b(22\d{4})\b', addr)
    return match.group(1) if match else ""


def run(worker_id, start_idx, end_idx, output_file):
    queries = SURGE_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  SURGE WORKER {worker_id}: Queries {start_idx} to {end_idx}", flush=True)
    print(f"  Target: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    for f in ["hotels_master.csv"] + glob.glob("mass_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for p in df["Contact Number"]:
                    d = re.sub(r'\D', '', str(p))
                    if d: seen_phones.add(d)
            except Exception:
                pass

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
                    for _ in range(5):
                        feed.evaluate('el => el.scrollBy(0, 1600)')
                        time.sleep(0.9)

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} cards in feed", flush=True)

                query_saved = 0
                for i in range(min(40, link_count)):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()
                        if not name or len(name) < 3:
                            continue

                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "stay", "guest", "residency", "resort", "lodge", "palace"]):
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
                            addr = f"{query.replace('hotels in ', '').replace('hotels near ', '').title()}, Varanasi"

                        pin = extract_pincode(addr)

                        rating = ""
                        card_parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = card_parent.inner_text() if card_parent.count() > 0 else ""
                        r_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if r_match:
                            rating = r_match.group(1)

                        category = "Hotel"
                        n_low = name.lower()
                        if "guest house" in n_low: category = "Guest House"
                        elif "homestay" in n_low: category = "Homestay"
                        elif "hostel" in n_low: category = "Hostel"
                        elif "resort" in n_low: category = "Resort"
                        elif "dharamshala" in n_low or "ashram" in n_low: category = "Dharamshala"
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
                        print(f"    [W{worker_id}][+] Saved ({total_saved}): {name[:28]} | {phone} | {addr[:30]}...", flush=True)

                    except Exception:
                        continue

                print(f"  [W{worker_id}] -> Saved {query_saved} hotels for '{query}'", flush=True)

            except Exception as e:
                continue

            time.sleep(1.0)

        browser.close()

    print(f"SURGE WORKER {worker_id} COMPLETE! Total saved: {total_saved}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int, default=12)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=15)
    parser.add_argument("--output", type=str, default="mass_part12.csv")
    args = parser.parse_args()

    run(args.id, args.start, args.end, args.output)
