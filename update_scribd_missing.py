import pandas as pd

updates = {
    "Raj English School": "7703004334",
    "Lalita Shastri Inter College": "9643004425",
    "Rajarshi Shishu Vihar": "N/A",
    "Viveka Nand Junior High School": "0542-2414505",
    "Jewan Deep Public School": "0542-2290862",
    "Mukularanyam English School": "9473942869",
    "Dharma Devi Sewa Samiti": "9794344503"
}

df = pd.read_csv("schools_varanasi.csv")

for school, phone in updates.items():
    # Update where School Name contains the substring
    mask = df["School Name"].str.contains(school, case=False, na=False)
    
    # Check if we got any matches
    if mask.any():
        print(f"Updating: {school}")
        df.loc[mask, "Phone Number"] = phone

df.to_csv("schools_varanasi.csv", index=False)
print("Finished updating specific missing numbers.")
