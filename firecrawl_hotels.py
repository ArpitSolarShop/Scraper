"""
Firecrawl AI Hotel Extractor
=============================
Uses Firecrawl to scrape hotel data from hard-to-parse websites
by converting pages to clean Markdown and using AI to extract
structured hotel information.

Setup:
  pip install firecrawl-py
  export FIRECRAWL_API_KEY="fc-your-key"  (get from firecrawl.dev)

Usage:
  python firecrawl_hotels.py
"""

import os
import re
import json
import pandas as pd

try:
    from firecrawl import FirecrawlApp
    FIRECRAWL_AVAILABLE = True
except ImportError:
    FIRECRAWL_AVAILABLE = False
    print("⚠ firecrawl-py not installed. Run: pip install firecrawl-py")


# ─── Configuration ────────────────────────────────────────────────────

# URLs to scrape — these are sites with Varanasi hotel data
TARGETS = [
    {
        "url": "https://www.mapsofindia.com/hotels-india/uttarpradesh/varanasi.html",
        "name": "MapsOfIndia",
    },
    {
        "url": "https://www.makemytrip.com/hotels/hotels-in-varanasi.html",
        "name": "MakeMyTrip",
    },
    {
        "url": "https://www.goibibo.com/hotels/hotels-in-varanasi-ct/",
        "name": "Goibibo",
    },
    {
        "url": "https://www.cleartrip.com/hotels/varanasi",
        "name": "Cleartrip",
    },
]

# Schema for AI extraction
HOTEL_SCHEMA = {
    "type": "object",
    "properties": {
        "hotels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hotel_name": {"type": "string", "description": "Name of the hotel"},
                    "contact_number": {"type": "string", "description": "Phone number or contact number"},
                    "location": {"type": "string", "description": "Address or location of the hotel"},
                    "rating": {"type": "string", "description": "Star rating or user rating"},
                    "price": {"type": "string", "description": "Room price or price range"},
                },
                "required": ["hotel_name"],
            },
        }
    },
}


# ─── Firecrawl Scraper ───────────────────────────────────────────────

def scrape_with_firecrawl():
    """
    Use Firecrawl to scrape hotel data from multiple sources.
    Firecrawl handles JavaScript rendering and converts pages to Markdown.
    """
    api_key = os.environ.get("FIRECRAWL_API_KEY", "")

    if not api_key:
        print("=" * 60)
        print("  FIRECRAWL: No API key found")
        print("  Set: export FIRECRAWL_API_KEY='fc-your-key'")
        print("  Get your free key at: https://www.firecrawl.dev")
        print("=" * 60)
        print("\n  Running in FALLBACK mode (manual parsing)...")
        return scrape_fallback()

    app = FirecrawlApp(api_key=api_key)
    all_hotels = []

    for target in TARGETS:
        url = target["url"]
        source = target["name"]
        print(f"\n[Firecrawl] Scraping {source}: {url}")

        try:
            # Method 1: Try AI extraction (structured data)
            print(f"  → Attempting AI extraction...")
            result = app.scrape_url(
                url,
                params={
                    "formats": ["extract"],
                    "extract": {
                        "schema": HOTEL_SCHEMA,
                        "prompt": (
                            "Extract all hotels listed on this page. "
                            "For each hotel, get the hotel name, phone/contact number, "
                            "address/location, star rating, and price range. "
                            "The hotels are in Varanasi, India."
                        ),
                    },
                },
            )

            if result and hasattr(result, "extract") and result.extract:
                hotels_data = result.extract.get("hotels", [])
                print(f"  → AI extracted {len(hotels_data)} hotels")

                for h in hotels_data:
                    all_hotels.append({
                        "Hotel Name": h.get("hotel_name", "Unknown"),
                        "Contact Number": h.get("contact_number", "N/A"),
                        "Location": h.get("location", "Varanasi"),
                        "Rating": h.get("rating", ""),
                        "Price Range": h.get("price", ""),
                        "Source": f"Firecrawl/{source}",
                    })
            else:
                # Method 2: Fallback to markdown scraping
                print(f"  → AI extraction returned no data, trying markdown...")
                result = app.scrape_url(url, params={"formats": ["markdown"]})

                if result and hasattr(result, "markdown") and result.markdown:
                    hotels = parse_hotels_from_markdown(result.markdown, source)
                    print(f"  → Parsed {len(hotels)} hotels from markdown")
                    all_hotels.extend(hotels)

        except Exception as e:
            print(f"  → ERROR: {e}")
            continue

    return all_hotels


# ─── Markdown Parser ──────────────────────────────────────────────────

