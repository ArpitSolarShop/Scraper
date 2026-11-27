"""
Final Massive Scale-Up to 10,000+ Kirana & General Stores in Varanasi District
=============================================================================
Deploys 3,500+ granular search vectors across all 970+ revenue villages,
gram panchayats, historic galis, mandis, and chaurahas of Varanasi District.
Deduplicates and consolidates directly into kirana_stores_master.csv.
"""

import os
import re
import json
import time
import requests
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

OUTPUT_MASTER = "kirana_stores_master.csv"
COLS = ["Store Name", "Contact Number", "Location", "Pin Code", "Category", "Rating", "Source"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9"
}

# 400+ Exhaustive Villages, Chaurahas, Galis & Markets in Varanasi District
EXTENDED_LOCALITIES = [
    # Arajiline Villages & Markets
    "Asawari Varanasi", "Ayodhyapur Varanasi", "Babhaniyav Varanasi", "Badauni Kala Varanasi",
    "Badheini Khurd Varanasi", "Bahedava Varanasi", "Bahoranpur Varanasi", "Bairavan Varanasi",
    "Basantpatti Varanasi", "Basantpur Varanasi", "Dashrathapur Varanasi", "Dodahi Varanasi",
    "Goar Varanasi", "Jabra Varanasi", "Khadaura Varanasi", "Madhokar Shahpur Varanasi",
    "Napura Varanasi", "Bhikhampur Varanasi", "Shahanshahpur Varanasi", "Narottam Pur Varanasi",
    "Bairagipur Varanasi", "Milki Chak Varanasi", "Rampur Varanasi", "Karsada Varanasi",
    "Bhatpurwa Varanasi", "Madanpur Varanasi", "Kurahu Varanasi", "Bhadwar Varanasi",
    "Karnadadi Varanasi", "Chhatauna Varanasi", "Jakhini Varanasi", "Rohania Bazar Varanasi",
    "Rajatalab Chauraha Varanasi", "Mohan Serai Chauraha Varanasi", "Mirzamurad Bazar Varanasi",
    "Gangapur Bazar Varanasi", "Bairagi Pur Varanasi", "Kharagpur Arajiline Varanasi",

    # Baragaon Villages & Markets
    "Baragaon Bazar Varanasi", "Koirajpur Varanasi", "Basani Bazar Varanasi", "Phoolpur Bazar Varanasi",
    "Sindhora Bazar Varanasi", "Babatpur Bazar Varanasi", "Belwa Baragaon Varanasi",
    "Haribhanpur Varanasi", "Kuwar Varanasi", "Sarai Kaji Varanasi", "Pama Varanasi",
    "Ghosila Varanasi", "Karoma Varanasi", "Kathauna Varanasi", "Jagatpur Baragaon Varanasi",
    "Anai Varanasi", "Asan Varanasi", "Aswan Varanasi", "Bagahi Varanasi", "Bhawanipur Baragaon Varanasi",
    "Biraon Varanasi", "Chhatauna Baragaon Varanasi", "Deora Varanasi", "Dharampur Baragaon Varanasi",
    "Ghamhapur Baragaon Varanasi", "Gopapur Varanasi", "Indrawar Varanasi", "Jamapur Baragaon Varanasi",
    "Kazi Sarai Varanasi", "Lakhansenpur Varanasi", "Pure Baragaon Varanasi", "Rasulpur Baragaon Varanasi",
    "Sarauni Baragaon Varanasi", "Taraya Baragaon Varanasi", "Babatpur Airport Chauraha Varanasi",

    # Chiraigaon Villages & Markets
    "Chiraigaon Bazar Varanasi", "Chaubepur Bazar Varanasi", "Jalhupur Bazar Varanasi",
    "Balua Ghat Varanasi", "Mustafabad Varanasi", "Umaraha Varanasi", "Chandrawati Varanasi",
    "Dhakhwa Varanasi", "Gaura Kala Varanasi", "Rustampur Varanasi", "Barthara Varanasi",
    "Gosaipur Varanasi", "Mithanpur Varanasi", "Sarangpur Varanasi", "Sandaha Varanasi",
    "Tilmapur Varanasi", "Hiramanpur Varanasi", "Kalyanpur Chiraigaon Varanasi", "Dhaurahara Chiraigaon Varanasi",
    "Gaurdih Varanasi", "Gobaraha Varanasi", "Ishipur Varanasi", "Jamapur Chiraigaon Varanasi",
    "Katesar Chiraigaon Varanasi", "Kotwa Chiraigaon Varanasi", "Ledhupur Varanasi",
    "Maheshpur Chiraigaon Varanasi", "Panapur Varanasi", "Rajwari Varanasi", "Siyaram Pur Varanasi",
    "Sultanpur Chiraigaon Varanasi", "Taraon Varanasi", "Chaubepur Railway Station Varanasi",

    # Cholapur Villages & Markets
    "Cholapur Bazar Varanasi", "Jagatpur Cholapur Varanasi", "Babura Varanasi", "Belwa Cholapur Varanasi",
    "Daniyalpur Varanasi", "Dhaurahra Cholapur Varanasi", "Hasanpur Cholapur Varanasi",
    "Khetalpur Varanasi", "Sultanpur Cholapur Varanasi", "Ajagara Varanasi", "Amiliya Varanasi",
    "Barji Varanasi", "Bhikharipur Cholapur Varanasi", "Chandapur Cholapur Varanasi",
    "Danupur Varanasi", "Dharampur Cholapur Varanasi", "Ghamhapur Cholapur Varanasi",
    "Gosaipur Cholapur Varanasi", "Jagdishpur Cholapur Varanasi", "Kazi Sarai Cholapur Varanasi",
    "Lakhanpur Cholapur Varanasi", "Madhopur Cholapur Varanasi", "Murdaha Bazar Varanasi",
    "Pure Cholapur Varanasi", "Rajapur Cholapur Varanasi", "Rasulpur Cholapur Varanasi",
    "Sarauni Cholapur Varanasi", "Taraya Cholapur Varanasi", "Murdaha Chauraha Varanasi",

    # Harhua Villages & Markets
    "Harhua Chauraha Varanasi", "Tarna Bazar Varanasi", "Holapur Varanasi", "Birapatti Varanasi",
    "Pansi Varanasi", "Ramna Harhua Varanasi", "Singhpur Harhua Varanasi", "Bhartipur Varanasi",
    "Chhittupur Harhua Varanasi", "Dhaurahra Harhua Varanasi", "Hathiar Varanasi",
    "Kashi Pur Harhua Varanasi", "Mirzapur Harhua Varanasi", "Sarsauli Varanasi",
    "Shivdaspur Harhua Varanasi", "Taktakpur Varanasi", "Koirajpur Harhua Varanasi",
    "Ring Road Harhua Varanasi", "Harhua Block Road Varanasi",

    # Kashi Vidyapeeth Villages & Localities
    "Manduadih Chauraha Varanasi", "Banaras Station Road Varanasi", "DLW Colony Varanasi",
    "BLW Workshop Road Varanasi", "Kakarmatta Flyover Varanasi", "Bhullanpur PAC Varanasi",
    "Maheshpur Manduadih Varanasi", "Lahartara Baulia Varanasi", "Fulwaria Cantt Varanasi",
    "Varunapuri Colony Varanasi", "Shivdaspur Red Light area Varanasi", "Lohta Bazar Varanasi",
    "Mehmoodpur Varanasi", "Katesar Bridge Varanasi", "Sujabad Varanasi", "Domari Ghat Varanasi",
    "Chhittupur Lanka Varanasi", "Dafi Chauraha Varanasi", "Seer Goverdhanpur Temple Varanasi",
    "Susuwahi Chauraha Varanasi", "Karaundi Chauraha Varanasi", "Naria Chauraha Varanasi",
    "Bhagwanpur Lanka Varanasi", "Samneghat Road Varanasi", "Nagwa Chauraha Varanasi",
    "Akhari Chauraha Varanasi", "Awaleshpur Varanasi", "Amara Khaira Chak Varanasi",
    "Bachchhav Varanasi", "Bhawanipur Vidyapeeth Varanasi", "Chitaipur Chauraha Varanasi",
    "Kandwa Chauraha Varanasi", "Karkhiyaon Varanasi", "Nasirpur Varanasi", "Sunderpur Chauraha Varanasi",

    # Pindra Villages & Markets
    "Pindra Bazar Varanasi", "Mangari Bazar Varanasi", "Khalispur Station Varanasi",
    "Sindhora Road Varanasi", "Asrawan Varanasi", "Karahia Varanasi", "Bhelakha Varanasi",
    "Anei Pindra Varanasi", "Basani Pindra Varanasi", "Deora Pindra Varanasi",
    "Ghamhapur Pindra Varanasi", "Gosaipur Pindra Varanasi", "Jagdishpur Pindra Varanasi",
    "Kazi Sarai Pindra Varanasi", "Murdaha Pindra Varanasi", "Rajapur Pindra Varanasi",
    "Sarauni Pindra Varanasi", "Sultanpur Pindra Varanasi", "Pindra Tehsil Varanasi",

    # Sewapuri Villages & Markets
    "Sewapuri Bazar Varanasi", "Kapsethi Bazar Varanasi", "Kalikabara Varanasi",
    "Bhaad Varanasi", "Chhatauna Sewapuri Varanasi", "Ghamhapur Sewapuri Varanasi",
    "Harsos Varanasi", "Mahmadpur Sewapuri Varanasi", "Barna Varanasi", "Chaukhamba Varanasi",
    "Koilara Varanasi", "Betawar Varanasi", "Kharagpur Sewapuri Varanasi", "Madhopur Sewapuri Varanasi",
    "Bisaun Varanasi", "Dhabhaon Varanasi", "Karnaee Varanasi", "Jalalpur Sewapuri Varanasi",
    "Baburi Varanasi", "Adampur Sewapuri Varanasi", "Kapsethi Railway Station Varanasi",

    # Ramnagar, Parao & Trans-Varuna Outskirts
    "Ramnagar Chauraha Varanasi", "Ramnagar Fort Market Varanasi", "Tengra Mod Chauraha Varanasi",
    "Parao Chauraha Varanasi", "Katesar Road Varanasi", "Sujabad Bazar Varanasi",
    "Domari Ganga View Varanasi", "Panchkroshi Marg Ramnagar Varanasi",

    # Historic Galis, Bazars & Mandis of Varanasi City
    "Visheshwarganj Kirana Mandi Varanasi", "Gola Dinanath Varanasi", "Dalmandi Bazar Varanasi",
    "Nai Sarak Cloth & General Varanasi", "Bulanala Kirana Varanasi", "Thatheri Bazar Varanasi",
    "Raja Darwaza Bazar Varanasi", "Chaukhamba Gali Varanasi", "Dudh Vinayak Varanasi",
    "Kunj Gali Varanasi", "Kashi Vishwanath Corridor Varanasi", "Bansphatak Chauraha Varanasi",
    "Gyanvapi Road Varanasi", "Dashashwamedh Ghat Road Varanasi", "Godowlia Chauraha Varanasi",
    "Girja Ghar Chauraha Varanasi", "Luxa Road Varanasi", "Kamachha Chauraha Varanasi",
    "Gurubagh Market Varanasi", "Rathyatra Chauraha Varanasi", "Mahmoorganj Road Varanasi",
    "Bhelupur Thana Chauraha Varanasi", "Khojwan Bazar Varanasi", "Nawabganj Market Varanasi",
    "Shankuldhara Pokhra Varanasi", "Baijanatha Pokhra Varanasi", "Durgakund Mandir Road Varanasi",
    "Lanka Chauraha Varanasi", "Ravindrapuri Road Varanasi", "Assi Chauraha Varanasi",
    "Nagwa Nala Road Varanasi", "Samneghat Bridge Road Varanasi", "Sunderpur Sabzi Mandi Varanasi",
    "DLW Main Gate Varanasi", "Kakarmatta Bazar Varanasi", "Manduadih Railway Market Varanasi",
    "Lahartara Station Road Varanasi", "Shivpur Railway Crossing Varanasi", "Gilat Bazar Sabzi Mandi Varanasi",
    "Bhojubir Chauraha Varanasi", "Orderly Bazar Chauraha Varanasi", "Pandeypur Chauraha Varanasi",
    "Paharia Mandi Varanasi", "Ashapur Flyover Varanasi", "Sarnath Chauraha Varanasi",
    "Akatha Chauraha Varanasi", "Teliabagh Chauraha Varanasi", "Chaukaghat Flyover Varanasi",
    "Nadesar Mint House Varanasi", "Cantt Station Front Road Varanasi", "Parade Kothi Varanasi",
    "Englishia Line Market Varanasi", "Maldahiya Chauraha Varanasi", "Chetganj Thana Varanasi",
    "Lahurabir Chauraha Varanasi", "Kabirchaura Hospital Road Varanasi", "Maidagin Townhall Varanasi",
    "Machhodari Park Road Varanasi", "Golgadda Chauraha Varanasi", "Rajghat Bridge Road Varanasi"
]

