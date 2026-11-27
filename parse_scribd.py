import re
import pandas as pd

def parse_scribd():
    print("Parsing Scribd document text...")
    
    with open("scribd_text.txt", "r", encoding="utf-8") as f:
        lines = f.readlines()
        
    schools_data = []
    
    current_name = None
    current_loc = None
    current_phone = None
    
    for i, line in enumerate(lines):
        line = line.strip()
        # Find school name which is followed by (http://www.edufrog...)
        if "(http://www.edufrog.in" in line:
            # We found a new school, save the previous one if exists
            if current_name:
                schools_data.append({
                    "School Name": current_name,
                    "Phone Number": current_phone if current_phone else "N/A",
                    "Location": current_loc if current_loc else "N/A"
                })
                
            # Reset
            current_name = line.split("(http")[0].strip()
            current_loc = None
            current_phone = None
            
        elif current_name:
            # Look for address (usually contains 'Varanasi' or 'Uttar Pradesh')
            if "Varanasi" in line or "Uttar Pradesh" in line:
                # Remove the weird icon character if it exists
                clean_loc = re.sub(r'^[^\w\s]', '', line).strip()
                if not current_loc:
                    current_loc = clean_loc
            
            # Look for phone number
            elif re.search(r'\d{6,}', line) or "0542" in line:
                if "Varanasi" not in line:
                    clean_phone = re.sub(r'^[^\w\s]', '', line).strip()
                    if not current_phone:
                        current_phone = clean_phone
                        
    # Append the last one
    if current_name:
        schools_data.append({
            "School Name": current_name,
            "Phone Number": current_phone if current_phone else "N/A",
            "Location": current_loc if current_loc else "N/A"
        })
        
    print(f"Extracted {len(schools_data)} schools from Scribd.")
    
    # Read the existing CSV
    try:
        existing_df = pd.read_csv("schools_varanasi.csv")
    except FileNotFoundError:
        existing_df = pd.DataFrame(columns=["School Name", "Phone Number", "Location"])
        
    # Append and remove duplicates
    new_df = pd.DataFrame(schools_data)
    combined_df = pd.concat([existing_df, new_df]).drop_duplicates(subset=["School Name"], keep="first")
    
    combined_df.to_csv("schools_varanasi.csv", index=False)
    print("Successfully merged Scribd data into schools_varanasi.csv")

if __name__ == "__main__":
    parse_scribd()
