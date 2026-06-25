# Crawl TruyenFull — Design Spec

## Goal

Build a Python CLI crawler dùng Scrapy để crawl nội dung 1 chương truyện từ truyenfull.today theo URL do user nhập. Sau này mở rộng crawl nhiều chương liên tiếp.

## Scope (v1)

- Input: URL 1 chương (VD: `https://truyenfull.today/ten-truyen/chuong-1/`)
- Output: JSON file chứa data của chương đó
- Không xử lý login, captcha, hay JS render (site dùng HTML tĩnh)

## Data Model

Mỗi chương extract các field sau:

| Field | Mô tả | Ví dụ |
|-------|-------|-------|
| `story_title` | Tên truyện | "Thập Niên 70..." |
| `chapter_title` | Tên chương | "Chương 1: ..." |
| `chapter_url` | URL chương hiện tại | `https://...` |
| `next_chapter_url` | URL chương tiếp theo (null nếu cuối) | `https://...` |
| `content` | Nội dung chương (full text) | "..." |

## Architecture

```
CLI (scrapy crawl)
    └── TruyenSpider
            ├── Request URL
            ├── Parse HTML với CSS selectors
            ├── Yield ChapterItem
            └── JsonWriterPipeline → output/chapters.json
```

## Command

```bash
scrapy crawl truyen -a url="https://truyenfull.today/ten-truyen/chuong-1/"
```

Output: `output/chapters.json`

## Project Structure

```
crawl-truyenfull/
├── crawl_truyenfull/
│   ├── __init__.py
│   ├── items.py          # ChapterItem dataclass
│   ├── pipelines.py      # JsonWriterPipeline
│   ├── settings.py       # Scrapy config
│   └── spiders/
│       ├── __init__.py
│       └── truyen_spider.py
├── output/               # JSON output files (gitignored)
├── tests/
│   └── test_spider.py
├── scrapy.cfg
└── requirements.txt
```

## Error Handling

| Tình huống | Xử lý |
|-----------|-------|
| HTTP 4xx/5xx | Scrapy retry tối đa 3 lần, log error |
| Selector không tìm thấy | Log warning, field = None |
| URL không có dạng truyenfull.today | Validate đầu vào, raise ValueError |
| Timeout | 30s timeout per request |

## Settings Scrapy

- `ROBOTSTXT_OBEY = False` (site không có robots.txt hữu ích)
- `DOWNLOAD_DELAY = 1` (tránh bị block)
- `RETRY_TIMES = 3`
- `DEFAULT_REQUEST_HEADERS`: User-Agent browser thông thường

## Future (v2)

- Crawl nhiều chương: sau khi crawl xong chương N, follow `next_chapter_url` để crawl chương N+1, dừng khi `next_chapter_url = null`
- Lưu Google Sheets thay vì JSON

## Libraries

| Library | Version | Mục đích |
|---------|---------|---------|
| `scrapy` | >=2.11 | Framework crawl chính |
| `pytest` | >=8.0 | Test |
| `pytest-scrapy` | latest | Test Scrapy spider |
