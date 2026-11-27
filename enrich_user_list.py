import requests
from bs4 import BeautifulSoup
import re
import time
import pandas as pd

def extract_phone(text):
    # Matches common Indian phone formats, ignore 6 digit pincodes
    phones = re.findall(r"(?:\+91[\-\s]?)?(?:0\d{3,4}[\-\s]?)?\d{6,10}", text)
    valid_phones = []
    for p in phones:
        clean_p = re.sub(r'\D', '', p)
        if len(clean_p) >= 8 and len(clean_p) <= 12 and not clean_p.startswith("2210"):
            valid_phones.append(p)
    if valid_phones:
        return valid_phones[0]
    return "N/A"

def enrich_user_list():
    print("Reading user_schools.txt...")
    with open("user_schools.txt", "r") as f:
        schools = [line.strip() for line in f if line.strip()]
        
    enriched_data = []
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}
    
    for name in schools:
        query = f"{name} Varanasi phone number contact"
        url = f"https://html.duckduckgo.com/html/?q={query.replace(' ', '+')}"
        print(f"Searching DuckDuckGo HTML for: {name}")
        
        found_number = "N/A"
        
        try:
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "lxml")
                snippets = soup.find_all("a", class_="result__snippet")
                for s in snippets:
                    extracted = extract_phone(s.text)
                    if extracted != "N/A":
                        found_number = extracted
                        break
        except Exception as e:
            print(f"  -> Search error: {e}")
            
        print(f"  -> Found: {found_number}")
        
        enriched_data.append({
            "School Name": name,
            "Phone Number": found_number,
            "Location": "Varanasi"
        })
        
        time.sleep(1)
        
    # Append this to the main CSV
    new_df = pd.DataFrame(enriched_data)
    
    try:
        existing_df = pd.read_csv("schools_varanasi.csv")
        combined_df = pd.concat([existing_df, new_df]).drop_duplicates(subset=["School Name"], keep="last")
    except FileNotFoundError:
        combined_df = new_df
        
    combined_df.to_csv("schools_varanasi.csv", index=False)
    print("\nSuccessfully added the specific schools back with their Phone Numbers!")

if __name__ == "__main__":
    enrich_user_list()
