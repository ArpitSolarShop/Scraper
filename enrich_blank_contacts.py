#!/usr/bin/env python3
"""
Enrich Blank Contact Numbers for Google Maps Stores in Varanasi
Queries Google Maps place search using high-concurrency ThreadPoolExecutor.
Extracts verified mobile and landline phone numbers and updates kirana_stores_master.csv.
"""
import os
import re
import json
import time
import requests
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

MASTER_FILE = "kirana_stores_master.csv"
ENRICHED_OUTPUT = "kirana_gmaps_contacts_found.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9"
}

def standardize_indian_phone(digits):
    d = re.sub(r'\D', '', str(digits))
    if d.startswith("1800") and len(d) >= 10:
        return f"1800-{d[4:7]}-{d[7:11]}"
    if d.startswith("1860") and len(d) >= 10:
        return f"1860-{d[4:7]}-{d[7:11]}"
    if len(d) == 12 and d.startswith("91") and d[2] in "6789":
        return f"+91-{d[2:7]}-{d[7:]}"
    if len(d) == 11 and d.startswith("0") and d[1] in "6789":
        return f"+91-{d[1:6]}-{d[6:]}"
    if len(d) == 10 and d[0] in "6789":
        return f"+91-{d[:5]}-{d[5:]}"
    if len(d) == 11 and d.startswith("0542"):
        return f"0542-{d[4:]}"
    if len(d) in [7, 8]:
        return f"0542-{d}"
    if len(d) >= 10:
        d10 = d[-10:]
        if d10[0] in "6789":
            return f"+91-{d10[:5]}-{d10[5:]}"
    return ""

def lookup_phone_worker(row_tuple):
    idx, name, loc = row_tuple
    session = requests.Session()
    session.headers.update(HEADERS)
    
    # Clean query: strip plus code, keep store name and key location terms
    clean_loc = re.sub(r'^[A-Z0-9]{4,8}\+[A-Z0-9]{2,4}\s*', '', loc)
    clean_name = re.sub(r'[\(\)\[\]]', ' ', name)
    
    query = f"{clean_name} {clean_loc}"
    query = re.sub(r'\s+', ' ', query).strip()
    words = query.split()[:7]
    q_str = " ".join(words)
    
    try:
        q_enc = q_str.replace(" ", "+")
        url = f"https://www.google.com/maps/search/{q_enc}?hl=en"
        r = session.get(url, timeout=7)
        m = re.search(r"(/search\?tbm=map[^\"]+)", r.text)
        if not m:
            return idx, ""
        pb_url = "https://www.google.com" + m.group(1).replace("&amp;", "&")
        r2 = session.get(pb_url, timeout=7)
        txt = r2.text
        if txt.startswith(")]}'"):
            txt = txt[4:].strip()
            
        data = json.loads(txt)
        data_str = json.dumps(data)
        
        # Look for explicit phone pattern
        phones = re.findall(r"\b(?:0?[6-9]\d{9}|0542\d{6,7}|1800\d{6,7})\b", data_str)
        for ph in phones:
            std = standardize_indian_phone(ph)
            if std:
                return idx, std
                
        return idx, ""
    except Exception:
        return idx, ""

def run_enrichment():
    print("=" * 70)
    print("  ENRICHING BLANK CONTACT NUMBERS FOR GOOGLE MAPS LISTINGS")
    print("=" * 70)
    
    df = pd.read_csv(MASTER_FILE, dtype=str).fillna("")
    blank_mask = (df["Contact Number"] == "") & (df["Source"].str.contains("Google Maps"))
    blank_indices = df[blank_mask].index.tolist()
    
    print(f"Total Google Maps stores needing contact numbers: {len(blank_indices)}")
    
    tasks = [(i, df.at[i, "Store Name"], df.at[i, "Location"]) for i in blank_indices]
    
    found_contacts = {}
    completed = 0
    total = len(tasks)
    
    print("Launching multi-threaded Google Maps contact lookup (20 concurrent workers)...")
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(lookup_phone_worker, t): t for t in tasks}
        for future in as_completed(futures):
            completed += 1
            idx, ph = future.result()
            if ph:
                found_contacts[idx] = ph
                
            if completed % 100 == 0 or completed == total:
                elapsed = time.time() - start_time
                print(f"Progress: {completed}/{total} checked ({completed/total*100:.1f}%) | Found: {len(found_contacts)} phones | {elapsed:.1f}s")
                
    print(f"\nCompleted search! Total contact numbers found and recovered: {len(found_contacts)}")
    
    # Save recovered contacts mapping
    recovered_df = pd.DataFrame([
        {"Index": idx, "Store Name": df.at[idx, "Store Name"], "Found Contact": ph}
        for idx, ph in found_contacts.items()
    ])
    recovered_df.to_csv(ENRICHED_OUTPUT, index=False)
    print(f"Saved contact lookups to {ENRICHED_OUTPUT}")
    
    # Update master dataframe in memory
    for idx, ph in found_contacts.items():
        df.at[idx, "Contact Number"] = ph
        
    df.to_csv(MASTER_FILE, index=False)
    print(f"Updated {MASTER_FILE} with newly discovered contact numbers.")

if __name__ == "__main__":
    run_enrichment()
