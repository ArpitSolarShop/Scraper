"""
Varanasi Hotels Scraper
=======================
Scrapes Hotel Name, Contact Number, and Location for hotels in Varanasi
from MapsOfIndia.com — a directory that openly lists hotel details including
phone numbers, addresses, star ratings, and room details.

Output: hotels_varanasi.csv
"""

import pandas as pd
import requests
from bs4 import BeautifulSoup
import re


# ─── Source ───────────────────────────────────────────────────────────

SOURCE_URL = "https://www.mapsofindia.com/hotels-india/uttarpradesh/varanasi.html"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ─── Scraper ──────────────────────────────────────────────────────────

def scrape_hotels():
    """
    Parse the MapsOfIndia Varanasi hotels page.
    
    The HTML structure is:
      <strong>Hotel Name</strong><br />
      Address : ...<br />
      City : Varanasi<br />
      State : Uttar Pradesh<br />
      Pin Code : ...<br />
      Phone No. : ...<br />
      ...
    Each hotel is inside a <li> within a <td> inside a <table class="tableizer-table">.
    """
    print(f"Fetching {SOURCE_URL}...")
    response = requests.get(SOURCE_URL, headers=HEADERS, timeout=20)
    response.raise_for_status()
    print(f"  → Status: {response.status_code}, Size: {len(response.text)} bytes")

    soup = BeautifulSoup(response.text, "lxml")

    hotels = []

    # Each hotel is in a <li> inside tables with class "tableizer-table"
    # The hotel name is inside a <strong> tag
    hotel_items = soup.select("table.tableizer-table li")

    print(f"  → Found {len(hotel_items)} hotel entries")

    for item in hotel_items:
        # Get full text content for parsing
        raw_html = str(item)
        text = item.get_text(separator="\n")

        # ── Hotel Name ──
        strong = item.find("strong")
        name = strong.get_text(strip=True) if strong else "Unknown"

        # ── Phone Number ──
        phone = "N/A"
        phone_match = re.search(
            r'Phone\s*No\.?\s*:?\s*(.+?)(?:\n|$)',
            text, re.IGNORECASE
        )
        if phone_match:
            phone = phone_match.group(1).strip()
            # Clean trailing labels like "Fax No.", "Email ID"
            phone = re.split(r'(?:Fax|Email|Website|Type|Rooms)', phone, flags=re.IGNORECASE)[0].strip()
            phone = phone.rstrip(',').strip()

        # ── Address / Location ──
        address = "Varanasi"
        addr_match = re.search(
            r'Address\s*:?\s*(.+?)(?:\n|$)',
            text, re.IGNORECASE
        )
        if addr_match:
            address = addr_match.group(1).strip()
            # Append city if not already present
            if "varanasi" not in address.lower():
                address = f"{address}, Varanasi"

        # ── Star Rating (bonus info) ──
        star_type = "N/A"
        type_match = re.search(
            r'Type\s*:?\s*(.+?)(?:\n|$)',
            text, re.IGNORECASE
        )
        if type_match:
            star_type = type_match.group(1).strip()
            star_type = re.split(r'(?:Rooms|Maximum|Minimum)', star_type, flags=re.IGNORECASE)[0].strip()

        # ── Pin Code ──
        pin_code = ""
        pin_match = re.search(r'Pin\s*Code\s*:?\s*(\d{6})', text, re.IGNORECASE)
        if pin_match:
            pin_code = pin_match.group(1)

        hotels.append({
            "Hotel Name": name,
            "Contact Number": phone,
            "Location": address,
            "Pin Code": pin_code,
            "Category": star_type,
        })

    return hotels


# ─── Main ─────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  VARANASI HOTELS SCRAPER")
    print("  Source: MapsOfIndia.com")
    print("  Fields: Hotel Name, Contact Number, Location")
    print("=" * 60)

    hotels = scrape_hotels()

    if not hotels:
        print("\n✗ No hotels found. The page structure may have changed.")
        return

    df = pd.DataFrame(hotels)
    df["Source"] = "MapsOfIndia"

    # Stats
    has_phone = (df["Contact Number"] != "N/A").sum()
    print(f"\n{'=' * 60}")
    print(f"  RESULTS:")
    print(f"    Total Hotels  : {len(df)}")
    print(f"    With Phone    : {has_phone}")
    print(f"    Without Phone : {len(df) - has_phone}")
    print(f"{'=' * 60}")

    # Show all
    print("\n" + df.to_string(index=False))

    # Append to master CSV
    append_to_master(df)


def append_to_master(new_df):
    """Append new hotels to hotels_master.csv, skipping duplicates."""
    import os
    from fuzzywuzzy import fuzz

    MASTER = "hotels_master.csv"
    COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

    # Ensure all columns exist in new data
    for col in COLS:
        if col not in new_df.columns:
            new_df[col] = ""

    if os.path.exists(MASTER):
        existing = pd.read_csv(MASTER)
        existing_names = existing["Hotel Name"].str.lower().str.strip().tolist()

        # Only add hotels that don't already exist (fuzzy match)
        new_hotels = []
        for _, row in new_df.iterrows():
            name = str(row["Hotel Name"]).lower().strip()
            is_dup = any(fuzz.token_sort_ratio(name, en) >= 85 for en in existing_names)
            if not is_dup:
                new_hotels.append(row)

        if new_hotels:
            new_rows = pd.DataFrame(new_hotels)[COLS]
            combined = pd.concat([existing, new_rows], ignore_index=True)
            combined.to_csv(MASTER, index=False)
            print(f"\n✓ Added {len(new_hotels)} NEW hotels to {MASTER} (total: {len(combined)})")
        else:
            print(f"\n✓ No new hotels to add. {MASTER} already has all {len(existing)} hotels.")
    else:
        new_df[COLS].to_csv(MASTER, index=False)
        print(f"\n✓ Created {MASTER} with {len(new_df)} hotels")


if __name__ == "__main__":
    main()

