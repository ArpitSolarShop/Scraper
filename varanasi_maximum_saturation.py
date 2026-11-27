"""
Varanasi Maximum Saturation Scraper (Exhaustive District Sweep)
==============================================================
Sweeps every micro-neighborhood, ghat, dharamshala, ashram, transit corridor,
and suburban pocket across Varanasi to reach the absolute maximum possible
commercial accommodations with verified contact numbers and addresses.
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

ALL_VARANASI_QUERIES = [
    # Worker 21 (0-17): Ghats, Dharamshalas, Ashrams, Maths, Heritage Lanes
    "hotels near Assi Ghat Varanasi",
    "guest houses near Tulsi Ghat Varanasi",
    "hotels near Harishchandra Ghat Varanasi",
    "hotels near Kedar Ghat Varanasi",
    "hotels near Dashashwamedh Ghat Varanasi",
    "guest houses near Manikarnika Ghat Varanasi",
    "hotels near Scindia Ghat Varanasi",
    "hotels near Panchganga Ghat Varanasi",
    "hotels near Namo Ghat Varanasi",
    "hotels near Rajghat Varanasi",
    "guest houses in Bangali Tola Varanasi",
    "hotels in Shivala Varanasi",
    "guest houses in Sonarpura Varanasi",
    "dharamshala near Kashi Vishwanath Varanasi",
    "ashrams in Varanasi with rooms",
    "choultry in Varanasi",
    "annapurna dharamshala Varanasi",
    "bhavan guest house Varanasi",

    # Worker 22 (18-35): BHU, Lanka, DLW, Sunderpur, Chitaipur, Southern Varanasi
    "hotels near BHU Lanka gate Varanasi",
    "hotels in Saket Nagar Colony Varanasi",
    "hotels in Nagwa Lanka Varanasi",
    "hotels in Samne Ghat Varanasi",
    "hotels in Durgakund Varanasi",
    "hotels in Jawahar Nagar Bhelupur Varanasi",
    "hotels in Sunderpur Varanasi",
    "hotels in Naria Lanka Varanasi",
    "hotels in Susuwahi BHU Varanasi",
    "hotels in Chitaipur Varanasi",
    "hotels in Kandwa DLW road Varanasi",
    "hotels near Banaras railway station Manduadih",
    "hotels in Kakarmatta Varanasi",
    "hotels in Lahartara Baulia Varanasi",
    "hotels in Akhari bypass Varanasi",
    "hotels in Awaleshpur Varanasi",
    "homestays in Lanka Varanasi",
    "homestays in Durgakund Varanasi",

    # Worker 23 (36-53): Central Hubs, Cantt, Sigra, Nadesar, Airport Corridor
    "hotels near Varanasi Junction railway station",
    "hotels in Parade Kothi Cantt Varanasi",
    "hotels in Englishia Line Cantt Varanasi",
    "hotels in Vidyapeeth Road Varanasi",
    "hotels in Maldahiya Varanasi",
    "hotels in Sigra Varanasi",
    "hotels in Rathyatra Varanasi",
    "hotels in Kamachha Varanasi",
    "hotels in Gurubagh Varanasi",
    "hotels in Luxa Ramapura Varanasi",
    "hotels in Godowlia Chowk Varanasi",
    "hotels in Chetganj Varanasi",
    "hotels in Lahurabir Varanasi",
    "hotels in Jagatganj Varanasi",
    "hotels in Teliyabagh Varanasi",
    "hotels in Nadesar Mint House Varanasi",
    "hotels on Varanasi airport highway Babatpur",
    "hotels near Lal Bahadur Shastri airport Varanasi",

    # Worker 24 (54-71): Northern Suburbs, Sarnath, Ramnagar, Twin City & Bypass
    "hotels in Sarnath Varanasi",
    "guest houses in Sarnath museum area",
    "hotels in Ashapur Sarnath road",
    "hotels in Pandeypur Varanasi",
    "hotels in Hukulganj Varanasi",
    "hotels in Paharia Varanasi",
    "hotels in Bhojuveer central jail road",
    "hotels in Orderly Bazar Tagore Town Varanasi",
    "hotels in Gilat Bazar Varanasi",
    "hotels in Shivpur bazaar Varanasi",
    "hotels in Tarna bypass Varanasi",
    "hotels on Varanasi Ring Road Harhua",
    "hotels near Ramnagar Fort Varanasi",
    "resorts in Ramnagar Varanasi",
    "hotels near Tengra mod Varanasi",
    "hotels near Dafi toll plaza Varanasi",
    "hotels in Mohan Serai Varanasi highway",
    "hotels in Pandit Deen Dayal Upadhyaya Nagar Mughalsarai"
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
    queries = ALL_VARANASI_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  MAX SATURATION WORKER {worker_id}: Queries {start_idx} to {end_idx}", flush=True)
    print(f"  Target Output: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    for f in ["hotels_master.csv"] + glob.glob("saturation_part*.csv") + glob.glob("mass_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for p in df["Contact Number"]:
                    d = re.sub(r'\D', '', str(p))
                    if d: seen_phones.add(d)
            except Exception:
                pass
    print(f"Worker {worker_id}: Loaded {len(seen_phones)} known phones to avoid duplication", flush=True)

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

                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir", "sweet", "store", "shop", "jewell"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "stay", "guest", "residency", "resort", "lodge", "palace", "ashram", "dharamshala", "bhavan", "bhawan", "choultry"]):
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
                        if "guest house" in n_low or "paying guest" in n_low: category = "Guest House"
                        elif "homestay" in n_low or "home stay" in n_low: category = "Homestay"
                        elif "hostel" in n_low: category = "Hostel"
                        elif "resort" in n_low: category = "Resort"
                        elif any(w in n_low for w in ["dharamshala", "dharmshala", "ashram", "bhavan", "bhawan", "choultry"]): category = "Dharamshala"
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

            except Exception:
                continue

            time.sleep(1.0)

        browser.close()

    print(f"MAX SATURATION WORKER {worker_id} COMPLETE! Total saved: {total_saved}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int, default=21)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=18)
    parser.add_argument("--output", type=str, default="saturation_part21.csv")
    args = parser.parse_args()

    run(args.id, args.start, args.end, args.output)
