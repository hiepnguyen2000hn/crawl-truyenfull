# Crawl TruyenFull Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây dựng Scrapy spider crawl nội dung 1 chương truyện từ truyenfull.today theo URL đầu vào, output ra JSON file.

**Architecture:** Scrapy spider nhận URL qua argument `-a url=...`, parse HTML tĩnh với CSS selectors, yield ChapterItem, pipeline ghi ra `output/chapters.json`.

**Tech Stack:** Python 3.11+, Scrapy 2.11+, pytest 8+

## Global Constraints

- Python >= 3.11
- Scrapy >= 2.11
- `DOWNLOAD_DELAY = 1` — tránh bị block
- `RETRY_TIMES = 3`
- Output luôn là UTF-8
- Tất cả field có thể là `None` nếu selector không tìm thấy (không raise exception)

---

### Task 1: Project Scaffold + Requirements

**Files:**
- Create: `requirements.txt`
- Create: `scrapy.cfg`
- Create: `crawl_truyenfull/__init__.py`
- Create: `crawl_truyenfull/settings.py`
- Create: `crawl_truyenfull/spiders/__init__.py`
- Create: `output/.gitkeep`
- Modify: `.gitignore`

**Interfaces:**
- Produces: Scrapy project có thể chạy `scrapy crawl` lệnh

- [ ] **Step 1: Tạo requirements.txt**

```
scrapy>=2.11
pytest>=8.0
```

- [ ] **Step 2: Tạo scrapy.cfg**

```ini
[settings]
default = crawl_truyenfull.settings

[deploy]
project = crawl_truyenfull
```

- [ ] **Step 3: Tạo crawl_truyenfull/__init__.py**

File rỗng.

- [ ] **Step 4: Tạo crawl_truyenfull/spiders/__init__.py**

File rỗng.

- [ ] **Step 5: Tạo crawl_truyenfull/settings.py**

```python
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
```

- [ ] **Step 6: Tạo output/.gitkeep và .gitignore**

`.gitignore`:
```
output/*.json
__pycache__/
*.pyc
.scrapy/
```

- [ ] **Step 7: Cài dependencies**

```bash
pip install -r requirements.txt
```

Expected: Scrapy cài thành công, `scrapy version` hiện >= 2.11

- [ ] **Step 8: Commit**

```bash
git add requirements.txt scrapy.cfg crawl_truyenfull/ output/.gitkeep .gitignore
git commit -m "feat: scaffold scrapy project"
```

---

### Task 2: ChapterItem

**Files:**
- Create: `crawl_truyenfull/items.py`
- Create: `tests/__init__.py`
- Create: `tests/test_items.py`

**Interfaces:**
- Produces: `ChapterItem` với fields: `story_title`, `chapter_title`, `chapter_url`, `next_chapter_url`, `content`

- [ ] **Step 1: Viết failing test**

`tests/__init__.py` — file rỗng.

`tests/test_items.py`:
```python
from crawl_truyenfull.items import ChapterItem


def test_chapter_item_fields():
    item = ChapterItem()
    item["story_title"] = "Tên Truyện"
    item["chapter_title"] = "Chương 1"
    item["chapter_url"] = "https://truyenfull.today/ten-truyen/chuong-1/"
    item["next_chapter_url"] = "https://truyenfull.today/ten-truyen/chuong-2/"
    item["content"] = "Nội dung chương 1..."

    assert item["story_title"] == "Tên Truyện"
    assert item["chapter_title"] == "Chương 1"
    assert item["chapter_url"] == "https://truyenfull.today/ten-truyen/chuong-1/"
    assert item["next_chapter_url"] == "https://truyenfull.today/ten-truyen/chuong-2/"
    assert item["content"] == "Nội dung chương 1..."


def test_chapter_item_optional_next_url():
    item = ChapterItem()
    item["next_chapter_url"] = None
    assert item["next_chapter_url"] is None
```

- [ ] **Step 2: Chạy test để xác nhận FAIL**

```bash
pytest tests/test_items.py -v
```

Expected: `ImportError: cannot import name 'ChapterItem'`

- [ ] **Step 3: Implement ChapterItem**

`crawl_truyenfull/items.py`:
```python
import scrapy


class ChapterItem(scrapy.Item):
    story_title = scrapy.Field()
    chapter_title = scrapy.Field()
    chapter_url = scrapy.Field()
    next_chapter_url = scrapy.Field()
    content = scrapy.Field()
```

