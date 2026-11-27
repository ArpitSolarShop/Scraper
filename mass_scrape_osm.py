"""
Mass OpenStreetMap & Nominatim Hotel Extractor for Varanasi
===========================================================
Queries Nominatim & Overpass across all Varanasi sectors, ghats,
transit hubs, and postal pin codes.
Extracts hotel names, phone numbers, exact road addresses, and pin codes.
Appends directly to hotels_master.csv with deduplication.
"""

import os
import re
import time
import requests
import pandas as pd
from fuzzywuzzy import fuzz

MASTER_CSV = "hotels_master.csv"
COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*"
}


def append_to_master(new_hotels):
    if not new_hotels:
        return 0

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
        updated_phones = 0

        for _, row in new_df.iterrows():
            name = str(row["Hotel Name"]).lower().strip()
            match_idx = -1
            for idx, en in enumerate(existing_names):
                if fuzz.token_sort_ratio(name, en) >= 85:
                    match_idx = idx
                    break

            if match_idx >= 0:
                # Merge phone if existing has none
                curr_phone = str(existing.at[match_idx, "Contact Number"])
                new_phone = str(row["Contact Number"])
                if (curr_phone == "nan" or curr_phone == "N/A" or not curr_phone.strip()) and new_phone != "N/A" and new_phone.strip():
                    existing.at[match_idx, "Contact Number"] = new_phone
                    existing.at[match_idx, "Source"] = str(existing.at[match_idx, "Source"]) + ", " + str(row["Source"])
                    updated_phones += 1
                
                # Merge pin code if missing
                curr_pin = str(existing.at[match_idx, "Pin Code"])
                new_pin = str(row["Pin Code"])
                if (curr_pin == "nan" or not curr_pin.strip()) and new_pin.strip():
                    existing.at[match_idx, "Pin Code"] = new_pin
            else:
                to_add.append(row)
                existing_names.append(name)

        if to_add:
            add_df = pd.DataFrame(to_add)[COLS]
            updated = pd.concat([existing, add_df], ignore_index=True)
            updated.to_csv(MASTER_CSV, index=False)
            print(f"  ✓ Appended {len(to_add)} NEW entries to {MASTER_CSV} (Total: {len(updated)})", flush=True)
            return len(to_add)
        else:
            existing.to_csv(MASTER_CSV, index=False)
            return 0
    else:
        new_df[COLS].to_csv(MASTER_CSV, index=False)
        print(f"  ✓ Created {MASTER_CSV} with {len(new_df)} hotels", flush=True)
        return len(new_df)


