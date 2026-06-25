#!/usr/bin/env python3
"""
Upload crawled story data to Cloudflare D1 (metadata) + R2 (content).

Usage:
  python upload_to_cloudflare.py [--story SLUG] [--dry-run]

Environment variables required:
  CF_ACCOUNT_ID     - Cloudflare account ID
  CF_R2_BUCKET      - R2 bucket name
  CF_R2_ACCESS_KEY  - R2 access key ID
  CF_R2_SECRET_KEY  - R2 secret access key

D1 uses wrangler CLI (already authenticated via `wrangler login`).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import boto3
from botocore.config import Config
from dotenv import load_dotenv

load_dotenv()

OUTPUT_DIR = Path(__file__).parent / "output"
D1_DATABASE = "truyen-db"


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    return text


def escape_sql_string(value: str) -> str:
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


class WranglerD1:
    def __init__(self, database: str):
        self.database = database

    def execute_sql_file(self, sql_path: str):
        result = subprocess.run(
            ["wrangler", "d1", "execute", self.database, "--remote", f"--file={sql_path}"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"wrangler d1 execute failed:\n{result.stderr}")
        return result.stdout

    def execute_batch(self, statements: list[str]):
        sql = ";\n".join(s for s in statements if s.strip()) + ";"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".sql", delete=False, encoding="utf-8") as f:
            f.write(sql)
            tmp_path = f.name
        try:
            self.execute_sql_file(tmp_path)
        finally:
            os.unlink(tmp_path)

    def query_one(self, sql: str) -> dict | None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".sql", delete=False, encoding="utf-8") as f:
            f.write(sql)
            tmp_path = f.name
        try:
            result = subprocess.run(
                ["wrangler", "d1", "execute", self.database, "--remote", "--json", f"--file={tmp_path}"],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                raise RuntimeError(f"wrangler d1 query failed:\n{result.stderr}")
            data = json.loads(result.stdout)
            results = data[0].get("results", [])
            return results[0] if results else None
        finally:
            os.unlink(tmp_path)


class R2Client:
    def __init__(self, account_id: str, access_key: str, secret_key: str, bucket: str):
        self.bucket = bucket
        self.s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(signature_version="s3v4"),
            region_name="auto",
        )

    def put(self, key: str, content: str) -> None:
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=content.encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )


def parse_chapter_order(slug: str) -> int:
    m = re.search(r"(\d+)", slug)
    return int(m.group(1)) if m else 0


def upload_story(story_slug: str, d1: WranglerD1, r2: R2Client, dry_run: bool):
    story_dir = OUTPUT_DIR / story_slug
    index_file = story_dir / "index.json"

    if not index_file.exists():
        print(f"  SKIP: no index.json in {story_dir}")
        return

    meta = json.loads(index_file.read_text(encoding="utf-8"))
    print(f"\nProcessing: {meta['title']} ({story_slug})")

    author_name = meta["author"]
    author_slug = slugify(author_name)
    categories = meta.get("categories", [])

    chapter_files = sorted(
        [f for f in story_dir.glob("chuong-*.json")],
        key=lambda f: parse_chapter_order(f.stem),
    )
    print(f"  Found {len(chapter_files)} chapters")

    if dry_run:
        print(f"  [D1] INSERT author: {author_name}")
        for cat in categories:
            print(f"  [D1] INSERT category: {cat}")
        print(f"  [D1] INSERT story: {meta['title']}")
        for cf in chapter_files:
            print(f"  [R2] PUT chapters/{story_slug}/{cf.stem}")
            print(f"  [D1] INSERT chapter: {cf.stem}")
        return

    # --- Build D1 SQL batch (metadata, no content) ---
    statements = []

    statements.append(
        f"INSERT INTO authors (name, slug) VALUES ({escape_sql_string(author_name)}, {escape_sql_string(author_slug)}) ON CONFLICT(name) DO NOTHING"
    )

    for cat_name in categories:
        cat_slug = slugify(cat_name)
        statements.append(
            f"INSERT INTO categories (name, slug) VALUES ({escape_sql_string(cat_name)}, {escape_sql_string(cat_slug)}) ON CONFLICT(name) DO NOTHING"
        )

    statements.append(
        f"""INSERT INTO stories (slug, title, author_id, status, description, cover_url, story_url)
        VALUES (
          {escape_sql_string(story_slug)},
          {escape_sql_string(meta['title'])},
          (SELECT id FROM authors WHERE slug = {escape_sql_string(author_slug)}),
          {escape_sql_string(meta.get('status', 'ongoing').lower())},
          {escape_sql_string(meta.get('description'))},
          {escape_sql_string(meta.get('cover_url'))},
          {escape_sql_string(meta.get('story_url'))}
        )
        ON CONFLICT(slug) DO UPDATE SET
          title=excluded.title,
          author_id=excluded.author_id,
          status=excluded.status,
          description=excluded.description,
          cover_url=excluded.cover_url,
          story_url=excluded.story_url"""
    )

    for cat_name in categories:
        cat_slug = slugify(cat_name)
        statements.append(
            f"""INSERT INTO story_categories (story_id, category_id)
            VALUES (
              (SELECT id FROM stories WHERE slug = {escape_sql_string(story_slug)}),
              (SELECT id FROM categories WHERE slug = {escape_sql_string(cat_slug)})
            )
            ON CONFLICT DO NOTHING"""
        )

    for chapter_file in chapter_files:
        chapter_slug = chapter_file.stem
        chapter_data = json.loads(chapter_file.read_text(encoding="utf-8"))
        r2_key = f"chapters/{story_slug}/{chapter_slug}"
        order_num = parse_chapter_order(chapter_slug)
        chapter_title = chapter_data.get("chapter_title", chapter_slug)
        chapter_url = chapter_data.get("chapter_url")
        next_chapter_url = chapter_data.get("next_chapter_url")

        statements.append(
            f"""INSERT INTO chapters (story_id, slug, title, order_num, r2_key, chapter_url, next_chapter_url)
            VALUES (
              (SELECT id FROM stories WHERE slug = {escape_sql_string(story_slug)}),
              {escape_sql_string(chapter_slug)},
              {escape_sql_string(chapter_title)},
              {order_num},
              {escape_sql_string(r2_key)},
              {escape_sql_string(chapter_url)},
              {escape_sql_string(next_chapter_url)}
            )
            ON CONFLICT(story_id, slug) DO UPDATE SET
              title=excluded.title,
              order_num=excluded.order_num,
              r2_key=excluded.r2_key,
              chapter_url=excluded.chapter_url,
              next_chapter_url=excluded.next_chapter_url"""
        )

    print(f"  Inserting metadata into D1 ({len(statements)} statements)...")
    # wrangler has a limit per file, batch in chunks of 100
    chunk_size = 100
    for i in range(0, len(statements), chunk_size):
        chunk = statements[i : i + chunk_size]
        d1.execute_batch(chunk)
        print(f"  D1 batch {i // chunk_size + 1}/{(len(statements) - 1) // chunk_size + 1} done")

    # --- Upload chapter content to R2 ---
    print(f"  Uploading content to R2...")
    for idx, chapter_file in enumerate(chapter_files, 1):
        chapter_slug = chapter_file.stem
        chapter_data = json.loads(chapter_file.read_text(encoding="utf-8"))
        r2_key = f"chapters/{story_slug}/{chapter_slug}"
        r2.put(r2_key, chapter_data.get("content", ""))
        if idx % 50 == 0 or idx == len(chapter_files):
            print(f"  R2: {idx}/{len(chapter_files)} chapters uploaded")

    print(f"  Done: {meta['title']}")


def main():
    parser = argparse.ArgumentParser(description="Upload crawled stories to Cloudflare D1 + R2")
    parser.add_argument("--story", help="Upload only this story slug (default: all)")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without uploading")
    parser.add_argument("--list", action="store_true", help="List available stories in output/")
    args = parser.parse_args()

    if args.list:
        stories = sorted(OUTPUT_DIR.iterdir())
        print("Available stories:")
        for s in stories:
            if s.is_dir():
                index = s / "index.json"
                if index.exists():
                    meta = json.loads(index.read_text(encoding="utf-8"))
                    chapters = len(list(s.glob("chuong-*.json")))
                    print(f"  {s.name:<60} {meta['title']} ({chapters} chương)")
        sys.exit(0)

    required_env = ["CF_ACCOUNT_ID", "CF_R2_BUCKET", "CF_R2_ACCESS_KEY", "CF_R2_SECRET_KEY"]
    missing = [k for k in required_env if not os.environ.get(k)]
    if missing:
        print(f"Missing environment variables: {', '.join(missing)}")
        sys.exit(1)

    d1 = WranglerD1(D1_DATABASE)
    r2 = R2Client(
        account_id=os.environ["CF_ACCOUNT_ID"],
        access_key=os.environ["CF_R2_ACCESS_KEY"],
        secret_key=os.environ["CF_R2_SECRET_KEY"],
        bucket=os.environ["CF_R2_BUCKET"],
    )

    if args.story:
        slugs = [args.story]
    else:
        slugs = [d.name for d in OUTPUT_DIR.iterdir() if d.is_dir()]

    if args.dry_run:
        print("=== DRY RUN (no actual uploads) ===")

    for slug in slugs:
        upload_story(slug, d1, r2, dry_run=args.dry_run)

    print("\nAll done.")


if __name__ == "__main__":
    main()
