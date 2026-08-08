from __future__ import annotations

import re
import time
import logging

import requests
from bs4 import BeautifulSoup
from dateutil.parser import isoparse

import config
from models import RawPost

logger = logging.getLogger(__name__)


def _headers() -> dict[str, str]:
    return {
        "User-Agent": config.USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "uk-UA,uk;q=0.9,en;q=0.5",
    }


def _fetch_page(url: str) -> str:
    for attempt in range(config.MAX_RETRIES):
        try:
            resp = requests.get(url, headers=_headers(), timeout=15)
            if resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", 30))
                logger.warning("Rate limited, waiting %ds", wait)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as e:
            if attempt < config.MAX_RETRIES - 1:
                delay = 2 ** (attempt + 1)
                logger.warning("Request failed (%s), retrying in %ds", e, delay)
                time.sleep(delay)
            else:
                raise
    return ""


def _extract_image_url(style: str) -> str | None:
    m = re.search(r"background-image:\s*url\(['\"]?(.*?)['\"]?\)", style)
    return m.group(1) if m else None


def _parse_messages(html: str, channel: str) -> list[RawPost]:
    soup = BeautifulSoup(html, "lxml")
    posts: list[RawPost] = []

    for msg in soup.select(".tgme_widget_message"):
        data_post = msg.get("data-post", "")
        if "/" not in data_post:
            continue
        post_id = int(data_post.split("/")[-1])

        time_el = msg.select_one(".tgme_widget_message_date time")
        date_str = time_el["datetime"] if time_el and time_el.has_attr("datetime") else ""

        text_el = msg.select_one(".tgme_widget_message_text")
        text_html = str(text_el) if text_el else ""
        text_plain = text_el.get_text(separator="\n").strip() if text_el else ""

        images: list[str] = []
        for photo in msg.select(".tgme_widget_message_photo_wrap"):
            style = photo.get("style", "")
            img_url = _extract_image_url(style)
            if img_url:
                images.append(img_url)

        external_links: list[str] = []
        if text_el:
            for a in text_el.select("a[href]"):
                href = a["href"]
                if "t.me" not in href and href.startswith("http"):
                    external_links.append(href)

        fwd = msg.select_one(".tgme_widget_message_forwarded_from")
        is_forwarded = fwd is not None
        forwarded_from = None
        if fwd:
            fwd_link = fwd.select_one("a[href]")
            forwarded_from = fwd_link["href"] if fwd_link else None

        views_el = msg.select_one(".tgme_widget_message_views")
        views = views_el.get_text(strip=True) if views_el else None

        posts.append(RawPost(
            post_id=post_id,
            channel=channel,
            url=f"https://t.me/{channel}/{post_id}",
            date=date_str,
            text_html=text_html,
            text_plain=text_plain,
            images=images,
            external_links=external_links,
            is_forwarded=is_forwarded,
            forwarded_from=forwarded_from,
            views=views,
        ))

    return posts


def scrape_channel(channel: str | None = None, since_date: str | None = None) -> list[RawPost]:
    channel = channel or config.CHANNEL
    base_url = f"https://t.me/s/{channel}"

    all_posts: list[RawPost] = []
    url = base_url
    seen_ids: set[int] = set()
    page = 0
    max_pages = 200

    logger.info("Scraping channel %s since %s", channel, since_date or "all time")

    while page < max_pages:
        page += 1
        logger.info("Fetching page %d: %s", page, url)

        html = _fetch_page(url)
        if not html:
            break

        posts = _parse_messages(html, channel)
        if not posts:
            logger.info("No more posts found, stopping")
            break

        new_posts = [p for p in posts if p.post_id not in seen_ids]
        if not new_posts:
            logger.info("No new posts on this page, stopping")
            break

        for p in new_posts:
            seen_ids.add(p.post_id)
        all_posts.extend(new_posts)

        if since_date:
            oldest = min(new_posts, key=lambda p: p.date)
            if oldest.date and oldest.date < since_date:
                logger.info("Reached target date, stopping")
                break

        lowest_id = min(p.post_id for p in new_posts)
        url = f"{base_url}?before={lowest_id}"

        time.sleep(config.REQUEST_DELAY)

    if since_date:
        all_posts = [p for p in all_posts if not p.date or p.date >= since_date]

    all_posts.sort(key=lambda p: p.post_id)
    logger.info("Scraped %d posts total", len(all_posts))
    return all_posts
