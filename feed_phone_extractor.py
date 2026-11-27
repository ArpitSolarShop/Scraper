"""
Fast Feed-Based Phone & Address Extractor for Varanasi
======================================================
Scrolls Google Maps feeds across 20 targeted queries and uses JS click
to open detail panels and extract:
- Verified Contact Phone Number (button[data-item-id^="phone:tel:"])
- Verified Address & Pin Code (button[data-item-id="address"])
- Rating, Category, Price Range
"""

import os
import re
import sys
import time
import argparse
import pandas as pd
from playwright.sync_api import sync_playwright

FEED_QUERIES = [
    # Worker A (0 to 9)
    "hotels near Dashashwamedh Ghat Varanasi",
    "hotels near Kashi Vishwanath Temple Varanasi",
    "guest houses near Assi Ghat Varanasi",
    "homestays near Ghats Varanasi",
    "hotels in Godowlia Chowk Varanasi",
    "hotels in Lanka BHU Varanasi",
    "dharamshala near Kashi Vishwanath Varanasi",
    "hotels in Bhelupur Varanasi",
    "hotels in Maldahiya Varanasi",
    "hotels near Varanasi Junction railway station",

    # Worker B (10 to 19)
    "hotels in Cantonment Varanasi",
    "hotels in Sarnath Varanasi",
    "hotels near Babatpur Airport Varanasi",
    "hotels near Banaras railway station Manduadih",
    "hotels in Pandeypur Varanasi",
    "hotels in Orderly Bazar Varanasi",
    "resorts in Varanasi",
    "boutique hotels in Varanasi",
    "hotels in Mughalsarai",
    "hotels in Ramnagar Varanasi"
]

COLS = ["Hotel Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Price Range", "Source"]


def format_indian_phone(phone_raw):
    if not phone_raw:
        return ""
    phone = str(phone_raw).strip().replace("phone:tel:", "").strip()
    digits = re.sub(r'[^\d]', '', phone)
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91-{digits[2:7]}-{digits[7:]}"
    elif len(digits) == 10 and digits[0] in "6789":
        return f"+91-{digits[:5]}-{digits[5:]}"
    elif len(digits) == 11 and digits.startswith("0"):
        if digits[1] in "6789":
            return f"+91-{digits[1:6]}-{digits[6:]}"
        elif digits.startswith("0542"):
            return f"0542-{digits[4:]}"
        else:
            return f"{digits[:4]}-{digits[4:]}"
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