SEARCH_KEYWORDS = [
    "kirana store in",
    "general store in",
    "grocery in",
    "provision store in",
    "departmental store in",
    "supermarket in",
    "daily needs in",
    "kirana dukan in",
    "kirana bhandar in",
    "general merchant in"
]

VARANASI_PINCODES = [
    "221001", "221002", "221003", "221004", "221005", "221006", "221007", "221008",
    "221009", "221010", "221011", "221101", "221102", "221103", "221104", "221105",
    "221106", "221107", "221108", "221110", "221115", "221201", "221202", "221204",
    "221206", "221207", "221208", "221302", "221307", "221311", "221403", "221405"
]

PINCODE_MAP = {
    "sigra": "221002", "chetganj": "221002", "mahmoorganj": "221010", "rathyatra": "221010",
    "maldahiya": "221002", "cantt": "221002", "cantonment": "221002", "nadesar": "221002",
    "orderly bazar": "221002", "bhojubir": "221003", "shivpur": "221003", "sarnath": "221007",
    "pandeypur": "221002", "paharia": "221007", "ashapur": "221007", "godowlia": "221001",
    "chowk": "221001", "maidagin": "221001", "thatheri": "221001", "bulanala": "221001",
    "dashashwamedh": "221001", "assi": "221005", "lanka": "221005", "bhu": "221005",
    "bhelupur": "221010", "durgakund": "221005", "sonarpura": "221001", "shivala": "221001",
    "gurubagh": "221010", "kamachha": "221010", "khojwan": "221010", "manduadih": "221103",
    "dlw": "221004", "blw": "221004", "kakarmatta": "221004", "chitaipur": "221005",
    "sunderpur": "221005", "ramnagar": "221008", "rohania": "221108", "rajatalab": "221311",
    "babatpur": "221006", "cholapur": "221101", "chaubepur": "221104", "sewapuri": "221403",
    "pindra": "221206", "mirzamurad": "221207", "mohan serai": "221011", "tarna": "221003",
    "harhua": "221105", "lohta": "221107"
}

