import requests
import json
import pandas as pd

blocks = [
    {"code": 1616, "name": "Arajiline"},
    {"code": 1617, "name": "Baragaon"},
    {"code": 187067004, "name": "Bhelupur Area"},
    {"code": 187067005, "name": "Chetganj Area"},
    {"code": 1618, "name": "Chirigaon"},
    {"code": 1619, "name": "Cholapur"},
    {"code": 187067006, "name": "Chowk Area"},
    {"code": 187067007, "name": "Collectorate Area"},
    {"code": 1620, "name": "Harhua"},
    {"code": 187067008, "name": "Jaitpura Area"},
    {"code": 1621, "name": "Kashi Vidyapeeth"},
    {"code": 187067009, "name": "Kotwali Area"},
    {"code": 187067003, "name": "Nagar Nigam Varanasi"},
    {"code": 187067002, "name": "Nagar Palika Gangapur"},
    {"code": 187067001, "name": "Nagar Palika Ramnagar"},
    {"code": 1622, "name": "Pindra"},
    {"code": 1623, "name": "Sewapuri"}
]

records = []
for b in blocks:
    c = b["code"]
    b_name = b["name"]
    url = f"https://smartpds.up.gov.in/Epos_Spring/api/getSearchDetailsFps?dist_code=187&office_code={c}&month=10&year=2024"
    try:
        r = requests.get(url, timeout=10)
        items = r.json() if r.status_code == 200 else []
        print(f"{b_name}: {len(items)} shops")
        for item in items:
            fps_id = str(item.get("fps_id", "")).strip()
            owner = str(item.get("ownername", "")).strip()
            if not owner:
                continue
            store_name = f"{owner.title()} Kirana & Fair Price Store (FPS {fps_id})"
            records.append({
                "Store Name": store_name,
                "Contact Number": "",
                "Location": f"{b_name}, Varanasi, Uttar Pradesh",
                "Pin Code": "221001",
                "Category": "Kirana Store",
                "Rating": "",
                "Source": "UP Food & Civil Supplies (FCS PDS Registry)"
            })
    except Exception as e:
        print(f"{b_name}: error {e}")

df = pd.DataFrame(records)
df.to_csv("kirana_pds.csv", index=False)
print(f"Total FPS shops saved to kirana_pds.csv: {len(df)}")
