"""
Scrapy Settings for the hotel_scraper project.
Configured for polite, production-grade crawling.
"""

BOT_NAME = "hotel_scraper"
SPIDER_MODULES = ["hotel_scraper.spiders"]
NEWSPIDER_MODULE = "hotel_scraper.spiders"

# ─── Polite Crawling ─────────────────────────────────────────────────
# Obey robots.txt
ROBOTSTXT_OBEY = True

# Delay between consecutive requests to the same domain (seconds)
DOWNLOAD_DELAY = 2

# Max concurrent requests per domain
CONCURRENT_REQUESTS_PER_DOMAIN = 2

# Max concurrent requests overall
CONCURRENT_REQUESTS = 8

# ─── User Agent Rotation ─────────────────────────────────────────────
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

# ─── Retry Configuration ─────────────────────────────────────────────
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]

# ─── Timeouts ─────────────────────────────────────────────────────────
DOWNLOAD_TIMEOUT = 30

# ─── Pipelines ────────────────────────────────────────────────────────
ITEM_PIPELINES = {
    "hotel_scraper.pipelines.CleaningPipeline": 100,
    "hotel_scraper.pipelines.DeduplicationPipeline": 200,
    "hotel_scraper.pipelines.CsvExportPipeline": 300,
}

# ─── Feed Export (built-in JSON output) ───────────────────────────────
FEEDS = {
    "hotels_scrapy_output.json": {
        "format": "json",
        "encoding": "utf-8",
        "indent": 2,
        "overwrite": True,
    },
}

# ─── Logging ──────────────────────────────────────────────────────────
LOG_LEVEL = "INFO"

# ─── Auto-throttle (adapts speed to server response) ──────────────────
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0

# ─── Cache (speed up re-runs during development) ─────────────────────
# Uncomment to enable:
# HTTPCACHE_ENABLED = True
# HTTPCACHE_EXPIRATION_SECS = 3600
# HTTPCACHE_DIR = "httpcache"

# Set settings whose default value is deprecated to a future-proof value
REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"
