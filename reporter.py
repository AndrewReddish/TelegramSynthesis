from __future__ import annotations

import html
import logging
from datetime import datetime
from pathlib import Path
from collections import defaultdict

import config
from models import PostGroup, AnalyzedPost

logger = logging.getLogger(__name__)

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Аналітика Куш — Дайджест</title>
<style>
:root {{
  --bg: #ffffff;
  --fg: #1a1a2e;
  --card-bg: #f8f9fa;
  --border: #dee2e6;
  --accent: #2563eb;
  --accent-light: #dbeafe;
  --topic-bg: #e8f0fe;
  --link: #1d4ed8;
  --muted: #6b7280;
  --shadow: 0 1px 3px rgba(0,0,0,0.08);
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    --bg: #0f172a;
    --fg: #e2e8f0;
    --card-bg: #1e293b;
    --border: #334155;
    --accent: #60a5fa;
    --accent-light: #1e3a5f;
    --topic-bg: #1e3a5f;
    --link: #93c5fd;
    --muted: #94a3b8;
    --shadow: 0 1px 3px rgba(0,0,0,0.3);
  }}
}}
:root[data-theme="dark"] {{
  --bg: #0f172a;
  --fg: #e2e8f0;
  --card-bg: #1e293b;
  --border: #334155;
  --accent: #60a5fa;
  --accent-light: #1e3a5f;
  --topic-bg: #1e3a5f;
  --link: #93c5fd;
  --muted: #94a3b8;
  --shadow: 0 1px 3px rgba(0,0,0,0.3);
}}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--fg);
  line-height: 1.6;
  max-width: 900px;
  margin: 0 auto;
  padding: 2rem 1rem;
}}
h1 {{
  font-size: 1.8rem;
  margin-bottom: 0.3rem;
}}
.subtitle {{
  color: var(--muted);
  margin-bottom: 2rem;
  font-size: 0.95rem;
}}
.toc {{
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.2rem 1.5rem;
  margin-bottom: 2rem;
}}
.toc h2 {{
  font-size: 1.1rem;
  margin-bottom: 0.8rem;
}}
.toc-topic {{
  font-weight: 600;
  color: var(--accent);
  margin-top: 0.6rem;
  margin-bottom: 0.2rem;
}}
.toc ul {{
  list-style: none;
  padding-left: 1rem;
}}
.toc li {{
  margin: 0.15rem 0;
}}
.toc a {{
  color: var(--link);
  text-decoration: none;
  font-size: 0.9rem;
}}
.toc a:hover {{
  text-decoration: underline;
}}
.topic-section {{
  margin-bottom: 2.5rem;
}}
.topic-header {{
  font-size: 1.3rem;
  padding: 0.5rem 1rem;
  background: var(--topic-bg);
  border-radius: 6px;
  margin-bottom: 1rem;
}}
.post-card {{
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.2rem 1.5rem;
  margin-bottom: 1.2rem;
  box-shadow: var(--shadow);
}}
.post-card h3 {{
  font-size: 1.1rem;
  margin-bottom: 0.3rem;
}}
.post-meta {{
  color: var(--muted);
  font-size: 0.85rem;
  margin-bottom: 0.8rem;
}}
.post-meta a {{
  color: var(--link);
  text-decoration: none;
}}
.post-summary {{
  font-weight: 500;
  margin-bottom: 0.8rem;
  padding: 0.6rem;
  background: var(--accent-light);
  border-radius: 4px;
  font-size: 0.95rem;
}}
.post-retelling {{
  margin-bottom: 0.8rem;
  font-size: 0.93rem;
}}
.post-retelling p {{
  margin-bottom: 0.5rem;
}}
.resources {{
  margin-top: 0.6rem;
  font-size: 0.88rem;
}}
.resources a {{
  color: var(--link);
  word-break: break-all;
}}
.images {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.6rem;
}}
.images img {{
  max-width: 200px;
  max-height: 150px;
  border-radius: 4px;
  border: 1px solid var(--border);
  object-fit: cover;
}}
.raw-text {{
  white-space: pre-wrap;
  font-size: 0.92rem;
  line-height: 1.5;
}}
footer {{
  text-align: center;
  color: var(--muted);
  font-size: 0.8rem;
  margin-top: 3rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border);
}}
</style>
</head>
<body>
<h1>Аналітика Куш — Дайджест</h1>
<div class="subtitle">Період: {date_from} — {date_to} | Постів: {total_posts} | Груп: {total_groups}</div>

{toc}

{content}

