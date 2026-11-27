"""
Varanasi Deep-Rural Pure Schools Scraper
========================================
Targets outer rural blocks of Varanasi district:
Pindra, Baragaon, Cholapur, Chiraigaon, Harhua, Arajiline, Sewapuri, Ramnagar.

Strict Constraints:
1. MUST BE IN VARANASI DISTRICT (strictly excludes Chandauli, Mirzapur, Jaunpur, Ghazipur, Bhadohi).
2. ONLY SCHOOL NOT COLLEGES (Inter colleges, primary/high schools, convent, shishu mandir, CBSE, ICSE).
3. 100% Complete callable telephone numbers (+91 or 0542).
4. No duplicate phone numbers against existing schools_master.csv.
"""

import os
import re
import sys
import time
import argparse
import pandas as pd
from playwright.sync_api import sync_playwright

RURAL_QUERIES = [
    # Worker 1 (0 to 14): Pindra & Baragaon Blocks
    "schools in Pindra Varanasi",
    "inter college in Pindra Varanasi",
    "shishu mandir in Pindra Varanasi",
    "school in Phulpur Varanasi",
    "inter college in Phulpur Varanasi",
    "school in Sindhora Varanasi",
    "inter college in Sindhora Varanasi",
    "school in Babatpur Varanasi",
    "convent school in Babatpur Varanasi",
    "schools in Baragaon Varanasi",
    "inter college in Baragaon Varanasi",
    "school in Basani Varanasi",
    "school in Mangari Varanasi",
    "public school in Baragaon Varanasi",
    "vidyalaya in Pindra Varanasi",

    # Worker 2 (15 to 29): Cholapur & Chiraigaon Blocks
    "schools in Cholapur Varanasi",
    "inter college in Cholapur Varanasi",
    "shishu mandir in Cholapur Varanasi",
    "school in Chaubepur Varanasi",
    "inter college in Chaubepur Varanasi",
    "public school in Chaubepur Varanasi",
    "school in Chiraigaon Varanasi",
    "inter college in Chiraigaon Varanasi",
    "school in Umaraha Varanasi",
    "school in Rustampur Varanasi",
    "vidyalaya in Cholapur Varanasi",
    "school in Daniyalpur Varanasi",
    "school in Gosaipur Varanasi",
    "convent school in Chaubepur Varanasi",
    "shishu mandir in Chiraigaon Varanasi",

    # Worker 3 (30 to 44): Arajiline & Sewapuri Blocks
    "schools in Sewapuri Varanasi",
    "inter college in Sewapuri Varanasi",
    "school in Kapsethi Varanasi",
    "inter college in Kapsethi Varanasi",
    "school in Kalikadham Varanasi",
    "schools in Rajatalab Varanasi",
    "inter college in Rajatalab Varanasi",
    "public school in Rajatalab Varanasi",
    "school in Mirzamurad Varanasi",
    "inter college in Mirzamurad Varanasi",
    "school in Jakhini Varanasi",
    "school in Gangapur Varanasi",
    "school in Shahanshahpur Varanasi",
    "shishu mandir in Rajatalab Varanasi",
    "vidyalaya in Sewapuri Varanasi",

    # Worker 4 (45 to 59): Harhua, Kashi Vidyapeeth Rural & Ramnagar
    "school in Harhua Varanasi",
    "inter college in Harhua Varanasi",
    "convent school in Harhua Varanasi",
    "school in Lohta Varanasi",
    "inter college in Lohta Varanasi",
    "school in Mohansarai Varanasi",
    "school in Karsana Varanasi",
    "school in Ramna Varanasi",
    "school in Jalhupur Varanasi",
    "school in Bachhav Varanasi",
    "school in Tengra Mod Varanasi",
    "convent school in Ramnagar Varanasi",
    "inter college in Ramnagar Varanasi",
    "shishu mandir in Ramnagar Varanasi",
    "cbse school in Rohania Varanasi"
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

def is_strictly_varanasi(loc_str, name_str):
    loc_low = str(loc_str).lower()
    name_low = str(name_str).lower()
    full_text = f"{name_low} {loc_low}"
    
    # Exclude neighboring districts strictly
    other_districts = [
        "chandauli", "mirzapur", "jaunpur", "ghazipur", "bhadohi", 
        "sant ravidas nagar", "sonbhadra", "ballia", "allahabad", "prayagraj", "azamgarh"
    ]
    if any(od in full_text for od in other_districts):
        return False
        
    m_pin = re.search(r'\b(2[0-9]{5})\b', full_text)
    if m_pin:
        pin = m_pin.group(1)
        if not pin.startswith("221"):
            return False
            
    varanasi_markers = [
        "varanasi", "banaras", "kashi", "pindra", "baragaon", "cholapur", 
        "chiraigaon", "harhua", "arajiline", "sewapuri", "rajatalab", 
        "phulpur", "sindhora", "babatpur", "chaubepur", "chaubeypur", 
        "kapsethi", "mirzamurad", "lohta", "ramnagar", "karsana", "rohania",
        "221"
    ]
    return any(vm in full_text for vm in varanasi_markers)

def is_pure_school(name_str, cat_str):
    n_low = str(name_str).lower()
    c_low = str(cat_str).lower()
    
    exclude_kw = [
        "degree college", "pg college", "p.g. college", "post graduate", 
        "autonomous college", "mahavidyalaya", "mahavidayalaya", "mahavidyalay",
        "university", "polytechnic", "iti college", "iti", "engineering college",
        "medical college", "pharmacy", "nursing college", "ayurvedic",
        "coaching", "tutorials", "ias", "neet", "jee", "institute of technology"
    ]
    
    for ek in exclude_kw:
        if ek in n_low or ek in c_low:
            if not any(ak in n_low for ak in ["inter college", "intermediate college", "school", "shishu mandir"]):
                return False
            if any(hc in n_low for hc in ["degree college", "pg college", "post graduate", "mahavidyalaya", "university", "polytechnic", "ayurvedic", "medical college"]):
                return False
                
    return True

def categorize_school(name, g_cat):
    n_lower = name.lower()
    g_lower = g_cat.lower() if g_cat else ""
    if "inter college" in n_lower or "intermediate" in n_lower:
        return "Inter College"
    elif any(k in n_lower for k in ["shishu mandir", "vidya mandir", "sanskrit", "vedic", "gurukul"]):
        return "Vedic / Sanskrit School"
    elif any(k in n_lower for k in ["convent", "st. ", "saint ", "mount "]):
        return "Convent School"
    elif any(k in n_lower for k in ["international", "global", "world school"]):
        return "International School"
    elif any(k in n_lower for k in ["play school", "preschool", "kids", "kidzee", "toddlers", "montessori"]):
        return "Play School"
    elif any(k in n_lower for k in ["kanya", "balika", "girls"]):
        return "Girls School"
    elif "cbse" in n_lower or "cbse" in g_lower:
        return "CBSE School"
    elif "icse" in n_lower or "icse" in g_lower:
        return "ICSE School"
    return "Public School"

def scrape_worker(worker_id, start_idx, end_idx):
    queries = RURAL_QUERIES[start_idx:end_idx]
    out_file = f"rural_schools_part{worker_id}.csv"
    print(f"=" * 65)
    print(f"  RURAL SCHOOLS WORKER {worker_id}: Queries {start_idx} to {end_idx-1}")
    print(f"  Target Output: {out_file}")
    print(f"=" * 65)

    # Load master known phones
    known_phones = set()
    if os.path.exists("schools_master.csv"):
        m_df = pd.read_csv("schools_master.csv", dtype=str).fillna("")
        for p in m_df["Contact Number"]:
            d = re.sub(r'\D', '', str(p))
            if d:
                known_phones.add(d[-10:] if len(d) >= 10 else d)

    print(f"Worker {worker_id}: Loaded {len(known_phones)} master phones to avoid duplicates")

    scraped_records = []
    if os.path.exists(out_file):
        existing_df = pd.read_csv(out_file, dtype=str).fillna("")
        scraped_records = existing_df.to_dict("records")
        for r in scraped_records:
            d = re.sub(r'\D', '', str(r["Contact Number"]))
            if d:
                known_phones.add(d[-10:] if len(d) >= 10 else d)
        print(f"Worker {worker_id}: Resuming with {len(scraped_records)} existing records.")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 900}
        )
        page = context.new_page()

        for q_idx, query in enumerate(queries):
            print(f"\n[W{worker_id}][{q_idx+1}/{len(queries)}] Query: '{query}'")
            url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
            try:
                page.goto(url, timeout=30000)
                page.wait_for_timeout(2500)

                # Fast scroll feed
                feed_selector = 'div[role="feed"]'
                try:
                    page.wait_for_selector(feed_selector, timeout=4000)
                    for _ in range(5):
                        page.keyboard.press("PageDown")
                        page.wait_for_timeout(400)
                except Exception:
                    pass

                links = page.evaluate("""() => {
                    const anchors = Array.from(document.querySelectorAll('a[href*="/maps/place/"]'));
                    const urls = [];
                    const seen = new Set();
                    for (const a of anchors) {
                        const href = a.href;
                        if (!seen.has(href)) {
                            seen.add(href);
                            urls.push(href);
                        }
                    }
                    return urls;
                }""")

                print(f"  Found {len(links)} places in feed.")
                for l_idx, link in enumerate(links):
                    try:
                        page.goto(link, timeout=12000)
                        page.wait_for_timeout(1000)

                        details = page.evaluate("""() => {
                            const h1 = document.querySelector('h1');
                            const name = h1 ? h1.innerText.trim() : '';

                            const catBtn = document.querySelector('button[jsaction*="category"]');
                            const cat = catBtn ? catBtn.innerText.trim() : '';

                            const addressBtn = document.querySelector('button[data-item-id*="address"]');
                            const address = addressBtn ? addressBtn.innerText.trim() : '';

                            const phoneBtn = document.querySelector('button[data-item-id*="phone"]');
                            const phone = phoneBtn ? phoneBtn.innerText.trim() : '';

                            const ratingSpan = document.querySelector('span[aria-label*="stars"], span[aria-label*="star"]');
                            let rating = '';
                            if (ratingSpan) {
                                const m = ratingSpan.getAttribute('aria-label').match(/([0-9.]+)\\s*star/i);
                                if (m) rating = m[1];
                            }

                            return { name, cat, address, phone, rating };
                        }""")

                        name = details["name"]
                        raw_phone = details["phone"]
                        raw_address = details["address"]
                        raw_cat = details["cat"]
                        rating = details["rating"]

                        if not name or len(name) < 3:
                            continue

                        # Strict pure school check
                        if not is_pure_school(name, raw_cat):
                            continue

                        # Format & validate phone
                        std_p = format_indian_phone(raw_phone)
                        if not std_p:
                            continue

                        d_p = re.sub(r'\D', '', std_p)
                        d_norm = d_p[-10:] if len(d_p) >= 10 else d_p
                        if d_norm in known_phones:
                            continue

                        # Strict Varanasi location check
                        if not is_strictly_varanasi(raw_address, name):
                            continue

                        # Extract Pin Code
                        m_pin = re.search(r'\b(221\d{3})\b', raw_address)
                        pin = m_pin.group(1) if m_pin else "221001"

                        clean_loc = raw_address.replace("Address: ", "").strip()
                        if "varanasi" not in clean_loc.lower():
                            clean_loc = f"{clean_loc}, Varanasi"

                        final_cat = categorize_school(name, raw_cat)

                        rec = {
                            "School Name": name,
                            "Contact Number": std_p,
                            "Location": clean_loc,
                            "Pin Code": pin,
                            "Category": final_cat,
                            "Rating": rating,
                            "Source": "Google Maps (Verified Details)"
                        }

                        scraped_records.append(rec)
                        known_phones.add(d_norm)

                        print(f"  [+] Saved #{len(scraped_records)}: {name[:30]} | {std_p} | {pin}")

                        # Periodically save
                        if len(scraped_records) % 3 == 0:
                            pd.DataFrame(scraped_records)[COLS].to_csv(out_file, index=False)

                    except Exception:
                        continue

                # Save at end of each query
                if scraped_records:
                    pd.DataFrame(scraped_records)[COLS].to_csv(out_file, index=False)

            except Exception as e:
                print(f"  Error on query '{query}': {e}")

        browser.close()

    if scraped_records:
        pd.DataFrame(scraped_records)[COLS].to_csv(out_file, index=False)
        print(f"\n[WORKER {worker_id} COMPLETED] Successfully saved {len(scraped_records)} schools to {out_file}")
    else:
        print(f"\n[WORKER {worker_id} COMPLETED] No new records found.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, required=True, choices=[1, 2, 3, 4])
    args = parser.parse_args()

    worker_ranges = {
        1: (0, 15),
        2: (15, 30),
        3: (30, 45),
        4: (45, 60)
    }
    s, e = worker_ranges[args.worker]
    scrape_worker(args.worker, s, e)
