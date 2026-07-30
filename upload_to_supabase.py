#!/usr/bin/env python3
"""
Upload crawled story data to Supabase (metadata) + Cloudflare R2 (content).

Usage:
  python upload_to_supabase.py [--story SLUG] [--dry-run] [--list]

Environment variables required:
  SUPABASE_URL              - e.g. https://xxxx.supabase.co
  SUPABASE_SERVICE_ROLE_KEY - service role key (bypasses RLS)
  CF_ACCOUNT_ID             - Cloudflare account ID
  CF_R2_BUCKET              - R2 bucket name
  CF_R2_ACCESS_KEY          - R2 access key ID
  CF_R2_SECRET_KEY          - R2 secret access key
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import boto3
from botocore.config import Config
from dotenv import load_dotenv
from supabase import create_client, Client
from unidecode import unidecode

load_dotenv()

OUTPUT_DIR = Path(__file__).parent / "output"


# ── Pure helpers ──────────────────────────────────────────────────────────────

def slugify_vi(text: str) -> str:
    """Vietnamese text → ASCII slug. 'Ngôn Tình' → 'ngon-tinh'."""
    text = unidecode(text).lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text


def map_status(raw: str | None) -> str:
    if raw and raw.strip().lower() == "full":
        return "completed"
    return "ongoing"


def chapter_number_from_stem(stem: str) -> int:
    """'chuong-10' → 10"""
    m = re.search(r"(\d+)", stem)
    if not m:
        raise ValueError(f"Cannot extract chapter number from: {stem!r}")
    return int(m.group(1))


def word_count(content: str) -> int:
    return len(content.split()) if content.strip() else 0


# ── Supabase uploader ─────────────────────────────────────────────────────────

class SupabaseUploader:
    def __init__(self, url: str, service_key: str):
        self.client: Client = create_client(url, service_key)
        self._genre_cache: dict[str, dict] = {}
        self._load_genres()

    def _load_genres(self) -> None:
        res = self.client.table("genres").select("id, name, slug").execute()
        for g in res.data or []:
            self._genre_cache[g["slug"]] = g
        print(f"  Loaded {len(self._genre_cache)} genres from Supabase")

    def _ensure_genre(self, name: str) -> str:
        slug = slugify_vi(name)
        if slug in self._genre_cache:
            return self._genre_cache[slug]["id"]

        res = (
            self.client.table("genres")
            .upsert({"name": name, "slug": slug, "color": "#6B7280"}, on_conflict="slug")
            .execute()
        )
        genre = res.data[0]
        self._genre_cache[slug] = genre
        print(f"    [genres] Created: {name} ({slug})")
        return genre["id"]

    def resolve_genre_ids(self, categories: list[str]) -> list[str]:
        return [self._ensure_genre(cat) for cat in categories]

    def upsert_story(self, meta: dict) -> str:
        """Upsert story by (title, author). Returns story UUID."""
        res = (
            self.client.table("stories")
            .select("id")
            .eq("title", meta["title"])
            .eq("author", meta["author"])
            .limit(1)
            .execute()
        )
        payload = {
            "title": meta["title"],
            "author": meta["author"],
            "cover_url": meta.get("cover_url"),
            "description": meta.get("description"),
            "status": map_status(meta.get("status")),
        }
        existing = res.data[0] if res.data else None
        if existing:
            story_id = existing["id"]
            self.client.table("stories").update(payload).eq("id", story_id).execute()
            print(f"  [stories] Updated: {meta['title']}")
        else:
            ins = self.client.table("stories").insert(payload).execute()
            story_id = ins.data[0]["id"]
            print(f"  [stories] Inserted: {meta['title']} → {story_id}")
        return story_id

    def upsert_story_genres(self, story_id: str, genre_ids: list[str]) -> None:
        rows = [{"story_id": story_id, "genre_id": gid} for gid in genre_ids]
        if rows:
            self.client.table("story_genres").upsert(
                rows, on_conflict="story_id,genre_id"
            ).execute()

    def upsert_chapter(
        self,
        story_id: str,
        number: int,
        title: str,
        r2_key: str,
        content: str,
    ) -> None:
        self.client.table("chapters").upsert(
            {
                "story_id": story_id,
                "number": number,
                "title": title,
                "content_r2_key": r2_key,
                "word_count": word_count(content),
            },
            on_conflict="story_id,number",
        ).execute()

    def update_total_chapters(self, story_id: str, total: int) -> None:
        self.client.table("stories").update({"total_chapters": total}).eq("id", story_id).execute()


# ── R2 client ─────────────────────────────────────────────────────────────────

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

    def build_chapter_key(self, story_id: str, number: int) -> str:
        """Matches BE-TRUYEN StorageService.buildChapterKey(storyId, number)."""
        return f"chapters/{story_id}/{number}.txt"


# ── Upload logic ──────────────────────────────────────────────────────────────

def upload_story(
    story_slug: str,
    uploader: SupabaseUploader,
    r2: R2Client,
    dry_run: bool,
) -> None:
    story_dir = OUTPUT_DIR / story_slug
    index_file = story_dir / "index.json"

    if not index_file.exists():
        print(f"  SKIP: no index.json in {story_dir}")
        return

    meta = json.loads(index_file.read_text(encoding="utf-8"))
    print(f"\nProcessing: {meta['title']} ({story_slug})")

    chapter_files = sorted(
        story_dir.glob("chuong-*.json"),
        key=lambda f: chapter_number_from_stem(f.stem),
    )
    print(f"  Found {len(chapter_files)} chapters")

    if dry_run:
        print(f"  [Supabase] UPSERT story: {meta['title']} by {meta['author']}")
        for cat in meta.get("categories", []):
            print(f"  [Supabase] RESOLVE genre: {cat} → {slugify_vi(cat)}")
        for cf in chapter_files:
            n = chapter_number_from_stem(cf.stem)
            print(f"  [R2] PUT chapters/<story_uuid>/{n}.txt")
            print(f"  [Supabase] UPSERT chapter #{n}")
        return

    # 1. Upsert story → get UUID
    story_id = uploader.upsert_story(meta)

    # 2. Resolve genres + link
    genre_ids = uploader.resolve_genre_ids(meta.get("categories", []))
    uploader.upsert_story_genres(story_id, genre_ids)
    print(f"  Linked {len(genre_ids)} genres")

    # 3. Upload each chapter: R2 content + Supabase metadata
    total = len(chapter_files)
    for idx, chapter_file in enumerate(chapter_files, 1):
        chapter_data = json.loads(chapter_file.read_text(encoding="utf-8"))
        number = chapter_number_from_stem(chapter_file.stem)
        content = chapter_data.get("content", "")
        title = chapter_data.get("chapter_title", chapter_file.stem)

        r2_key = r2.build_chapter_key(story_id, number)
        r2.put(r2_key, content)
        uploader.upsert_chapter(story_id, number, title, r2_key, content)

        if idx % 20 == 0 or idx == total:
            print(f"  {idx}/{total} chapters uploaded")

    # 4. Update total_chapters
    uploader.update_total_chapters(story_id, total)
    print(f"  Done: {meta['title']} ({total} chapters)")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Upload crawled stories to Supabase + R2")
    parser.add_argument("--story", help="Upload only this story slug")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without uploading")
    parser.add_argument("--list", action="store_true", help="List available stories in output/")
    args = parser.parse_args()

    if args.list:
        for d in sorted(OUTPUT_DIR.iterdir()):
            if d.is_dir() and (d / "index.json").exists():
                meta = json.loads((d / "index.json").read_text(encoding="utf-8"))
                n = len(list(d.glob("chuong-*.json")))
                print(f"  {d.name:<60} {meta['title']} ({n} chương)")
        sys.exit(0)

    required_env = [
        "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
        "CF_ACCOUNT_ID", "CF_R2_BUCKET", "CF_R2_ACCESS_KEY", "CF_R2_SECRET_KEY",
    ]
    missing = [k for k in required_env if not os.environ.get(k)]
    if missing:
        print(f"Missing env vars: {', '.join(missing)}")
        sys.exit(1)

    uploader = SupabaseUploader(
        url=os.environ["SUPABASE_URL"],
        service_key=os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )
    r2 = R2Client(
        account_id=os.environ["CF_ACCOUNT_ID"],
        access_key=os.environ["CF_R2_ACCESS_KEY"],
        secret_key=os.environ["CF_R2_SECRET_KEY"],
        bucket=os.environ["CF_R2_BUCKET"],
    )

    slugs = [args.story] if args.story else [
        d.name for d in sorted(OUTPUT_DIR.iterdir()) if d.is_dir()
    ]

    if args.dry_run:
        print("=== DRY RUN ===")

    for slug in slugs:
        upload_story(slug, uploader, r2, dry_run=args.dry_run)

    print("\nAll done.")


if __name__ == "__main__":
    main()
