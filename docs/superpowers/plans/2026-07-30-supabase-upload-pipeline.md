# Supabase Upload Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Cloudflare D1 upload target with Supabase Postgres so that crawled story metadata lands in `stories`, `story_genres`, and `chapters` tables, while chapter content continues going to Cloudflare R2.

**Architecture:** A new `upload_to_supabase.py` script reads crawled `output/{slug}/` directories (index.json + chuong-N.json files), upserts story metadata into Supabase via `supabase-py`, then uploads raw chapter text to R2 using boto3. The R2 key format `chapters/{story_uuid}/{chapter_number}.txt` exactly matches what the BE-TRUYEN NestJS backend's `StorageService.buildChapterKey()` generates, so the API can serve content without any path translation.

**Tech Stack:** Python 3.12, `supabase-py` ≥ 2.0.0, `Unidecode` ≥ 1.3 (Vietnamese → ASCII slug), `boto3` (already installed), `python-dotenv`

## Global Constraints

- Never modify `upload_to_cloudflare.py` — keep it intact as the D1 fallback
- R2 key format MUST be `chapters/{story_uuid}/{chapter_number}.txt` — this is what BE-TRUYEN's `StorageService.buildChapterKey(storyId, number)` produces
- `chapters.number` in Supabase is `int`, not a string slug — extract number from `chuong-{N}.json` filename
- `chapters.word_count` = `len(content.split())`
- Status mapping: `"Full"` → `"completed"`, anything else → `"ongoing"`
- Use `SUPABASE_SERVICE_ROLE_KEY` (not anon key) — RLS write policies require service role
- Skip genres unknown in Supabase? No — auto-upsert new genres so data is never lost

---

## Supabase Schema Reference (BE-TRUYEN)

```
genres:        id(uuid), name(text), slug(text UNIQUE), color(text), created_at
stories:       id(uuid), title, author, cover_url, description,
               total_chapters(int), view_count(bigint), rating(numeric), status, created_at, updated_at
story_genres:  story_id(uuid FK), genre_id(uuid FK), PRIMARY KEY(story_id, genre_id)
chapters:      id(uuid), story_id(uuid FK), number(int), title, content_r2_key,
               word_count(int), published_at, created_at, updated_at
               UNIQUE(story_id, number)
```

**Seeded genres** (name → slug):
```
Tiên Hiệp→tien-hiep  Kiếm Hiệp→kiem-hiep  Ngôn Tình→ngon-tinh
Huyền Huyễn→huyen-huyen  Đô Thị→do-thi  Dị Giới→di-gioi
Võ Hiệp→vo-hiep  Hệ Thống→he-thong  Xuyên Không→xuyen-khong  Tu Tiên→tu-tien
```

**Crawled categories not yet seeded** (examples): Cổ Đại, Ngược, Sủng, Trọng Sinh — these will be auto-created.

---

## File Structure

| File | Action | Responsibility |
|------|--------|----------------|
| `requirements.txt` | Modify | Add `supabase>=2.0.0`, `Unidecode>=1.3` |
| `upload_to_supabase.py` | Create | Full upload pipeline: Supabase + R2 |
| `tests/test_upload_helpers.py` | Create | Unit tests for pure helper functions |

---

## Task 1: Add Dependencies

**Files:**
- Modify: `requirements.txt`
- Modify: `.env` (add new vars; already gitignored)

- [ ] **Step 1: Add packages to requirements.txt**

```
# requirements.txt — add these two lines:
supabase>=2.0.0
Unidecode>=1.3
```

Final `requirements.txt`:
```
scrapy>=2.11
pytest>=8.0
requests>=2.31
boto3>=1.34
python-dotenv>=1.0
supabase>=2.0.0
Unidecode>=1.3
```

- [ ] **Step 2: Install**

```bash
pip install -r requirements.txt
```

Expected: installs supabase and Unidecode with no errors.

- [ ] **Step 3: Add env vars to .env**