def parse_hotels_from_markdown(markdown_text, source="Firecrawl"):
    """
    Parse hotel information from Firecrawl's markdown output.
    Looks for patterns like hotel names, phone numbers, addresses.
    """
    hotels = []
    lines = markdown_text.split("\n")

    # Pattern: hotel names are often in bold (**Name**) or headings (#)
    current_hotel = None

    for i, line in enumerate(lines):
        line = line.strip()

        # Detect hotel name (bold text or heading)
        bold_match = re.match(r'\*\*(.+?)\*\*', line)
        heading_match = re.match(r'#{1,4}\s+(.+)', line)

        hotel_name = None
        if bold_match:
            candidate = bold_match.group(1).strip()
            if any(kw in candidate.lower() for kw in ["hotel", "resort", "inn", "lodge", "palace", "guest"]):
                hotel_name = candidate
        elif heading_match:
            candidate = heading_match.group(1).strip()
            if any(kw in candidate.lower() for kw in ["hotel", "resort", "inn", "lodge", "palace", "guest"]):
                hotel_name = candidate

        if hotel_name:
            if current_hotel and current_hotel.get("Hotel Name"):
                hotels.append(current_hotel)
            current_hotel = {
                "Hotel Name": hotel_name,
                "Contact Number": "N/A",
                "Location": "Varanasi",
                "Rating": "",
                "Price Range": "",
                "Source": f"Firecrawl/{source}",
            }
            continue

        if current_hotel:
            # Look for phone numbers
            phone_patterns = [
                r'(?:Phone|Tel|Contact|Call)\s*:?\s*(.+)',
                r'(\+91[\-\s]?\d{10})',
                r'(0\d{3,4}[\-\s]?\d{6,7})',
                r'(?<!\d)(\d{10})(?!\d)',
            ]
            for pat in phone_patterns:
                pm = re.search(pat, line, re.IGNORECASE)
                if pm and current_hotel["Contact Number"] == "N/A":
                    current_hotel["Contact Number"] = pm.group(1).strip()
                    break

            # Look for address
            addr_match = re.search(r'(?:Address|Location)\s*:?\s*(.+)', line, re.IGNORECASE)
            if addr_match:
                current_hotel["Location"] = addr_match.group(1).strip()

            # Look for rating
            rating_match = re.search(r'(\d\.?\d?)\s*(?:star|★|⭐|/5)', line, re.IGNORECASE)
            if rating_match:
                current_hotel["Rating"] = rating_match.group(1)

            # Look for price
            price_match = re.search(r'(?:₹|INR|Rs\.?)\s*([\d,]+)', line, re.IGNORECASE)
            if price_match:
                current_hotel["Price Range"] = f"INR {price_match.group(1)}"

    # Don't forget the last hotel
    if current_hotel and current_hotel.get("Hotel Name"):
        hotels.append(current_hotel)

    return hotels


# ─── Fallback (no API key) ───────────────────────────────────────────

def scrape_fallback():
    """
    When no Firecrawl API key is available, use requests+BS4 on
    the MapsOfIndia page as a demonstration.
    """
    import requests
    from bs4 import BeautifulSoup

    print("\n[Fallback] Scraping MapsOfIndia directly...")

    url = "https://www.mapsofindia.com/hotels-india/uttarpradesh/varanasi.html"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        hotels = []
        for li in soup.select("table.tableizer-table li"):
            text = li.get_text(separator="\n")
            strong = li.find("strong")
            name = strong.get_text(strip=True) if strong else None
            if not name:
                continue

            phone = "N/A"
            pm = re.search(r'Phone\s*No\.?\s*:?\s*(.+?)(?:\n|Fax|Email|Website|Type|Rooms)', text, re.I)
            if pm:
                phone = pm.group(1).strip().rstrip(",")

            addr = "Varanasi"
            am = re.search(r'Address\s*:?\s*(.+?)(?:\n|City)', text, re.I)
            if am:
                addr = am.group(1).strip().rstrip(",")

            hotels.append({
                "Hotel Name": name,
                "Contact Number": phone,
                "Location": addr if "varanasi" in addr.lower() else f"{addr}, Varanasi",
                "Rating": "",
                "Price Range": "",
                "Source": "Firecrawl/Fallback",
            })

        print(f"  → Found {len(hotels)} hotels")
        return hotels

    except Exception as e:
        print(f"  → ERROR: {e}")
        return []


# ─── Main ─────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  FIRECRAWL AI HOTEL EXTRACTOR")
    print("  Smart extraction from hard-to-scrape sites")
    print("=" * 60)

    if not FIRECRAWL_AVAILABLE:
        print("firecrawl-py is not installed. Install it with:")
        print("  pip install firecrawl-py")
        return

    hotels = scrape_with_firecrawl()

    if not hotels:
        print("\n✗ No hotels found from any source.")
        return

    df = pd.DataFrame(hotels)

    # Dedup
    df["_key"] = df["Hotel Name"].str.lower().str.strip()
    df = df.drop_duplicates(subset=["_key"], keep="first").drop(columns=["_key"])

    has_phone = (df["Contact Number"] != "N/A").sum()
    print(f"\n{'=' * 60}")
    print(f"  RESULTS: {len(df)} hotels, {has_phone} with phone numbers")
    print(f"{'=' * 60}")
    print(f"\n{df.to_string(index=False)}")

    # Append to master CSV
    append_to_master(df)


def append_to_master(new_df):
    """Append new hotels to hotels_master.csv, skipping duplicates."""
    import os
    from fuzzywuzzy import fuzz

    MASTER = "hotels_master.csv"
    COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

    # Normalize column names
    col_map = {"Price": "Price Range", "Reviews": "Rating"}
    new_df = new_df.rename(columns=col_map)

    for col in COLS:
        if col not in new_df.columns:
            new_df[col] = ""

    if os.path.exists(MASTER):
        existing = pd.read_csv(MASTER)
        existing_names = existing["Hotel Name"].str.lower().str.strip().tolist()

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

