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
