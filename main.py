#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
from models import PostGroup, AnalyzedPost
from scraper import scrape_channel
from grouper import group_posts
from analyzer import analyze_posts
from reporter import generate_analyzed_report, generate_raw_report
from storage import (
    load_raw_posts,
    save_raw_posts,
    load_analyzed_posts,
    save_analyzed_posts,
    get_last_scraped_post_id,
    merge_raw_posts,
)


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Аналіз Telegram-каналу Analityka_Kush"
    )
    parser.add_argument(
        "--mode",
        choices=["full", "update", "report"],
        default="full",
        help="full: скрапити за останні N днів; "
             "update: тільки нові пости; "
             "report: згенерувати звіт з наявних даних",
    )
    parser.add_argument(
        "--days", type=int, default=config.LOOKBACK_DAYS,
        help="Кількість днів для скрапінгу (режим full)",
    )
    parser.add_argument(
        "--channel", default=config.CHANNEL,
        help="Назва каналу (без @)",
    )
    parser.add_argument(
        "--output", default=str(config.OUTPUT_DIR),
        help="Директорія для результатів",
    )
    parser.add_argument(
        "--skip-analysis", action="store_true",
        help="Тільки скрапити, без аналізу",
    )
    parser.add_argument(
        "--import-analysis",
        help="Імпортувати JSON з аналізом (з Claude Chat)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="Детальний вивід",
    )
    args = parser.parse_args()

    setup_logging(args.verbose)
    logger = logging.getLogger("main")
    output_dir = Path(args.output)
    raw_path = output_dir / "posts_raw.json"
    analyzed_path = output_dir / "posts_analyzed.json"

    if args.import_analysis:
        logger.info("Importing analysis from %s", args.import_analysis)
        import_path = Path(args.import_analysis)
        if not import_path.exists():
            print(f"Файл не знайдено: {import_path}")
            sys.exit(1)

        analysis_data = json.loads(import_path.read_text(encoding="utf-8"))
        raw_posts = load_raw_posts(raw_path)
        groups = group_posts(raw_posts)
        group_map = {g.group_id: g for g in groups}

        analyzed: list[AnalyzedPost] = []
        for item in analysis_data:
            gid = item.get("group_id", "")
            group = group_map.get(gid)
            if not group:
                logger.warning("Group %s not found in raw posts, skipping", gid)
                continue
            analyzed.append(AnalyzedPost(
                group=group,
                title=item.get("title", ""),
                topic=item.get("topic", "Інше"),
                summary=item.get("summary", ""),
                retelling=item.get("retelling", ""),
                external_resources=item.get("external_resources", []),
            ))

        save_analyzed_posts(analyzed, analyzed_path)
        report_path = generate_analyzed_report(analyzed, output_dir)
        print(f"\nЗвіт збережено: {report_path}")
        return

    if args.mode == "report":
        analyzed = load_analyzed_posts(analyzed_path)
        if analyzed:
            report_path = generate_analyzed_report(analyzed, output_dir)
            print(f"\nЗвіт збережено: {report_path}")
        else:
            raw_posts = load_raw_posts(raw_path)
            if raw_posts:
                groups = group_posts(raw_posts)
                report_path = generate_raw_report(groups, output_dir)
                print(f"\nЗвіт (без аналізу) збережено: {report_path}")
            else:
                print("Немає даних. Спочатку запустіть: python main.py --mode full")
        return

    if args.mode == "full":
        since = datetime.now(timezone.utc) - timedelta(days=args.days)
        since_date = since.strftime("%Y-%m-%dT%H:%M:%S+00:00")
        logger.info("Full scrape: last %d days (since %s)", args.days, since_date)
    else:
        existing_posts = load_raw_posts(raw_path)
        if existing_posts:
            last_date = max(p.date for p in existing_posts if p.date)
            since_date = last_date
            logger.info("Update mode: scraping since %s", since_date)
        else:
            since = datetime.now(timezone.utc) - timedelta(days=args.days)
            since_date = since.strftime("%Y-%m-%dT%H:%M:%S+00:00")
            logger.info("No existing data, falling back to full scrape")

    posts = scrape_channel(args.channel, since_date)
    if not posts:
        print("Жодного поста не знайдено.")
        return

    existing_raw = load_raw_posts(raw_path) if args.mode == "update" else []
    all_posts = merge_raw_posts(existing_raw, posts)
    save_raw_posts(all_posts, raw_path)
    print(f"Скрапнуто {len(posts)} нових постів (всього: {len(all_posts)})")

    groups = group_posts(all_posts)
    print(f"Згруповано в {len(groups)} груп")

    if args.skip_analysis:
        report_path = generate_raw_report(groups, output_dir)
        print(f"\nЗвіт (без аналізу) збережено: {report_path}")
        return

    existing_analyzed = load_analyzed_posts(analyzed_path)
    analyzed = analyze_posts(groups, existing_analyzed, output_dir)

    if analyzed:
        save_analyzed_posts(analyzed, analyzed_path)
        report_path = generate_analyzed_report(analyzed, output_dir)
        print(f"\nЗвіт збережено: {report_path}")
    else:
        report_path = generate_raw_report(groups, output_dir)
        print(f"\nЗвіт (без аналізу) збережено: {report_path}")


if __name__ == "__main__":
    main()
