import logging
import sqlite3
from datetime import datetime, timezone
from typing import Optional

from config import SQLITE_PATH, SUPABASE_KEY, SUPABASE_TABLE, SUPABASE_URL

logger = logging.getLogger(__name__)

try:
    from supabase import Client, create_client  # type: ignore[import-not-found]
except Exception:  # pragma: no cover
    Client = None
    create_client = None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _init_sqlite() -> None:
    with sqlite3.connect(SQLITE_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prompts (
                chat_id INTEGER PRIMARY KEY,
                prompt TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


_init_sqlite()


def _get_supabase_client() -> Optional["Client"]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    if not create_client:
        return None
    try:
        return create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        logger.error("Не удалось создать клиент Supabase: %s", exc)
        return None


_supabase_client = _get_supabase_client()


def _sqlite_get(chat_id: int) -> Optional[str]:
    with sqlite3.connect(SQLITE_PATH) as conn:
        row = conn.execute(
            "SELECT prompt FROM prompts WHERE chat_id = ?",
            (chat_id,),
        ).fetchone()
    return row[0] if row else None


def _sqlite_set(chat_id: int, prompt: str) -> None:
    with sqlite3.connect(SQLITE_PATH) as conn:
        conn.execute(
            """
            INSERT INTO prompts(chat_id, prompt, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                prompt = excluded.prompt,
                updated_at = excluded.updated_at
            """,
            (chat_id, prompt, _utc_now_iso()),
        )
        conn.commit()


def get_system_prompt(chat_id: int) -> Optional[str]:
    if _supabase_client:
        try:
            result = (
                _supabase_client.table(SUPABASE_TABLE)
                .select("prompt")
                .eq("chat_id", chat_id)
                .limit(1)
                .execute()
            )
            if result.data:
                return result.data[0].get("prompt")
        except Exception as exc:
            logger.error(
                "Ошибка чтения из Supabase, использую SQLite: %s",
                exc,
            )

    return _sqlite_get(chat_id)


def set_system_prompt(chat_id: int, prompt: str) -> None:
    wrote_to_supabase = False
    if _supabase_client:
        try:
            (
                _supabase_client.table(SUPABASE_TABLE)
                .upsert(
                    {
                        "chat_id": chat_id,
                        "prompt": prompt,
                        "updated_at": _utc_now_iso(),
                    },
                    on_conflict="chat_id",
                )
                .execute()
            )
            wrote_to_supabase = True
        except Exception as exc:
            logger.error("Ошибка записи в Supabase, использую SQLite: %s", exc)

    _sqlite_set(chat_id, prompt)
    if wrote_to_supabase:
        logger.info(
            "Промпт для chat_id=%s сохранен в Supabase и SQLite",
            chat_id,
        )
    else:
        logger.info(
            "Промпт для chat_id=%s сохранен в SQLite (fallback)",
            chat_id,
        )