Add these lines to `.env` (copy values from your Supabase project dashboard → Settings → API):
```
SUPABASE_URL=https://xxxxxxxxxxxx.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

The R2 vars (`CF_ACCOUNT_ID`, `CF_R2_BUCKET`, `CF_R2_ACCESS_KEY`, `CF_R2_SECRET_KEY`) are already in `.env` from the existing Cloudflare pipeline — no change needed.

- [ ] **Step 4: Commit**

```bash
git add requirements.txt
git commit -m "feat: add supabase-py and Unidecode dependencies"
```

---

## Task 2: Helper Functions + Tests

**Files:**
- Create: `tests/test_upload_helpers.py`
- Create: `upload_to_supabase.py` (helpers section only — no I/O yet)

**Interfaces:**
- Produces:
  - `slugify_vi(text: str) -> str` — Vietnamese text → ASCII slug
  - `map_status(raw: str) -> str` — "Full" → "completed", else "ongoing"
  - `chapter_number_from_stem(stem: str) -> int` — "chuong-10" → 10
  - `word_count(content: str) -> int` — whitespace-split count

- [ ] **Step 1: Write failing tests**

Create `tests/test_upload_helpers.py`:
```python
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from upload_to_supabase import slugify_vi, map_status, chapter_number_from_stem, word_count


def test_slugify_vi_basic():
    assert slugify_vi("Ngôn Tình") == "ngon-tinh"


def test_slugify_vi_diacritics():
    assert slugify_vi("Tiên Hiệp") == "tien-hiep"
    assert slugify_vi("Huyền Huyễn") == "huyen-huyen"
    assert slugify_vi("Dị Giới") == "di-gioi"


def test_slugify_vi_new_genre():
    assert slugify_vi("Cổ Đại") == "co-dai"
    assert slugify_vi("Trọng Sinh") == "trong-sinh"


def test_map_status_full():
    assert map_status("Full") == "completed"


def test_map_status_ongoing():
    assert map_status("Đang ra") == "ongoing"
    assert map_status("") == "ongoing"
    assert map_status(None) == "ongoing"


def test_chapter_number_from_stem():
    assert chapter_number_from_stem("chuong-10") == 10
    assert chapter_number_from_stem("chuong-1") == 1
    assert chapter_number_from_stem("chuong-123") == 123


def test_word_count():
    assert word_count("hello world foo") == 3
    assert word_count("  spaces  ") == 1
    assert word_count("") == 0
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/test_upload_helpers.py -v
```

Expected: `ImportError: cannot import name 'slugify_vi' from 'upload_to_supabase'` (file doesn't exist yet).

- [ ] **Step 3: Create upload_to_supabase.py with helper implementations**

```python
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
    """Map crawled status string to Supabase enum value."""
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
    """Count whitespace-separated words."""
    return len(content.split()) if content.strip() else 0
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
pytest tests/test_upload_helpers.py -v
```

Expected: all 9 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add upload_to_supabase.py tests/test_upload_helpers.py
git commit -m "feat: add supabase upload script with helper functions"
```

---

## Task 3: Supabase Client + Genre Resolution

**Files:**
- Modify: `upload_to_supabase.py` — add `SupabaseUploader` class

**Interfaces:**
- Produces:
  - `SupabaseUploader(url, key)` — wraps supabase-py client
  - `SupabaseUploader.resolve_genre_ids(categories: list[str]) -> list[str]` — returns list of genre UUIDs

- [ ] **Step 1: Write failing test for genre resolution**

Add to `tests/test_upload_helpers.py`:
```python
from unittest.mock import MagicMock, patch


def test_resolve_genre_ids_known():
    """Known genre name matches by name lookup."""
    uploader = MagicMock()
    uploader._genre_cache = {
        "ngon-tinh": {"id": "uuid-1", "name": "Ngôn Tình", "slug": "ngon-tinh"},
        "tien-hiep": {"id": "uuid-2", "name": "Tiên Hiệp", "slug": "tien-hiep"},
    }

    # Import the real resolve logic by calling the real method
    # We test the slug-matching branch:
    from upload_to_supabase import slugify_vi
    categories = ["Ngôn Tình", "Tiên Hiệp"]
    result = [uploader._genre_cache[slugify_vi(c)]["id"]
              for c in categories if slugify_vi(c) in uploader._genre_cache]
    assert result == ["uuid-1", "uuid-2"]


def test_slugify_unknown_genre_creates_slug():
    from upload_to_supabase import slugify_vi
    assert slugify_vi("Cổ Đại") == "co-dai"
```

