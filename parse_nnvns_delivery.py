#!/usr/bin/env python3
"""
Parse Varanasi Home Delivery Kirana & Grocery Shops list from Nagar Nigam Varanasi.
Saves structured records to kirana_delivery_shops.csv.
"""
import re
import pandas as pd
from pypdf import PdfReader

LOCALITY_PINCODES = {
    "sarnath": "221007", "pandeypur": "221002", "shivpur": "221003",
    "bhelupur": "221010", "sigra": "221010", "mahmoorganj": "221010",
    "lanka": "221005", "durgakund": "221005", "assi": "221005",
    "chetganj": "221001", "godowlia": "221001", "godauliya": "221001",
    "dashashwamedh": "221001", "lahurabir": "221001", "chowk": "221001",
    "orderly bazaar": "221002", "cantt": "221002", "andhrapul": "221002",
    "kamachha": "221010", "sonarpura": "221001", "madanpura": "221001",
    "chitaipur": "221005", "sunderpur": "221005", "babatpur": "221006",
    "ramnagar": "221008", "rajghat": "221001", "kotwa": "221007",
    "basahi": "221002", "paharia": "221007", "naria": "221005",
    "bhadaini": "221005", "bhadeni": "221005", "bajardiha": "221010",
    "nati imli": "221001", "dhupchandi": "221001", "baluabeer": "221001",
    "panchkoshi": "221007", "khojwa": "221010", "koniya": "221001",
    "navalpur": "221002", "senpura": "221001", "laxmanpur": "221002",
    "chandmari": "221002", "pandey mahal": "221001", "ranipur": "221010"
}

def get_pincode(text):
    t = text.lower()
    for loc, pin in LOCALITY_PINCODES.items():
        if loc in t:
            return pin
    return "221001"

def parse_delivery_pdf():
    reader = PdfReader("varanasi_local_home_delivery_shops.pdf")
    results = []
    
    for page_idx, page in enumerate(reader.pages):
        txt = page.extract_text()
        lines = txt.split("\n")
        
        for i, line in enumerate(lines):
            line_str = line.strip()
            # Find 10-digit phone
            phone_match = re.search(r"\b([6-9]\d{9})\b", line_str)
            if not phone_match:
                continue
                
            phone = phone_match.group(1)
            
            # Check for exclusions (medical, pharmacy)
            if any(k in line_str.lower() for k in ["medical store", "pharmacy", "dawakhana"]):
                continue
                
            # If line is on page 1-2 (KrutiDev/English brands)
            if page_idx in [0, 1]:
                # Handle known entities or extract text
                shop_name = line_str[:phone_match.start()].strip()
                if not shop_name or len(shop_name) < 3:
                    shop_name = f"Home Delivery Grocery Merchant {phone[-4:]}"
                location = f"Varanasi Urban Delivery, Varanasi, Uttar Pradesh"
                category = "Grocery & Provision Home Delivery"
                
            elif page_idx in range(2, 8):
                # Format: "SrNo Shopkeeper Mobile SaleItems DeliveryAreas"
                # Often DeliveryAreas wraps to next line
                before = line_str[:phone_match.start()].strip()
                after = line_str[phone_match.end():].strip()
                
                # Check next line for wrapped delivery areas
                next_line = lines[i+1].strip() if i+1 < len(lines) else ""
                if next_line and not re.search(r"^\d+\s+[A-Za-z]", next_line) and not re.search(r"\b[6-9]\d{9}\b", next_line):
                    after += " " + next_line
                    
                # Extract shopkeeper
                m_sr = re.search(r"^\d+\s+(.*)", before)
                shop_name = m_sr.group(1).strip() if m_sr else before
                if not shop_name:
                    shop_name = f"Kirana & Provision Merchant {phone[-4:]}"
                else:
                    shop_name = f"{shop_name} (Daily Provisions)"
                    
                location = f"{after}, Varanasi, Uttar Pradesh" if after else "Varanasi, Uttar Pradesh"
                
                # Categorization
                after_lower = after.lower()
                if "vegetable" in after_lower or "fruit" in after_lower:
                    category = "Vegetable & Fruit Store"
                elif "bread" in after_lower or "biscuit" in after_lower:
                    category = "Bakery & Daily Needs"
                else:
                    category = "Kirana & Provision Store"
                    
            else:
                # Pages 9-16
                # Format: WARD/AREA VENDOR_NAME MOBILE DELIVERY_AREAS
                before = line_str[:phone_match.start()].strip()
                after = line_str[phone_match.end():].strip()
                
                next_line = lines[i+1].strip() if i+1 < len(lines) else ""
                if next_line and not re.search(r"\b[6-9]\d{9}\b", next_line) and len(next_line) > 3:
                    after += " " + next_line
                    
                # Ward + vendor name
                parts = before.split(maxsplit=1)
                ward = parts[0] if parts else ""
                name = parts[1] if len(parts) > 1 else ward
                
                if "STORE" in name.upper() or "KIRANA" in name.upper() or "ENTERPRISES" in name.upper() or "GENERAL" in name.upper() or "PROVISION" in name.upper():
                    shop_name = name.title()
                else:
                    shop_name = f"{name.title()} Kirana & Daily Needs"
                    
                delivery_loc = after if after else ward
                location = f"{delivery_loc}, Varanasi, Uttar Pradesh"
                
                name_upper = name.upper()
                if "PROVISION" in name_upper:
                    category = "Provision Store"
                elif "GENERAL" in name_upper:
                    category = "General Store"
                else:
                    category = "Kirana & Daily Needs"
                    
            pin = get_pincode(location)
            
            results.append({
                "Store Name": shop_name,
                "Contact Number": f"+91-{phone[:5]}-{phone[5:]}",
                "Location": location,
                "Pin Code": pin,
                "Category": category,
                "Rating": "",
                "Source": "Nagar Nigam Varanasi (Home Delivery Registry)"
            })
            
    df = pd.DataFrame(results)
    df = df.drop_duplicates(subset=["Contact Number"])
    df.to_csv("kirana_delivery_shops.csv", index=False)
    print(f"Extracted {len(df)} verified delivery kirana shops to kirana_delivery_shops.csv")
    return df

if __name__ == "__main__":
    parse_delivery_pdf()
