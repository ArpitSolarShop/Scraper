"""
Varanasi Kirana & General Stores OpenStreetMap Scraper
======================================================
Queries Overpass API for all convenience, general, grocery, supermarket,
and daily-needs stores across Greater Varanasi.
"""

import os
import re
import requests
import pandas as pd

COLS = ["Store Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Source"]
OUTPUT_CSV = "kirana_osm.csv"

HEADERS = {
    "User-Agent": "VaranasiKiranaScraper/1.0 (contact: admin@local.dev)",
    "Accept": "application/json"
}

def format_phone(phone_raw):
    if not phone_raw:
        return ""
    p = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'\D', '', p)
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
    elif len(digits) >= 10:
        d10 = digits[-10:]
        if d10[0] in "6789":
            return f"+91-{d10[:5]}-{d10[5:]}"
    return ""

def scrape_osm():
    print("=" * 65)
    print("  SCRAPING OPENSTREETMAP FOR VARANASI KIRANA & GENERAL STORES")
    print("=" * 65)

    # Bounding box covers Greater Varanasi: south 25.15 to north 25.48, west 82.80 to east 83.18
    query = """[out:json][timeout:35];
    (
      node["shop"~"convenience|general|supermarket|grocery|department_store|kiosk|food"](25.15,82.80,25.48,83.18);
      way["shop"~"convenience|general|supermarket|grocery|department_store|kiosk|food"](25.15,82.80,25.48,83.18);
    );
    out tags center;"""

    servers = [
        "https://lz4.overpass-api.de/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

    elements = []
    for srv in servers:
        try:
            print(f"Querying Overpass endpoint: {srv}...")
            r = requests.post(srv, data={"data": query}, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                elements = r.json().get("elements", [])
                print(f"  Successfully retrieved {len(elements)} elements from OSM.")
                break
        except Exception as e:
            print(f"  Endpoint {srv} failed: {e}")

    records = []
    seen = set()

    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("name:en") or tags.get("name:hi") or ""
        name = name.strip()
        if not name or len(name) < 3:
            continue

        name_lower = name.lower()
        if name_lower in seen:
            continue
        seen.add(name_lower)

        shop_type = tags.get("shop", "grocery")
        category_map = {
            "convenience": "Kirana Store",
            "general": "General Store",
            "supermarket": "Supermarket",
            "grocery": "Grocery Store",
            "department_store": "Departmental Store",
            "food": "Food & Daily Needs",
            "kiosk": "General Merchant / Kiosk"
        }
        category = category_map.get(shop_type, "Kirana & General Store")

        phone_raw = tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or ""
        phone = format_phone(phone_raw)

        # Address construction
        street = tags.get("addr:street", "")
        housenumber = tags.get("addr:housenumber", "")
        suburb = tags.get("addr:suburb", tags.get("addr:neighbourhood", tags.get("addr:subdistrict", "")))
        city = tags.get("addr:city", "Varanasi")
        postcode = tags.get("addr:postcode", "")

        addr_parts = [p for p in [housenumber, street, suburb, city, "Uttar Pradesh"] if p]
        location = ", ".join(addr_parts) if addr_parts else "Varanasi, Uttar Pradesh"

        records.append({
            "Store Name": name,
            "Contact Number": phone,
            "Location": location,
            "Pin Code": postcode,
            "Category": category,
            "Rating": "",
            "Source": "OpenStreetMap"
        })

    df = pd.DataFrame(records, columns=COLS)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"  ✓ Saved {len(df)} stores to {OUTPUT_CSV}")
    return df

if __name__ == "__main__":
    scrape_osm()