- [ ] **Step 4: Chạy test để xác nhận PASS**

```bash
pytest tests/test_items.py -v
```

Expected: 2 tests PASSED

- [ ] **Step 5: Commit**

```bash
git add crawl_truyenfull/items.py tests/
git commit -m "feat: add ChapterItem"
```

---

### Task 3: JsonWriterPipeline

**Files:**
- Create: `crawl_truyenfull/pipelines.py`
- Create: `tests/test_pipelines.py`

**Interfaces:**
- Consumes: `ChapterItem` (từ Task 2)
- Produces: `JsonWriterPipeline` — ghi item ra `output/chapters.json`, mỗi item 1 dòng JSON (JSON Lines format)

- [ ] **Step 1: Viết failing test**

`tests/test_pipelines.py`:
```python
import json
import os
from unittest.mock import MagicMock

import pytest

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.pipelines import JsonWriterPipeline


@pytest.fixture
def output_file(tmp_path, monkeypatch):
    out = tmp_path / "chapters.json"
    monkeypatch.setattr("crawl_truyenfull.pipelines.OUTPUT_PATH", str(out))
    return out


def test_pipeline_writes_json(output_file):
    pipeline = JsonWriterPipeline()
    spider = MagicMock()

    item = ChapterItem()
    item["story_title"] = "Tên Truyện"
    item["chapter_title"] = "Chương 1"
    item["chapter_url"] = "https://truyenfull.today/ten-truyen/chuong-1/"
    item["next_chapter_url"] = None
    item["content"] = "Nội dung..."

    pipeline.open_spider(spider)
    pipeline.process_item(item, spider)
    pipeline.close_spider(spider)

    lines = output_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert data["story_title"] == "Tên Truyện"
    assert data["chapter_title"] == "Chương 1"
    assert data["next_chapter_url"] is None
```

- [ ] **Step 2: Chạy test để xác nhận FAIL**

```bash
pytest tests/test_pipelines.py -v
```

Expected: `ImportError: cannot import name 'JsonWriterPipeline'`

- [ ] **Step 3: Implement JsonWriterPipeline**

`crawl_truyenfull/pipelines.py`:
```python
import json
import os

OUTPUT_PATH = os.path.join("output", "chapters.json")


class JsonWriterPipeline:
    def open_spider(self, spider):
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        self.file = open(OUTPUT_PATH, "w", encoding="utf-8")

    def close_spider(self, spider):
        self.file.close()

    def process_item(self, item, spider):
        line = json.dumps(dict(item), ensure_ascii=False)
        self.file.write(line + "\n")
        return item
```

- [ ] **Step 4: Chạy test để xác nhận PASS**

```bash
pytest tests/test_pipelines.py -v
```

Expected: 1 test PASSED

- [ ] **Step 5: Commit**

```bash
git add crawl_truyenfull/pipelines.py tests/test_pipelines.py
git commit -m "feat: add JsonWriterPipeline"
```

---

### Task 4: TruyenSpider

**Files:**
- Create: `crawl_truyenfull/spiders/truyen_spider.py`
- Create: `tests/test_spider.py`

**Interfaces:**
- Consumes: `ChapterItem` (Task 2), URL argument `-a url=...`
- Produces: Spider parse HTML → yield `ChapterItem`

**Note về selectors:** Selectors dưới đây dựa trên cấu trúc HTML phổ biến của truyenfull.today. Nếu site thay đổi layout, cần inspect HTML thực tế và điều chỉnh selectors cho phù hợp.

- [ ] **Step 1: Inspect HTML thực tế của truyenfull.today**

Mở browser, vào URL mẫu, F12 → inspect:
- Tên truyện: thường trong `h3.title > a` hoặc `.truyen-title`
- Tên chương: thường trong `h2` hoặc `a.chapter-title`
- Nội dung: thường trong `div#chapter-c` hoặc `div.chapter-c`
- Next chapter: thường `a#next_chap` hoặc `a[title="Chương sau"]`

Ghi lại selectors chính xác trước khi code.

- [ ] **Step 2: Viết failing test với fake HTML**

