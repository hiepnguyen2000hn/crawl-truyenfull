import json
import os
from urllib.parse import urlparse, urlunparse

import scrapy

from crawl_truyenfull.items import ChapterItem, StoryItem
from crawl_truyenfull.pipelines import OUTPUT_DIR

ALLOWED_DOMAINS = ["truyenfull.today", "truyenfull.live"]


def _story_slug(url: str) -> str:
    return urlparse(url).path.strip("/").split("/")[0]


def _chapter_file(story_slug: str, chapter_num: int) -> str:
    return os.path.join(OUTPUT_DIR, story_slug, f"chuong-{chapter_num}.json")


def _chapter_url(story_url: str, chapter_num: int) -> str:
    return f"{story_url.rstrip('/')}/chuong-{chapter_num}/"


class TruyenSpider(scrapy.Spider):
    name = "truyen"
    allowed_domains = ALLOWED_DOMAINS

    def __init__(self, url=None, start="1", end=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if url is None:
            raise ValueError(
                "Thiếu argument url.\n"
                "Dùng: scrapy crawl truyen -a url=https://truyenfull.today/ten-truyen/ -a start=1 -a end=10"
            )
        parsed = urlparse(url)
        if not any(d in parsed.netloc for d in ALLOWED_DOMAINS):
            raise ValueError(f"URL không hợp lệ: phải là URL từ {ALLOWED_DOMAINS}")
        # Strip UTM params and query string
        url = urlunparse(parsed._replace(query="", fragment=""))
        if end is None:
            raise ValueError("Thiếu argument end. Dùng: -a end=10 hoặc -a end=all")

        self.story_url = url.rstrip("/") + "/"
        self.slug = _story_slug(url)
        self.start_chapter = int(start)
        self.end_chapter = None if end == "all" else int(end)
        self.current_chapter = self.start_chapter
        # Bắt đầu bằng trang truyện để lấy metadata
        self.start_urls = [self.story_url]

    def parse(self, response):
        """Parse trang chủ truyện → lưu index.json → bắt đầu crawl chương."""
        index_path = os.path.join(OUTPUT_DIR, self.slug, "index.json")
        if not os.path.exists(index_path):
            item = StoryItem()
            item["title"] = response.css("h3.title::text").get()
            item["author"] = response.css("a[itemprop='author']::text").get()
            item["categories"] = list(dict.fromkeys(
                response.css("a[itemprop='genre']::text").getall()
            ))
            item["status"] = (
                response.css(".text-success::text").get()
                or response.css(".text-primary::text").get()
            )
            item["description"] = " ".join(
                response.css(".desc-text *::text").getall()
            ).strip()
            item["cover_url"] = response.css("img[itemprop='image']::attr(src)").get()
            item["story_url"] = self.story_url
            yield item
        else:
            self.logger.info(f"index.json đã có, bỏ qua fetch metadata")

        yield scrapy.Request(
            _chapter_url(self.story_url, self.start_chapter),
            callback=self.parse_chapter,
        )

    def parse_chapter(self, response):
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
            has_next = response.css("a#next_chap").get() is not None
            if has_next or os.path.exists(_chapter_file(self.slug, self.current_chapter)):
                yield scrapy.Request(
                    _chapter_url(self.story_url, self.current_chapter),
                    callback=self.parse_chapter,
                )
