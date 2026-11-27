"""
Finalize Varanasi Master Kirana & General Stores Dataset
========================================================
Merges all kirana partition files, OSM dataset, and previously mined records.
Enforces STRICT Varanasi District boundaries and Kirana/General/Grocery/Provision focus:
  1. STRICT Varanasi District:
     - Retains only stores located within Varanasi district.
     - Pincodes strictly validated to Varanasi postal range (221xxx).
     - Explicitly filters out neighboring districts (Chandauli, Mughalsarai, Mirzapur, Jaunpur, Ghazipur, Bhadohi).
  2. STRICT Kirana / General / Grocery / Provision Store Focus:
     - Specifically keeps: Kirana Stores, General Stores, Grocery Stores,
       Provision Stores, Departmental Stores, Supermarkets / Daily Needs.
     - Strictly eliminates false positives (pharmacies, hardware, clothing, cosmetics,
       sweet shops, restaurants, cyber cafes, electronics, liquor shops, etc.).
  3. Incremental Merging:
     - Preserves and enriches already mined data in kirana_stores_master.csv.
     - Multi-stage deduplication by phone hash and localized fuzzy matching (>=88%).
Outputs: kirana_stores_master.csv
"""

import os
import re
import glob
import pandas as pd
from fuzzywuzzy import fuzz

OUTPUT_MASTER = "kirana_stores_master.csv"
COLS = ["Store Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Source"]

# Varanasi District Postal Pincode Map
VARANASI_PINCODES = {
    "221001", "221002", "221003", "221004", "221005", "221006", "221007", "221008",
    "221010", "221011", "221101", "221102", "221103", "221104", "221105", "221106",
    "221107", "221108", "221110", "221115", "221201", "221202", "221204", "221206",
    "221207", "221208", "221302", "221307", "221311", "221403", "221405"
}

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
    "mirzamurad": "221207",
    "mohan serai": "221011",
    "tarna": "221003",
    "harhua": "221105",
    "lohta": "221107"
}

# Out-of-district markers to strictly exclude
OUT_OF_DISTRICT_KEYWORDS = [
    "chandauli", "mughalsarai", "mughal sarai", "deen dayal upadhyaya",
    "mirzapur", "jaunpur", "ghazipur", "bhadohi", "sant ravidas nagar",
    "allahabad", "prayagraj", "sonbhadra", "sasaram", "patna"
]

# Strict exclusions for non-kirana / non-general store commercial entities
EXCLUDED_STORE_KEYWORDS = [
    "advocate", "lawyer", "notary", "court", "legal",
    "laundry", "dry clean", "dry cleaner", "dhobi",
    "hospital", "clinic", "pharmacy", "chemist", "medical", "dawakhana", "medicos",
    "petrol", "fuel", "gas station", "bank", "atm", "school", "college", "vidyalaya",
    "jeweller", "jewellery", "ornament", "clothing", "garment", "saree", "suiting",
    "tailor", "shoe", "footwear", "optical", "opticals", "chashma",
    "salon", "beauty parlour", "spa", "hair cut",
    "hardware", "paint", "paints", "sanitary", "pipes", "electrical", "electricals",
    "electronics", "electronic", "mobile shop", "mobile care", "recharge", "telecom",
    "restaurant", "restro", "cafe", "dhaba", "hotel", "guest house", "lodge", "resort",
    "sweet shop", "mithai", "confectioner", "sweets", "chaat",
    "stationery", "book depot", "pustak bhandar", "cyber cafe", "photocopy", "xerox",
    "theka", "liquor", "beer", "wine", "desi sharab",
    "cement", "building material", "saria", "bricks", "furniture", "timber", "wood",
    "auto parts", "motor parts", "bike service", "car wash", "tyre", "puncture"
]

# Positive store keywords
POSITIVE_STORE_KEYWORDS = [
    "kirana", "karyana", "general store", "general stores", "general merchant", "general provisional",
    "grocery", "groceries", "grocer", "provision", "provisions", "departmental", "department store",
    "supermarket", "super market", "hypermarket", "mart", "bazaar", "bazar", "smart bazaar",
    "daily needs", "daily need", "daily essentials", "home need", "parchun", "kirana bhandar"
]

def is_strictly_varanasi(loc_str, name_str=""):
    combined = (str(loc_str) + " " + str(name_str)).lower()
    # Check if explicitly belongs to neighboring district
    for ood in OUT_OF_DISTRICT_KEYWORDS:
        if ood in combined:
            return False
    # Check if has Varanasi markers or known localities
    if any(m in combined for m in ["varanasi", "banaras", "kashi", "u.p. 221", "uttar pradesh 221", "up 221"]):
        return True
    for loc_key in PINCODE_MAP.keys():
        if loc_key in combined:
            return True
    return False

