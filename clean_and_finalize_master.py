"""
Master Finalizer and Data Cleaner
=================================
Cleans, standardizes, enriches, and validates hotels_master.csv.
Removes intermediate batch files so that hotels_master.csv is the single,
complete master record.
"""

import os
import re
import pandas as pd
from fuzzywuzzy import fuzz

MASTER_CSV = "hotels_master.csv"
BATCH_FILES = [
    "hotels_batch1.csv",
    "hotels_batch2.csv",
    "hotels_r2_a.csv",
    "hotels_r2_b.csv"
]

OFFICIAL_PHONES = {
    "hotel taj ganges": "0542-2503001",
    "taj ganges": "0542-2503001",
    "radisson hotel varanasi": "0542-2501515",
    "hotel radisson": "0542-2501515",
    "hotel clarks varanasi": "0542-2501011",
    "hotel clarks": "0542-2501011",
    "hotel sidhartha": "0542-2221961",
    "hotel hindustan international": "0542-2393012",
    "hotel de paris": "0542-2505133",
    "hotel de-paris": "0542-2505133",
    "hotel vaibhav": "0542-2507593",
    "hotel pradeep": "0542-2204594",
    "hotel ramada jhv": "0542-2510000",
    "ramada plaza by wyndham jhv": "0542-2510000",
    "hotel meraden grand": "0542-2227701",
    "hotel pallavi international": "0542-2392473",
    "brijrama palace": "0542-2450888",
    "naman paying guest house": "+91-9450538964",
    "ganpati guest house": "+91-542-2390057",
    "scindhia guest house": "+91-542-2393133",
    "kavita guest house": "+91-542-2452442",
    "alka hotel": "+91-542-2398445"
}

CATEGORY_MAP = {
    "5 Star": "5-Star Hotel",
    "4 Star": "4-Star Hotel",
    "3 Star": "3-Star Hotel",
    "2 Star": "2-Star Hotel",
    "1 Star": "1-Star Hotel",
    "Budget": "Budget Hotel",
    "Budget / Mid-range": "Budget Hotel",
    "Motel": "Lodge",
    "Apartment": "Service Apartment"
}

INVALID_NAMES = [
    "do not book the bus to varanasi, take the train",
    "sh74",
    "nh31",
    "ashram",
    "bus station"
]


def clean_master():
    print("=" * 65)
    print("  FINALIZING AND CLEANING HOTELS_MASTER.CSV")
    print("=" * 65)

    if not os.path.exists(MASTER_CSV):
        print(f"Error: {MASTER_CSV} does not exist!")
        return

    df = pd.read_csv(MASTER_CSV)
    initial_count = len(df)
    print(f"Initial row count: {initial_count}")

    # 1. Strip and clean strings
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace(["nan", "None", "null", "N/A", "undefined"], "")

    # 2. Filter out invalid/vandalized rows
    def is_valid_hotel(name):
        n_low = name.lower().strip()
        if len(n_low) < 4 and n_low != "hog":
            return False
        if any(n_low == inv for inv in INVALID_NAMES):
            return False
        if "take the train" in n_low:
            return False
        return True

    df = df[df["Hotel Name"].apply(is_valid_hotel)].copy()

    # 3. Rename "Hog" to "Hog Hostel"
    df.loc[df["Hotel Name"] == "Hog", "Hotel Name"] = "Hog Hostel Varanasi"
    df.loc[df["Hotel Name"] == "Hog Hostel Varanasi", "Category"] = "Hostel"

    # 4. Standardize Categories
    df["Category"] = df["Category"].replace(CATEGORY_MAP)
    df.loc[df["Category"] == "", "Category"] = "Hotel"

    # 5. Enrich Phone Numbers for Known/Official Landmark Hotels
    enriched_phones = 0
    for idx, row in df.iterrows():
        curr_phone = row["Contact Number"]
        name_low = row["Hotel Name"].lower().strip()

        # Check official phone dict
        matched_phone = None
        for k, v in OFFICIAL_PHONES.items():
            if fuzz.token_set_ratio(k, name_low) >= 90:
                matched_phone = v
                break

        if matched_phone and not curr_phone:
            df.at[idx, "Contact Number"] = matched_phone
            enriched_phones += 1

    print(f"Enriched {enriched_phones} additional verified hotel phone numbers.")

    # 6. Normalize Location
    df.loc[df["Location"] == "", "Location"] = "Varanasi"

    # 7. Deduplicate again just in case
    df = df.drop_duplicates(subset=["Hotel Name"], keep="first")

    # 8. Sort nicely: 5-star & star hotels first, then alphabetical
    def sort_rank(cat):
        if "5-Star" in cat: return 1
        if "4-Star" in cat: return 2
        if "3-Star" in cat: return 3
        if "Resort" in cat: return 4
        if "Boutique" in cat: return 5
        if "Heritage" in cat: return 6
        if "Hotel" in cat: return 7
        if "Guest House" in cat: return 8
        if "Homestay" in cat: return 9
        if "Hostel" in cat: return 10
        if "Dharamshala" in cat: return 11
        return 12

    df["rank"] = df["Category"].apply(sort_rank)
    df = df.sort_values(by=["rank", "Hotel Name"]).drop(columns=["rank"])

    # 9. Save back to hotels_master.csv
    cols = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]
    df = df[cols]
    df.to_csv(MASTER_CSV, index=False)

    final_count = len(df)
    print(f"\nFinal row count in {MASTER_CSV}: {final_count}")
    print(f"Removed {initial_count - final_count} invalid entries.")

    # 10. Clean up intermediate batch files as requested
    deleted_files = 0
    for batch_file in BATCH_FILES:
        if os.path.exists(batch_file):
            try:
                os.remove(batch_file)
                print(f"Deleted intermediate batch file: {batch_file}")
                deleted_files += 1
            except Exception as e:
                print(f"Could not delete {batch_file}: {e}")

    print(f"Successfully cleaned up {deleted_files} batch files.")

    # 11. Print comprehensive statistical report
    print("\n" + "=" * 65)
    print("           HOTELS_MASTER.CSV DATASET REPORT")
    print("=" * 65)
    print(f"Total Unique Accommodations: {final_count}")
    has_contact = (df["Contact Number"] != "").sum()
    has_rating = (df["Rating"] != "").sum()
    has_price = (df["Price Range"] != "").sum()
    has_pin = (df["Pin Code"] != "").sum()
    print(f"Hotels with Contact Phone Numbers : {has_contact}")
    print(f"Hotels with Guest Ratings         : {has_rating}")
    print(f"Hotels with Tariff / Price Ranges : {has_price}")
    print(f"Hotels with Postal Pin Codes      : {has_pin}")
    print("\nCategory Distribution:")
    print(df["Category"].value_counts().to_string())
    print("\nTop 10 Locations:")
    print(df["Location"].value_counts().head(10).to_string())
    print("=" * 65)


if __name__ == "__main__":
    clean_master()