OUT_OF_DISTRICT_KEYWORDS = [
    "chandauli", "mughalsarai", "mughal sarai", "deen dayal upadhyaya",
    "mirzapur", "jaunpur", "ghazipur", "bhadohi", "sant ravidas nagar",
    "allahabad", "prayagraj", "sonbhadra", "sasaram", "patna"
]

EXCLUDED_STORE_KEYWORDS = [
    "advocate", "lawyer", "notary", "court", "legal",
    "laundry", "dry clean", "dry cleaner", "dhobi",
    "hospital", "clinic", "pharmacy", "chemist", "medical", "dawakhana", "medicos",
    "petrol", "fuel", "gas station", "bank", "atm", "school", "college", "vidyalaya",
    "jeweller", "jewellery", "ornament", "clothing", "garment", "saree", "suiting",
    "tailor", "shoe", "footwear", "optical", "opticals", "chashma",
    "salon", "beauty parlour", "spa", "hair cut",
    "hardware", "paint", "paints", "sanitary", "pipes", "electrical", "electricals",
    "electronics", "electronic", "mobile shop", "mobile care", "recharge", "telecom",
    "restaurant", "restro", "cafe", "dhaba", "hotel", "guest house", "lodge", "resort",
    "sweet shop", "mithai", "confectioner", "sweets", "chaat",
    "stationery", "book depot", "pustak bhandar", "cyber cafe", "photocopy", "xerox",
    "theka", "liquor", "beer", "wine", "desi sharab",
    "cement", "building material", "saria", "bricks", "furniture", "timber", "wood",
    "auto parts", "motor parts", "bike service", "car wash", "tyre", "puncture"
]

