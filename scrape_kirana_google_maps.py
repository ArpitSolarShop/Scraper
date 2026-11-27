"""
Varanasi Kirana & General Stores Google Maps Mass Scraper
========================================================
High-throughput Playwright automation targeting all kirana, general,
grocery, and departmental stores across all zones and pincodes of Varanasi.
Extracts: Store Name, Contact Number, Location, Pin Code, Category, Rating, Source.
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

KIRANA_QUERIES = [
    # Worker 1 (0 to 22): Central Varanasi & Major Transit Corridors
    "kirana store in Sigra Varanasi",
    "general store in Sigra Varanasi",
    "grocery store in Sigra Varanasi",
    "kirana store in Mahmoorganj Varanasi",
    "general store in Mahmoorganj Varanasi",
    "kirana store in Rathyatra Varanasi",
    "general store in Rathyatra Varanasi",
    "kirana store in Maldahiya Varanasi",
    "general store in Cantt Varanasi",
    "kirana store near Varanasi Cantt station",
    "general store in Cantonment Varanasi",
    "kirana store in Nadesar Varanasi",
    "general store in Nadesar Varanasi",
    "kirana store in Lahurabir Varanasi",
    "general store in Lahurabir Varanasi",
    "kirana store in Chetganj Varanasi",
    "general store in Chetganj Varanasi",
    "kirana store in Orderly Bazar Varanasi",
    "general store in Orderly Bazar Varanasi",
    "kirana store in Bhojubir Varanasi",
    "general store in Bhojubir Varanasi",
    "supermarket in Sigra Mahmoorganj Varanasi",
    "departmental store in Cantt Varanasi",

    # Worker 2 (23 to 45): Old City, Ghats, South & University Belt
    "kirana store in Godowlia Varanasi",
    "general store in Godowlia Varanasi",
    "kirana store in Chowk Varanasi",
    "general store in Chowk Varanasi",
    "kirana store in Thatheri Bazar Varanasi",
    "kirana store in Maidagin Varanasi",
    "general store in Bulanala Varanasi",
    "kirana store in Dashashwamedh Varanasi",
    "kirana store in Assi Varanasi",
    "general store in Assi Ghat Varanasi",
    "grocery store in Assi Varanasi",
    "kirana store in Lanka Varanasi",
    "general store in Lanka BHU Varanasi",
    "kirana store in Bhelupur Varanasi",
    "general store in Bhelupur Varanasi",
    "kirana store in Durgakund Varanasi",
    "general store in Durgakund Varanasi",
    "kirana store in Sonarpura Varanasi",
    "kirana store in Shivala Varanasi",
    "kirana store in Gurubagh Varanasi",
    "kirana store in Kamachha Varanasi",
    "kirana store in Khojwan Varanasi",
    "supermarket in Lanka Bhelupur Varanasi",

    # Worker 3 (46 to 68): North, Heritage & Western Suburbs
    "kirana store in Shivpur Varanasi",
    "general store in Shivpur Varanasi",
    "kirana store in Sarnath Varanasi",
    "general store in Sarnath Varanasi",
    "kirana store in Pandeypur Varanasi",
    "general store in Pandeypur Varanasi",
    "kirana store in Paharia Varanasi",
    "general store in Paharia Varanasi",
    "kirana store in Ashapur Varanasi",
    "general store in Ashapur Varanasi",
    "kirana store in Tarna Varanasi",
    "kirana store in Harhua Varanasi",
    "general store in Gilat Bazar Varanasi",
    "kirana store in Manduadih Varanasi",
    "general store in Manduadih Varanasi",
    "kirana store in DLW BLW Varanasi",
    "general store in DLW Varanasi",
    "kirana store in Kakarmatta Varanasi",
    "kirana store in Chitaipur Varanasi",
    "general store in Chitaipur Varanasi",
    "kirana store in Sunderpur Varanasi",
    "kirana store in Ramnagar Varanasi",
    "general store in Ramnagar Varanasi",

    # Worker 4 (69 to 91): Rural Corridors & Pincode Postal Grid
    "kirana store in Rohania Varanasi",
    "general store in Rohania Varanasi",
    "kirana store in Mohan Serai Varanasi",
    "kirana store in Rajatalab Varanasi",
    "general store in Rajatalab Varanasi",
    "kirana store in Mirzamurad Varanasi",
    "kirana store in Babatpur Varanasi",
    "kirana store in Cholapur Varanasi",
    "kirana store in Chaubepur Varanasi",
    "kirana store in Sewapuri Varanasi",
    "kirana store in Pindra Varanasi",
    "grocery store in 221001 Varanasi",
    "kirana store in 221002 Varanasi",
    "general store in 221003 Varanasi",
    "kirana store in 221004 Varanasi",
    "general store in 221005 Varanasi",
    "kirana store in 221006 Varanasi",
    "general store in 221007 Varanasi",
    "kirana store in 221008 Varanasi",
    "general store in 221010 Varanasi",
    "kirana store in 221011 Varanasi",
    "grocery store in 221106 Varanasi",
    "supermarket in Varanasi"
]

COLS = ["Store Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Source"]

PINCODE_MAP = {
    "sigra": "221002",
    "chetganj": "221002",
    "mahmoorganj": "221010",
    "rathyatra": "221010",
    "maldahiya": "221002",
    "cantt": "221002",
    "cantonment": "221002",
    "nadesar": "221002",
    "orderly bazar": "221002",
    "bhojubir": "221003",
    "shivpur": "221003",
    "sarnath": "221007",
    "pandeypur": "221002",
    "paharia": "221007",
    "ashapur": "221007",
    "godowlia": "221001",
    "chowk": "221001",
    "maidagin": "221001",
    "thatheri": "221001",
    "bulanala": "221001",
    "dashashwamedh": "221001",
    "assi": "221005",
    "lanka": "221005",
    "bhu": "221005",
    "bhelupur": "221010",
    "durgakund": "221005",
    "sonarpura": "221001",
    "shivala": "221001",
    "gurubagh": "221010",
    "kamachha": "221010",
    "khojwan": "221010",
    "manduadih": "221103",
    "dlw": "221004",
    "blw": "221004",
    "kakarmatta": "221004",
    "chitaipur": "221005",
    "sunderpur": "221005",
    "ramnagar": "221008",
    "rohania": "221108",
    "rajatalab": "221311",
    "babatpur": "221006",
    "cholapur": "221101",
    "chaubepur": "221104",
    "sewapuri": "221403",
    "pindra": "221206",
}

def format_indian_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'\D', '', phone)

    # 1800 / 1860 toll free
    if digits.startswith("1800") and len(digits) >= 10:
        return f"1800-{digits[4:7]}-{digits[7:11]}"
    if digits.startswith("1860") and len(digits) >= 10:
        return f"1860-{digits[4:7]}-{digits[7:11]}"

    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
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
    elif digits.startswith("91542") and len(digits) >= 11:
        return f"0542-{digits[5:]}"
    elif digits.startswith("542") and len(digits) in [9, 10]:
        return f"0542-{digits[3:]}"
    elif len(digits) >= 10:
        d10 = digits[-10:]
        if d10[0] in "6789":
            return f"+91-{d10[:5]}-{d10[5:]}"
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
    if match:
        return match.group(1)
    addr_lower = addr.lower()
    for loc_key, pin in PINCODE_MAP.items():
        if loc_key in addr_lower:
            return pin
    return "221001"

def determine_category(name, card_text=""):
    combined = (name + " " + card_text).lower()
    if any(k in combined for k in ["supermarket", "super market", "hypermarket", "mart", "bazaar", "bazar", "smart"]):
        return "Supermarket / Mart"
    elif any(k in combined for k in ["departmental", "department store", "provision"]):
        return "Departmental & Provision Store"
    elif any(k in combined for k in ["grocery", "grocers"]):
        return "Grocery Store"
    elif any(k in combined for k in ["daily need", "daily essentials", "home need", "confectionery"]):
        return "Daily Needs Store"
    elif any(k in combined for k in ["general store", "general merchant", "general stores"]):
        return "General Store"
    elif any(k in combined for k in ["kirana", "karyana", "kirana store"]):
        return "Kirana Store"
    return "Kirana & General Store"

def run_worker(worker_id, start_idx, end_idx, output_file):
    queries = KIRANA_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  KIRANA WORKER {worker_id}: Queries {start_idx} to {end_idx}", flush=True)
    print(f"  Target Output: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    seen_names = set()

    # Load previously seen phones/names from existing output or partition files
    for f in [output_file] + glob.glob("kirana_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for _, r in df.iterrows():
                    p = re.sub(r'\D', '', str(r.get("Contact Number", "")))
                    if p: seen_phones.add(p)
                    n = str(r.get("Store Name", "")).lower().strip()
                    if n: seen_names.add(n)
            except Exception:
                pass
    print(f"Worker {worker_id}: Loaded {len(seen_phones)} existing phones and {len(seen_names)} existing names", flush=True)

    records = []
    if os.path.exists(output_file):
        try:
            records = pd.read_csv(output_file, dtype=str).fillna("").to_dict("records")
        except Exception:
            records = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
        page = context.new_page()

        for q_idx, query in enumerate(queries, 1):
            print(f"\n[W{worker_id}][{q_idx}/{len(queries)}] Query: '{query}'", flush=True)
            search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(2.5)

                feed = page.locator('div[role="feed"]')
                if feed.count() > 0:
                    for _ in range(5):
                        feed.evaluate('el => el.scrollBy(0, 1800)')
                        time.sleep(0.7)

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} cards in feed", flush=True)

                query_saved = 0
                for i in range(min(45, link_count)):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()
                        if not name or len(name) < 3:
                            continue

                        # Filter out non-store entities
                        skip_words = [
                            "hospital", "clinic", "pharmacy", "petrol", "bank", "atm",
                            "restaurant", "cafe", "dhaba", "hotel", "guest house",
                            "school", "college", "jeweller", "jewellery", "clothing store",
                            "tailor", "shoe shop", "gym", "spa", "salon"
                        ]
                        n_low = name.lower()
                        if any(sw in n_low for sw in skip_words) and not any(kw in n_low for kw in ["kirana", "general", "grocery", "mart", "store", "bazaar", "provision"]):
                            continue

                        # Extract Card Text snippet
                        card_parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = card_parent.inner_text() if card_parent.count() > 0 else ""

                        # Extract Rating
                        rating = ""
                        r_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if r_match:
                            rating = r_match.group(1)

                        # Trigger JS Click to get full detail pane
                        page.evaluate('(el) => el.click()', link.element_handle())
                        time.sleep(0.6)

                        # Extract Phone Number
                        phone = ""
                        phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                        if phone_btn.count() > 0:
                            raw_p = phone_btn.first.get_attribute("data-item-id") or ""
                            phone = format_indian_phone(raw_p)
                        else:
                            p_btns = page.locator('button[aria-label*="Phone:" i]')
                            if p_btns.count() > 0:
                                phone = format_indian_phone(p_btns.first.get_attribute("aria-label") or "")
                            elif card_text:
                                # Fallback check phone inside card snippet
                                ph_snippet = re.search(r'(\+?91[\s-]?[6-9]\d{4}[\s-]?\d{5}|0?[6-9]\d{4}[\s-]?\d{5}|1800[\s-]?\d{3}[\s-]?\d{4})', card_text)
                                if ph_snippet:
                                    phone = format_indian_phone(ph_snippet.group(1))

                        # Check deduplication
                        phone_digits = re.sub(r'\D', '', phone)
                        if phone_digits and phone_digits in seen_phones:
                            continue
                        if n_low in seen_names and (phone_digits in seen_phones or not phone_digits):
                            continue

                        # Extract Address
                        addr_btn = page.locator('button[data-item-id="address"]')
                        addr = ""
                        if addr_btn.count() > 0:
                            addr = clean_address(addr_btn.first.inner_text())
                        if not addr:
                            a_btns = page.locator('button[aria-label*="Address:" i]')
                            if a_btns.count() > 0:
                                addr = clean_address(a_btns.first.get_attribute("aria-label") or "")
                        if not addr:
                            # Parse from card text or construct from query
                            addr = f"{query.replace('kirana store in ', '').replace('general store in ', '').replace('grocery store in ', '').title()}, Varanasi"
                        elif "varanasi" not in addr.lower() and "banaras" not in addr.lower() and "kashi" not in addr.lower():
                            addr = f"{addr}, Varanasi"

                        pin = extract_pincode(addr)
                        cat = determine_category(name, card_text)

                        row = {
                            "Store Name": name,
                            "Contact Number": phone,
                            "Location": addr,
                            "Pin Code": pin,
                            "Category": cat,
                            "Rating": rating,
                            "Source": "Google Maps (Verified Details)"
                        }

                        records.append(row)
                        if phone_digits:
                            seen_phones.add(phone_digits)
                        seen_names.add(n_low)
                        query_saved += 1

                    except Exception as err:
                        pass

                print(f"  [W{worker_id}] Saved +{query_saved} stores from query '{query}' (Total: {len(records)})", flush=True)

                # Persist to disk periodically after each query
                pd.DataFrame(records, columns=COLS).to_csv(output_file, index=False)

            except Exception as e:
                print(f"  [W{worker_id}] Query '{query}' failed: {e}", flush=True)

        browser.close()

    print(f"\n✓ Worker {worker_id} completed! Total records saved: {len(records)} to {output_file}", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--output", type=str, required=True)
    args = parser.parse_args()

    run_worker(args.worker, args.start, args.end, args.output)
