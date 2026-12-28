# novosti-bot

Новости и лимиты ChatGPT / Codex / Claude в Телеграм. Без ИИ и платных API: GitHub Actions раз в 5 минут читает открытые ленты и шлёт новое с переводом.

- `bot.py` — бот, `test_bot.py` — проверка без сети.
- Ключи — только в Settings → Secrets and variables → Actions: `TG_TOKEN` (от @BotFather) и `TG_CHAT` (номер чата).
- Первый запуск молчит: запоминает то, что уже опубликовано, в `seen.json`.
- Данные о сбросах лимитов: [GPT Resets](https://gpt-resets.com/) и [Claude Code Resets](https://claude-reset.com/), CC BY 4.0.