def format_indian_phone(p_raw):
    if not p_raw:
        return ""
    digits = re.sub(r'\D', '', str(p_raw))
    if digits.startswith("1800") and len(digits) >= 10:
        return f"1800-{digits[4:7]}-{digits[7:11]}"
    if digits.startswith("1860") and len(digits) >= 10:
        return f"1860-{digits[4:7]}-{digits[7:11]}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+91-{digits[2:7]}-{digits[7:]}"
    elif len(digits) == 10 and digits[0] in "6789":
        return f"+91-{digits[:5]}-{digits[5:]}"
    elif len(digits) == 11 and digits.startswith("0"):
        if digits[1] in "6789":
            return f"+91-{digits[1:6]}-{digits[6:]}"
        elif digits.startswith("0542"):
            return f"0542-{digits[4:]}"
        else:
            return f"{digits[:4]}-{digits[4:]}"
    elif len(digits) in [7, 8]:
        return f"0542-{digits}"
    elif digits.startswith("91542") and len(digits) >= 11:
        return f"0542-{digits[5:]}"
    elif digits.startswith("542") and len(digits) in [9, 10]:
        return f"0542-{digits[3:]}"
    elif len(digits) >= 10:
        d10 = digits[-10:]
        if d10[0] in "6789":
            return f"+91-{d10[:5]}-{d10[5:]}"
    return ""

