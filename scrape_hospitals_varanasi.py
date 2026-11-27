"""
Google Maps Hospital Scraper for Varanasi (Playwright)
======================================================
Automates Google Maps across various hospital and clinic related queries in Varanasi.
Extracts: Hospital Name, Rating, Category, Location, Phone Number (if visible), Website, and Email.
Emails are extracted by visiting the scraped websites and searching for email patterns.

Usage:
  ./venv/bin/python scrape_hospitals_varanasi.py
"""

import os
import re
import time
import urllib.parse
import pandas as pd
from playwright.sync_api import sync_playwright
from fuzzywuzzy import fuzz

MASTER_CSV = "hospitals_master.csv"
COLS = ["Hospital Name", "Contact Number", "Email", "Website", "Location", "Category", "Rating", "Source"]

SEARCH_QUERIES = [
    ("private hospitals in Varanasi", "Varanasi"),
    ("semi private hospitals in Varanasi", "Varanasi"),
    ("multispeciality hospitals in Varanasi", "Varanasi"),
    ("clinics in Varanasi", "Varanasi"),
    ("nursing homes in Varanasi", "Varanasi"),
    ("hospitals in Lanka Varanasi", "Lanka, Varanasi"),
    ("hospitals in Bhelupur Varanasi", "Bhelupur, Varanasi"),
    ("hospitals in Mahmoorganj Varanasi", "Mahmoorganj, Varanasi"),
    ("hospitals in Sigra Varanasi", "Sigra, Varanasi"),
    ("hospitals in Cantt Varanasi", "Cantonment, Varanasi"),
    ("hospitals in Pandeypur Varanasi", "Pandeypur, Varanasi"),
    ("hospitals in Shivpur Varanasi", "Shivpur, Varanasi")
]

def extract_emails_from_page(page, url):
    """Visits a URL and tries to extract emails."""
    emails = set()
    try:
        page.goto(url, timeout=15000, wait_until="domcontentloaded")
        time.sleep(2) # Allow some JS to load
        
        # Look for mailto links
        mailto_elements = page.query_selector_all('a[href^="mailto:"]')
        for el in mailto_elements:
            href = el.get_attribute("href")
            if href:
                email = href.replace("mailto:", "").split("?")[0].strip()
                if "@" in email and "." in email:
                    emails.add(email)
        
        # Regex search on visible text
        body_text = page.locator("body").inner_text()
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        found_emails = re.findall(email_pattern, body_text)
        for email in found_emails:
            # Basic validation
            if not email.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                emails.add(email.lower())
                
    except Exception as e:
        print(f"    [!] Error extracting email from {url}: {e}")
    return ", ".join(emails)

def run_scraper():
    print("=" * 65)
    print("  GOOGLE MAPS HOSPITAL SCRAPER (WITH EMAIL EXTRACTION)")
    print("=" * 65)

    all_hospitals = []
    seen_names = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 850},
            locale="en-IN"
        )
        page = context.new_page()
        email_page = context.new_page() # separate page for website crawling

        for q_idx, (query, default_loc) in enumerate(SEARCH_QUERIES):
            print(f"\n[{q_idx+1}/{len(SEARCH_QUERIES)}] Query: '{query}'")
            search_url = f"https://www.google.com/maps/search/{urllib.parse.quote_plus(query)}"

            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(4)

                feed = page.locator('div[role="feed"]')
                if feed.count() == 0:
                    feed = page.locator('div[aria-label*="Results"]')

                if feed.count() > 0:
                    print(f"  Scrolling feed...", flush=True)
                    for s in range(8): # Scroll a few times to load results
                        try:
                            feed.evaluate("el => el.scrollTop = el.scrollHeight")
                            time.sleep(1.5)
                        except Exception:
                            break

                links = page.locator('a[href*="/maps/place/"]')
                link_count = links.count()
                print(f"  Found {link_count} places", flush=True)

                for i in range(link_count):
                    try:
                        link = links.nth(i)
                        name = link.get_attribute("aria-label") or ""
                        name = name.strip()

                        if not name or name.lower() in seen_names:
                            continue

                        # Click on the listing to open the side panel
                        link.click(force=True)
                        time.sleep(2.5) # wait for side panel to load
                        
                        seen_names.add(name.lower())

                        # Extract details from the side panel
                        side_panel = page.locator('div[role="main"][aria-label="' + name + '"]')
                        
                        if side_panel.count() == 0:
                             side_panel = page.locator('div[role="main"]') # fallback

                        side_text = side_panel.inner_text() if side_panel.count() > 0 else ""

                        rating = ""
                        rating_match = re.search(r'\b([1-5]\.\d)\b', side_text)
                        if rating_match:
                            rating = rating_match.group(1)

                        phone = ""
                        phone_match = re.search(r'(0\d{2,4}\s\d{6,8}|\+91[\s\-]?\d{5}[\s\-]?\d{5}|\d{4,5}[\s\-]?\d{5,6})', side_text)
                        if phone_match:
                             phone = phone_match.group(1).strip()
                             
                        category = "Hospital"
                        if "clinic" in side_text.lower():
                            category = "Clinic"
                        elif "nursing home" in side_text.lower():
                            category = "Nursing Home"

                        # Extract website
                        website = ""
                        website_locator = side_panel.locator('a[data-item-id="authority"]')
                        if website_locator.count() > 0:
                            website = website_locator.first.get_attribute("href")
                        
                        if not website:
                            # fallback: find link with "Website" label
                            website_btn = side_panel.locator('a:has-text("Website")')
                            if website_btn.count() > 0:
                                website = website_btn.first.get_attribute("href")

                        email = ""
                        if website and website.startswith("http"):
                            print(f"  -> Scraping website for email: {name} ({website})")
                            email = extract_emails_from_page(email_page, website)

                        hospital_data = {
                            "Hospital Name": name,
                            "Contact Number": phone if phone else "N/A",
                            "Email": email if email else "N/A",
                            "Website": website if website else "N/A",
                            "Location": default_loc,
                            "Category": category,
                            "Rating": rating,
                            "Source": "Google Maps"
                        }
                        
                        all_hospitals.append(hospital_data)
                        print(f"  + Added: {name} | Email: {email}")

                    except Exception as e:
                        print(f"  Error processing place {i}: {e}")
                        continue

            except Exception as e:
                print(f"  Error querying '{query}': {e}", flush=True)
                continue

        browser.close()

    # Save to CSV
    if all_hospitals:
        df = pd.DataFrame(all_hospitals)
        df = df[COLS]
        if os.path.exists(MASTER_CSV):
            existing = pd.read_csv(MASTER_CSV)
            updated = pd.concat([existing, df], ignore_index=True).drop_duplicates(subset=["Hospital Name"])
            updated.to_csv(MASTER_CSV, index=False)
            print(f"\nAppended {len(all_hospitals)} to {MASTER_CSV}. Total: {len(updated)}")
        else:
            df.to_csv(MASTER_CSV, index=False)
            print(f"\nCreated {MASTER_CSV} with {len(df)} hospitals.")
    else:
        print("\nNo new hospitals found.")

if __name__ == "__main__":
    run_scraper()
