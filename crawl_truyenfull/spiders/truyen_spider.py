import scrapy

from crawl_truyenfull.items import ChapterItem

ALLOWED_DOMAIN = "truyenfull.today"


class TruyenSpider(scrapy.Spider):
    name = "truyen"
    allowed_domains = [ALLOWED_DOMAIN]

    def __init__(self, url=None, chapters="1", *args, **kwargs):
        super().__init__(*args, **kwargs)
        if url is None:
            raise ValueError("Thiếu argument url. Dùng: scrapy crawl truyen -a url=<URL>")
        self.start_requests_from_url(url)
        self.start_urls = [url]
        # chapters="all" hoặc số lượng cụ thể, ví dụ chapters="10"
        self.max_chapters = None if chapters == "all" else int(chapters)
        self.crawled_count = 0

    def start_requests_from_url(self, url: str):
        if ALLOWED_DOMAIN not in url:
            raise ValueError(f"URL không hợp lệ: phải là URL từ {ALLOWED_DOMAIN}")

    def parse(self, response):
        item = ChapterItem()
        item["story_title"] = response.css("a.truyen-title::text").get()
        item["chapter_title"] = " ".join(
            " ".join(response.css("a.chapter-title *::text").getall()).split()
        )
        item["chapter_url"] = response.url
        item["next_chapter_url"] = response.css("a#next_chap::attr(href)").get()
        item["content"] = "".join(
            response.css("div.chapter-c ::text").getall()
        ).strip()
        yield item

        self.crawled_count += 1
        if item["next_chapter_url"] and (
            self.max_chapters is None or self.crawled_count < self.max_chapters
        ):
            yield scrapy.Request(item["next_chapter_url"], callback=self.parse)