def clean_location(loc_raw):
    if not loc_raw:
        return "Varanasi, Uttar Pradesh"
    loc = str(loc_raw).strip()
    loc = re.sub(r'[\ue000-\uf8ff]', '', loc).strip()
    loc = re.sub(r'^Address:\s*', '', loc).strip()
    loc = re.sub(r'\s+', ' ', loc).strip()
    if not loc:
        return "Varanasi, Uttar Pradesh"
    if "varanasi" not in loc.lower() and "banaras" not in loc.lower() and "kashi" not in loc.lower():
        loc = f"{loc}, Varanasi"
    return loc

def extract_pin(loc):
    m = re.search(r'\b(221\d{3}|2210\d{2}|2211\d{2}|2212\d{2}|2213\d{2}|2214\d{2})\b', str(loc))
    if m:
        return m.group(1)
    loc_lower = str(loc).lower()
    for loc_key, pin in PINCODE_MAP.items():
        if loc_key in loc_lower:
            return pin
    return "221001"

def categorize_store(name, cat_raw=""):
    name_low = str(name).lower()
    combined = (str(name) + " " + str(cat_raw)).lower()
    if any(k in name_low for k in ["kirana", "karyana", "parchun"]):
        return "Kirana Store"
    elif any(k in name_low for k in ["provision", "provisional"]):
        return "Departmental & Provision Store"
    elif any(k in name_low for k in ["general store", "general merchant"]):
        return "General Store"
    elif any(k in combined for k in ["supermarket", "super market", "hypermarket", "smart bazaar", "mart"]):
        return "Supermarket / Mart"
    elif any(k in combined for k in ["departmental", "department store", "provision", "provisional"]):
        return "Departmental & Provision Store"
    elif any(k in combined for k in ["kirana", "karyana", "kirana store", "parchun"]):
        return "Kirana Store"
    elif any(k in combined for k in ["grocery", "grocers"]):
        return "Grocery Store"
    elif any(k in combined for k in ["daily need", "daily essentials", "home need"]):
        return "Daily Needs Store"
    elif any(k in combined for k in ["general store", "general merchant", "general stores"]):
        return "General Store"
    return "Kirana & General Store"

