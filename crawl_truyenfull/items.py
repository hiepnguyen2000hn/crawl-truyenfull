import scrapy


class ChapterItem(scrapy.Item):
    story_title = scrapy.Field()
    chapter_title = scrapy.Field()
    chapter_url = scrapy.Field()
    next_chapter_url = scrapy.Field()
    content = scrapy.Field()
