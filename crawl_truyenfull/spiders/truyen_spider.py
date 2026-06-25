import json
import os
from urllib.parse import urlparse

import scrapy

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.pipelines import OUTPUT_DIR

ALLOWED_DOMAIN = "truyenfull.today"


def _story_slug(url: str) -> str:
    return urlparse(url).path.strip("/").split("/")[0]


def _chapter_file(story_slug: str, chapter_num: int) -> str:
    return os.path.join(OUTPUT_DIR, story_slug, f"chuong-{chapter_num}.json")


def _chapter_url(story_url: str, chapter_num: int) -> str:
    base = story_url.rstrip("/")
    return f"{base}/chuong-{chapter_num}/"


class TruyenSpider(scrapy.Spider):
    name = "truyen"
    allowed_domains = [ALLOWED_DOMAIN]

    def __init__(self, url=None, start="1", end=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if url is None:
            raise ValueError(
                "Thiếu argument url.\n"
                "Dùng: scrapy crawl truyen -a url=https://truyenfull.today/ten-truyen/ -a start=1 -a end=10"
            )
        if ALLOWED_DOMAIN not in url:
            raise ValueError(f"URL không hợp lệ: phải là URL từ {ALLOWED_DOMAIN}")
        if end is None:
            raise ValueError("Thiếu argument end. Dùng: -a end=10 hoặc -a end=all")

        self.story_url = url.rstrip("/") + "/"
        self.slug = _story_slug(url)
        self.start_chapter = int(start)
        self.end_chapter = None if end == "all" else int(end)
        self.current_chapter = self.start_chapter
        self.start_urls = [_chapter_url(self.story_url, self.start_chapter)]

    def parse(self, response):
        path = _chapter_file(self.slug, self.current_chapter)

        if os.path.exists(path):
            self.logger.info(f"Bỏ qua (đã crawl): chuong-{self.current_chapter}")
        else:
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

        self.current_chapter += 1
        if self.end_chapter is None or self.current_chapter <= self.end_chapter:
            next_url = _chapter_url(self.story_url, self.current_chapter)
            # Dừng nếu không còn chương tiếp (kiểm tra next_chap trên trang)
            has_next = response.css("a#next_chap").get() is not None
            if has_next or os.path.exists(_chapter_file(self.slug, self.current_chapter)):
                yield scrapy.Request(next_url, callback=self.parse)
