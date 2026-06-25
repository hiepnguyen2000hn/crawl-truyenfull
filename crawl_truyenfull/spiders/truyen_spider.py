import json
import os
from urllib.parse import urlparse

import scrapy

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.pipelines import OUTPUT_DIR

ALLOWED_DOMAIN = "truyenfull.today"


def _chapter_file(url: str) -> str:
    parts = urlparse(url).path.strip("/").split("/")
    story_slug = parts[0] if len(parts) > 0 else "unknown"
    chapter_slug = parts[1] if len(parts) > 1 else "chapter"
    return os.path.join(OUTPUT_DIR, story_slug, f"{chapter_slug}.json")


class TruyenSpider(scrapy.Spider):
    name = "truyen"
    allowed_domains = [ALLOWED_DOMAIN]

    def __init__(self, url=None, chapters="1", *args, **kwargs):
        super().__init__(*args, **kwargs)
        if url is None:
            raise ValueError("Thiếu argument url. Dùng: scrapy crawl truyen -a url=<URL>")
        self.start_requests_from_url(url)
        self.max_chapters = None if chapters == "all" else int(chapters)
        self.crawled_count = 0
        self._skipped = 0
        # Resolve starting URL — skip qua các chương đã crawl trước khi request
        self.start_urls = [self._resolve_start_url(url, self.max_chapters)]

    def start_requests_from_url(self, url: str):
        if ALLOWED_DOMAIN not in url:
            raise ValueError(f"URL không hợp lệ: phải là URL từ {ALLOWED_DOMAIN}")

    def _resolve_start_url(self, url: str, max_chapters) -> str:
        """Nhảy qua các chương đã có file, trả về URL chương chưa crawl đầu tiên."""
        current = url
        while current:
            path = _chapter_file(current)
            if not os.path.exists(path):
                break
            self.logger.info(f"Bỏ qua (đã crawl): {current}")
            self._skipped = getattr(self, "_skipped", 0) + 1
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            next_url = data.get("next_chapter_url")
            if not next_url:
                return current  # chương cuối đã crawl, crawl lại để biết
            if max_chapters is not None and self._skipped >= max_chapters:
                return next_url
            current = next_url
        return current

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
        total = self.crawled_count + getattr(self, "_skipped", 0)
        if item["next_chapter_url"] and (
            self.max_chapters is None or total < self.max_chapters
        ):
            yield scrapy.Request(item["next_chapter_url"], callback=self.parse)
