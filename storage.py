from __future__ import annotations

import json
import logging
from pathlib import Path

from models import RawPost, AnalyzedPost

logger = logging.getLogger(__name__)


def _ensure_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def load_raw_posts(path: Path) -> list[RawPost]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [RawPost.from_dict(d) for d in data]


def save_raw_posts(posts: list[RawPost], path: Path) -> None:
    _ensure_dir(path)
    data = [p.to_dict() for p in posts]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Saved %d raw posts to %s", len(posts), path)


def load_analyzed_posts(path: Path) -> list[AnalyzedPost]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [AnalyzedPost.from_dict(d) for d in data]


def save_analyzed_posts(posts: list[AnalyzedPost], path: Path) -> None:
    _ensure_dir(path)
    data = [p.to_dict() for p in posts]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Saved %d analyzed posts to %s", len(posts), path)


def get_last_scraped_post_id(path: Path) -> int | None:
    posts = load_raw_posts(path)
    if not posts:
        return None
    return max(p.post_id for p in posts)


def merge_raw_posts(existing: list[RawPost], new: list[RawPost]) -> list[RawPost]:
    by_id = {p.post_id: p for p in existing}
    for p in new:
        by_id[p.post_id] = p
    return sorted(by_id.values(), key=lambda p: p.post_id)
