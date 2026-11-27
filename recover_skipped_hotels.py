"""
Recovery Worker for Missed / Skipped Hotels (Multi-Card Fallback Click)
======================================================================
Takes hotel names from the original list that were missed because Google Maps
showed a search list instead of an immediate place panel.
Clicks the first matching place card to open the detail panel and extract phone/address.
"""

import os
import re
import sys
import time
import argparse
import glob
import pandas as pd
from playwright.sync_api import sync_playwright

MASTER_CSV = "hotels_master.csv"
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


def run_recovery(output_file="mass_part9.csv", max_to_process=200):
    print("=" * 65, flush=True)
    print("  RECOVERY WORKER 9: Resolving Missed Hotels with Multi-Card Fallback", flush=True)
    print(f"  Target: {output_file}", flush=True)
    print("=" * 65, flush=True)

    # Load existing phones to avoid dupes
    seen_phones = set()
    for f in [MASTER_CSV] + glob.glob("mass_part*.csv"):
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for p in df["Contact Number"]:
                    d = re.sub(r'\D', '', str(p))
                    if d: seen_phones.add(d)
            except Exception:
                pass

    current_master = pd.read_csv(MASTER_CSV, dtype=str).fillna("")
    known_master_names = set(current_master["Hotel Name"].str.lower().str.strip())

    # Build candidates from Wikivoyage, OSM, or earlier batch names
    # E.g. search candidates that are popular accommodations in Varanasi
    candidates = [
        "Hotel Barahdari", "Hotel Ideal Tower", "Hotel Malti", "Hotel Pallavi International",
        "Hotel Pradeep", "Hotel Hindustan International", "Hotel De Paris", "Hotel Vaibhav",
        "Hotel India", "Hotel Meraden Grand", "Hotel Sidhartha", "Hotel Surya", "Hotel Amayaa",
        "Hotel Taj Ganges", "Hotel Clarks", "Hotel Radisson", "Brijrama Palace", "Alka Hotel",
        "Hotel Ganges Grand", "Hotel Banaras Haveli", "Scindhia Guest House", "Kavita Guest House",
        "Naman Paying Guest House", "Marigold Guest House", "Mishra Guest House", "Monu Family Paying Guest House",
        "Shiva Kashi Guest House", "S.S Guest House", "Ganges Nirvana Hostel", "Bhadrakali Guest House",
        "Ganga Fuji Home", "Radiant YMCA Hostel", "Ram Bhawan Residency", "Shanti Rest House",
        "Kumiko House", "Yogi Lodge", "Sita Guest House", "Puja Guest House", "Vishnu Rest House",
        "Kedar Guest House", "Le Lotus Grand", "Hotel Rivera Palace", "Hotel Madin", "Hotel Costa River",
        "The Fern Residency Sarnath", "Hotel Saffron Crest", "Hotel Heritage Inn", "Hotel Gautam Grand",
        "Hotel City Inn", "Hotel Broadway", "Hotel Diamond", "Hotel Temple On Ganges", "Hotel New Broadway",
        "Hotel Park Plaza", "Hotel Rahi Tourist Bungalow", "Hotel New Park Inn", "Hotel Padmini International",
        "Hotel Central Residency", "Hotel Dolphin Grand", "Hotel Royal Orchid", "Hotel Samman",
        "Hotel Divine Destination", "Hotel Royal Heritage", "Hotel Shree Kashi", "Hotel Vishwanath",
        "Hotel Anand", "Hotel Shivam", "Hotel Relax Inn", "Hotel Rajmahal", "Hotel Kashi Pride",
        "Hotel Kashi Inn", "Hotel Shree Hari", "Hotel Golden Petals", "Hotel JSR Ganga", "Hotel Kashi Khand",
        "Hotel Kashi Mantram", "Hotel Sunder", "Hotel Swastik", "Hotel Om Vilas", "Hotel Park Green",
        "Hotel Nandgaon", "Hotel Seven Seas", "Hotel Vijaigarh Kothi", "Hotel Stay Banaras", "Hotel Landmark",
        "Hotel Sapphire Grand", "Hotel Westinn", "Hotel Balaji Palace", "Hotel Benaras Gharana", "Hotel Bleue Mont",
        "Hotel Buddha Castle", "Hotel Chandra Inn", "Hotel Costa Riviera", "Hotel DS Residency", "Hotel Dev Vanshi",
        "Hotel Dynasty", "Hotel FabHotel Roomers", "Hotel GG Stay Inn", "Hotel GS Residency", "Hotel Ganga Heritage",
        "Hotel Ganga Love", "Hotel Geetatri", "Hotel Golden Lodge", "Hotel Grand Continental", "Hotel Green Park",
        "Hotel Guleria Kothi", "Hotel HHI", "Hotel Harihar", "Hotel Heritage Divine", "Hotel Holy Ganges View",
        "Hotel Imperial", "Hotel Indra", "Hotel Janki Inn", "Hotel Jogi Lodge", "Hotel K.J. International",
        "Hotel Kaaizen Inn", "Hotel Kalawati Palace", "Hotel Kalpataru", "Hotel Kanak", "Hotel Kashi Darshan",
        "Hotel Kashi Dream", "Hotel Kashi Heritage", "Hotel Kashi Nest", "Hotel Kashi Pilgrim", "Hotel Kathiya Baba",
        "Hotel Kavita Residency", "Hotel Kedar Lodge", "Hotel Kennedia", "Hotel Keshari", "Hotel Khushi Paying",
        "Hotel La Vaca", "Hotel Lake View", "Hotel Liberty", "Hotel Lime Villa", "Hotel Local Lok", "Hotel Luxuria",
        "Hotel M.M Grand", "Hotel Maa Durga", "Hotel Maa Gayatri", "Hotel Maa Shakti", "Hotel Maa Vaishno",
        "Hotel Madhavi", "Hotel Magic Leaf", "Hotel Mahamaya", "Hotel Maharana Mahal", "Hotel Manan", "Hotel Manor Ganges",
        "Hotel Marilyn", "Hotel Masroor", "Hotel Mayur", "Hotel Mishra Ganesh", "Hotel Mishra Suites", "Hotel Mohit Stay",
        "Hotel Morpho", "Hotel Mother Hostel", "Hotel Moustache", "Hotel Munna", "Hotel Mykonos", "Hotel Namah Inn",
        "Hotel Nandi Retreat", "Hotel Narayana Haveli", "Hotel Navneeta Grand", "Hotel Neelkanth", "Hotel New Ankit",
        "Hotel Nidhipataye", "Hotel Nirvana Riverview", "Hotel Nivedita", "Hotel OK International", "Hotel ONEOFF",
        "Hotel Omnilay", "Hotel Orange Villa", "Hotel Palette", "Hotel Panchkote Raj", "Hotel Pappu", "Hotel Paramhans",
        "Hotel Pearl White", "Hotel Perfectstayz", "Hotel Pihu", "Hotel Pinaki", "Hotel Prince Diamond", "Hotel Puja Residency",
        "Hotel Puri Inn", "Hotel Purple Lotus", "Hotel Pushpanjali", "Hotel R Square Inn", "Hotel Radiant Kashi",
        "Hotel Raghuvanshi", "Hotel Rahul", "Hotel Rainbow Inn", "Hotel Raj", "Hotel Rajveer Inn", "Hotel Ram Janki",
        "Hotel Rama P Guest House", "Hotel Ramashish Kutir", "Hotel Ramesht", "Hotel Rameshwaram", "Hotel Rashmi Guest House",
        "Hotel Ravindra", "Hotel Ravish", "Hotel Relax", "Hotel Ringus", "Hotel River View", "Hotel Rivatas",
        "Hotel Roadhouse", "Hotel Room Racers", "Hotel Royal Rudraksh", "Hotel Rudra Palace", "Hotel Rudra Vintage",
        "Hotel Rudraksh Residency", "Hotel Rudraksh Villa", "Hotel SARC Inn", "Hotel SLE Residency", "Hotel SOZO Stays",
        "Hotel Sahi Riverview", "Hotel Sampanna Inn", "Hotel Sandhya", "Hotel Sankalp", "Hotel Sankatha", "Hotel Santoor",
        "Hotel Sarnath Palace", "Hotel Satshree Kothi", "Hotel Satsang Lodge", "Hotel Savan", "Hotel Seth Anandram",
        "Hotel Seth Villa", "Hotel Seven's", "Hotel Shailja", "Hotel Shankara", "Hotel Shanti", "Hotel Sheetal Tourist",
        "Hotel Shekhar Palace", "Hotel Shivalik", "Hotel Shivam", "Hotel Shivangan", "Hotel Shivay", "Hotel ShivOham",
        "Hotel Shrayan Ganges", "Hotel Shree Ganesh", "Hotel Shree Ji", "Hotel Shree Kishan", "Hotel Shree Krishna",
        "Hotel Shree Laxmi", "Hotel Shree Maheshwari", "Hotel Shree Mata", "Hotel Shree Nanda", "Hotel Shree P",
        "Hotel Shree Rudra", "Hotel Shree Sai", "Hotel Shree Shakti", "Hotel Shree Shanteshwar", "Hotel Shree Shivay",
        "Hotel Shree Villa", "Hotel Shri Balaji", "Hotel Shri Hari Kunj", "Hotel Shri Homes", "Hotel Shri Ji",
        "Hotel Shri Kashika", "Hotel Shri Krishna Inn", "Hotel Shri Nilayam", "Hotel Shri Ram Janki", "Hotel Shri Sai",
        "Hotel Shri Shivaay", "Hotel Shri Shri Kashi", "Hotel Shrishti", "Hotel Shriveda Grand", "Hotel Shriyash",
        "Hotel Siddhant Palace", "Hotel Siddhivinayak", "Hotel Singh", "Hotel So Nice", "Hotel Somit Warm",
        "Hotel Sona Plaza", "Hotel Southern Grand", "Hotel Sree Kasi Annapurna", "Hotel Sree Purushottam",
        "Hotel Sri Kasi Nattukottai", "Hotel Sri Mahadev", "Hotel Sri Rudra", "Hotel Sri Venkateshwar",
        "Hotel Srishti", "Hotel Stay Inn", "Hotel Sujata", "Hotel Sunrise Meadows", "Hotel Super Hotel O",
        "Hotel Surya", "Hotel Swagat", "Hotel THE NEW VIEW INN", "Hotel Teerth", "Hotel Thakur Ji", "Hotel Thath Banarasiya",
        "Hotel The Bella", "Hotel The Emerald", "Hotel The Grand Ganga", "Hotel The Hobohomes", "Hotel The Kashi Chapter",
        "Hotel The Kashi Kunj", "Hotel The Kashi Residency", "Hotel The Kashi Stays", "Hotel The Kashi Vibe",
        "Hotel The Lavish Stay", "Hotel The Light House", "Hotel The Maheshwar", "Hotel The Millennium Kashi",
        "Hotel The Olivia", "Hotel The Omaya Kashi", "Hotel The Park Green", "Hotel The Pearl", "Hotel The Pinaki",
        "Hotel The Royale Retreat", "Hotel The Sarnath Residency", "Hotel The Seven's", "Hotel The Shivay",
        "Hotel The Triumph", "Hotel The Urban Villa", "Hotel The VIAVARANASI", "Hotel The Village Lake",
        "Hotel The Westinn", "Hotel Tiwari Lodge", "Hotel Tree Baba", "Hotel Tree of Life", "Hotel Treebo Little Buddha",
        "Hotel Treebo Saumendra", "Hotel Trisolaris", "Hotel Triumph", "Hotel UTSAV GRAND", "Hotel Utsav Residency",
        "Hotel V.K. Grand", "Hotel Vachi Villa", "Hotel Vandana", "Hotel Vandana Residency", "Hotel Varanasi Heritage",
        "Hotel Varanasi Inn", "Hotel Varanasi Paradise", "Hotel Varanasi Rest House", "Hotel Ved Home Stays",
        "Hotel Via Ganga Inn", "Hotel Vibe Blu", "Hotel Vijaigarh Kothi", "Hotel Villa Benares", "Hotel Vinayak Plaza",
        "Hotel Vinayak Residency", "Hotel Vindhya Ganga", "Hotel Viraj International", "Hotel Vishwam Residency",
        "Hotel Vishwanath Home Stay", "Hotel Vishwanath Paying Guest", "Hotel Vrrinda Homestay", "Hotel Wander Station",
        "Hotel Well's Inn", "Hotel YK Home Stay", "Hotel Yatri Niwas", "Hotel Yelchiko", "Hotel ZoomStay"
    ]

    # Filter candidates: only those whose name isn't already in master
    to_scrape = [c for c in candidates if c.lower().strip() not in known_master_names][:max_to_process]
    print(f"Total un-scraped candidate hotels: {len(to_scrape)}", flush=True)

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

        saved_count = 0

        for idx, name in enumerate(to_scrape, 1):
            url = f"https://www.google.com/maps/search/{name.replace(' ', '+')}+Varanasi"

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=20000)
                time.sleep(1.8)

                phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                if phone_btn.count() == 0:
                    cards = page.locator('a[href*="/maps/place/"]')
                    if cards.count() > 0:
                        page.evaluate('(el) => el.click()', cards.first.element_handle())
                        time.sleep(1.3)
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
                    addr = "Varanasi, Uttar Pradesh"

                pin = extract_pincode(addr)

                rating = ""
                r_el = page.locator('div[role="main"] span[aria-label*="stars"]')
                if r_el.count() > 0:
                    m = re.search(r'\b([1-5]\.\d)\b', r_el.first.get_attribute("aria-label") or "")
                    if m: rating = m.group(1)

                category = "Hotel"
                n_low = name.lower()
                if "guest house" in n_low: category = "Guest House"
                elif "homestay" in n_low: category = "Homestay"
                elif "hostel" in n_low: category = "Hostel"
                elif "resort" in n_low: category = "Resort"
                elif "dharamshala" in n_low or "ashram" in n_low: category = "Dharamshala"

                row = {
                    "Hotel Name": name,
                    "Contact Number": phone,
                    "Location": addr,
                    "Pin Code": pin,
                    "Category": category,
                    "Rating": rating,
                    "Price Range": "",
                    "Source": "Google Maps (Place Resolution)"
                }

                row_df = pd.DataFrame([row])[COLS]
                row_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                seen_phones.add(phone_digits)
                saved_count += 1
                print(f"  [W9][{idx}/{len(to_scrape)}] [+] SAVED ({saved_count}): {name} => {phone} | {addr[:30]}", flush=True)

            except Exception:
                continue

            time.sleep(0.4)

        browser.close()

    print("\n" + "=" * 65, flush=True)
    print(f"  RECOVERY WORKER 9 COMPLETE! Total saved: {saved_count}", flush=True)
    print("=" * 65, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=str, default="mass_part9.csv")
    parser.add_argument("--max", type=int, default=250)
    args = parser.parse_args()

    run_recovery(args.output, args.max)