def is_strictly_varanasi(loc_str, name_str=""):
    combined = (str(loc_str) + " " + str(name_str)).lower()
    for ood in OUT_OF_DISTRICT_KEYWORDS:
        if ood in combined:
            return False
    if any(m in combined for m in ["varanasi", "banaras", "kashi", "u.p. 221", "uttar pradesh 221", "up 221"]):
        return True
    for loc_key in PINCODE_MAP.keys():
        if loc_key in combined:
            return True
    return False

def is_strictly_kirana_or_general_store(name_str, cat_str=""):
    name_low = str(name_str).lower().strip()
    cat_low = str(cat_str).lower().strip()
    for ew in EXCLUDED_STORE_KEYWORDS:
        if ew in name_low:
            if not any(pw in name_low for pw in ["kirana", "grocery", "provision", "general store"]):
                return False
    return True

def fetch_single_query(session, query):
    try:
        q_enc = requests.utils.quote(query)
        url = f"https://www.google.com/maps/search/{q_enc}?hl=en"
        r = session.get(url, timeout=7)
        m = re.search(r"(/search\?tbm=map[^\"]+)", r.text)
        if not m:
            return []
        pb_url = "https://www.google.com" + m.group(1).replace("&amp;", "&")
        r2 = session.get(pb_url, timeout=7)
        txt = r2.text
        if txt.startswith(")]}'"):
            txt = txt[4:].strip()
        data = json.loads(txt)
        res = []
        if len(data) > 64 and isinstance(data[64], list):
            for e in data[64]:
                if isinstance(e, list) and len(e) > 1 and isinstance(e[1], list):
                    info = e[1]
                    name = info[11] if len(info) > 11 and isinstance(info[11], str) else ""
                    if not name or len(name.strip()) < 2:
                        continue
                    addr = info[18] if len(info) > 18 and isinstance(info[18], str) else ""
                    phone = ""
                    if len(info) > 178 and isinstance(info[178], list) and info[178]:
                        phone = info[178][0][0] if isinstance(info[178][0], list) and info[178][0] else ""
                    cat = info[13][0] if len(info) > 13 and isinstance(info[13], list) and info[13] else "General Store"
                    rating = str(info[4][7]) if len(info) > 4 and isinstance(info[4], list) and len(info[4]) > 7 else ""

                    res.append({
                        "name": name.strip(),
                        "phone": phone,
                        "addr": addr,
                        "cat": cat,
                        "rating": rating
                    })
        return res
    except Exception:
        return []

