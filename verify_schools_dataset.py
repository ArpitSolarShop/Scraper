"""
Comprehensive Forensic Quality Audit for schools_master.csv
============================================================
Checks:
- Completeness of mandatory fields: School Name, Contact Number, Location
- Digit length and telecom format compliance (+91 mobile, 0542 landline)
- Zero dummy/placeholder numbers
- Zero duplicate phone numbers
- Pin code verification
- Category distribution
"""

import re
import pandas as pd

def audit_schools():
    df = pd.read_csv("schools_master.csv", dtype=str).fillna("")
    total = len(df)
    print("=" * 70)
    print(f"COMPREHENSIVE AUDIT & CROSS-VERIFICATION OF SCHOOLS_MASTER.CSV")
    print(f"Total Records: {total}")
    print("=" * 70)

    # 1. Sources
    print("\n--- 1. DATA SOURCES BREAKDOWN ---")
    print(df["Source"].value_counts().to_string())

    # 2. Contact Numbers In-Depth
    print("\n--- 2. CONTACT NUMBER INTEGRITY ---")
    blank_phones = (df["Contact Number"] == "").sum()
    print(f"Blank / Empty Contact Numbers: {blank_phones}")

    phone_digits = df["Contact Number"].apply(lambda x: re.sub(r'\D', '', str(x)))
    digit_lengths = phone_digits.apply(len).value_counts().sort_index()
    print("Phone Number Digit Length Distribution:")
    for l, c in digit_lengths.items():
        print(f"  {l} digits: {c} records")

    # Check for suspicious / dummy phone numbers
    suspicious_patterns = [
        r'^0+$', r'^1+$', r'^9+$', r'^123456', r'0123456', r'9876543210', r'(\d)\1{7,}'
    ]
    suspicious_records = []
    for idx, row in df.iterrows():
        d = phone_digits.iloc[idx]
        for pat in suspicious_patterns:
            if re.search(pat, d):
                suspicious_records.append((row["School Name"], row["Contact Number"]))
                break
    print(f"Suspicious / Dummy Numbers Found: {len(suspicious_records)}")

    # Check phone types: Mobile (+91) vs Varanasi Landline (0542) vs Other
    mobiles = 0
    landlines = 0
    other = 0
    unusual_phones = []

    for idx, row in df.iterrows():
        raw = row["Contact Number"]
        d = phone_digits.iloc[idx]
        national_d = d[2:] if (len(d) == 12 and d.startswith("91")) else d

        if len(national_d) == 10 and national_d[0] in "6789":
            mobiles += 1
        elif d.startswith("0542") or d.startswith("542") or (len(national_d) in [7, 8] and not national_d.startswith(('6','7','8','9'))):
            landlines += 1
        elif d.startswith("0") and len(d) == 11:
            other += 1
        else:
            unusual_phones.append((row["School Name"], raw))

    print(f"\nPhone Types Distribution:")
    print(f"  Mobile Numbers (Indian 10-digit 6/7/8/9): {mobiles} ({mobiles/total*100:.1f}%)")
    print(f"  Varanasi Landlines (0542-XXXXXXX): {landlines} ({landlines/total*100:.1f}%)")
    print(f"  Other Standard Landlines: {other} ({other/total*100:.1f}%)")
    print(f"  Unusual / Questionable Phone Numbers: {len(unusual_phones)}")

    # Duplicates
    phone_dupes = df[df.duplicated(subset=["Contact Number"], keep=False)]
    print(f"\nDuplicate Contact Numbers: {len(phone_dupes)} rows affected ({df['Contact Number'].nunique()} unique numbers)")

    # 3. Location & Address Quality
    print("\n--- 3. LOCATION & ADDRESS QUALITY ---")
    blank_locations = (df["Location"] == "").sum()
    print(f"Blank / Empty Locations: {blank_locations}")
    has_varanasi = df["Location"].str.contains(r'Varanasi|Banaras|Kashi|221\d{3}', case=False).sum()
    print(f"Explicit Varanasi / Banaras / 221xxx in Address: {has_varanasi} / {total} ({has_varanasi/total*100:.1f}%)")

    # Check Pin Codes
    pin_counts = df["Pin Code"].value_counts()
    print(f"Unique Pin Codes found: {df['Pin Code'].nunique()}")
    print("Top Pin Codes:")
    print(pin_counts.head(8).to_string())

    # 4. School Name Integrity
    print("\n--- 4. SCHOOL NAME INTEGRITY ---")
    blank_names = (df["School Name"] == "").sum()
    print(f"Blank / Empty Names: {blank_names}")

    # 5. Category Distribution
    print("\n--- 5. CATEGORY DISTRIBUTION ---")
    print(df["Category"].value_counts().to_string())

if __name__ == "__main__":
    audit_schools()
