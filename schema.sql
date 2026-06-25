CREATE TABLE IF NOT EXISTS authors (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name  TEXT NOT NULL UNIQUE,
  slug  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS categories (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name  TEXT NOT NULL UNIQUE,
  slug  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS stories (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  slug        TEXT NOT NULL UNIQUE,
  title       TEXT NOT NULL,
  author_id   INTEGER REFERENCES authors(id),
  status      TEXT NOT NULL DEFAULT 'ongoing',
  description TEXT,
  cover_url   TEXT,
  story_url   TEXT,
  created_at  INTEGER DEFAULT (unixepoch())
);

CREATE TABLE IF NOT EXISTS story_categories (
  story_id    INTEGER REFERENCES stories(id),
  category_id INTEGER REFERENCES categories(id),
  PRIMARY KEY (story_id, category_id)
);

CREATE TABLE IF NOT EXISTS chapters (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  story_id         INTEGER NOT NULL REFERENCES stories(id),
  slug             TEXT NOT NULL,
  title            TEXT NOT NULL,
  order_num        INTEGER NOT NULL,
  r2_key           TEXT NOT NULL,
  chapter_url      TEXT,
  next_chapter_url TEXT,
  UNIQUE (story_id, slug)
);

CREATE INDEX IF NOT EXISTS idx_chapters_story ON chapters(story_id, order_num);