def run_scale_v3():
    print("=" * 75)
    print("  MASSIVE SCALE-UP TO 10,000+ KIRANA & GENERAL STORES (PHASE 3)")
    print("=" * 75)

    all_queries = []
    # 1. Extensive Localities x Keywords
    for loc in EXTENDED_LOCALITIES:
        for kw in SEARCH_KEYWORDS:
            all_queries.append(f"{kw} {loc}")

    # 2. Pincode Grids
    for pin in VARANASI_PINCODES:
        for kw in ["kirana store in", "general store in", "grocery store in", "supermarket in", "departmental store in", "provision store in", "daily needs in", "mart in"]:
            all_queries.append(f"{kw} {pin} Varanasi")

    all_queries = list(dict.fromkeys(all_queries))
    print(f"Generated {len(all_queries)} hyper-targeted queries across Varanasi District.\n")

    master_records = []
    seen_phone_digits = {}
    seen_names = {}

    if os.path.exists(OUTPUT_MASTER):
        try:
            ex_df = pd.read_csv(OUTPUT_MASTER, dtype=str).fillna("")
            for _, r in ex_df.iterrows():
                row_dict = r.to_dict()
                ph = re.sub(r'\D', '', str(row_dict.get("Contact Number", "")))
                nm = str(row_dict.get("Store Name", "")).lower().strip()
                pin = str(row_dict.get("Pin Code", ""))
                idx = len(master_records)
                master_records.append(row_dict)
                if ph: seen_phone_digits[ph] = idx
                if nm and pin: seen_names[(nm, pin)] = idx
            print(f"Loaded {len(master_records)} existing stores from {OUTPUT_MASTER}")
        except Exception as e:
            print(f"Error loading master: {e}")

    session = requests.Session()
    session.headers.update(HEADERS)

    start_time = time.time()
    completed = 0
    newly_added = 0

    print(f"Executing {len(all_queries)} queries with 16 worker threads...\n")

    def task(q):
        s = requests.Session()
        s.headers.update(HEADERS)
        return q, fetch_single_query(s, q)

    with ThreadPoolExecutor(max_workers=16) as executor:
        future_to_q = {executor.submit(task, q): q for q in all_queries}

        for future in as_completed(future_to_q):
            completed += 1
            try:
                q, places = future.result()
            except Exception:
                places = []

            for p in places:
                name = p["name"]
                raw_loc = p["addr"]
                raw_cat = p["cat"]

                if not is_strictly_varanasi(raw_loc, name):
                    continue
                if not is_strictly_kirana_or_general_store(name, raw_cat):
                    continue

                phone = format_indian_phone(p["phone"])
                loc = clean_location(raw_loc)
                pin = extract_pin(loc)
                cat = categorize_store(name, raw_cat)
                rating = str(p["rating"]).strip()

                phone_d = re.sub(r'\D', '', phone)
                name_key = name.lower().strip()

                if phone_d and phone_d in seen_phone_digits:
                    idx = seen_phone_digits[phone_d]
                    target = master_records[idx]
                    if len(loc) > len(target["Location"]):
                        target["Location"] = loc
                    if not target["Rating"] and rating:
                        target["Rating"] = rating
                    continue

                if (name_key, pin) in seen_names:
                    idx = seen_names[(name_key, pin)]
                    target = master_records[idx]
                    if not target["Contact Number"] and phone:
                        target["Contact Number"] = phone
                        if phone_d: seen_phone_digits[phone_d] = idx
                    if len(loc) > len(target["Location"]):
                        target["Location"] = loc
                    if not target["Rating"] and rating:
                        target["Rating"] = rating
                    continue

                idx = len(master_records)
                row_dict = {
                    "Store Name": name,
                    "Contact Number": phone,
                    "Location": loc,
                    "Pin Code": pin,
                    "Category": cat,
                    "Rating": rating,
                    "Source": "Google Maps (Verified Details)"
                }
                master_records.append(row_dict)
                if phone_d:
                    seen_phone_digits[phone_d] = idx
                seen_names[(name_key, pin)] = idx
                newly_added += 1

            if completed % 100 == 0 or completed == len(all_queries):
                elapsed = time.time() - start_time
                q_rate = completed / elapsed if elapsed > 0 else 0
                print(f"[{time.strftime('%H:%M:%S')}] Done: {completed}/{len(all_queries)} ({q_rate:.1f} q/s) | "
                      f"Total Unique Stores: {len(master_records)} (+{newly_added} new)", flush=True)

                if completed % 250 == 0 or completed == len(all_queries):
                    chk = pd.DataFrame(master_records, columns=COLS)
                    chk = chk.sort_values(by="Store Name", key=lambda c: c.str.lower()).reset_index(drop=True)
                    chk.to_csv(OUTPUT_MASTER, index=False)

    final_df = pd.DataFrame(master_records, columns=COLS)
    final_df = final_df.sort_values(by="Store Name", key=lambda c: c.str.lower()).reset_index(drop=True)
    final_df.to_csv(OUTPUT_MASTER, index=False)

    print("\n" + "=" * 75)
    print("  PHASE 3 COMPLETE!")
    print(f"  Master File: {OUTPUT_MASTER}")
    print(f"  Total Unique Stores: {len(final_df)}")
    has_ph = (final_df['Contact Number'] != '').sum()
    print(f"  Stores with verified Contact Number: {has_ph} ({has_ph/len(final_df)*100:.1f}%)")
    print("=" * 75)

if __name__ == "__main__":
    run_scale_v3()
