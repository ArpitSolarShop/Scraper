"""
MapsOfIndia Spider
==================
Scrapes hotel listings from MapsOfIndia.com's Varanasi hotels page.
This is a static HTML page — no JavaScript rendering needed.

Run: cd hotel_scraper && scrapy crawl mapsofindia
"""

import re
import scrapy
from hotel_scraper.items import HotelItem


class MapsOfIndiaSpider(scrapy.Spider):
    name = "mapsofindia"
    allowed_domains = ["mapsofindia.com"]
    start_urls = [
        "https://www.mapsofindia.com/hotels-india/uttarpradesh/varanasi.html"
    ]

    def parse(self, response):
        """
        Parse the hotel listing page. Hotels are in <li> elements
        inside <table class="tableizer-table">.

        Each <li> contains:
          <strong>Hotel Name</strong><br />
          Address : ...<br />
          City : Varanasi<br />
          Phone No. : ...<br />
          ...
        """
        hotel_items = response.css("table.tableizer-table li")
        self.logger.info(f"Found {len(hotel_items)} hotel entries on MapsOfIndia")

        for item in hotel_items:
            text = item.get()  # raw HTML
            plain = item.css("::text").getall()
            full_text = " ".join(plain)

            # Hotel name
            name = item.css("strong::text").get()
            if not name:
                continue
            name = name.strip()

            # Phone number
            phone = "N/A"
            phone_match = re.search(
                r'Phone\s*No\.?\s*:?\s*(.+?)(?:Fax|Email|Website|Type|Rooms|$)',
                full_text, re.IGNORECASE
            )
            if phone_match:
                phone = phone_match.group(1).strip().rstrip(",").strip()

            # Address
            address = "Varanasi"
            addr_match = re.search(
                r'Address\s*:?\s*(.+?)(?:City|$)',
                full_text, re.IGNORECASE
            )
            if addr_match:
                address = addr_match.group(1).strip().rstrip(",").strip()

            # Pin code
            pin_code = ""
            pin_match = re.search(r'Pin\s*Code\s*:?\s*(\d{6})', full_text)
            if pin_match:
                pin_code = pin_match.group(1)

            # Category / Star rating
            category = "N/A"
            type_match = re.search(
                r'Type\s*:?\s*(.+?)(?:Rooms|Maximum|Minimum|$)',
                full_text, re.IGNORECASE
            )
            if type_match:
                category = type_match.group(1).strip()

            # Price range
            price_range = ""
            min_match = re.search(r'Minimum\s*Room\s*Rate\s*:?\s*(INR\s*\d+)', full_text, re.IGNORECASE)
            max_match = re.search(r'Maximum\s*Room\s*Rate\s*:?\s*(INR\s*\d+)', full_text, re.IGNORECASE)
            if min_match and max_match:
                price_range = f"{min_match.group(1)} - {max_match.group(1)}"

            hotel = HotelItem()
            hotel["hotel_name"] = name
            hotel["contact_number"] = phone
            hotel["location"] = address
            hotel["pin_code"] = pin_code
            hotel["category"] = category
            hotel["source"] = "MapsOfIndia"
            hotel["rating"] = ""
            hotel["price_range"] = price_range

            yield hotel
