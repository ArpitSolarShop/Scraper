"""
Scrapy Pipelines — post-processing for scraped hotel data.
"""

import csv
import os


class DeduplicationPipeline:
    """
    Drops duplicate hotels by name (case-insensitive).
    """

    def __init__(self):
        self.seen_names = set()

    def process_item(self, item, spider):
        key = item.get("hotel_name", "").strip().lower()
        if key in self.seen_names:
            from scrapy.exceptions import DropItem
            raise DropItem(f"Duplicate hotel: {item['hotel_name']}")
        self.seen_names.add(key)
        return item


class CleaningPipeline:
    """
    Cleans and normalizes hotel fields.
    """

    def process_item(self, item, spider):
        # Strip whitespace from all text fields
        for field in ["hotel_name", "contact_number", "location", "pin_code", "category"]:
            if item.get(field):
                item[field] = item[field].strip()

        # Ensure location contains "Varanasi"
        location = item.get("location", "")
        if location and "varanasi" not in location.lower():
            item["location"] = f"{location}, Varanasi"

        # Default missing fields
        if not item.get("contact_number"):
            item["contact_number"] = "N/A"
        if not item.get("location"):
            item["location"] = "Varanasi"
        if not item.get("category"):
            item["category"] = "N/A"

        return item


class CsvExportPipeline:
    """
    Appends scraped hotels to a master CSV file.
    """

    CSV_FILE = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "hotels_master.csv"
    )

    FIELDS = [
        "Hotel Name", "Contact Number", "Location",
        "Pin Code", "Category", "Rating", "Price Range", "Source"
    ]

    # Map Scrapy item field names to master CSV column names
    FIELD_MAP = {
        "hotel_name": "Hotel Name",
        "contact_number": "Contact Number",
        "location": "Location",
        "pin_code": "Pin Code",
        "category": "Category",
        "rating": "Rating",
        "price_range": "Price Range",
        "source": "Source",
    }


    def open_spider(self, spider):
        file_exists = os.path.exists(self.CSV_FILE)
        self.file = open(self.CSV_FILE, "a", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.file, fieldnames=self.FIELDS, extrasaction="ignore")
        if not file_exists:
            self.writer.writeheader()

    def close_spider(self, spider):
        self.file.close()

    def process_item(self, item, spider):
        row = {}
        for scrapy_field, csv_col in self.FIELD_MAP.items():
            row[csv_col] = item.get(scrapy_field, "")
        self.writer.writerow(row)
        return item
