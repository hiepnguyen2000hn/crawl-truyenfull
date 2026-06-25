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