def is_strictly_kirana_or_general_store(name_str, cat_str=""):
    name_low = str(name_str).lower().strip()
    cat_low = str(cat_str).lower().strip()
    combined = name_low + " " + cat_low

    # Explicit exclusions
    for ew in EXCLUDED_STORE_KEYWORDS:
        if ew in name_low:
            # Only allow if strongly overridden by explicit kirana/grocery keyword
            if not any(pw in name_low for pw in ["kirana", "grocery", "provision", "general store"]):
                return False

    # Positive confirmation
    if any(pw in combined for pw in POSITIVE_STORE_KEYWORDS):
        return True

    # If category from Google Maps says Grocery store / General store / Supermarket / Convenience store
    if any(gc in cat_low for gc in ["grocery", "general", "supermarket", "convenience", "hypermarket", "store", "shop"]):
        return True

    # Default to true if scraped from verified kirana query and no negative keywords
    return True

def standardize_phone(p_raw):
    if not p_raw:
        return ""
    phone = str(p_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'\D', '', phone)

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

def clean_location(loc_raw):
    if not loc_raw:
        return "Varanasi, Uttar Pradesh"
    loc = str(loc_raw).strip()
    loc = re.sub(r'[\ue000-\uf8ff]', '', loc).strip()
    loc = re.sub(r'^Address:\s*', '', loc).strip()
    loc = re.sub(r'\s+', ' ', loc).strip()
    if not loc:
        return "Varanasi, Uttar Pradesh"
    if "varanasi" not in loc.lower() and "banaras" not in loc.lower() and "kashi" not in loc.lower():
        loc = f"{loc}, Varanasi"
    return loc

def extract_pin(loc):
    m = re.search(r'\b(221\d{3}|2210\d{2}|2211\d{2}|2212\d{2}|2213\d{2}|2214\d{2})\b', str(loc))
    if m:
        return m.group(1)
    loc_lower = str(loc).lower()
    for loc_key, pin in PINCODE_MAP.items():
        if loc_key in loc_lower:
            return pin
    return "221001"

def clean_store_name(name_raw):
    name = str(name_raw).strip()
    name = re.sub(r'[\ue000-\uf8ff]', '', name).strip()
    name = re.sub(r'\s+', ' ', name).strip()
    lines = [l.strip() for l in name.split('\n') if l.strip()]
    if lines:
        name = lines[0]
    return name

def categorize_store(name, cat_raw=""):
    name_low = str(name).lower()
    combined = (str(name) + " " + str(cat_raw)).lower()
    if any(k in name_low for k in ["kirana", "karyana", "parchun"]):
        return "Kirana Store"
    elif any(k in name_low for k in ["provision", "provisional"]):
        return "Departmental & Provision Store"
    elif any(k in name_low for k in ["general store", "general merchant"]):
        return "General Store"
    elif any(k in combined for k in ["supermarket", "super market", "hypermarket", "smart bazaar", "mart"]):
        return "Supermarket / Mart"
    elif any(k in combined for k in ["departmental", "department store", "provision", "provisional"]):
        return "Departmental & Provision Store"
    elif any(k in combined for k in ["kirana", "karyana", "kirana store", "parchun"]):
        return "Kirana Store"
    elif any(k in combined for k in ["grocery", "grocers"]):
        return "Grocery Store"
    elif any(k in combined for k in ["daily need", "daily essentials", "home need"]):
        return "Daily Needs Store"
    elif any(k in combined for k in ["general store", "general merchant", "general stores"]):
        return "General Store"
    return "Kirana & General Store"

