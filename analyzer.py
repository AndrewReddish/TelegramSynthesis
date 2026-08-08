from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import config
from models import PostGroup, AnalyzedPost

logger = logging.getLogger(__name__)

ANALYSIS_PROMPT = """\
Ти аналізуєш пост з українського Telegram-каналу аналітики.
Текст поста наведено нижче (українською).

Дай відповідь УКРАЇНСЬКОЮ мовою у форматі JSON з такими ключами:
- "title": короткий описовий заголовок (5-10 слів)
- "topic": одна з категорій: Економіка, Військове, Дипломатія, Політика, Енергетика, Суспільство, Технології, Інше
- "summary": рівно 2 речення з ключовою сутністю
- "retelling": 2-4 абзаци з основними ідеями, прогнозами, закликами та аналітичними інсайтами. Зберігай суть без редакторських коментарів.
- "external_resources": масив об'єктів {{"url": "...", "description": "..."}} для будь-яких згаданих URL

ТЕКСТ ПОСТА:
{text}

ПОСИЛАННЯ З ПОСТА:
{links}
"""


def _analyze_with_api(groups: list[PostGroup]) -> list[AnalyzedPost]:
    try:
        import anthropic
    except ImportError:
        logger.error("anthropic package not installed. Run: pip install anthropic")
        return []

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    results: list[AnalyzedPost] = []

    for i, group in enumerate(groups):
        logger.info("Analyzing group %d/%d: %s", i + 1, len(groups), group.group_id)

        links_str = "\n".join(group.all_links) if group.all_links else "(немає)"
        prompt = ANALYSIS_PROMPT.format(text=group.combined_text, links=links_str)

        try:
            message = client.messages.create(
                model=config.ANTHROPIC_MODEL,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )

            response_text = message.content[0].text
            response_text = response_text.strip()
            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[1]
                if response_text.endswith("```"):
                    response_text = response_text[:-3]
                response_text = response_text.strip()

            data = json.loads(response_text)
            results.append(AnalyzedPost(
                group=group,
                title=data.get("title", ""),
                topic=data.get("topic", "Інше"),
                summary=data.get("summary", ""),
                retelling=data.get("retelling", ""),
                external_resources=data.get("external_resources", []),
            ))

        except Exception as e:
            logger.error("Failed to analyze group %s: %s", group.group_id, e)
            results.append(AnalyzedPost(
                group=group,
                title="[Помилка аналізу]",
                topic="Інше",
                summary=group.combined_text[:200],
                retelling=group.combined_text,
                external_resources=[{"url": u, "description": ""} for u in group.all_links],
            ))

        if i < len(groups) - 1:
            time.sleep(1)

    return results


def generate_prompt_file(groups: list[PostGroup], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "=" * 60,
        "ПРОМПТ ДЛЯ АНАЛІЗУ ПОСТІВ КАНАЛУ ANALITYKA_KUSH",
        "=" * 60,
        "",
        "Скопіюй весь текст нижче у Claude Chat (claude.ai).",
        "Результат збережи як output/posts_analyzed.json",
        "і перезапусти: python main.py --mode report",
        "",
        "=" * 60,
        "",
        "Проаналізуй наступні пости з українського Telegram-каналу аналітики.",
        "Для КОЖНОГО поста дай відповідь УКРАЇНСЬКОЮ мовою.",
        "",
        "Поверни результат як JSON масив, де кожен елемент має такі ключі:",
        '- "group_id": ID групи (вказано перед кожним постом)',
        '- "title": короткий описовий заголовок (5-10 слів)',
        '- "topic": одна з: Економіка, Військове, Дипломатія, Політика, Енергетика, Суспільство, Технології, Інше',
        '- "summary": рівно 2 речення з ключовою сутністю',
        '- "retelling": 2-4 абзаци — основні ідеї, прогнози, заклики, аналітичні інсайти',
        '- "external_resources": масив {{"url": "...", "description": "..."}}',
        "",
        "ПОСТИ:",
        "",
    ]

    for i, group in enumerate(groups):
        lines.append(f"--- ПОСТ {i + 1} (group_id: {group.group_id}) ---")
        lines.append(f"Дата: {group.date}")
        lines.append(f"Посилання: {group.url}")
        if group.all_links:
            lines.append(f"Посилання в тексті: {', '.join(group.all_links)}")
        lines.append("")
        lines.append(group.combined_text)
        lines.append("")
        lines.append("")

    content = "\n".join(lines)
    output_path.write_text(content, encoding="utf-8")
    logger.info("Prompt file saved to %s (%d groups)", output_path, len(groups))
    return output_path


def analyze_posts(
    groups: list[PostGroup],
    existing: list[AnalyzedPost] | None = None,
    output_dir: Path | None = None,
) -> list[AnalyzedPost]:
    output_dir = output_dir or config.OUTPUT_DIR
    existing = existing or []
    analyzed_ids = {a.group.group_id for a in existing}
    new_groups = [g for g in groups if g.group_id not in analyzed_ids]

    if not new_groups:
        logger.info("All groups already analyzed")
        return existing

    if config.ANTHROPIC_API_KEY:
        logger.info("Using Claude API for analysis (%d new groups)", len(new_groups))
        new_analyzed = _analyze_with_api(new_groups)
        return existing + new_analyzed
    else:
        logger.info("No API key — generating prompt file for manual analysis")
        prompt_path = generate_prompt_file(new_groups, output_dir / "for_claude_analysis.txt")
        print(f"\n{'=' * 50}")
        print("API-ключ не знайдено.")
        print(f"Промпт-файл збережено: {prompt_path}")
        print("Скопіюйте його вміст у Claude Chat (claude.ai),")
        print("збережіть результат як output/posts_analyzed.json,")
        print("потім запустіть: python main.py --mode report")
        print(f"{'=' * 50}\n")
        return existing
