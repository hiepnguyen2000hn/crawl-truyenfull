import scrapy


class StoryItem(scrapy.Item):
    title = scrapy.Field()
    author = scrapy.Field()
    categories = scrapy.Field()
    status = scrapy.Field()
    description = scrapy.Field()
    cover_url = scrapy.Field()
    story_url = scrapy.Field()


class ChapterItem(scrapy.Item):
    story_title = scrapy.Field()
    chapter_title = scrapy.Field()
    chapter_url = scrapy.Field()
    next_chapter_url = scrapy.Field()
    content = scrapy.Field()