def run_nominatim_mass():
    queries = [
        # Ghats & Heritage
        "hotels Assi Ghat Varanasi", "hotels Dashashwamedh Ghat Varanasi", "hotels Godowlia Varanasi",
        "hotels Chowk Varanasi", "hotels Kashi Vishwanath Varanasi", "hotels Manikarnika Varanasi",
        "hotels Harishchandra Ghat Varanasi", "hotels Shivala Varanasi", "hotels Sonarpura Varanasi",
        "hotels Kedar Ghat Varanasi", "hotels Panchganga Varanasi", "hotels Rajghat Varanasi",
        # Central & Railway
        "hotels Cantt Varanasi", "hotels Cantonment Varanasi", "hotels Varanasi Junction",
        "hotels Sigra Varanasi", "hotels Mahmoorganj Varanasi", "hotels Rathyatra Varanasi",
        "hotels Maldahiya Varanasi", "hotels Lahurabir Varanasi", "hotels Chetganj Varanasi",
        "hotels Manduadih Varanasi", "hotels Banaras railway station",
        # South & BHU
        "hotels Lanka Varanasi", "hotels BHU Varanasi", "hotels Bhelupur Varanasi",
        "hotels Durgakund Varanasi", "hotels Ramnagar Varanasi", "hotels Rohaniya Varanasi",
        # North & Sarnath
        "hotels Sarnath Varanasi", "hotels Shivpur Varanasi", "hotels Orderly Bazar Varanasi",
        "hotels Nadesar Varanasi", "hotels Pandeypur Varanasi", "hotels Babatpur Airport Varanasi",
        # Categories
        "guest house Varanasi", "guest house Assi Varanasi", "guest house Ghats Varanasi",
        "homestay Varanasi", "homestay Assi Varanasi", "homestay Ghats Varanasi",
        "hostel Varanasi", "hostel Assi Varanasi", "hostel Ghats Varanasi",
        "dharamshala Varanasi", "dharamshala Godowlia Varanasi", "dharamshala Chowk Varanasi",
        "ashram Varanasi", "ashram Assi Varanasi", "resort Varanasi",
        "lodge Varanasi", "lodge Cantt Varanasi", "lodge Godowlia Varanasi",
        # Pincodes
        "hotel 221001", "hotel 221002", "hotel 221005", "hotel 221010", "hotel 221003", "hotel 221007"
    ]

    print(f"[Nominatim] Running search across {len(queries)} localities...", flush=True)
    seen = set()
    total_new = 0

    for idx, q in enumerate(queries):
        try:
            url = f"https://nominatim.openstreetmap.org/search?q={requests.utils.quote(q)}&format=json&limit=50&addressdetails=1"
            r = requests.get(url, headers=HEADERS, timeout=8)
            if r.status_code == 200:
                items = r.json()
                batch = []
                for it in items:
                    name = it.get("name") or it.get("display_name", "").split(",")[0]
                    name = name.strip()
                    if not name or len(name) < 3 or name.lower() in seen:
                        continue

                    bad_keywords = ["bank", "atm", "school", "college", "hospital", "police", "store", "shop", "station"]
                    if any(b in name.lower() for b in bad_keywords):
                        continue

                    seen.add(name.lower())

                    addr = it.get("address", {})
                    road = addr.get("road", "")
                    suburb = addr.get("suburb", addr.get("neighbourhood", addr.get("subdistrict", "")))
                    city = addr.get("city", "Varanasi")
                    loc_parts = [p for p in [road, suburb, city] if p]
                    location = ", ".join(loc_parts) if loc_parts else "Varanasi"

                    pincode = addr.get("postcode", "")
                    cat = it.get("type", "hotel").replace("_", " ").title()

                    batch.append({
                        "Hotel Name": name,
                        "Contact Number": "N/A",
                        "Location": location,
                        "Pin Code": pincode,
                        "Category": cat,
                        "Rating": "",
                        "Price Range": "",
                        "Source": "OSM/Nominatim"
                    })

                if batch:
                    added = append_to_master(batch)
                    total_new += added
                    print(f"[{idx+1}/{len(queries)}] {q} -> +{added} unique added", flush=True)
            time.sleep(0.8)
        except Exception as e:
            print(f"  Error on {q}: {e}", flush=True)

    print(f"\n[Nominatim] Finished! Total new unique added: {total_new}", flush=True)


def run_overpass_fast():
    print("[Overpass] Running fast query for central Varanasi accommodations...", flush=True)
    query = """[out:json][timeout:15];
(
  node["tourism"~"hotel|guest_house|hostel|motel"](25.26,82.96,25.35,83.04);
  way["tourism"~"hotel|guest_house|hostel|motel"](25.26,82.96,25.35,83.04);
);
out tags center;"""
    try:
        r = requests.post("https://lz4.overpass-api.de/api/interpreter", data={"data": query}, headers=HEADERS, timeout=20)
        if r.status_code == 200:
            elements = r.json().get("elements", [])
            print(f"  → Found {len(elements)} elements from Overpass", flush=True)
            batch = []
            for el in elements:
                tags = el.get("tags", {})
                name = tags.get("name")
                if not name or len(name.strip()) < 3:
                    continue
                phone = tags.get("phone") or tags.get("contact:phone") or "N/A"
                street = tags.get("addr:street", "")
                suburb = tags.get("addr:suburb", "Varanasi")
                loc = f"{street}, {suburb}".strip(", ") if street else "Varanasi"
                pincode = tags.get("addr:postcode", "")
                cat = tags.get("tourism", "hotel").title()

                batch.append({
                    "Hotel Name": name.strip(),
                    "Contact Number": phone,
                    "Location": loc,
                    "Pin Code": pincode,
                    "Category": cat,
                    "Rating": "",
                    "Price Range": "",
                    "Source": "OpenStreetMap"
                })
            append_to_master(batch)
    except Exception as e:
        print(f"  Overpass fast query failed: {e}", flush=True)


if __name__ == "__main__":
    print("=" * 60, flush=True)
    print("  MASS OSM & NOMINATIM EXTRACTOR", flush=True)
    print("=" * 60, flush=True)
    run_overpass_fast()
    run_nominatim_mass()
