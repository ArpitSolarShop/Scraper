"""
Hotel Data Aggregator
=====================
Combines hotel data from ALL scraping sources into a single,
deduplicated CSV with the most complete information per hotel.

Sources read:
  1. hotels_varanasi.csv       (MapsOfIndia — direct scraper)
  2. hotels_scrapy_output.csv  (Scrapy spiders)
  3. hotels_firecrawl.csv      (Firecrawl AI extraction)
  4. hotels_google_maps.csv    (Google Maps Playwright)
  5. hotels_tripadvisor.csv    (TripAdvisor Playwright)

Output:
  hotels_varanasi_complete.csv — final merged dataset

Usage:
  python aggregate_hotels.py
"""

import os
import pandas as pd
from fuzzywuzzy import fuzz


# ─── Configuration ────────────────────────────────────────────────────

SOURCE_FILES = [
    {"file": "hotels_varanasi.csv", "source": "MapsOfIndia"},
    {"file": "hotels_scrapy_output.csv", "source": "Scrapy"},
    {"file": "hotels_firecrawl.csv", "source": "Firecrawl"},
    {"file": "hotels_google_maps.csv", "source": "Google Maps"},
    {"file": "hotels_tripadvisor.csv", "source": "TripAdvisor"},
]

# Column name mapping — normalize different CSVs to a common schema
COLUMN_MAP = {
    # hotel name variants
    "hotel name": "Hotel Name",
    "hotel_name": "Hotel Name",
    "name": "Hotel Name",
    # contact number variants
    "contact number": "Contact Number",
    "contact_number": "Contact Number",
    "phone number": "Contact Number",
    "phone": "Contact Number",
    "phone_number": "Contact Number",
    # location variants
    "location": "Location",
    "address": "Location",
    # category
    "category": "Category",
    "star": "Category",
    # rating
    "rating": "Rating",
    # source
    "source": "Source",
    # price
    "price range": "Price Range",
    "price_range": "Price Range",
    "price": "Price Range",
    # pin code
    "pin code": "Pin Code",
    "pin_code": "Pin Code",
}

OUTPUT_COLUMNS = [
    "Hotel Name", "Contact Number", "Location",
    "Category", "Rating", "Price Range", "Pin Code", "Source"
]

# Fuzzy matching threshold (0-100). Hotels with similarity >= this are considered duplicates
FUZZY_THRESHOLD = 85


# ─── Load & Normalize ────────────────────────────────────────────────

def load_source(file_path, source_label):
    """Load a CSV and normalize column names."""
    if not os.path.exists(file_path):
        print(f"  ⊘ {file_path} not found, skipping.")
        return pd.DataFrame()

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        print(f"  ✗ Error reading {file_path}: {e}")
        return pd.DataFrame()

    # Normalize column names
    df.columns = [COLUMN_MAP.get(col.lower().strip(), col) for col in df.columns]

    # Ensure required columns exist
    for col in OUTPUT_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    # Add source if missing
    if df["Source"].isna().all() or (df["Source"] == "").all():
        df["Source"] = source_label

    df = df[OUTPUT_COLUMNS]
    print(f"  ✓ {file_path}: {len(df)} hotels loaded")
    return df


# ─── Fuzzy Deduplication ─────────────────────────────────────────────

def fuzzy_deduplicate(df):
    """
    Remove duplicate hotels using fuzzy name matching.
    When duplicates are found, merge data (prefer non-empty values).
    """
    if df.empty:
        return df

    # Sort by number of filled fields (most complete first)
    df["_completeness"] = df.apply(
        lambda row: sum(1 for v in row if pd.notna(v) and str(v).strip() not in ["", "N/A"]),
        axis=1
    )
    df = df.sort_values("_completeness", ascending=False).reset_index(drop=True)

    keep_indices = []
    merged_data = {}  # index -> merged row
    skip_indices = set()

    names = df["Hotel Name"].str.lower().str.strip().tolist()

    for i in range(len(names)):
        if i in skip_indices:
            continue

        best_row = df.iloc[i].copy()

        for j in range(i + 1, len(names)):
            if j in skip_indices:
                continue

            similarity = fuzz.token_sort_ratio(names[i], names[j])

            if similarity >= FUZZY_THRESHOLD:
                # Merge: fill in missing data from the duplicate
                other_row = df.iloc[j]
                for col in OUTPUT_COLUMNS:
                    if col == "Source":
                        # Combine sources
                        sources = set()
                        if pd.notna(best_row[col]) and best_row[col]:
                            sources.add(str(best_row[col]))
                        if pd.notna(other_row[col]) and other_row[col]:
                            sources.add(str(other_row[col]))
                        best_row[col] = ", ".join(sorted(sources))
                    else:
                        # Prefer non-empty value
                        current = str(best_row[col]).strip() if pd.notna(best_row[col]) else ""
                        other = str(other_row[col]).strip() if pd.notna(other_row[col]) else ""
                        if current in ["", "N/A", "nan"] and other not in ["", "N/A", "nan"]:
                            best_row[col] = other_row[col]

                skip_indices.add(j)

        merged_data[i] = best_row
        keep_indices.append(i)

    # Build result dataframe
    result_rows = [merged_data[i] for i in keep_indices]
    result = pd.DataFrame(result_rows, columns=df.columns)
    result = result.drop(columns=["_completeness"])

    return result.reset_index(drop=True)


# ─── Main ─────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  HOTEL DATA AGGREGATOR")
    print("  Combining all scraping sources")
    print("=" * 60)

    # Load all sources
    print("\n▶ Loading source files...")
    all_dfs = []

    for src in SOURCE_FILES:
        df = load_source(src["file"], src["source"])
        if not df.empty:
            all_dfs.append(df)

    if not all_dfs:
        print("\n✗ No source files found! Run the scrapers first:")
        print("  python scrape_hotels.py")
        print("  cd hotel_scraper && scrapy crawl mapsofindia")
        print("  python firecrawl_hotels.py")
        print("  python scrape_google_maps.py")
        print("  python scrape_tripadvisor.py")
        return

    # Combine
    combined = pd.concat(all_dfs, ignore_index=True)
    print(f"\n  Total hotels before deduplication: {len(combined)}")

    # Deduplicate with fuzzy matching
    print("\n▶ Fuzzy deduplicating...")
    final = fuzzy_deduplicate(combined)
    print(f"  Total hotels after deduplication: {len(final)}")

    # Stats
    has_phone = final["Contact Number"].apply(
        lambda x: pd.notna(x) and str(x).strip() not in ["", "N/A", "nan"]
    ).sum()

    has_location = final["Location"].apply(
        lambda x: pd.notna(x) and str(x).strip() not in ["", "Varanasi", "nan"]
    ).sum()

    print(f"\n{'=' * 60}")
    print(f"  FINAL RESULTS")
    print(f"    Unique Hotels       : {len(final)}")
    print(f"    With Phone Numbers  : {has_phone}")
    print(f"    With Detailed Addr  : {has_location}")
    print(f"    Sources Combined    : {len(all_dfs)}")
    print(f"{'=' * 60}")

    # Show preview
    print(f"\n{final.to_string(index=False)}")

    # Save
    output = "hotels_varanasi_complete.csv"
    final.to_csv(output, index=False)
    print(f"\n✓ Final dataset saved to {output}")

    # Per-source breakdown
    print("\n▶ Source breakdown:")
    for src in SOURCE_FILES:
        count = final["Source"].str.contains(src["source"], na=False).sum()
        if count > 0:
            print(f"  {src['source']}: {count} hotels")


if __name__ == "__main__":
    main()
