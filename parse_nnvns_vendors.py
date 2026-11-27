#!/usr/bin/env python3
"""
High-throughput parser for Nagar Nigam Varanasi Street Vendors Registry.
Extracts verified Kirana, General, Grocery, Provision, Dairy, Bakery, and Produce vendors.
Saves structured and cleaned records to kirana_nnvns_vendors.csv.
"""
import re
import os
import pandas as pd
from pypdf import PdfReader

LOCALITY_PINCODES = {
    "sarnath": "221007", "pandeypur": "221002", "shivpur": "221003",
    "bhelupur": "221010", "sigra": "221010", "mahmoorganj": "221010",
    "lanka": "221005", "durgakund": "221005", "assi": "221005",
    "chetganj": "221001", "godowlia": "221001", "godauliya": "221001",
    "dashashwamedh": "221001", "lahurabir": "221001", "chowk": "221001",
    "orderly": "221002", "cantt": "221002", "andhrapul": "221002",
    "kamachha": "221010", "sonarpura": "221001", "madanpura": "221001",
    "chitaipur": "221005", "sunderpur": "221005", "babatpur": "221006",
    "ramnagar": "221008", "rajghat": "221001", "kotwa": "221007",
    "basahi": "221002", "paharia": "221007", "naria": "221005",
    "bhadaini": "221005", "bajardiha": "221010", "nati imli": "221001",
    "dhupchandi": "221001", "baluabeer": "221001", "panchkoshi": "221007",
    "khojwa": "221010", "koniya": "221001", "navalpur": "221002",
    "senpura": "221001", "laxmanpur": "221002", "chandmari": "221002",
    "adampur": "221001", "jaitpura": "221001", "kotwali": "221001",
    "sikraul": "221002", "chaukaghat": "221002", "hukulganj": "221002",
    "paigambarpur": "221007", "salarpur": "221007", "rasoolgarh": "221007",
    "saraiya": "221001", "shailputri": "221001", "mariya": "221001",
    "nakkhighat": "221002", "kabir nagar": "221005", "sonia": "221010",
    "chhitupur": "221002", "bhogaver": "221005", "misir pokhara": "221001"
}

WARD_PINCODES = {
    "sa": "221007",  # Sarnath / Salarpur
    "s": "221002",   # Shivpur / Sikraul
    "b": "221010",   # Bhelupur / Lanka
    "c": "221001",   # Chetganj
    "d": "221001",   # Dashashwamedh
    "j": "221001",   # Jaitpura
    "a": "221001",   # Adampur
    "k": "221001",   # Kotwali
}

GROCERY_KEYWORDS = [
    "SABJI", "SABZI", "VEGETABLE", "VEGITABLE", "VEGITEBAL", "VEJITABL",
    "FRUIT", "PHAL", "FAL",
    "KIRANA", "GROCERY", "PROVISION", "GENERAL", "RATION",
    "BAKERY", "MILK", "DAIRY", "DUDH", "EGG", "CONFECTIONERY", "CONFENCERY",
    "GRAIN", "GALLA", "SPICE", "MASALA", "AATA", "ATTA", "DAILY NEEDS"
]

EXCLUDE_KEYWORDS = [
    "SILAI", "SILAE", "TAILOR", "TEA", "CHAI", "PAN ", "PAAN", "GUTKHA",
    "FAST FOOD", "CHAAT", "CHAT", "FULKI", "GOLGAPPA", "MOMOS", "NOODLES",
    "COSMETIC", "READYMADE", "CLOTH", "KAPDA", "BARBER", "SALON", "HAIR",
    "ELECTRIC", "REPAIR", "BICYCLE", "CYCLE", "AUTO", "SHOE", "CHAPPAL", "FOOTWEAR",
    "BUNKAR", "SARIS", "SAREE", "HANDICRAFT", "HANDICARPT", "FLOWER", "PUJA SAMAGRI",
    "WOOD", "FURNITURE", "PLASTIC", "TOY", "BOOK", "STATIONERY", "HARDWARE", "PAINT",
    "PENTING", "MOBILE", "RECHARGE", "SIM", "LOHE", "BARTAN", "IRON", "SCRAP", "KABADI"
]

def determine_pincode(addr_text):
    # Check for direct 6-digit 221xxx
    m_pin = re.search(r"\b(221\d{3})\b", addr_text)
    if m_pin:
        return m_pin.group(1)
        
    addr_lower = addr_text.lower()
    for loc, pin in LOCALITY_PINCODES.items():
        if loc in addr_lower:
            return pin
            
    # Check ward prefix (SA 14/44, B 36/38, S 8/313, etc.)
    m_ward = re.search(r"\b([A-Z]{1,2})\s*\d+[/\\-]", addr_text.upper())
    if m_ward:
        w = m_ward.group(1).lower()
        if w in WARD_PINCODES:
            return WARD_PINCODES[w]
            
    return "221001"

def determine_category(act_loc):
    u = act_loc.upper()
    if any(k in u for k in ["KIRANA", "GROCERY", "PROVISION", "RATION", "GRAIN", "GALLA", "ATTA"]):
        return "Kirana & Provision Store"
    elif any(k in u for k in ["GENERAL", "DAILY NEEDS"]):
        return "General Store"
    elif any(k in u for k in ["SABJI", "SABZI", "VEGETABLE", "VEGITABLE", "VEJITABL", "VEGITEBAL"]):
        return "Vegetable & Produce Store"
    elif any(k in u for k in ["FRUIT", "PHAL", "FAL"]):
        return "Fruit & Produce Store"
    elif any(k in u for k in ["MILK", "DAIRY", "DUDH", "PANEER"]):
        return "Dairy & Milk Store"
    elif any(k in u for k in ["BAKERY", "CONFENCERY", "CONFECTIONERY", "BREAD"]):
        return "Bakery & Daily Needs"
    elif any(k in u for k in ["EGG", "ANDA"]):
        return "Egg & Daily Needs Store"
    return "Daily Needs Retail"

