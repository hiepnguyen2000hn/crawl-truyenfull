import json
from unittest.mock import MagicMock

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.pipelines import JsonWriterPipeline


def test_pipeline_writes_json(tmp_path, monkeypatch):
    out = tmp_path / "chapters.json"
    monkeypatch.setattr("crawl_truyenfull.pipelines.OUTPUT_PATH", str(out))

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

    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert data["story_title"] == "Tên Truyện"
    assert data["chapter_title"] == "Chương 1"
    assert data["next_chapter_url"] is None
