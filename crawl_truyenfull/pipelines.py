import json
import os
from urllib.parse import urlparse

from crawl_truyenfull.items import ChapterItem, StoryItem

OUTPUT_DIR = "output"


def _story_slug_from_url(url: str) -> str:
    return urlparse(url).path.strip("/").split("/")[0]


class JsonWriterPipeline:
    def process_item(self, item):
        if isinstance(item, StoryItem):
            slug = _story_slug_from_url(item["story_url"])
            out_dir = os.path.join(OUTPUT_DIR, slug)
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, "index.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(dict(item), f, ensure_ascii=False, indent=2)

        elif isinstance(item, ChapterItem):
            parts = urlparse(item["chapter_url"]).path.strip("/").split("/")
            story_slug = parts[0]
            chapter_slug = parts[1] if len(parts) > 1 else "chapter"
            out_dir = os.path.join(OUTPUT_DIR, story_slug)
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, f"{chapter_slug}.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(dict(item), f, ensure_ascii=False, indent=2)

        return item