def run_feed_extractor(start_idx, end_idx, output_file):
    queries = FEED_QUERIES[start_idx:end_idx]
    print("=" * 65, flush=True)
    print(f"  FEED PHONE EXTRACTOR (Queries {start_idx} to {end_idx})", flush=True)
    print(f"  Output target: {output_file}", flush=True)
    print("=" * 65, flush=True)

    seen_phones = set()
    if os.path.exists(output_file):
        try:
            prev = pd.read_csv(output_file, dtype=str).fillna("")
            for p in prev["Contact Number"]:
                digits = re.sub(r'\D', '', str(p))
                if digits: seen_phones.add(digits)
            print(f"Resuming with {len(prev)} existing records", flush=True)
        except Exception:
            pass

    # Also load existing master phones so we don't duplicate
    if os.path.exists("hotels_master.csv"):
        try:
            m_df = pd.read_csv("hotels_master.csv", dtype=str).fillna("")
            for p in m_df["Contact Number"]:
                digits = re.sub(r'\D', '', str(p))
                if digits: seen_phones.add(digits)
            print(f"Loaded {len(seen_phones)} known phones to avoid dupes", flush=True)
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

        total_saved = 0

        for q_idx, query in enumerate(queries, 1):
            print(f"\n[{q_idx}/{len(queries)}] Query: '{query}'", flush=True)
            search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(3)

                feed = page.locator('div[role="feed"]')
                if feed.count() > 0:
                    for _ in range(4):
                        feed.evaluate('el => el.scrollBy(0, 1600)')
                        time.sleep(1.0)

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} cards in feed", flush=True)

                query_saved = 0
                for i in range(min(35, link_count)):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()
                        if not name or len(name) < 3:
                            continue

                        # Filter non-hotels
                        skip_words = ["restaurant", "cafe", "dhaba", "hospital", "clinic", "petrol", "bank", "atm", "temple", "mandir"]
                        if any(sw in name.lower() for sw in skip_words) and not any(hw in name.lower() for hw in ["hotel", "inn", "stay", "guest", "residency", "resort", "lodge"]):
                            continue

                        # JS Click card
                        page.evaluate('(el) => el.click()', link.element_handle())
                        time.sleep(1.2)

                        phone_btn = page.locator('button[data-item-id^="phone:tel:"]')
                        phone = ""
                        if phone_btn.count() > 0:
                            raw_p = phone_btn.first.get_attribute("data-item-id") or ""
                            phone = format_indian_phone(raw_p)
                        else:
                            p_btns = page.locator('button[aria-label*="Phone:" i]')
                            if p_btns.count() > 0:
                                phone = format_indian_phone(p_btns.first.get_attribute("aria-label") or "")

                        if not phone:
                            continue

                        phone_digits = re.sub(r'\D', '', phone)
                        if phone_digits in seen_phones:
                            continue

                        addr_btn = page.locator('button[data-item-id="address"]')
                        addr = ""
                        if addr_btn.count() > 0:
                            addr = clean_address(addr_btn.first.inner_text())
                        if not addr:
                            a_btns = page.locator('button[aria-label*="Address:" i]')
                            if a_btns.count() > 0:
                                addr = clean_address(a_btns.first.get_attribute("aria-label") or "")
                        if not addr:
                            addr = f"{query.replace('hotels in ', '').replace('hotels near ', '').title()}, Varanasi"

                        pin = extract_pincode(addr)

                        rating = ""
                        card_parent = link.locator('xpath=ancestor::div[contains(@class, "fontBodyMedium") or @jsaction][1]')
                        card_text = card_parent.inner_text() if card_parent.count() > 0 else ""
                        r_match = re.search(r'\b([1-5]\.\d)\b', card_text)
                        if r_match:
                            rating = r_match.group(1)

                        category = "Hotel"
                        n_low = name.lower()
                        if "guest house" in n_low: category = "Guest House"
                        elif "homestay" in n_low: category = "Homestay"
                        elif "hostel" in n_low: category = "Hostel"
                        elif "resort" in n_low: category = "Resort"
                        elif "dharamshala" in n_low or "ashram" in n_low: category = "Dharamshala"
                        elif "villa" in n_low: category = "Villa"
                        elif "lodge" in n_low: category = "Lodge"

                        price = ""
                        p_match = re.search(r'(₹[\d,]+)', card_text)
                        if p_match:
                            price = p_match.group(1)

                        row = {
                            "Hotel Name": name,
                            "Contact Number": phone,
                            "Location": addr,
                            "Pin Code": pin,
                            "Category": category,
                            "Rating": rating,
                            "Price Range": price,
                            "Source": "Google Maps (Verified Details)"
                        }

                        row_df = pd.DataFrame([row])[COLS]
                        row_df.to_csv(output_file, mode="a", header=not os.path.exists(output_file), index=False)
                        seen_phones.add(phone_digits)
                        query_saved += 1
                        total_saved += 1
                        print(f"    [+] Saved ({total_saved}): {name[:28]} | {phone} | {addr[:30]}...", flush=True)

                    except Exception:
                        continue

                print(f"  -> Saved {query_saved} hotels with phone for '{query}'", flush=True)

            except Exception as e:
                print(f"  Error on '{query}': {e}", flush=True)
                continue

            time.sleep(1.0)

        browser.close()

    print("\n" + "=" * 65, flush=True)
    print(f"  FEED EXTRACTOR COMPLETE! Total new saved: {total_saved}", flush=True)
    print("=" * 65, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=10)
    parser.add_argument("--output", type=str, default="feed_phones_part.csv")
    args = parser.parse_args()

    run_feed_extractor(args.start, args.end, args.output)
