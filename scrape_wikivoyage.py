"""
Wikivoyage Hotel Scraper
========================
Extracts verified Varanasi accommodations from the Wikivoyage Sleep guide,
including hotel names, contact phone numbers, street addresses, and prices.
Appends directly to hotels_master.csv with deduplication.
"""

import os
import re
import requests
import pandas as pd
from bs4 import BeautifulSoup
from fuzzywuzzy import fuzz

MASTER_CSV = "hotels_master.csv"
COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]


def scrape_wikivoyage():
    print("[Wikivoyage] Fetching Varanasi travel guide...")
    url = "https://en.wikivoyage.org/wiki/Varanasi"
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200:
            print(f"[Wikivoyage] HTTP Error: {r.status_code}")
            return []
    except Exception as e:
        print(f"[Wikivoyage] Network Error: {e}")
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    sleep_span = soup.find(id="Sleep")
    if not sleep_span:
        print("[Wikivoyage] 'Sleep' section not found")
        return []

    parent = sleep_span.parent
    hotels = []
    current_category = "Budget / Mid-range"

    for sib in parent.find_next_siblings():
        if sib.name == "h2":
            break
        if sib.name == "h3":
            current_category = sib.get_text(strip=True)
            continue

        for v in sib.select(".vcard"):
            name_el = v.select_one(".listing-name, .fn")
            if not name_el:
                continue
            name = name_el.get_text(strip=True)
            if not name or len(name) < 3:
                continue

            phone_el = v.select_one(".listing-phone, .tel")
            phone = phone_el.get_text(strip=True) if phone_el else "N/A"

            addr_el = v.select_one(".listing-address, .adr")
            addr = addr_el.get_text(strip=True) if addr_el else "Varanasi"

            price_el = v.select_one(".listing-price")
            price = price_el.get_text(strip=True) if price_el else ""

            # Extract pincode if in address
            pincode = ""
            pin_match = re.search(r'\b(221\d{3})\b', addr)
            if pin_match:
                pincode = pin_match.group(1)

            hotels.append({
                "Hotel Name": name,
                "Contact Number": phone,
                "Location": addr,
                "Pin Code": pincode,
                "Category": current_category,
                "Rating": "",
                "Price Range": price,
                "Source": "Wikivoyage"
            })

    print(f"[Wikivoyage] Extracted {len(hotels)} accommodation listings.")
    return hotels


def append_to_master(new_hotels):
    if not new_hotels:
        return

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
            # check fuzzy dup
            match_idx = -1
            for idx, en in enumerate(existing_names):
                if fuzz.token_sort_ratio(name, en) >= 85:
                    match_idx = idx
                    break

            if match_idx >= 0:
                # Update phone if existing has none
                curr_phone = str(existing.at[match_idx, "Contact Number"])
                new_phone = str(row["Contact Number"])
                if (curr_phone == "nan" or curr_phone == "N/A" or not curr_phone.strip()) and new_phone != "N/A" and new_phone.strip():
                    existing.at[match_idx, "Contact Number"] = new_phone
                    existing.at[match_idx, "Source"] = str(existing.at[match_idx, "Source"]) + ", Wikivoyage"
            else:
                to_add.append(row)
                existing_names.append(name)

        if to_add:
            add_df = pd.DataFrame(to_add)[COLS]
            updated = pd.concat([existing, add_df], ignore_index=True)
            updated.to_csv(MASTER_CSV, index=False)
            print(f"✓ Added {len(to_add)} NEW hotels to {MASTER_CSV} (Total: {len(updated)})")
        else:
            existing.to_csv(MASTER_CSV, index=False)
            print(f"✓ Updated existing entries in {MASTER_CSV} (Total: {len(existing)})")
    else:
        new_df[COLS].to_csv(MASTER_CSV, index=False)
        print(f"✓ Created {MASTER_CSV} with {len(new_df)} hotels")


if __name__ == "__main__":
    results = scrape_wikivoyage()
    append_to_master(results)
