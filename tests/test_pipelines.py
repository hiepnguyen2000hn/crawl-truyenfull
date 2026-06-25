import json
import os

from crawl_truyenfull.items import ChapterItem
from crawl_truyenfull.pipelines import JsonWriterPipeline


def test_pipeline_writes_per_chapter_file(tmp_path, monkeypatch):
    monkeypatch.setattr("crawl_truyenfull.pipelines.OUTPUT_DIR", str(tmp_path))

    pipeline = JsonWriterPipeline()
    item = ChapterItem()
    item["story_title"] = "Tên Truyện"
    item["chapter_title"] = "Chương 1"
    item["chapter_url"] = "https://truyenfull.today/ten-truyen/chuong-1/"
    item["next_chapter_url"] = "https://truyenfull.today/ten-truyen/chuong-2/"
    item["content"] = "Nội dung..."

    pipeline.process_item(item)

    out_file = tmp_path / "ten-truyen" / "chuong-1.json"
    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["story_title"] == "Tên Truyện"
    assert data["chapter_title"] == "Chương 1"
    assert data["next_chapter_url"] == "https://truyenfull.today/ten-truyen/chuong-2/"


def test_pipeline_creates_story_folder(tmp_path, monkeypatch):
    monkeypatch.setattr("crawl_truyenfull.pipelines.OUTPUT_DIR", str(tmp_path))

    pipeline = JsonWriterPipeline()
    item = ChapterItem()
    item["story_title"] = "Truyện Khác"
    item["chapter_title"] = "Chương 5"
    item["chapter_url"] = "https://truyenfull.today/truyen-khac/chuong-5/"
    item["next_chapter_url"] = None
    item["content"] = "Nội dung chương 5"

    pipeline.process_item(item)

    assert (tmp_path / "truyen-khac").is_dir()
    assert (tmp_path / "truyen-khac" / "chuong-5.json").exists()
