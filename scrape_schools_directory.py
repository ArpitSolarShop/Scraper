"""
TargetStudy Varanasi Schools Directory Scraper
==============================================
Paginates through TargetStudy Varanasi schools directory (recNo = 0, 25, 50, ...)
Extracts School Name, Phone Number, Location, Pin Code, and Category.
Saves only records with valid contact numbers to schools_targetstudy.csv.
"""

import os
import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup

OUTPUT_CSV = "schools_targetstudy.csv"
BASE_URL = "https://targetstudy.com/school/schools-in-varanasi.html"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def clean_phone(phone_str):
    if not phone_str:
        return ""
    # Find all 10-digit mobiles or (0542)-XXXXXXX
    m = re.search(r'\b([6-9]\d{9})\b', phone_str)
    if m:
        digits = m.group(1)
        return f"+91-{digits[:5]}-{digits[5:]}"
    l = re.search(r'\(?(0?542)\)?[\s\-](\d{6,7})', phone_str)
    if l:
        return f"0542-{l.group(2)}"
    # Any 10 digits
    d = re.sub(r'\D', '', phone_str)
    if len(d) >= 10:
        d10 = d[-10:]
        if d10[0] in '6789':
            return f"+91-{d10[:5]}-{d10[5:]}"
    return ""

def extract_pin(addr):
    m = re.search(r'\b(22\d{4}|23\d{4})\b', addr)
    return m.group(1) if m else ""

def scrape_all():
    print("=" * 65)
    print("  SCRAPING TARGETSTUDY VARANASI DIRECTORY")
    print("=" * 65)

    all_schools = []
    seen_names = set()
    rec_no = 0
    consecutive_empty = 0

    while True:
        url = BASE_URL if rec_no == 0 else f"{BASE_URL}?recNo={rec_no}"
        print(f"\nFetching {url} (recNo={rec_no})...", flush=True)

        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200:
                print(f"Status code {resp.status_code}, stopping.")
                break

            soup = BeautifulSoup(resp.text, "lxml")
            headers = soup.find_all("h4")

            if not headers:
                print("No school headers found on this page.")
                consecutive_empty += 1
                if consecutive_empty >= 2:
                    break
                rec_no += 25
                continue

            page_added = 0
            for header in headers:
                name = header.text.strip()
                if not name or len(name) < 3:
                    continue
                name_low = name.lower()
                if name_low in seen_names:
                    continue

                container = header.parent.parent
                text_content = container.get_text(separator=" | ")

                phone = ""
                location = ""

                # Look for icons
                icons = container.find_all("i")
                for icon in icons:
                    itxt = (icon.string or "").lower()
                    if "phone" in itxt or "call" in itxt:
                        if icon.next_sibling:
                            raw_p = str(icon.next_sibling).strip()
                            phone = clean_phone(raw_p)
                    elif "location" in itxt:
                        loc_parts = []
                        sib = icon.next_sibling
                        while sib and getattr(sib, 'name', None) not in ["br", "i", "span"]:
                            if isinstance(sib, str):
                                loc_parts.append(sib.strip())
                            sib = sib.next_sibling
                        span = container.find("span", class_="ml-3")
                        if span:
                            loc_parts.append(span.text.strip())
                        location = " ".join([p for p in loc_parts if p]).strip()

                # Fallback phone search in text
                if not phone:
                    phone = clean_phone(text_content)

                if not location:
                    location = "Varanasi"
                elif "varanasi" not in location.lower():
                    location = f"{location}, Varanasi"

                # Filter: must have valid phone
                if not phone:
                    continue

                pin = extract_pin(location)

                # Determine Category
                cat = "Public School"
                n_low = name.lower()
                if "inter college" in n_low or "inter mahavidyalaya" in n_low:
                    cat = "Inter College"
                elif "convent" in n_low:
                    cat = "Convent School"
                elif any(w in n_low for w in ["play school", "preschool", "pre-school", "kindergarten", "toddler"]):
                    cat = "Play School"
                elif "international" in n_low:
                    cat = "International School"
                elif "girls" in n_low:
                    cat = "Girls School"
                elif "cbse" in text_content.lower():
                    cat = "CBSE School"
                elif "icse" in text_content.lower():
                    cat = "ICSE School"

                row = {
                    "School Name": name,
                    "Contact Number": phone,
                    "Location": location,
                    "Pin Code": pin,
                    "Category": cat,
                    "Rating": "",
                    "Source": "TargetStudy Directory"
                }

                all_schools.append(row)
                seen_names.add(name_low)
                page_added += 1

            print(f"  Added {page_added} verified schools with phones. Total: {len(all_schools)}")

            if page_added == 0 and len(headers) < 5:
                consecutive_empty += 1
                if consecutive_empty >= 2:
                    print("Reached end of directory.")
                    break
            else:
                consecutive_empty = 0

            rec_no += 25
            time.sleep(1.2)

        except Exception as e:
            print(f"Error fetching recNo {rec_no}: {e}")
            break

    if all_schools:
        df = pd.DataFrame(all_schools)
        df.to_csv(OUTPUT_CSV, index=False)
        print(f"\n[DONE] Saved {len(df)} verified schools to {OUTPUT_CSV}")
    else:
        print("No schools saved.")

if __name__ == "__main__":
    scrape_all()
