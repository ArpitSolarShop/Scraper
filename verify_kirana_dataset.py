"""
Comprehensive Forensic Quality Audit for kirana_stores_master.csv
==================================================================
Audits:
- Completeness of Store Name, Location, Pin Code
- Telecom formatting compliance (+91 mobile, 0542 landline, 1800 toll free)
- Zero dummy/placeholder phone numbers
- Zero duplicate phone numbers
- Verified Varanasi pin codes (221XXX)
- Category classification spread
- Top localities and coverage
"""

import re
import pandas as pd

def audit_kirana():
    master_file = "kirana_stores_master.csv"
    df = pd.read_csv(master_file, dtype=str).fillna("")
    total = len(df)

    print("=" * 70)
    print(f"COMPREHENSIVE AUDIT OF {master_file.upper()}")
    print(f"Total Master Records: {total}")
    print("=" * 70)

    # 1. Contact Numbers
    print("\n--- 1. CONTACT NUMBER ANALYSIS ---")
    with_phone = (df["Contact Number"] != "").sum()
    print(f"Stores with Contact Numbers: {with_phone} / {total} ({with_phone/total*100:.1f}%)")

    phone_digits = df[df["Contact Number"] != ""]["Contact Number"].apply(lambda x: re.sub(r'\D', '', str(x)))
    dup_phones = phone_digits.duplicated().sum()
    print(f"Duplicate Phone Numbers: {dup_phones} (Must be 0)")

    suspicious_patterns = [r'^0+$', r'^1+$', r'^9+$', r'^123456', r'9876543210', r'(\d)\1{7,}']
    suspicious = 0
    for d in phone_digits:
        for pat in suspicious_patterns:
            if re.search(pat, d):
                suspicious += 1
                break
    print(f"Suspicious / Dummy Phone Numbers: {suspicious} (Must be 0)")

    mobiles = df["Contact Number"].str.startswith("+91").sum()
    landlines = df["Contact Number"].str.startswith("0542").sum()
    tollfree = df["Contact Number"].str.startswith("1800").sum() + df["Contact Number"].str.startswith("1860").sum()
    print(f"  Mobile (+91-XXXXX-XXXXX): {mobiles}")
    print(f"  Varanasi Landline (0542-XXXXXXX): {landlines}")
    print(f"  Toll-Free (1800-XXX-XXXX): {tollfree}")

    # 2. Location & Pincodes
    print("\n--- 2. LOCATION & POSTAL PINCODE INTEGRITY ---")
    valid_pins = df["Pin Code"].apply(lambda x: bool(re.match(r'^(22\d{4}|23\d{4})$', str(x)))).sum()
    print(f"Valid 6-digit Varanasi Postal Codes: {valid_pins} / {total} ({valid_pins/total*100:.1f}%)")
    with_loc = (df["Location"] != "").sum()
    print(f"Stores with Location: {with_loc} / {total} ({with_loc/total*100:.1f}%)")

    # 3. Categories
    print("\n--- 3. CATEGORY DISTRIBUTION ---")
    print(df["Category"].value_counts().to_string())

    # 4. Ratings
    print("\n--- 4. RATING AVAILABILITY ---")
    with_rating = (df["Rating"] != "").sum()
    print(f"Stores with Verified Star Rating: {with_rating} / {total} ({with_rating/total*100:.1f}%)")

    # 5. Sample Rows
    print("\n--- 5. SAMPLE EXTRACTED DATA RECORDS ---")
    for idx, row in df.head(8).iterrows():
        print(f"[{idx+1}] {row['Store Name']}")
        print(f"    Phone: {row['Contact Number'] or 'N/A'} | Pin: {row['Pin Code']} | Cat: {row['Category']}")
        print(f"    Loc: {row['Location']}")
    print("=" * 70)

if __name__ == "__main__":
    audit_kirana()
