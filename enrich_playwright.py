import pandas as pd
from playwright.sync_api import sync_playwright
import re
import time

def extract_phone(text):
    # Matches common Indian phone formats
    phones = re.findall(r"(?:\+91[\-\s]?)?(?:0\d{3,4}[\-\s]?)?\d{6,10}", text)
    valid_phones = []
    for p in phones:
        clean_p = re.sub(r'\D', '', p)
        if len(clean_p) >= 10:
            valid_phones.append(p)
    if valid_phones:
        return valid_phones[0]
    return "N/A"

def enrich_playwright():
    print("Reading user_schools.txt...")
    with open("user_schools.txt", "r") as f:
        schools = [line.strip() for line in f if line.strip()]
        
    enriched_data = []
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        
        for name in schools:
            query = f"{name} Varanasi phone number contact official"
            url = f"https://html.duckduckgo.com/html/?q={query.replace(' ', '+')}"
            print(f"Searching DuckDuckGo HTML for: {name}")
            
            found_number = "N/A"
            
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                body_text = page.inner_text("body")
                
                # Let's extract the phone
                extracted = extract_phone(body_text)
                if extracted != "N/A":
                    found_number = extracted
                    
            except Exception as e:
                print(f"  -> Search error: {e}")
                
            print(f"  -> Found: {found_number}")
            
            enriched_data.append({
                "School Name": name,
                "Phone Number": found_number,
                "Location": "Varanasi"
            })
            
            time.sleep(1)
            
        browser.close()
        
    # Append this to the main CSV
    new_df = pd.DataFrame(enriched_data)
    
    try:
        existing_df = pd.read_csv("schools_varanasi.csv")
        combined_df = pd.concat([existing_df, new_df]).drop_duplicates(subset=["School Name"], keep="last")
    except FileNotFoundError:
        combined_df = new_df
        
    combined_df.to_csv("schools_varanasi.csv", index=False)
    print("\nSuccessfully added the specific schools back with their Phone Numbers using Playwright!")

if __name__ == "__main__":
    enrich_playwright()