`tests/test_spider.py`:
```python
import pytest
from scrapy.http import HtmlResponse, Request

from crawl_truyenfull.spiders.truyen_spider import TruyenSpider

SAMPLE_URL = "https://truyenfull.today/ten-truyen/chuong-1/"

SAMPLE_HTML = b"""
<!DOCTYPE html>
<html>
<head><title>Test</title></head>
<body>
  <h3 class="title"><a href="/ten-truyen/">T\xean Truy\xe1\xbb\x87n</a></h3>
  <a class="chapter-title" href="/ten-truyen/chuong-1/">Ch\xc6\xb0\xc6\xa1ng 1: B\xe1\xba\xaft \xc4\x91\xe1\xba\xa7u</a>
  <div id="chapter-c">N\xe1\xbb\x99i dung ch\xc6\xb0\xc6\xa1ng 1...</div>
  <a id="next_chap" href="/ten-truyen/chuong-2/">Ch\xc6\xb0\xc6\xa1ng sau</a>
</body>
</html>
"""


def fake_response(url=SAMPLE_URL, body=SAMPLE_HTML):
    request = Request(url=url)
    return HtmlResponse(url=url, body=body, request=request)


def test_spider_parses_chapter():
    spider = TruyenSpider()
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
    html = b"""
    <html><body>
      <h3 class="title"><a>T\xean Truy\xe1\xbb\x87n</a></h3>
      <a class="chapter-title">Ch\xc6\xb0\xc6\xa1ng cu\xe1\xbb\x91i</a>
      <div id="chapter-c">N\xe1\xbb\x99i dung...</div>
    </body></html>
    """
    spider = TruyenSpider()
    response = fake_response(body=html)
    items = list(spider.parse(response))

    assert len(items) == 1
    assert items[0]["next_chapter_url"] is None


def test_spider_rejects_invalid_url():
    spider = TruyenSpider()
    with pytest.raises(ValueError, match="URL không hợp lệ"):
        spider.start_requests_from_url("https://google.com/khong-phai-truyen")
```

- [ ] **Step 3: Chạy test để xác nhận FAIL**

```bash
pytest tests/test_spider.py -v
```

Expected: `ImportError: cannot import name 'TruyenSpider'`

- [ ] **Step 4: Implement TruyenSpider**

`crawl_truyenfull/spiders/truyen_spider.py`:
```python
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
        self.start_url = url

    def start_requests(self):
        self.start_requests_from_url(self.start_url)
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
```

**Lưu ý:** Nếu sau khi inspect HTML thực tế mà selectors khác, chỉnh sửa các dòng `response.css(...)` cho đúng với HTML thực. Selectors test (SAMPLE_HTML) cũng cần cập nhật tương ứng.

- [ ] **Step 5: Chạy test để xác nhận PASS**

```bash
pytest tests/test_spider.py -v
```

Expected: 3 tests PASSED

- [ ] **Step 6: Chạy thử với URL thực**

```bash
scrapy crawl truyen -a url="https://truyenfull.today/thap-nien-70-xuyen-thanh-vo-truoc-doc-ac-cua-dai-lao-duoc-ca-nha-cung-chieu/chuong-1/"
```

Kiểm tra `output/chapters.json` — xem data có đúng không. Nếu field nào trả về `null`, inspect HTML và chỉnh selector.

- [ ] **Step 7: Commit**

```bash
git add crawl_truyenfull/spiders/truyen_spider.py tests/test_spider.py
git commit -m "feat: add TruyenSpider with single chapter crawl"
```

---

### Task 5: Chạy full test suite + README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Chạy toàn bộ test**

```bash
pytest tests/ -v
```

Expected: Tất cả tests PASSED (5 tests tổng cộng)

- [ ] **Step 2: Tạo README.md**

```markdown
# Crawl TruyenFull

Scrapy spider crawl nội dung truyện từ truyenfull.today.

## Cài đặt

```bash
pip install -r requirements.txt
```

## Crawl 1 chương

```bash
scrapy crawl truyen -a url="https://truyenfull.today/ten-truyen/chuong-1/"
```

Output: `output/chapters.json`

## Cấu trúc JSON output

```json
{
  "story_title": "Tên Truyện",
  "chapter_title": "Chương 1: ...",
  "chapter_url": "https://...",
  "next_chapter_url": "https://...",
  "content": "Nội dung chương..."
}
```
\```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add README with usage instructions"
```

---

## Libraries Summary

| Library | Version | Mục đích |
|---------|---------|---------|
| `scrapy` | >=2.11 | Framework crawl chính: HTTP requests, spider, pipeline |
| `pytest` | >=8.0 | Test runner |
