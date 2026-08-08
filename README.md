# TelegramSynthesis

Інструмент для скрапінгу та аналізу публічного Telegram-каналу [Analityka_Kush](https://t.me/Analityka_Kush).

## Можливості

- Скрапінг постів через веб-прев'ю (без API-ключів Telegram)
- Автоматичне групування пов'язаних повідомлень
- AI-аналіз через Claude API (заголовок, тематика, суть, переказ)
- Без API-ключа — генерує промпт-файл для ручного аналізу в Claude Chat
- HTML-звіт з навігацією, темною/світлою темою
- Інкрементальне оновлення (тільки нові пости)

## Встановлення

```bash
pip install -r requirements.txt
cp .env.example .env  # відредагуйте за потреби
```

## Використання

### Повний скрапінг за 30 днів
```bash
python main.py --mode full --days 30
```

### Оновити (тільки нові пости)
```bash
python main.py --mode update
```

### Тільки скрапити (без аналізу)
```bash
python main.py --mode full --skip-analysis
```

### Імпортувати аналіз з Claude Chat
```bash
python main.py --import-analysis analysis_result.json
```

### Перегенерувати звіт
```bash
python main.py --mode report
```

## Робочий процес без API-ключа

1. Запустіть скрапер: `python main.py --mode full`
2. Відкрийте `output/for_claude_analysis.txt`
3. Скопіюйте вміст у [Claude Chat](https://claude.ai)
4. Збережіть JSON-відповідь як `output/posts_analyzed.json`
5. Згенеруйте звіт: `python main.py --import-analysis output/posts_analyzed.json`

## Результати

Всі файли зберігаються в `output/`:
- `posts_raw.json` — скрапнуті пости
- `posts_analyzed.json` — результати аналізу
- `for_claude_analysis.txt` — промпт для Claude Chat
- `report_YYYY-MM-DD.html` — HTML-звіт
