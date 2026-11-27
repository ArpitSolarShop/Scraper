import pandas as pd
from duckduckgo_search import DDGS
import re
import time

def extract_phone(text):
    # Matches common Indian phone formats
    phones = re.findall(r"(?:\+91|0)?[ -]?\b\d{10}\b|\b\d{3,4}[- ]?\d{6,7}\b|\(\d{4}\)[- ]?\d{6,7}", text)
    if phones:
        return phones[0]
    return None

def enrich_missing_phones():
    print("Loading schools_varanasi.csv...")
    try:
        df = pd.read_csv("schools_varanasi.csv")
    except FileNotFoundError:
        print("CSV file not found!")
        return
        
    ddgs = DDGS()
    
    updated_count = 0
    
    for index, row in df.iterrows():
        phone = str(row.get("Phone Number", ""))
        name = row["School Name"]
        
        # Check if phone is missing or contains the placeholder
        if phone == "nan" or "Not visible" in phone or phone == "N/A" or not phone.strip():
            query = f"{name} Varanasi phone number contact"
            print(f"Searching for: {query}")
            
            try:
                # Search DDG and look at the first 3 results' snippets
                results = ddgs.text(query, max_results=3)
                found_number = None
                
                if results:
                    for r in results:
                        body_text = r.get("body", "")
                        extracted = extract_phone(body_text)
                        if extracted:
                            found_number = extracted
                            break
                            
                if found_number:
                    print(f"  -> Found: {found_number}")
                    df.at[index, "Phone Number"] = found_number
                    updated_count += 1
                else:
                    print("  -> No number found in snippets.")
                    
            except Exception as e:
                print(f"  -> Search error: {e}")
                
            # Sleep slightly to avoid rate-limiting
            time.sleep(1)
            
    if updated_count > 0:
        df.to_csv("schools_varanasi.csv", index=False)
        print(f"\nSuccessfully enriched {updated_count} schools with missing phone numbers!")
    else:
        print("\nNo new phone numbers could be extracted.")

if __name__ == "__main__":
    enrich_missing_phones()
