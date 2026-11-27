"""
Scrapy Item definitions for hotel data.
"""

import scrapy


class HotelItem(scrapy.Item):
    """Structured data model for a scraped hotel."""

    hotel_name = scrapy.Field()
    contact_number = scrapy.Field()
    location = scrapy.Field()
    pin_code = scrapy.Field()
    category = scrapy.Field()      # e.g. "3 Star", "Budget"
    source = scrapy.Field()        # which spider/website found it
    rating = scrapy.Field()        # numeric rating if available
    price_range = scrapy.Field()   # e.g. "INR 2000 - 5000"
