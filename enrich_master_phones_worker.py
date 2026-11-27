"""
High-Speed Google Maps Direct Place Enrichment Worker
=====================================================
Processes a slice of hotels_master.csv to resolve:
- Verified Contact Phone Number (button[data-item-id^="phone:tel:"])
- Verified Street Address & Pin Code (button[data-item-id="address"])

STRICT QUALITY RULE:
Only rows where a valid Contact Phone Number is found (or already exists)
are written to the output partition. Zero blank contact numbers.
"""

import os
import re
import sys
import time
import argparse
import pandas as pd
from playwright.sync_api import sync_playwright

MASTER_CSV = "hotels_master.csv"
COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]


def format_indian_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'[^\d]', '', phone)
    
    # 12 digits starting with 91 (e.g. 919876543210)
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91-{digits[2:7]}-{digits[7:]}"
    # 10 digits mobile (starts with 6, 7, 8, 9)
    elif len(digits) == 10 and digits[0] in "6789":
        return f"+91-{digits[:5]}-{digits[5:]}"
    # 11 digits starting with 0
    elif len(digits) == 11 and digits.startswith("0"):
        if digits[1] in "6789":
            return f"+91-{digits[1:6]}-{digits[6:]}"
        elif digits.startswith("0542"):
            return f"0542-{digits[4:]}"
        else:
            return f"{digits[:4]}-{digits[4:]}"
    # 7 or 8 digits landline
    elif len(digits) in [7, 8]:
        return f"0542-{digits}"
    elif len(digits) >= 9:
        return f"+91-{digits[-10:-5]}-{digits[-5:]}" if len(digits) >= 10 else digits
    return ""


def clean_address(addr_raw):
    if not addr_raw:
        return ""
    addr = str(addr_raw).strip()
    addr = re.sub(r'[\ue000-\uf8ff]', '', addr).strip()
    addr = re.sub(r'^Address:\s*', '', addr).strip()
    return addr


def extract_pincode(addr):
    match = re.search(r'\b(22\d{4})\b', addr)
    return match.group(1) if match else ""


def run_worker(worker_id, start_idx, end_idx, output_file):
    if not os.path.exists(MASTER_CSV):
        print(f"Error: {MASTER_CSV} not found!", flush=True)
        return

    df = pd.read_csv(MASTER_CSV, dtype=str).fillna("")
    total_master = len(df)
    if end_idx is None or end_idx > total_master:
        end_idx = total_master

    subset = df.iloc[start_idx:end_idx].copy()
    print("=" * 65, flush=True)
    print(f"  WORKER {worker_id}: Processing rows {start_idx} to {end_idx} ({len(subset)} hotels)", flush=True)
    print(f"  Output target: {output_file}", flush=True)
    print("=" * 65, flush=True)

    # Track already processed in output
    processed_names = set()
    if os.path.exists(output_file):
        try:
            prev = pd.read_csv(output_file, dtype=str).fillna("")
            processed_names = set(prev["Hotel Name"].str.lower().str.strip())
            print(f"Worker {worker_id}: Resuming with {len(prev)} existing records in {output_file}", flush=True)
        except Exception:
            pass

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
        page = context.new_page()

        saved_count = 0
        skipped_no_phone = 0

        for idx_offset, (_, row) in enumerate(subset.iterrows(), 1):
            name = str(row["Hotel Name"]).strip()
            if not name or name.lower() in processed_names:
                continue

            current_phone = format_indian_phone(row.get("Contact Number", ""))
            current_loc = str(row.get("Location", "")).strip()
            current_pin = str(row.get("Pin Code", "")).strip()
            category = str(row.get("Category", "Hotel")).strip()
            rating = str(row.get("Rating", "")).strip()
            price = str(row.get("Price Range", "")).strip()
            source = str(row.get("Source", "Google Maps")).strip()

            # If row ALREADY has a verified phone, write it immediately
            if current_phone and len(current_phone) >= 8:
                out_row = {
                    "Hotel Name": name,
                    "Contact Number": current_phone,
                    "Location": current_loc or "Varanasi",
                    "Pin Code": current_pin if current_pin != "nan" else "",
                    "Category": category,
                    "Rating": rating if rating != "nan" else "",
                    "Price Range": price if price != "nan" else "",
                    "Source": source
                }
                out_df = pd.DataFrame([out_row])[COLS]
                out_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                processed_names.add(name.lower())
                saved_count += 1
                print(f"  [W{worker_id}][{idx_offset}/{len(subset)}] Verified existing: {name} => {current_phone}", flush=True)
                continue

            # Look up on Google Maps
            search_query = f"{name} Varanasi"
            url = f"https://www.google.com/maps/search/{search_query.replace(' ', '+')}"

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=20000)
                time.sleep(1.8)

                phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                phone = ""
                if phone_btn.count() > 0:
                    raw_p = phone_btn.first.get_attribute("data-item-id") or ""
                    phone = format_indian_phone(raw_p)
                else:
                    # Fallback check aria-label
                    p_btns = page.locator('button[aria-label*="Phone:" i], button[aria-label*="phone" i]')
                    if p_btns.count() > 0:
                        phone = format_indian_phone(p_btns.first.get_attribute("aria-label") or "")

                # If NO phone found, strictly skip according to user constraint
                if not phone or len(phone) < 8:
                    skipped_no_phone += 1
                    continue

                # Extract address
                addr_btn = page.locator('button[data-item-id="address"]')
                addr = ""
                if addr_btn.count() > 0:
                    addr = clean_address(addr_btn.first.inner_text())
                if not addr:
                    a_btns = page.locator('button[aria-label*="Address:" i]')
                    if a_btns.count() > 0:
                        addr = clean_address(a_btns.first.get_attribute("aria-label") or "")

                final_loc = addr if addr else (current_loc if current_loc and current_loc != "nan" else "Varanasi")
                final_pin = extract_pincode(final_loc) or (current_pin if current_pin != "nan" else "")

                out_row = {
                    "Hotel Name": name,
                    "Contact Number": phone,
                    "Location": final_loc,
                    "Pin Code": final_pin,
                    "Category": category,
                    "Rating": rating if rating != "nan" else "",
                    "Price Range": price if price != "nan" else "",
                    "Source": source + ", Google Maps Verified"
                }

                out_df = pd.DataFrame([out_row])[COLS]
                out_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                processed_names.add(name.lower())
                saved_count += 1
                print(f"  [W{worker_id}][{idx_offset}/{len(subset)}] [+] SAVED: {name[:30]} | {phone} | {final_loc[:35]}...", flush=True)

            except Exception as e:
                continue

            time.sleep(0.4)

        browser.close()

    print("\n" + "=" * 65, flush=True)
    print(f"  WORKER {worker_id} COMPLETE!", flush=True)
    print(f"  Total with verified phones saved: {saved_count}", flush=True)
    print(f"  Skipped (no phone on Maps): {skipped_no_phone}", flush=True)
    print("=" * 65, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int, default=1)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--output", type=str, default="phones_part.csv")
    args = parser.parse_args()

    run_worker(
        worker_id=args.id,
        start_idx=args.start,
        end_idx=args.end,
        output_file=args.output
    )
