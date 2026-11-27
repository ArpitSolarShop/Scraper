"""
Varanasi Schools Saturation Round 2 (10 Blocks, Rural Tahsils, Inter Colleges & Colleges)
========================================================================================
Squeezes out every remaining listed educational institution in Varanasi district
across all 10 administrative blocks, rural village markets, and specific institution types.
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

SAT2_QUERIES = [
    # Worker 5 (0 to 14): Administrative Blocks & Rural Clusters
    "schools in Arajilines block Varanasi",
    "schools in Baragaon block Varanasi",
    "schools in Chiraigaon block Varanasi",
    "schools in Cholapur block Varanasi",
    "schools in Harhua block Varanasi",
    "schools in Kashi Vidyapeeth block Varanasi",
    "schools in Pindra block Varanasi",
    "schools in Sewapuri block Varanasi",
    "schools in Ramnagar block Varanasi",
    "schools in Chaubeypur Varanasi",
    "schools in Rajatalab Varanasi",
    "schools in Mirzamurad Varanasi",
    "schools in Lohta Varanasi",
    "schools in Phulpur Varanasi",
    "schools in Sindhora Varanasi",

    # Worker 6 (15 to 29): Village Markets & Suburban Corridors
    "schools in Kapsethi Varanasi",
    "schools in Rohaniya Varanasi",
    "schools in Babatpur Varanasi",
    "schools in Jalhupur Varanasi",
    "schools in Jakhini Varanasi",
    "schools in Anai Varanasi",
    "schools in Betavar Varanasi",
    "schools in Bhitti Ramnagar Varanasi",
    "schools on Chunar Road Varanasi",
    "schools on Ghazipur Road Varanasi",
    "schools on Azamgarh Road Varanasi",
    "schools on Jaunpur Road Varanasi",
    "schools in Sarnath Ward Varanasi",
    "schools in Bhelupur Ward Varanasi",
    "schools in Kotwali Ward Varanasi",

    # Worker 7 (30 to 44): Traditional, Board & Special Institutions
    "inter college in Varanasi",
    "uchchatar madhyamik vidyalaya Varanasi",
    "purva madhyamik vidyalaya Varanasi",
    "shishu mandir in Varanasi",
    "vidya mandir in Varanasi",
    "kanya inter college Varanasi",
    "balika vidyalaya Varanasi",
    "saraswati vidya mandir Varanasi",
    "madrasa in Varanasi",
    "islamic school in Varanasi",
    "mission school in Varanasi",
    "christian school in Varanasi",
    "gurukul in Varanasi",
    "vedic vidyalaya in Varanasi",
    "sanskrit mahavidyalaya in Varanasi",

    # Worker 8 (45 to 59): Higher Secondary, Colleges & Coaching Academies
    "degree college in Varanasi",
    "mahavidyalaya in Varanasi",
    "girls degree college Varanasi",
    "iti college in Varanasi",
    "polytechnic college in Varanasi",
    "coaching institute in Varanasi",
    "competition academy in Varanasi",
    "neet jee coaching in Varanasi",
    "civil services coaching in Varanasi",
    "computer institute in Varanasi",
    "higher secondary school Varanasi",
    "senior secondary school Varanasi",
    "residential school in Varanasi",
    "day boarding school in Varanasi",
    "special education school Varanasi"
]

COLS = ["School Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Source"]

def format_indian_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'[^\d]', '', phone)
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
    return match.group(1) if match else ""

def run_worker(worker_id, start_idx, end_idx, output_file):
    queries = SAT2_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  SCHOOLS SATURATION R2 WORKER {worker_id}: Queries {start_idx} to {end_idx}", flush=True)
    print(f"  Target Output: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    for f in ["schools_master.csv", output_file] + glob.glob("schools_sat2_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                col = "Contact Number" if "Contact Number" in df.columns else ("Phone Number" if "Phone Number" in df.columns else "")
                if col:
                    for p in df[col]:
                        d = re.sub(r'\D', '', str(p))
                        if d: seen_phones.add(d)
            except Exception:
                pass
    print(f"Worker {worker_id}: Loaded {len(seen_phones)} known phones", flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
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
                        feed.evaluate('el => el.scrollBy(0, 1800)')
                        time.sleep(0.8)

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

                        skip_words = ["hotel", "restaurant", "cafe", "hospital", "clinic", "petrol", "bank", "atm", "jeweller", "tailor", "sweets"]
                        n_low = name.lower()
                        if any(sw in n_low for sw in skip_words) and not any(kw in n_low for kw in ["school", "vidyalaya", "academy", "college", "convent", "institute", "mahavidyalaya"]):
                            continue

                        page.evaluate('(el) => el.click()', link.element_handle())
                        time.sleep(1.0)

                        phone = ""
                        phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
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
                            addr = f"{query.replace('schools in ', '').replace('schools on ', '').title()}, Varanasi"
                        elif "varanasi" not in addr.lower():
                            addr = f"{addr}, Varanasi"

                        pin = extract_pincode(addr)

                        rating = ""
                        card_parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = card_parent.inner_text() if card_parent.count() > 0 else ""
                        r_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if r_match:
                            rating = r_match.group(1)

                        category = "Public School"
                        if any(w in n_low for w in ["inter college", "intermediate college"]):
                            category = "Inter College"
                        elif any(w in n_low for w in ["degree college", "mahavidyalaya"]):
                            category = "College / Mahavidyalaya"
                        elif "cbse" in n_low:
                            category = "CBSE School"
                        elif "icse" in n_low or "isc" in n_low:
                            category = "ICSE School"
                        elif "convent" in n_low:
                            category = "Convent School"
                        elif any(w in n_low for w in ["coaching", "academy", "classes", "institute"]):
                            category = "Coaching / Training Academy"
                        elif any(w in n_low for w in ["play school", "preschool", "kindergarten", "montessori", "kids"]):
                            category = "Play School"
                        elif "international" in n_low:
                            category = "International School"
                        elif "girls" in n_low or "kanya" in n_low or "balika" in n_low:
                            category = "Girls School"
                        elif any(w in n_low for w in ["vedic", "sanskrit", "gurukul"]):
                            category = "Vedic / Sanskrit School"

                        row = {
                            "School Name": name,
                            "Contact Number": phone,
                            "Location": addr,
                            "Pin Code": pin,
                            "Category": category,
                            "Rating": rating,
                            "Source": "Google Maps (Verified Details)"
                        }

                        row_df = pd.DataFrame([row])[COLS]
                        row_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                        seen_phones.add(phone_digits)
                        query_saved += 1
                        total_saved += 1
                        print(f"    [+] Saved ({total_saved}): {name} | Phone: {phone} | Pin: {pin}", flush=True)

                    except Exception:
                        continue

                print(f"  [W{worker_id}] Query done: {query_saved} net-new saved. Total: {total_saved}", flush=True)

            except Exception as e:
                print(f"  [W{worker_id}] Error in query '{query}': {e}", flush=True)
                continue

        browser.close()
        print(f"\n[W{worker_id}] COMPLETED. Total net-new verified schools saved: {total_saved}", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, required=True, help="Worker ID (5, 6, 7, 8)")
    parser.add_argument("--start", type=int, required=True, help="Start query index")
    parser.add_argument("--end", type=int, required=True, help="End query index")
    parser.add_argument("--output", type=str, required=True, help="Output CSV path")
    args = parser.parse_args()

    run_worker(args.worker, args.start, args.end, args.output)
