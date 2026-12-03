# Telegram AI Assistant Bot

Простой Telegram-бот на Python, который работает как персональный ассистент через OpenAI-совместимый `chat/completions` API (чистый HTTP-запрос, без Assistants API и без high-level оберток).

## Требования

- Python 3.11+
- Telegram Bot Token
- API-ключ LLM-провайдера

## Установка

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows (bash)
pip install -r requirements.txt
```

## Конфигурация `.env`

Создайте файл `.env` рядом с `main.py`:

```env
TELEGRAM_BOT_TOKEN=your_telegram_token
LLM_API_KEY=your_llm_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_key
SUPABASE_TABLE=prompts

SQLITE_PATH=prompts.db
LLM_TEMPERATURE=0.7
LLM_TIMEOUT_SECONDS=30
SESSION_HISTORY_PAIRS=8
```

Если `SUPABASE_URL`/`SUPABASE_KEY` не заданы или Supabase недоступен, бот автоматически использует SQLite.

## Таблица в Supabase

Создайте таблицу `prompts` (или имя из `SUPABASE_TABLE`) с полями:

- `chat_id` (bigint, primary key)
- `prompt` (text, not null)
- `updated_at` (timestamptz или text)

## Запуск

```bash
python main.py
```

## Запуск в Docker

1) Соберите образ:

```bash
docker build -t telegram-ai-assistant .
```

2) Запустите контейнер с переменными из `.env`:

```bash
docker run --name telegram-ai-assistant --env-file .env telegram-ai-assistant
```

3) Если используете SQLite fallback и хотите сохранять БД между перезапусками,
используйте volume:

```bash
docker volume create assistant_bot_data
docker run --name telegram-ai-assistant \
  --env-file .env \
  -e SQLITE_PATH=/app/data/prompts.db \
  -v assistant_bot_data:/app/data \
  telegram-ai-assistant
```

Остановка и удаление контейнера:

```bash
docker stop telegram-ai-assistant
docker rm telegram-ai-assistant
```

## Поведение бота

- `/start` - приветствие и подсказки по командам.
- `/help` - список команд.
- `/set_prompt` - задание/изменение системного промпта.
- Кнопка `Изменить промпт` - быстрый вход в режим смены промпта.
- `/show_prompt` - показать текущий промпт.
- `/reset_context` - сбросить контекст диалога.
- Любое текстовое сообщение отправляется в LLM с:
  - системным промптом пользователя;
  - историей последних `N` пар вопрос/ответ (в памяти процесса);
  - текущим сообщением пользователя.

## Структура проекта

- `main.py` - запуск Telegram-бота и обработчики команд/сообщений.
- `llm_client.py` - HTTP-клиент для `POST /chat/completions`.
- `config.py` - загрузка `.env` и параметры приложения.
- `db.py` - хранение системного промпта в Supabase с фолбэком на SQLite.
