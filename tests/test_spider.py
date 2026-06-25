import pytest
import scrapy
from scrapy.http import HtmlResponse, Request

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.spiders.truyen_spider import TruyenSpider, _chapter_url

STORY_URL = "https://truyenfull.today/ten-truyen/"
CHAPTER_1_URL = "https://truyenfull.today/ten-truyen/chuong-1/"

SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Test</title></head>
<body>
  <a class="truyen-title" href="/ten-truyen/">Tên Truyện</a>
  <a class="chapter-title" href="/ten-truyen/chuong-1/"><span>Chương </span>1</a>
  <div class="chapter-c">Nội dung chương 1...</div>
  <a id="next_chap" href="https://truyenfull.today/ten-truyen/chuong-2/">Chương sau</a>
</body>
</html>
""".encode("utf-8")

LAST_CHAPTER_HTML = """
<html><body>
  <a class="truyen-title">Tên Truyện</a>
  <a class="chapter-title">Chương cuối</a>
  <div class="chapter-c">Nội dung...</div>
</body></html>
""".encode("utf-8")


def fake_response(url=CHAPTER_1_URL, body=SAMPLE_HTML):
    request = Request(url=url)
    return HtmlResponse(url=url, body=body, request=request)


def test_chapter_url_builder():
    assert _chapter_url("https://truyenfull.today/ten-truyen/", 1) == \
        "https://truyenfull.today/ten-truyen/chuong-1/"
    assert _chapter_url("https://truyenfull.today/ten-truyen/", 5) == \
        "https://truyenfull.today/ten-truyen/chuong-5/"


def test_spider_parses_chapter():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response()
    outputs = list(spider.parse(response))

    items = [o for o in outputs if isinstance(o, ChapterItem)]
    assert len(items) == 1
    item = items[0]
    assert item["story_title"] == "Tên Truyện"
    assert item["chapter_title"] == "Chương 1"
    assert item["chapter_url"] == CHAPTER_1_URL
    assert "Nội dung chương 1" in item["content"]


def test_spider_follows_next_chapter():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    response = fake_response()
    outputs = list(spider.parse(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 1
    assert requests[0].url == "https://truyenfull.today/ten-truyen/chuong-2/"


def test_spider_stops_at_end_chapter():
    spider = TruyenSpider(url=STORY_URL, start="1", end="1")
    response = fake_response()
    outputs = list(spider.parse(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 0


def test_spider_stops_at_last_chapter():
    spider = TruyenSpider(url=STORY_URL, start="1", end="5")
    spider.current_chapter = 5
    response = fake_response(url="https://truyenfull.today/ten-truyen/chuong-5/",
                              body=LAST_CHAPTER_HTML)
    outputs = list(spider.parse(response))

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
