import pytest
import scrapy
from scrapy.http import HtmlResponse, Request

from crawl_truyenfull.items import ChapterItem, StoryItem
from crawl_truyenfull.spiders.truyen_spider import TruyenSpider, _chapter_url

STORY_URL = "https://truyenfull.today/ten-truyen/"
CHAPTER_1_URL = "https://truyenfull.today/ten-truyen/chuong-1/"

INDEX_HTML = """
<html><body>
  <h3 class="title">Tên Truyện</h3>
  <a itemprop="author">Tác Giả</a>
  <a itemprop="genre">Tiên Hiệp</a>
  <a itemprop="genre">Huyền Huyễn</a>
  <span class="text-success">Full</span>
  <div class="desc-text desc-text-full"><p>Mô tả truyện.</p></div>
  <img itemprop="image" src="https://example.com/cover.jpg"/>
</body></html>
""".encode("utf-8")

CHAPTER_HTML = """
<html><body>
  <a class="truyen-title">Tên Truyện</a>
  <a class="chapter-title"><span>Chương </span>1</a>
  <div class="chapter-c">Nội dung chương 1...</div>
  <a id="next_chap" href="https://truyenfull.today/ten-truyen/chuong-2/">Tiếp</a>
</body></html>
""".encode("utf-8")

LAST_CHAPTER_HTML = """
<html><body>
  <a class="truyen-title">Tên Truyện</a>
  <a class="chapter-title">Chương cuối</a>
  <div class="chapter-c">Nội dung...</div>
</body></html>
""".encode("utf-8")


def fake_response(url, body):
    return HtmlResponse(url=url, body=body, request=Request(url=url))


def test_chapter_url_builder():
    assert _chapter_url("https://truyenfull.today/ten-truyen/", 1) == \
        "https://truyenfull.today/ten-truyen/chuong-1/"
    assert _chapter_url("https://truyenfull.today/ten-truyen/", 5) == \
        "https://truyenfull.today/ten-truyen/chuong-5/"


def test_parse_index_yields_story_item():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response(STORY_URL, INDEX_HTML)
    outputs = list(spider.parse(response))

    story_items = [o for o in outputs if isinstance(o, StoryItem)]
    assert len(story_items) == 1
    item = story_items[0]
    assert item["title"] == "Tên Truyện"
    assert item["author"] == "Tác Giả"
    assert item["categories"] == ["Tiên Hiệp", "Huyền Huyễn"]
    assert item["status"] == "Full"
    assert "Mô tả" in item["description"]
    assert item["cover_url"] == "https://example.com/cover.jpg"
    assert item["story_url"] == STORY_URL


def test_parse_index_yields_chapter_request():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response(STORY_URL, INDEX_HTML)
    outputs = list(spider.parse(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 1
    assert requests[0].url == CHAPTER_1_URL


def test_parse_chapter_yields_item():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response(CHAPTER_1_URL, CHAPTER_HTML)
    outputs = list(spider.parse_chapter(response))

    items = [o for o in outputs if isinstance(o, ChapterItem)]
    assert len(items) == 1
    assert items[0]["chapter_title"] == "Chương 1"


def test_parse_chapter_follows_next():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response(CHAPTER_1_URL, CHAPTER_HTML)
    outputs = list(spider.parse_chapter(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 1
    assert "chuong-2" in requests[0].url


def test_parse_chapter_stops_at_end():
    spider = TruyenSpider(url=STORY_URL, start="1", end="1")
    response = fake_response(CHAPTER_1_URL, CHAPTER_HTML)
    outputs = list(spider.parse_chapter(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 0


def test_parse_chapter_stops_at_last():
    spider = TruyenSpider(url=STORY_URL, start="5", end="5")
    spider.current_chapter = 5
    response = fake_response(
        "https://truyenfull.today/ten-truyen/chuong-5/", LAST_CHAPTER_HTML
    )
    outputs = list(spider.parse_chapter(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 0


def test_spider_rejects_missing_url():
    with pytest.raises(ValueError, match="Thiếu argument url"):
        TruyenSpider(url=None, end="5")


def test_spider_rejects_invalid_domain():
    with pytest.raises(ValueError, match="URL không hợp lệ"):
        TruyenSpider(url="https://google.com/truyen/", end="5")


def test_spider_rejects_missing_end():
    with pytest.raises(ValueError, match="Thiếu argument end"):
        TruyenSpider(url=STORY_URL)