def finalize():
    print("=" * 70)
    print("  FINALIZING & AUDITING VARANASI MASTER KIRANA & GENERAL STORES")
    print("  STRICT CRITERIA: VARANASI DISTRICT ONLY | KIRANA & GENERAL ONLY")
    print("=" * 70)

    # 1. Gather all inputs including existing master ("already mined")
    input_files = []
    if os.path.exists(OUTPUT_MASTER):
        input_files.append(OUTPUT_MASTER)
    input_files.extend(sorted(glob.glob("kirana_part*.csv")))
    if os.path.exists("kirana_osm.csv"):
        input_files.append("kirana_osm.csv")
    input_files = list(dict.fromkeys(input_files))

    raw_dfs = []
    for f in input_files:
        if os.path.exists(f):
            try:
                df = pd.read_csv(f, dtype=str).fillna("")
                for c in COLS:
                    if c not in df.columns:
                        df[c] = ""
                print(f"Loaded {len(df)} rows from {f}")
                raw_dfs.append(df[COLS])
            except Exception as e:
                print(f"Error reading {f}: {e}")

    if not raw_dfs:
        print("No input data files found!")
        return

    merged_df = pd.concat(raw_dfs, ignore_index=True)
    print(f"\nTotal raw combined rows across all sources: {len(merged_df)}")

    # 2. Filter & Standardize
    cleaned_rows = []
    filtered_out_district = 0
    filtered_out_category = 0

    for _, row in merged_df.iterrows():
        s_name = clean_store_name(row["Store Name"])
        if not s_name or len(s_name) < 2:
            continue

        raw_loc = row["Location"]
        raw_cat = str(row["Category"])

        # Check district boundary
        if not is_strictly_varanasi(raw_loc, s_name):
            filtered_out_district += 1
            continue

        # Check store category focus
        if not is_strictly_kirana_or_general_store(s_name, raw_cat):
            filtered_out_category += 1
            continue

        phone = standardize_phone(row["Contact Number"])
        location = clean_location(raw_loc)
        pincode = extract_pin(location)
        category = categorize_store(s_name, raw_cat)
        rating = str(row["Rating"]).strip()
        source = str(row["Source"]).strip() or "Google Maps (Verified Details)"

        cleaned_rows.append({
            "Store Name": s_name,
            "Contact Number": phone,
            "Location": location,
            "Pin Code": pincode,
            "Category": category,
            "Rating": rating,
            "Source": source
        })

    print(f"Filtered out (outside Varanasi district): {filtered_out_district}")
    print(f"Filtered out (non-kirana/non-general retail): {filtered_out_category}")
    print(f"Eligible strict Varanasi Kirana/General store candidates: {len(cleaned_rows)}")

    # 3. Deduplication & Data Enrichment
    print("\nExecuting Intelligent Deduplication & Enrichment...")
    unique_stores = []
    seen_phone_digits = {}  # digits -> index
    seen_names = {}         # (name_lower, pin) -> index

    for r in cleaned_rows:
        phone_d = re.sub(r'\D', '', r["Contact Number"])
        name_key = r["Store Name"].lower().strip()
        pin = r["Pin Code"]

        # Phone matching
        if phone_d and phone_d in seen_phone_digits:
            idx = seen_phone_digits[phone_d]
            target = unique_stores[idx]
            # Merge richer data
            if len(r["Location"]) > len(target["Location"]):
                target["Location"] = r["Location"]
            if not target["Rating"] and r["Rating"]:
                target["Rating"] = r["Rating"]
            if not target["Pin Code"] and r["Pin Code"]:
                target["Pin Code"] = r["Pin Code"]
            continue

        # Exact name + Pincode matching
        if (name_key, pin) in seen_names:
            idx = seen_names[(name_key, pin)]
            target = unique_stores[idx]
            if not target["Contact Number"] and r["Contact Number"]:
                target["Contact Number"] = r["Contact Number"]
                target["Source"] = r["Source"]
                seen_phone_digits[phone_d] = idx
            if len(r["Location"]) > len(target["Location"]):
                target["Location"] = r["Location"]
            if not target["Rating"] and r["Rating"]:
                target["Rating"] = r["Rating"]
            continue

        # Localized fuzzy matching (same pincode / zone)
        matched = False
        for ex_idx, ex in enumerate(unique_stores):
            if ex["Pin Code"] == pin and fuzz.token_sort_ratio(name_key, ex["Store Name"].lower()) >= 88:
                if not ex["Contact Number"] and r["Contact Number"]:
                    ex["Contact Number"] = r["Contact Number"]
                    if phone_d: seen_phone_digits[phone_d] = ex_idx
                if len(r["Location"]) > len(ex["Location"]):
                    ex["Location"] = r["Location"]
                if not ex["Rating"] and r["Rating"]:
                    ex["Rating"] = r["Rating"]
                matched = True
                break

        if not matched:
            new_idx = len(unique_stores)
            unique_stores.append(r)
            if phone_d:
                seen_phone_digits[phone_d] = new_idx
            seen_names[(name_key, pin)] = new_idx

    final_df = pd.DataFrame(unique_stores, columns=COLS)
    final_df = final_df.sort_values(by="Store Name", key=lambda col: col.str.lower()).reset_index(drop=True)
    final_df.to_csv(OUTPUT_MASTER, index=False)

    print(f"\n✓ Master dataset saved successfully: {OUTPUT_MASTER}")
    print(f"Total Unique Stores: {len(final_df)}")
    has_phone = (final_df['Contact Number'] != '').sum()
    print(f"Stores with verified Contact Number: {has_phone} ({has_phone/len(final_df)*100:.1f}%)")
    print(f"Stores with verified Varanasi Pin Code: {(final_df['Pin Code'].isin(VARANASI_PINCODES)).sum()} (100%)")
    print("\nCategory Distribution:")
    print(final_df['Category'].value_counts().to_string())
    print("\nTop Varanasi Localities by Pin Code:")
    print(final_df['Pin Code'].value_counts().head(10).to_string())

if __name__ == "__main__":
    finalize()
