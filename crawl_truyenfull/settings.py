BOT_NAME = "crawl_truyenfull"

SPIDER_MODULES = ["crawl_truyenfull.spiders"]
NEWSPIDER_MODULE = "crawl_truyenfull.spiders"

ROBOTSTXT_OBEY = False
DOWNLOAD_DELAY = 1
RETRY_TIMES = 3
DOWNLOAD_TIMEOUT = 30

DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi,en;q=0.5",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}

ITEM_PIPELINES = {
    "crawl_truyenfull.pipelines.JsonWriterPipeline": 300,
}

FEEDS = {}
LOG_LEVEL = "INFO"
