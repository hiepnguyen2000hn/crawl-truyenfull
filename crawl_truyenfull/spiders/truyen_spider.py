import scrapy

from crawl_truyenfull.items import ChapterItem

ALLOWED_DOMAIN = "truyenfull.today"


class TruyenSpider(scrapy.Spider):
    name = "truyen"
    allowed_domains = [ALLOWED_DOMAIN]

    def __init__(self, url=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if url is None:
            raise ValueError("Thiếu argument url. Dùng: scrapy crawl truyen -a url=<URL>")
        self.start_requests_from_url(url)
        self.start_url = url

    def start_requests(self):
        yield scrapy.Request(url=self.start_url, callback=self.parse)

    def start_requests_from_url(self, url: str):
        if ALLOWED_DOMAIN not in url:
            raise ValueError(f"URL không hợp lệ: phải là URL từ {ALLOWED_DOMAIN}")

    def parse(self, response):
        item = ChapterItem()
        item["story_title"] = response.css("h3.title a::text").get()
        item["chapter_title"] = response.css("a.chapter-title::text").get()
        item["chapter_url"] = response.url
        item["next_chapter_url"] = response.css("a#next_chap::attr(href)").get()
        item["content"] = "\n".join(
            response.css("div#chapter-c *::text").getall()
        ).strip()
        yield item
