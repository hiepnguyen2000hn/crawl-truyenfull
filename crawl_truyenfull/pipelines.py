import json
import os
from urllib.parse import urlparse

OUTPUT_DIR = "output"


def _paths_from_url(chapter_url: str) -> tuple[str, str]:
    parts = urlparse(chapter_url).path.strip("/").split("/")
    story_slug = parts[0] if len(parts) > 0 else "unknown"
    chapter_slug = parts[1] if len(parts) > 1 else "chapter"
    return story_slug, chapter_slug


class JsonWriterPipeline:
    def process_item(self, item):
        story_slug, chapter_slug = _paths_from_url(item["chapter_url"])
        out_dir = os.path.join(OUTPUT_DIR, story_slug)
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, f"{chapter_slug}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(dict(item), f, ensure_ascii=False, indent=2)
        return item
