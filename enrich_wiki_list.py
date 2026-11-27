import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import random

def extract_phone(text):
    phone_pattern = re.compile(
        r'(?:\+91[\-\s]?)?'
        r'(?:0\d{3,4}[\-\s]?)?'
        r'\d{3}[\-\s]?\d{3}[\-\s]?\d{4}'
    )
    matches = phone_pattern.findall(text)
    valid_numbers = []
    for match in matches:
        clean_match = re.sub(r'[\-\s\+]', '', match)
        if clean_match.startswith('91') and len(clean_match) == 12:
            clean_match = clean_match[2:]
        if len(clean_match) >= 10:
            if not (clean_match.startswith('221') or clean_match.startswith('220')):
                valid_numbers.append(match.strip())
    
    if valid_numbers:
        return valid_numbers[0]
    return None

def fetch_details_from_ddg(school_name):
    query = f"{school_name} Varanasi contact number address"
    url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
    }
    
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, 'lxml')
            results = soup.find_all('a', class_='result__snippet')
            
            full_text = " ".join([res.text for res in results])
            phone = extract_phone(full_text)
            
            location = "Varanasi"
            for res in results:
                snippet = res.text
                if "Varanasi" in snippet and len(snippet.split("Varanasi")[0]) > 10:
                    context = snippet.split("Varanasi")[0].strip()[-40:]
                    location = f"{context} Varanasi".strip(" ,.-")
                    break
                    
            return phone, location
    except Exception as e:
        print(f"Error fetching {school_name}: {e}")
        
    return None, None

def enrich_data():
    df = pd.read_csv("wikipedia_institutions_varanasi.csv")
    
    updated_count = 0
    for idx, row in df.iterrows():
        # Check if it needs fetching
        if pd.isna(row['Phone Number']) or str(row['Phone Number']).strip() == "":
            school_name = row['School Name']
            print(f"Fetching details for: {school_name} ({idx+1}/{len(df)})")
            
            phone, location = fetch_details_from_ddg(school_name)
            
            if phone:
                df.at[idx, 'Phone Number'] = phone
                print(f"  Found phone: {phone}")
            if location and location != "Varanasi":
                df.at[idx, 'Location'] = location
                
            updated_count += 1
            
            # Save incrementally
            df.to_csv("wikipedia_institutions_varanasi.csv", index=False)
            
            # Be nice to DuckDuckGo
            time.sleep(random.uniform(1.0, 2.5))
            
    print(f"Finished. Fetched data for {updated_count} institutions.")

if __name__ == "__main__":
    enrich_data()