<footer>
Згенеровано {generated_at} за допомогою TelegramSynthesis
</footer>
</body>
</html>
"""


def _slugify(text: str) -> str:
    return text.lower().replace(" ", "-").replace("і", "i").replace("о", "o")


def _format_date(iso_date: str) -> str:
    try:
        from dateutil.parser import isoparse
        dt = isoparse(iso_date)
        return dt.strftime("%d.%m.%Y %H:%M")
    except (ValueError, TypeError):
        return iso_date


def generate_analyzed_report(
    analyzed: list[AnalyzedPost],
    output_dir: Path,
) -> Path:
    by_topic: dict[str, list[AnalyzedPost]] = defaultdict(list)
    for a in analyzed:
        by_topic[a.topic].append(a)

    dates = [a.group.date for a in analyzed if a.group.date]
    date_from = _format_date(min(dates))[:10] if dates else "?"
    date_to = _format_date(max(dates))[:10] if dates else "?"

    toc_lines = ['<div class="toc"><h2>Зміст</h2>']
    for topic in sorted(by_topic):
        topic_slug = _slugify(topic)
        toc_lines.append(f'<div class="toc-topic">{html.escape(topic)}</div><ul>')
        for a in by_topic[topic]:
            anchor = f"post-{a.group.group_id}"
            toc_lines.append(
                f'<li><a href="#{anchor}">{html.escape(a.title)}</a> '
                f'<span style="color:var(--muted);font-size:0.8rem">'
                f'{_format_date(a.group.date)}</span></li>'
            )
        toc_lines.append("</ul>")
    toc_lines.append("</div>")
    toc_html = "\n".join(toc_lines)

    content_lines = []
    for topic in sorted(by_topic):
        content_lines.append(f'<div class="topic-section">')
        content_lines.append(f'<h2 class="topic-header">{html.escape(topic)}</h2>')

        for a in sorted(by_topic[topic], key=lambda x: x.group.date):
            anchor = f"post-{a.group.group_id}"
            content_lines.append(f'<div class="post-card" id="{anchor}">')
            content_lines.append(f'<h3>{html.escape(a.title)}</h3>')
            content_lines.append(
                f'<div class="post-meta">{_format_date(a.group.date)} | '
                f'<a href="{html.escape(a.group.url)}" target="_blank">Оригінал</a></div>'
            )

            if a.summary:
                content_lines.append(
                    f'<div class="post-summary">{html.escape(a.summary)}</div>'
                )

            if a.retelling:
                retelling_paragraphs = a.retelling.split("\n\n")
                content_lines.append('<div class="post-retelling">')
                for p in retelling_paragraphs:
                    p = p.strip()
                    if p:
                        content_lines.append(f"<p>{html.escape(p)}</p>")
                content_lines.append("</div>")

            if a.external_resources:
                content_lines.append('<div class="resources"><strong>Ресурси:</strong><ul>')
                for r in a.external_resources:
                    url = html.escape(r.get("url", ""))
                    desc = html.escape(r.get("description", url))
                    content_lines.append(
                        f'<li><a href="{url}" target="_blank">{desc}</a></li>'
                    )
                content_lines.append("</ul></div>")

            if a.group.all_images:
                content_lines.append('<div class="images">')
                for img_url in a.group.all_images:
                    content_lines.append(
                        f'<img src="{html.escape(img_url)}" alt="Post image" loading="lazy">'
                    )
                content_lines.append("</div>")

            content_lines.append("</div>")
        content_lines.append("</div>")

    content_html = "\n".join(content_lines)
    generated_at = datetime.now().strftime("%d.%m.%Y %H:%M")

    report = HTML_TEMPLATE.format(
        date_from=date_from,
        date_to=date_to,
        total_posts=sum(len(a.group.posts) for a in analyzed),
        total_groups=len(analyzed),
        toc=toc_html,
        content=content_html,
        generated_at=generated_at,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    output_path = output_dir / f"report_{today}.html"
    output_path.write_text(report, encoding="utf-8")
    logger.info("Report saved to %s", output_path)
    return output_path


def generate_raw_report(groups: list[PostGroup], output_dir: Path) -> Path:
    dates = [g.date for g in groups if g.date]
    date_from = _format_date(min(dates))[:10] if dates else "?"
    date_to = _format_date(max(dates))[:10] if dates else "?"

    toc_lines = ['<div class="toc"><h2>Зміст (без аналізу)</h2><ul>']
    for g in groups:
        anchor = f"post-{g.group_id}"
        preview = g.combined_text[:60].replace("\n", " ") + "..."
        toc_lines.append(
            f'<li><a href="#{anchor}">{html.escape(preview)}</a> '
            f'<span style="color:var(--muted);font-size:0.8rem">'
            f'{_format_date(g.date)}</span></li>'
        )
    toc_lines.append("</ul></div>")
    toc_html = "\n".join(toc_lines)

    content_lines = []
    for g in groups:
        anchor = f"post-{g.group_id}"
        posts_count = f" ({len(g.posts)} повідомлень)" if len(g.posts) > 1 else ""

        content_lines.append(f'<div class="post-card" id="{anchor}">')
        content_lines.append(
            f'<div class="post-meta">{_format_date(g.date)}{posts_count} | '
            f'<a href="{html.escape(g.url)}" target="_blank">Оригінал</a></div>'
        )
        content_lines.append(
            f'<div class="raw-text">{html.escape(g.combined_text)}</div>'
        )

        if g.all_links:
            content_lines.append('<div class="resources"><strong>Посилання:</strong><ul>')
            for link in g.all_links:
                content_lines.append(
                    f'<li><a href="{html.escape(link)}" target="_blank">'
                    f'{html.escape(link)}</a></li>'
                )
            content_lines.append("</ul></div>")

        if g.all_images:
            content_lines.append('<div class="images">')
            for img_url in g.all_images:
                content_lines.append(
                    f'<img src="{html.escape(img_url)}" alt="Post image" loading="lazy">'
                )
            content_lines.append("</div>")

        content_lines.append("</div>")

    content_html = "\n".join(content_lines)
    generated_at = datetime.now().strftime("%d.%m.%Y %H:%M")

    report = HTML_TEMPLATE.format(
        date_from=date_from,
        date_to=date_to,
        total_posts=sum(len(g.posts) for g in groups),
        total_groups=len(groups),
        toc=toc_html,
        content=content_html,
        generated_at=generated_at,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    output_path = output_dir / f"report_raw_{today}.html"
    output_path.write_text(report, encoding="utf-8")
    logger.info("Raw report saved to %s", output_path)
    return output_path
