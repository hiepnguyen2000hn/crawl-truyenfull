import pytest
import scrapy
from scrapy.http import HtmlResponse, Request

from crawl_truyenfull.spiders.truyen_spider import TruyenSpider

SAMPLE_URL = "https://truyenfull.today/ten-truyen/chuong-1/"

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


def fake_response(url=SAMPLE_URL, body=SAMPLE_HTML):
    request = Request(url=url)
    return HtmlResponse(url=url, body=body, request=request)


def test_spider_parses_chapter():
    spider = TruyenSpider(url=SAMPLE_URL)
    response = fake_response()
    items = list(spider.parse(response))

    assert len(items) == 1
    item = items[0]
    assert "Tên Truyện" in item["story_title"]
    assert "Chương 1" in item["chapter_title"]
    assert item["chapter_url"] == SAMPLE_URL
    assert "chuong-2" in item["next_chapter_url"]
    assert "Nội dung chương 1" in item["content"]


def test_spider_handles_missing_next_chapter():
    html = """
    <html><body>
      <a class="truyen-title">Tên Truyện</a>
      <a class="chapter-title">Chương cuối</a>
      <div class="chapter-c">Nội dung...</div>
    </body></html>
    """.encode("utf-8")
    spider = TruyenSpider(url=SAMPLE_URL)
    response = fake_response(body=html)
    items = list(spider.parse(response))

    assert len(items) == 1
    assert items[0]["next_chapter_url"] is None


def test_spider_rejects_invalid_url():
    with pytest.raises(ValueError, match="URL không hợp lệ"):
        TruyenSpider(url="https://google.com/khong-phai-truyen")


def test_spider_follows_next_chapter_when_chapters_all():
    spider = TruyenSpider(url=SAMPLE_URL, chapters="all")
    response = fake_response()
    outputs = list(spider.parse(response))

    # 1 item + 1 request tới chương tiếp
    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 1
    assert "chuong-2" in requests[0].url


def test_spider_stops_after_n_chapters():
    spider = TruyenSpider(url=SAMPLE_URL, chapters="1")
    response = fake_response()
    outputs = list(spider.parse(response))

    requests = [o for o in outputs if isinstance(o, scrapy.Request)]
    assert len(requests) == 0
