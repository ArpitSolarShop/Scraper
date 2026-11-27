import re
import pandas as pd

def audit():
    df = pd.read_csv('hotels_master.csv', dtype=str).fillna('')
    total = len(df)
    print("=" * 70)
    print(f"COMPREHENSIVE AUDIT & CROSS-VERIFICATION OF HOTELS_MASTER.CSV")
    print(f"Total Records: {total}")
    print("=" * 70)

    # 1. Sources
    print("\n--- 1. DATA SOURCES BREAKDOWN ---")
    print(df['Source'].value_counts().to_string())

    # 2. Contact Numbers In-Depth
    print("\n--- 2. CONTACT NUMBER INTEGRITY ---")
    blank_phones = (df['Contact Number'] == '').sum()
    print(f"Blank / Empty Contact Numbers: {blank_phones}")

    # Digits extraction
    phone_digits = df['Contact Number'].apply(lambda x: re.sub(r'\D', '', str(x)))
    digit_lengths = phone_digits.apply(len).value_counts().sort_index()
    print(f"Phone Number Digit Length Distribution:")
    for l, c in digit_lengths.items():
        print(f"  {l} digits: {c} records")

    # Check for suspicious / dummy phone numbers (e.g. 1111111111, 1234567890, 0000000000, 9999999999)
    suspicious_patterns = [
        r'^0+$', r'^1+$', r'^9+$', r'^123456', r'0123456', r'9876543210', r'(\d)\1{7,}'
    ]
    suspicious_records = []
    for idx, row in df.iterrows():
        d = phone_digits.iloc[idx]
        for pat in suspicious_patterns:
            if re.search(pat, d):
                suspicious_records.append((row['Hotel Name'], row['Contact Number'], "Suspicious pattern matched"))
                break

    print(f"\nSuspicious / Dummy Numbers Found: {len(suspicious_records)}")
    for r in suspicious_records[:10]:
        print(f"  {r[0]}: {r[1]} ({r[2]})")

    # Check phone types: Mobile (+91 6/7/8/9) vs Landline (0542) vs Other
    mobiles = 0
    landlines = 0
    other_std = 0
    unusual_phones = []

    for idx, row in df.iterrows():
        raw = row['Contact Number']
        d = phone_digits.iloc[idx]
        
        # Strip country code 91 if 12 digits
        national_d = d[2:] if (len(d) == 12 and d.startswith('91')) else d
        
        if len(national_d) == 10 and national_d[0] in '6789':
            mobiles += 1
        elif (d.startswith('0542') or d.startswith('542')) or (len(national_d) in [7, 8] and not national_d.startswith(('6','7','8','9'))):
            landlines += 1
        elif d.startswith('0') and len(d) == 11:
            other_std += 1
        elif len(national_d) == 10 and national_d[0] not in '6789':
            unusual_phones.append((row['Hotel Name'], raw, "10-digit not starting with 6,7,8,9"))
        elif len(national_d) < 8 or len(national_d) > 11:
            unusual_phones.append((row['Hotel Name'], raw, f"Unexpected digit count {len(national_d)}"))
        else:
            other_std += 1

    print(f"\nPhone Types Distribution:")
    print(f"  Mobile Numbers (Indian 10-digit 6/7/8/9): {mobiles} ({mobiles/total*100:.1f}%)")
    print(f"  Varanasi Landlines (0542-XXXXXXX / 7-8 digit): {landlines} ({landlines/total*100:.1f}%)")
    print(f"  Other Standard STD / Landlines: {other_std} ({other_std/total*100:.1f}%)")
    print(f"  Unusual / Questionable Phone Numbers: {len(unusual_phones)}")
    for u in unusual_phones[:10]:
        print(f"    {u[0]}: {u[1]} -> {u[2]}")

    # Check for duplicate phone numbers across different hotels
    phone_dupes = df[df.duplicated(subset=['Contact Number'], keep=False)]
    print(f"\nDuplicate Contact Numbers: {len(phone_dupes)} rows affected ({df['Contact Number'].nunique()} unique numbers)")
    if len(phone_dupes) > 0:
        dupe_groups = df.groupby('Contact Number').filter(lambda g: len(g) > 1).groupby('Contact Number')
        print("  Sample duplicate number occurrences:")
        count = 0
        for p, g in dupe_groups:
            print(f"    Phone {p}:")
            for _, r in g.iterrows():
                print(f"      - {r['Hotel Name']} ({r['Location'][:40]})")
            count += 1
            if count >= 5:
                break

    # 3. Location & Address Quality
    print("\n--- 3. LOCATION & ADDRESS QUALITY ---")
    blank_locations = (df['Location'] == '').sum()
    print(f"Blank / Empty Locations: {blank_locations}")
    has_varanasi = df['Location'].str.contains(r'Varanasi|Kashi|Banaras|221\d{3}', case=False).sum()
    print(f"Explicit Varanasi / Banaras / 221xxx in Address: {has_varanasi} / {total} ({has_varanasi/total*100:.1f}%)")
    
    # Check Pin Codes
    pin_counts = df['Pin Code'].value_counts()
    print(f"Unique Pin Codes found: {df['Pin Code'].nunique()}")
    print("Top Pin Codes:")
    print(pin_counts.head(10).to_string())

    # 4. Hotel Name Integrity
    print("\n--- 4. HOTEL NAME INTEGRITY ---")
    blank_names = (df['Hotel Name'] == '').sum()
    print(f"Blank / Empty Names: {blank_names}")
    short_names = df[df['Hotel Name'].str.len() < 4]
    print(f"Very short names (<4 chars): {len(short_names)}")
    for _, r in short_names.iterrows():
        print(f"  '{r['Hotel Name']}' (Phone: {r['Contact Number']})")

if __name__ == '__main__':
    audit()
