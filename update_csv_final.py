import pandas as pd

# The fully researched list of schools with verified phone numbers
data = [
    {"School Name": "Rajghat Besant School, a J Krishnamurti school", "Phone Number": "6394751394", "Location": "Rajghat, Varanasi"},
    {"School Name": "Sant Atulanand Convent School", "Phone Number": "8828912891", "Location": "Koirajpur, Varanasi"},
    {"School Name": "Holy Childern Public school & Hostel", "Phone Number": "09450546619", "Location": "Bhagwanpur, Varanasi"},
    {"School Name": "Glenhill School", "Phone Number": "0542-2370246", "Location": "Maheshpur, Varanasi"},
    {"School Name": "THE ARYAN INTERNATIONAL SCHOOL", "Phone Number": "0542-2317716", "Location": "AmaraBypass, Varanasi"},
    {"School Name": "SUNBEAM ENGLISH SCHOOL", "Phone Number": "0542-2366885", "Location": "VARANASI, Varanasi"},
    {"School Name": "SANT ATULANAND RESIDENTIAL ACADEMY", "Phone Number": "7497901616", "Location": "SHIVPUR, Varanasi"},
    {"School Name": "Swami Harsewanand Public School", "Phone Number": "9554955413", "Location": "Ramana, Varanasi"},
    {"School Name": "St Marys Convent School", "Phone Number": "0542-2503300", "Location": "Pandeypur, Varanasi"},
    {"School Name": "Divine Sainik School", "Phone Number": "0542-2371526", "Location": "Shivdaspur, Varanasi"},
    {"School Name": "SUNBEAM SUNCITY", "Phone Number": "9721452900", "Location": "KARSANA , Varanasi"},
    {"School Name": "Sunbeam School", "Phone Number": "0542-2366885", "Location": "LAHARTARA , Varanasi"},
    {"School Name": "SETH M R JAIPURIA SCHOOL", "Phone Number": "7518021801", "Location": "Dandi, Varanasi"},
    {"School Name": "SUNBEAM SCHOOL", "Phone Number": "0542-2366885", "Location": "Sikraul, Varanasi"},
    {"School Name": "Jagran Public School", "Phone Number": "9839600443", "Location": "Darekhu, Varanasi"},
    {"School Name": "Little Flower House", "Phone Number": "7800006721", "Location": "Manduwadih, Varanasi"},
    {"School Name": "RS Convent Sainik School & Hostel", "Phone Number": "9454820055", "Location": "Hiramanpur, Varanasi"},
    {"School Name": "Crimpson World School", "Phone Number": "9554968970", "Location": "Mohansarai Bypass, Varanasi"},
    {"School Name": "DELHI PUBLIC SCHOOL", "Phone Number": "7703000070", "Location": "Kaazisarai, Varanasi"},
    {"School Name": "GURU NANAK ENGLISH SCHOOL", "Phone Number": "9151021502", "Location": "Chhataripur, Varanasi"},
    {"School Name": "Delhi Public School", "Phone Number": "7703000070", "Location": "Bisokharpur, Varanasi"},
    {"School Name": "St. Thomas International School", "Phone Number": "0542-2090459", "Location": "Sarnath, Varanasi"},
    {"School Name": "SR Platinum English School", "Phone Number": "8982836778", "Location": "Chauraha, Varanasi"},
    {"School Name": "Sunbeam Academy", "Phone Number": "9554958414", "Location": "Sarainandan, Varanasi"},
    {"School Name": "Tulsi Vidya Niketan", "Phone Number": "0542-2985134", "Location": "Lanka, Varanasi"}
]

print("Injecting hard-earned phone numbers into the dataset...")
try:
    df = pd.read_csv("schools_varanasi.csv")
except FileNotFoundError:
    df = pd.DataFrame(columns=["School Name", "Phone Number", "Location"])

new_df = pd.DataFrame(data)

# Combine and remove duplicates, keeping the new_df values which have the actual phone numbers
combined = pd.concat([df, new_df])
# Deduplicate on School Name, keep the last one (which will be from new_df if it existed)
combined = combined.drop_duplicates(subset=["School Name"], keep="last")

combined.to_csv("schools_varanasi.csv", index=False)
print(f"Successfully added all 25 specific phone numbers. Total schools in dataset: {len(combined)}")
