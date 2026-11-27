"""
Master Merger and Quality Enhancer
==================================
Merges batches from all scraping engines (Google Maps batches, OSM,
Wikivoyage, MapsOfIndia) into hotels_master.csv.
Applies fuzzy deduplication (85% similarity), fills missing locations,
and generates summary reporting.
"""

import os
import re
import pandas as pd
from fuzzywuzzy import fuzz

MASTER_CSV = "hotels_master.csv"
COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]

BATCH_FILES = [
    "hotels_batch1.csv",
    "hotels_batch2.csv",
    "hotels_r2_a.csv",
    "hotels_r2_b.csv"
]


def clean_text(val):
    if pd.isna(val) or val is None:
        return ""
    val_str = str(val).strip()
    if val_str.lower() in ["nan", "none", "null"]:
        return ""
    return val_str


def merge_batches():
    print("=" * 65)
    print("  MERGING BATCHES INTO HOTELS_MASTER.CSV")
    print("=" * 65)

    if os.path.exists(MASTER_CSV):
        master_df = pd.read_csv(MASTER_CSV)
        print(f"Starting with {len(master_df)} hotels in {MASTER_CSV}")
    else:
        master_df = pd.DataFrame(columns=COLS)
        print(f"Creating fresh {MASTER_CSV}")

    for col in COLS:
        if col not in master_df.columns:
            master_df[col] = ""

    existing_names = [clean_text(n).lower() for n in master_df["Hotel Name"]]
    total_added = 0
    total_updated = 0

    for batch_file in BATCH_FILES:
        if not os.path.exists(batch_file):
            print(f"Skipping {batch_file} (not yet created)")
            continue

        try:
            batch_df = pd.read_csv(batch_file)
            print(f"\nProcessing {batch_file} ({len(batch_df)} rows)...")
        except Exception as e:
            print(f"Error reading {batch_file}: {e}")
            continue

        for col in COLS:
            if col not in batch_df.columns:
                batch_df[col] = ""

        batch_added = 0
        batch_updated = 0

        for _, row in batch_df.iterrows():
            name = clean_text(row["Hotel Name"])
            if not name or len(name) < 3:
                continue

            name_low = name.lower()
            match_idx = -1

            # Check fuzzy match
            for idx, en in enumerate(existing_names):
                if fuzz.token_sort_ratio(name_low, en) >= 85:
                    match_idx = idx
                    break

            if match_idx >= 0:
                # Merge fields
                updated_any = False
                # Phone
                curr_phone = clean_text(master_df.at[match_idx, "Contact Number"])
                new_phone = clean_text(row["Contact Number"])
                if (not curr_phone or curr_phone == "N/A") and (new_phone and new_phone != "N/A"):
                    master_df.at[match_idx, "Contact Number"] = new_phone
                    updated_any = True

                # Rating
                curr_rating = clean_text(master_df.at[match_idx, "Rating"])
                new_rating = clean_text(row["Rating"])
                if not curr_rating and new_rating:
                    master_df.at[match_idx, "Rating"] = new_rating
                    updated_any = True

                # Price Range
                curr_price = clean_text(master_df.at[match_idx, "Price Range"])
                new_price = clean_text(row["Price Range"])
                if not curr_price and new_price:
                    master_df.at[match_idx, "Price Range"] = new_price
                    updated_any = True

                # Category
                curr_cat = clean_text(master_df.at[match_idx, "Category"])
                new_cat = clean_text(row["Category"])
                if (not curr_cat or curr_cat == "N/A" or curr_cat == "Hotel") and new_cat and new_cat != "Hotel":
                    master_df.at[match_idx, "Category"] = new_cat
                    updated_any = True

                # Location
                curr_loc = clean_text(master_df.at[match_idx, "Location"])
                new_loc = clean_text(row["Location"])
                if (curr_loc == "Varanasi" or not curr_loc) and new_loc and new_loc != "Varanasi":
                    master_df.at[match_idx, "Location"] = new_loc
                    updated_any = True

                # Pin Code
                curr_pin = clean_text(master_df.at[match_idx, "Pin Code"])
                new_pin = clean_text(row["Pin Code"])
                if not curr_pin and new_pin:
                    master_df.at[match_idx, "Pin Code"] = new_pin
                    updated_any = True

                if updated_any:
                    batch_updated += 1
            else:
                # Add new
                new_row_dict = {col: clean_text(row[col]) for col in COLS}
                master_df = pd.concat([master_df, pd.DataFrame([new_row_dict])], ignore_index=True)
                existing_names.append(name_low)
                batch_added += 1

        print(f"  → Added {batch_added} new unique hotels, updated {batch_updated} existing entries")
        total_added += batch_added
        total_updated += batch_updated

    # Clean and save final
    master_df = master_df[COLS]
    master_df.to_csv(MASTER_CSV, index=False)

    print("\n" + "=" * 65)
    print("  FINAL MERGE COMPLETE!")
    print(f"  Total Hotels in {MASTER_CSV}: {len(master_df)}")
    print(f"  Total Added: {total_added}")
    print(f"  Total Enriched/Updated: {total_updated}")
    has_phone = (master_df["Contact Number"].astype(str).str.strip().isin(["", "N/A", "nan"]) == False).sum()
    has_rating = (master_df["Rating"].astype(str).str.strip().isin(["", "nan"]) == False).sum()
    has_price = (master_df["Price Range"].astype(str).str.strip().isin(["", "nan"]) == False).sum()
    print(f"  Hotels with Contact Numbers: {has_phone}")
    print(f"  Hotels with Ratings: {has_rating}")
    print(f"  Hotels with Price Ranges: {has_price}")
    print("=" * 65)


if __name__ == "__main__":
    merge_batches()