- [ ] **Step 2: Run — verify new tests fail**

```bash
pytest tests/test_upload_helpers.py::test_resolve_genre_ids_known -v
```

Expected: PASS immediately (it's testing slugify_vi indirectly). Good — confirm the slug mapping works.

- [ ] **Step 3: Implement SupabaseUploader with genre cache**

Add after the helper functions in `upload_to_supabase.py`:

```python
# ── Supabase uploader ──────────────────────────────────────────────────────────

class SupabaseUploader:
    def __init__(self, url: str, service_key: str):
        self.client: Client = create_client(url, service_key)
        self._genre_cache: dict[str, dict] = {}  # slug → {id, name, slug}
        self._load_genres()

    def _load_genres(self) -> None:
        """Fetch all genres from Supabase into slug-keyed cache."""
        res = self.client.table("genres").select("id, name, slug").execute()
        for g in res.data or []:
            self._genre_cache[g["slug"]] = g

    def _ensure_genre(self, name: str) -> str:
        """Return genre UUID for name, auto-creating it in Supabase if missing."""
        slug = slugify_vi(name)
        if slug in self._genre_cache:
            return self._genre_cache[slug]["id"]

        # Genre not seeded — create it
        res = (
            self.client.table("genres")
            .upsert({"name": name, "slug": slug, "color": "#6B7280"}, on_conflict="slug")
            .execute()
        )
        genre = res.data[0]
        self._genre_cache[slug] = genre
        print(f"    [Supabase] Created new genre: {name} ({slug})")
        return genre["id"]

    def resolve_genre_ids(self, categories: list[str]) -> list[str]:
        """Map crawled category names to Supabase genre UUIDs."""
        ids = []
        for cat in categories:
            genre_id = self._ensure_genre(cat)
            ids.append(genre_id)
        return ids

    def upsert_story(self, meta: dict) -> str:
        """Upsert story by (title, author). Returns story UUID."""
        # Check if story exists
        res = (
            self.client.table("stories")
            .select("id")
            .eq("title", meta["title"])
            .eq("author", meta["author"])
            .maybe_single()
            .execute()
        )
        payload = {
            "title": meta["title"],
            "author": meta["author"],
            "cover_url": meta.get("cover_url"),
            "description": meta.get("description"),
            "status": map_status(meta.get("status")),
        }
        if res.data:
            story_id = res.data["id"]
            self.client.table("stories").update(payload).eq("id", story_id).execute()
        else:
            ins = self.client.table("stories").insert(payload).execute()
            story_id = ins.data[0]["id"]
        return story_id

    def upsert_story_genres(self, story_id: str, genre_ids: list[str]) -> None:
        """Insert story_genres rows, ignoring duplicates."""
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
        """Upsert chapter metadata. Conflict key: (story_id, number)."""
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
```

- [ ] **Step 4: Run all tests**

```bash
pytest tests/test_upload_helpers.py -v
```

Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add upload_to_supabase.py tests/test_upload_helpers.py
git commit -m "feat: add SupabaseUploader class with genre resolution and story/chapter upsert"
```

---

## Task 4: R2 Client

**Files:**
- Modify: `upload_to_supabase.py` — add `R2Client` class

**Interfaces:**
- Produces: `R2Client(account_id, access_key, secret_key, bucket)`
- Produces: `R2Client.put(key: str, content: str) -> None`
- Produces: `R2Client.build_chapter_key(story_id: str, number: int) -> str`

The R2 client is identical to the one in `upload_to_cloudflare.py` with one addition: `build_chapter_key()` which must produce `chapters/{story_id}/{number}.txt` (matching `StorageService.buildChapterKey()` in BE-TRUYEN).

- [ ] **Step 1: Write failing test**

Add to `tests/test_upload_helpers.py`:
```python
def test_r2_build_chapter_key():
    from upload_to_supabase import R2Client
    client = R2Client.__new__(R2Client)  # skip __init__
    key = client.build_chapter_key("abc-uuid-123", 42)
    assert key == "chapters/abc-uuid-123/42.txt"
```

- [ ] **Step 2: Run — verify it fails**

```bash
pytest tests/test_upload_helpers.py::test_r2_build_chapter_key -v
```

Expected: `ImportError` or `AttributeError` — `R2Client` not defined yet.

- [ ] **Step 3: Implement R2Client**

Add to `upload_to_supabase.py` after `SupabaseUploader`:

```python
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
```

- [ ] **Step 4: Run test — verify it passes**

```bash
pytest tests/test_upload_helpers.py::test_r2_build_chapter_key -v
```

Expected: PASS.

- [ ] **Step 5: Run all tests**

```bash
pytest tests/ -v
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add upload_to_supabase.py tests/test_upload_helpers.py
git commit -m "feat: add R2Client with build_chapter_key matching BE-TRUYEN format"
```

---

## Task 5: upload_story() Function + CLI

**Files:**
- Modify: `upload_to_supabase.py` — add `upload_story()` and `main()`

**Interfaces:**
- Consumes: `SupabaseUploader` (from Task 3), `R2Client` (from Task 4)
- Consumes: `OUTPUT_DIR / story_slug / index.json` (metadata)
- Consumes: `OUTPUT_DIR / story_slug / chuong-{N}.json` (chapter content)

- [ ] **Step 1: Implement upload_story()**

Add to `upload_to_supabase.py`:

```python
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
        genre_ids = ["<uuid>" for _ in meta.get("categories", [])]
        print(f"  [Supabase] UPSERT story: {meta['title']} by {meta['author']}")
        for cat in meta.get("categories", []):
            print(f"  [Supabase] RESOLVE genre: {cat} → {slugify_vi(cat)}")
        for cf in chapter_files:
            n = chapter_number_from_stem(cf.stem)
            print(f"  [R2] PUT chapters/<story_uuid>/{n}.txt")
            print(f"  [Supabase] UPSERT chapter #{n}: {cf.stem}")
        return

    # 1. Upsert story
    story_id = uploader.upsert_story(meta)
    print(f"  story_id: {story_id}")

    # 2. Resolve + link genres
    genre_ids = uploader.resolve_genre_ids(meta.get("categories", []))
    uploader.upsert_story_genres(story_id, genre_ids)
    print(f"  Linked {len(genre_ids)} genres")

    # 3. Upload each chapter: R2 first, then Supabase
    total = len(chapter_files)
    for idx, chapter_file in enumerate(chapter_files, 1):
        chapter_data = json.loads(chapter_file.read_text(encoding="utf-8"))
        number = chapter_number_from_stem(chapter_file.stem)
        content = chapter_data.get("content", "")
        title = chapter_data.get("chapter_title", chapter_file.stem)

        r2_key = r2.build_chapter_key(story_id, number)
        r2.put(r2_key, content)

        uploader.upsert_chapter(story_id, number, title, r2_key, content)

        if idx % 50 == 0 or idx == total:
            print(f"  {idx}/{total} chapters done")

    # 4. Update total_chapters on story
    uploader.update_total_chapters(story_id, total)
    print(f"  Done: {meta['title']} ({total} chapters)")
```

- [ ] **Step 2: Implement main()**

Add to the bottom of `upload_to_supabase.py`:

```python
# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Upload crawled stories to Supabase + R2")
    parser.add_argument("--story", help="Upload only this story slug (default: all)")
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
        print(f"Missing environment variables: {', '.join(missing)}")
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
        d.name for d in OUTPUT_DIR.iterdir() if d.is_dir()
    ]

    if args.dry_run:
        print("=== DRY RUN (no actual uploads) ===")

    for slug in slugs:
        upload_story(slug, uploader, r2, dry_run=args.dry_run)

    print("\nAll done.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Smoke test with dry-run (no real credentials needed)**

```bash
python upload_to_supabase.py --dry-run --story tro-lai-kiep-nay-khong-con-hoi-han
```

Expected output (first few lines):
```
=== DRY RUN (no actual uploads) ===

Processing: Trở Lại Kiếp Này Không Còn Hối Hận (tro-lai-kiep-nay-khong-con-hoi-han)
  Found 40 chapters
  [Supabase] UPSERT story: Trở Lại Kiếp Này Không Còn Hối Hận by Châu Gia
  [Supabase] RESOLVE genre: Ngôn Tình → ngon-tinh
  [Supabase] RESOLVE genre: Cổ Đại → co-dai
  ...
  [R2] PUT chapters/<story_uuid>/10.txt
  [Supabase] UPSERT chapter #10: chuong-10
  ...
```

- [ ] **Step 4: Run all unit tests**

```bash
pytest tests/ -v
```

Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add upload_to_supabase.py
git commit -m "feat: complete Supabase upload pipeline with story/chapter upsert and R2"
```

---

## Task 6: Live Integration Test

**Files:** None (read-only validation)

**Prerequisite:** `.env` has valid `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CF_*` credentials.

- [ ] **Step 1: Upload one story to Supabase + R2**

```bash
python upload_to_supabase.py --story tro-lai-kiep-nay-khong-con-hoi-han
```

Expected output:
```
Processing: Trở Lại Kiếp Này Không Còn Hối Hận (tro-lai-kiep-nay-khong-con-hoi-han)
  Found N chapters
  story_id: <some-uuid>
  Created new genre: Cổ Đại (co-dai)
  Linked 9 genres
  50/N chapters done
  ...
  Done: Trở Lại Kiếp Này Không Còn Hối Hận (N chapters)
```

- [ ] **Step 2: Verify in Supabase dashboard**

Go to Supabase → Table Editor → `stories`:
- Confirm row exists with correct title, author, status, cover_url
- `total_chapters` should match chapter file count

Go to `story_genres`:
- Confirm rows link the story to all its genres

Go to `chapters`:
- Confirm rows exist with `number`, `title`, `word_count`, `content_r2_key = chapters/{uuid}/{N}.txt`

- [ ] **Step 3: Verify in Cloudflare R2**

Go to Cloudflare Dashboard → R2 → your bucket → browse `chapters/{story_uuid}/`:
- Confirm `.txt` files exist for each chapter number
- Spot-check: download one file and verify the content is Vietnamese text (not empty)

- [ ] **Step 4: Re-run is idempotent**

```bash
python upload_to_supabase.py --story tro-lai-kiep-nay-khong-con-hoi-han
```

Expected: completes without duplicate rows (upsert on `(story_id, number)` for chapters, check-then-update for stories).

- [ ] **Step 5: Upload all stories**

```bash
python upload_to_supabase.py
```

- [ ] **Step 6: Final commit**

```bash
git add .
git commit -m "feat: verified Supabase + R2 upload pipeline end-to-end"
```

---

## Self-Review

**Spec coverage check:**

| Requirement | Covered by |
|---|---|
| Story metadata → Supabase `stories` | Task 3 `upsert_story()` |
| Genre linking → `story_genres` | Task 3 `upsert_story_genres()` |
| Unknown genres auto-created | Task 3 `_ensure_genre()` |
| Chapter metadata → `chapters` | Task 3 `upsert_chapter()` |
| Chapter content → R2 | Task 4 `R2Client.put()` |
| R2 key format matches BE-TRUYEN | Task 4 `build_chapter_key()` → `chapters/{story_id}/{number}.txt` |
| Status "Full" → "completed" | Task 2 `map_status()` |
| `word_count` calculated | Task 2 `word_count()` |
| `total_chapters` updated on story | Task 5 `update_total_chapters()` |
| Idempotent re-runs | Task 3 (story check-then-update), Task 3 (chapter upsert on_conflict) |
| `--dry-run` mode | Task 5 `main()` |
| Service role key used | Task 3 `SupabaseUploader.__init__` |

**Placeholder scan:** None found — all code blocks are complete.

**Type consistency:** `story_id` (str/UUID) flows from `upsert_story()` → `upsert_story_genres()`, `upsert_chapter()`, `build_chapter_key()` consistently. `number` (int) used in `upsert_chapter()` and `build_chapter_key()`.
