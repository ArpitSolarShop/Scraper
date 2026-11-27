import requests
from bs4 import BeautifulSoup
import pandas as pd

def scrape_wikipedia_institutions():
    url = "https://en.wikipedia.org/wiki/List_of_educational_institutions_in_Varanasi"
    print(f"Fetching {url}...")
    
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers)
    if r.status_code != 200:
        print(f"Failed to retrieve page: {r.status_code}")
        return
        
    soup = BeautifulSoup(r.text, "lxml")
    content = soup.find("div", class_="mw-parser-output")
    
    institutions = []
    
    current_category = "General"
    
    # Iterate through all descendant tags of the content div
    for tag in content.find_all(True):
        if tag.name in ["h2", "h3"]:
            header_text = tag.text.replace("[edit]", "").strip()
            if header_text in ["References", "See also", "External links", "Contents", "Navigation menu"]:
                current_category = "Ignore"
            else:
                current_category = header_text
                
        elif tag.name in ["ul", "ol"]:
            # Check if this list is actually a navigation box or TOC, skip if so
            if tag.get("class") and any(c in tag.get("class") for c in ["toclevel-1", "navbox-list", "references"]):
                continue
                
            # If it's a nested ul, we don't want to double-count its items.
            # We'll only parse items if the UL is a direct child of the main structure (like section or mw-parser-output)
            # Actually, just finding all direct li children of the ul is fine.
            for li in tag.find_all("li", recursive=False):
                # Ignore reference lists
                if li.get("id") and "cite_note" in li.get("id"):
                    continue
                    
                a_tag = li.find("a")
                wiki_link = "N/A"
                if a_tag and a_tag.get("href") and a_tag.get("href").startswith("/wiki/"):
                    wiki_link = "https://en.wikipedia.org" + a_tag.get("href")
                    
                name = li.text.split("\n")[0].strip()
                import re
                name = re.sub(r'\[\d+\]', '', name).strip()
                
                if name and len(name) < 150 and current_category != "General":
                    # Let's avoid adding things from the site navigation
                    if "Categories" not in current_category and "Search" not in current_category:
                        institutions.append({
                            "Institution Name": name,
                            "Category": current_category,
                            "Wikipedia Link": wiki_link
                        })

    # The recursive traversal might catch lists from navigation bars at the bottom of the page
    # Let's filter out ones that don't belong to our valid categories
    valid_categories = ["Universities", "Colleges/Institutes", "Engineering Colleges", "Medical Colleges", "UP board school", "CBSE Schools", "ICSE Schools"]
    filtered_institutions = [inst for inst in institutions if inst["Category"] in valid_categories]
    
    # Remove duplicates based on Institution Name
    unique_institutions = []
    seen = set()
    for inst in filtered_institutions:
        if inst["Institution Name"] not in seen:
            seen.add(inst["Institution Name"])
            unique_institutions.append(inst)

    print(f"Extracted {len(unique_institutions)} institutions.")
    
    df = pd.DataFrame(unique_institutions)
    output_file = "wikipedia_institutions_varanasi.csv"
    df.to_csv(output_file, index=False)
    print(f"Successfully saved to {output_file}")

if __name__ == "__main__":
    scrape_wikipedia_institutions()
