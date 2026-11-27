"""
Yatra.com Spider
================
Scrapes hotel listings from Yatra.com's Varanasi hotels directory page.
Yatra has a static-ish listing page with hotel names and basic details.

Run: cd hotel_scraper && scrapy crawl yatra
"""

import re
import scrapy
from hotel_scraper.items import HotelItem


class YatraSpider(scrapy.Spider):
    name = "yatra"
    allowed_domains = ["yatra.com"]
    start_urls = [
        "https://www.yatra.com/hotels-in-varanasi"
    ]

    custom_settings = {
        "DOWNLOAD_DELAY": 3,  # extra polite for Yatra
    }

    def parse(self, response):
        """
        Parse Yatra's hotel listing page.
        Hotels are typically in card-like containers.
        """
        self.logger.info(f"Parsing Yatra.com, status: {response.status}")

        # Yatra uses various card layouts — try multiple selectors
        hotel_cards = response.css(
            "div.hotel-list div.hotel-info, "
            "div.hotel-card, "
            "div[class*='hotelTuple'], "
            "div.search-result"
        )

        if not hotel_cards:
            # Fallback: look for any hotel-name-like headings
            hotel_cards = response.css("div.hotel-name, h3.hotel-name, a.hotel-name")

        self.logger.info(f"Found {len(hotel_cards)} hotel cards on Yatra")

        for card in hotel_cards:
            # Hotel name — try multiple selectors
            name = (
                card.css("h3::text").get() or
                card.css("a.hotel-name::text").get() or
                card.css("div.hotel-name::text").get() or
                card.css("span.hotel-name::text").get() or
                card.css("h4::text").get() or
                ""
            ).strip()

            if not name or len(name) < 3:
                continue

            # Address/location
            location = (
                card.css("p.hotel-location::text").get() or
                card.css("span.hotel-location::text").get() or
                card.css("div.hotel-address::text").get() or
                card.css("span.locality::text").get() or
                "Varanasi"
            ).strip()

            # Rating
            rating = (
                card.css("span.rating::text").get() or
                card.css("div.rating-value::text").get() or
                ""
            ).strip()

            # Price
            price = (
                card.css("span.price::text").get() or
                card.css("div.hotel-price span::text").get() or
                ""
            ).strip()

            hotel = HotelItem()
            hotel["hotel_name"] = name
            hotel["contact_number"] = "N/A"  # Yatra doesn't show phone numbers
            hotel["location"] = location
            hotel["pin_code"] = ""
            hotel["category"] = "N/A"
            hotel["source"] = "Yatra.com"
            hotel["rating"] = rating
            hotel["price_range"] = price

            yield hotel

        # Handle pagination — follow "Next" links
        next_page = response.css("a.next-page::attr(href), a[rel='next']::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)