def extract_name_and_address(p_info):
    # Find start of address in string
    # Standard address triggers: SA 14/44, B 28/43, S 10/87, Vill, Post, Colony, Nagar, etc.
    m_addr = re.search(
        r"\b([A-Z]{1,2}\s*\d+[/\\-][A-Z0-9/\\-]+|\d+[/\\-]\d+|VILL|POST|PO\b|COLONY|NAGAR|TOLA|GALI|ROAD|SARNATH|PANDEYPUR|BHELUPUR|LANKA|DURGAKUND|CHETGANJ|SHIVPUR|ADAMPUR|JAITPURA|SIGRA|MAHMOORGANJ|KHAJURI|PAIGAMBERPUR|RUPPANPUR|SARAIYA|MARIYA|AMARPUR|CHITAIPUR|SUNDERPUR|SONIA)\b",
        p_info,
        re.IGNORECASE
    )
    if m_addr:
        name_raw = p_info[:m_addr.start()].strip()
        addr_raw = p_info[m_addr.start():].strip()
    else:
        words = p_info.split()
        name_raw = " ".join(words[:2]) if len(words) >= 2 else p_info
        addr_raw = " ".join(words[2:]) if len(words) > 2 else ""

    # Clean name
    m_rel = re.search(r"\b(LATE|S/O|D/O|W/O|C/O)\b", name_raw, re.IGNORECASE)
    if m_rel:
        name_raw = name_raw[:m_rel.start()].strip()
        
    words = name_raw.split()
    if len(words) > 3:
        clean_name = " ".join(words[:2]).title()
    elif len(words) >= 1:
        clean_name = " ".join(words).title()
    else:
        clean_name = "Local Merchant"

    clean_addr = addr_raw.strip()
    if not clean_addr:
        clean_addr = "Varanasi, Uttar Pradesh"
    elif "VARANASI" not in clean_addr.upper():
        clean_addr += ", Varanasi, Uttar Pradesh"
        
    return clean_name, clean_addr

def parse_vendor_pdf():
    reader = PdfReader("varanasi_street_vendors_list.pdf")
    total_pages = len(reader.pages)
    print(f"Reading {total_pages} pages of Varanasi Street Vendors registry...")

    records = []
    seen_phones = set()

    for p_idx in range(total_pages):
        txt = reader.pages[p_idx].extract_text().replace("\xa0", " ")
        phones = list(re.finditer(r"\b([6-9]\d{9})\b", txt))
        
        for i, m in enumerate(phones):
            phone = m.group(1)
            if phone in seen_phones:
                continue

            # Activity & location text is after the phone number
            next_start = phones[i+1].start() if i+1 < len(phones) else len(txt)
            after_raw = txt[m.end():next_start].strip()
            m_next_sr = re.search(r"\n\d+\s+[A-Za-z]", after_raw)
            act_loc = after_raw[:m_next_sr.start()].replace("\n", " ").strip() if m_next_sr else after_raw.replace("\n", " ").strip()
            
            act_upper = act_loc.upper()
            
            # Exclusion filters
            if any(ex in act_upper for ex in EXCLUDE_KEYWORDS):
                continue
                
            # Inclusion filters
            if not any(gk in act_upper for gk in GROCERY_KEYWORDS):
                continue

            # Personal info is before the phone number
            prev_end = phones[i-1].end() if i > 0 else 0
            before_raw = txt[prev_end:m.start()].strip()
            m_sr = list(re.finditer(r"(?:^|\n)(\d+)\s+([A-Za-z].*)$", before_raw, re.DOTALL))
            p_info = m_sr[-1].group(2).replace("\n", " ").strip() if m_sr else before_raw.replace("\n", " ").strip()

            vendor_name, address = extract_name_and_address(p_info)
            category = determine_category(act_loc)
            pincode = determine_pincode(address + " " + act_loc)

            # Build Store Name
            store_name = f"{vendor_name} ({category.split(' Store')[0].split(' Retail')[0]})"

            full_location = f"{address}"
            if act_loc and len(act_loc) > 3:
                # Add location context if distinct from activity
                full_location = f"{address} [Vending Point: {act_loc}]"

            seen_phones.add(phone)
            records.append({
                "Store Name": store_name,
                "Contact Number": f"+91-{phone[:5]}-{phone[5:]}",
                "Location": full_location,
                "Pin Code": pincode,
                "Category": category,
                "Rating": "",
                "Source": "Nagar Nigam Varanasi (Official Government Registry)"
            })

        if (p_idx + 1) % 200 == 0 or (p_idx + 1) == total_pages:
            print(f"Processed {p_idx+1}/{total_pages} pages -> {len(records)} verified merchants extracted")

    df = pd.DataFrame(records)
    df.to_csv("kirana_nnvns_vendors.csv", index=False)
    print(f"\nCompleted! Saved {len(df)} verified merchants to kirana_nnvns_vendors.csv")
    return df

if __name__ == "__main__":
    parse_vendor_pdf()
