import logging
from typing import Any

import httpx  # type: ignore[import-not-found]

from config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


def _extract_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not choices or not isinstance(choices, list):
        raise ValueError("В ответе LLM отсутствует поле choices")

    message = choices[0].get("message", {})
    content = message.get("content")
    if not content or not isinstance(content, str):
        raise ValueError("В ответе LLM отсутствует текст сообщения")

    return content.strip()


def generate_response(messages: list[dict[str, str]]) -> str:
    url = f"{LLM_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": LLM_MODEL,
        "messages": messages,
        "temperature": LLM_TEMPERATURE,
    }

    try:
        with httpx.Client(timeout=LLM_TIMEOUT_SECONDS) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        return _extract_content(data)
    except httpx.TimeoutException:
        logger.error("Таймаут при обращении к LLM API")
        return (
            "Сервис ИИ отвечает слишком долго. "
            "Попробуйте еще раз через пару секунд."
        )
    except httpx.HTTPStatusError as exc:
        logger.error(
            "LLM API вернул ошибку статуса: %s, body=%s",
            exc.response.status_code,
            exc.response.text[:500],
        )
        return (
            "Не удалось получить ответ от ИИ (ошибка сервиса). "
            "Попробуйте позже."
        )
    except ValueError as exc:
        logger.error("Неожиданный формат ответа LLM: %s", exc)
        return (
            "Сервис ИИ вернул неожиданный ответ. "
            "Попробуйте переформулировать запрос."
        )
    except Exception as exc:  # pragma: no cover
        logger.error("Непредвиденная ошибка при обращении к LLM API: %s", exc)
        return "Произошла ошибка при обработке запроса к ИИ. Попробуйте позже."
