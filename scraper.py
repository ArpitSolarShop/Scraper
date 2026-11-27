import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time

# We use TargetStudy because they openly display school phone numbers on their directory
TARGET_URL = "https://targetstudy.com/school/schools-in-varanasi.html"

def run_scraper():
    print(f"Fetching {TARGET_URL}...")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    schools_data = []
    
    try:
        response = requests.get(TARGET_URL, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "lxml")
        
        # Schools on this site are wrapped in an element with an <h4> tag
        school_headers = soup.find_all("h4")
        
        for header in school_headers:
            name = header.text.strip()
            
            # The actual container is the grandparent <div class="media-body">
            container = header.parent.parent
            text_content = container.get_text(separator=" | ")
            
            phones = re.findall(r"\b\d{10}\b|\(\d{4}\)-\d{7}", text_content)
            
            phone = "N/A"
            location = "N/A"
            
            icons = container.find_all("i")
            for icon in icons:
                icon_text = icon.string
                if icon_text and "phone" in icon_text:
                    if icon.next_sibling:
                        phone = icon.next_sibling.strip()
                elif icon_text and "location" in icon_text:
                    loc_parts = []
                    sibling = icon.next_sibling
                    while sibling and sibling.name not in ["br", "i", "span"]:
                        if isinstance(sibling, str):
                            loc_parts.append(sibling.strip())
                        sibling = sibling.next_sibling
                    # Also try to grab the span if it exists right after
                    span = container.find("span", class_="ml-3")
                    if span:
                        loc_parts.append(span.text.strip())
                        
                    location = " ".join([p for p in loc_parts if p]).strip()
            
            if phone == "N/A" and phones:
                phone = ", ".join(phones)
                
            schools_data.append({
                "School Name": name,
                "Phone Number": phone,
                "Location": location
            })
            
    except Exception as e:
        print(f"An error occurred: {e}")
        
    return schools_data

def main():
    schools = run_scraper()
    
    if schools:
        print(f"Successfully scraped {len(schools)} schools with PHONE NUMBERS!")
        
        df = pd.DataFrame(schools)
        print(df.head())
        
        output_file = "schools_varanasi.csv"
        df.to_csv(output_file, index=False)
        print(f"\nData successfully saved to {output_file}")
    else:
        print("No schools were found.")

if __name__ == "__main__":
    main()
