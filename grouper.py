from __future__ import annotations

import logging
from dateutil.parser import isoparse

from models import RawPost, PostGroup

logger = logging.getLogger(__name__)


def _minutes_apart(a: RawPost, b: RawPost) -> float:
    if not a.date or not b.date:
        return 999
    try:
        dt_a = isoparse(a.date)
        dt_b = isoparse(b.date)
        return abs((dt_b - dt_a).total_seconds()) / 60
    except (ValueError, TypeError):
        return 999


def _should_group(prev: RawPost, curr: RawPost) -> bool:
    if prev.is_forwarded or curr.is_forwarded:
        return False
    id_gap = curr.post_id - prev.post_id
    if id_gap < 1 or id_gap > 2:
        return False
    if _minutes_apart(prev, curr) > 5:
        return False
    return True


def _merge_group(posts: list[RawPost]) -> PostGroup:
    first = posts[0]
    combined_text = "\n\n".join(p.text_plain for p in posts if p.text_plain)
    combined_html = "\n".join(p.text_html for p in posts if p.text_html)

    all_images: list[str] = []
    all_links: list[str] = []
    for p in posts:
        all_images.extend(p.images)
        all_links.extend(p.external_links)

    return PostGroup(
        group_id=f"g_{first.post_id}",
        posts=posts,
        combined_text=combined_text,
        combined_html=combined_html,
        all_images=list(dict.fromkeys(all_images)),
        all_links=list(dict.fromkeys(all_links)),
        date=first.date,
        url=first.url,
    )


def group_posts(posts: list[RawPost]) -> list[PostGroup]:
    if not posts:
        return []

    sorted_posts = sorted(posts, key=lambda p: p.post_id)

    groups: list[list[RawPost]] = [[sorted_posts[0]]]

    for post in sorted_posts[1:]:
        prev = groups[-1][-1]
        if _should_group(prev, post):
            groups[-1].append(post)
        else:
            groups.append([post])

    result = [_merge_group(g) for g in groups]
    logger.info("Grouped %d posts into %d groups", len(posts), len(result))
    return result
