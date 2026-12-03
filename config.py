import os

from dotenv import load_dotenv  # type: ignore[import-not-found]


load_dotenv()


TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = (
    os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    .strip()
    .rstrip("/")
)
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
SUPABASE_TABLE = os.getenv("SUPABASE_TABLE", "prompts").strip()

SQLITE_PATH = os.getenv("SQLITE_PATH", "prompts.db").strip()

LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.7"))
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
SESSION_HISTORY_PAIRS = int(os.getenv("SESSION_HISTORY_PAIRS", "8"))

DEFAULT_SYSTEM_PROMPT = (
    "Ты дружелюбный ассистент, отвечай кратко и по делу."
)


def validate_required_settings() -> None:
    missing = []
    if not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not LLM_API_KEY:
        missing.append("LLM_API_KEY")

    if missing:
        missing_values = ", ".join(missing)
        raise ValueError(
            f"Не заданы обязательные переменные окружения: {missing_values}"
        )
