import asyncio
import logging
from typing import Dict, List

from aiogram import Bot, Dispatcher, F  # type: ignore[import-not-found]
from aiogram.filters import (  # type: ignore[import-not-found]
    Command,
    CommandStart,
)
from aiogram.fsm.context import FSMContext  # type: ignore[import-not-found]
from aiogram.fsm.state import State, StatesGroup  # type: ignore[import-not-found]
from aiogram.fsm.storage.memory import (  # type: ignore[import-not-found]
    MemoryStorage,
)
from aiogram.types import (  # type: ignore[import-not-found]
    BotCommand,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

from config import (
    DEFAULT_SYSTEM_PROMPT,
    SESSION_HISTORY_PAIRS,
    TELEGRAM_BOT_TOKEN,
    validate_required_settings,
)
from db import get_system_prompt, set_system_prompt
from llm_client import generate_response


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


user_sessions: Dict[int, List[dict[str, str]]] = {}

PROMPT_BUTTON_TEXT = "Изменить промпт"


class PromptState(StatesGroup):
    waiting_for_prompt = State()


def _main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=PROMPT_BUTTON_TEXT)]],
        resize_keyboard=True,
    )


def _trim_history(chat_id: int) -> None:
    max_messages = SESSION_HISTORY_PAIRS * 2
    if len(user_sessions[chat_id]) > max_messages:
        user_sessions[chat_id] = user_sessions[chat_id][-max_messages:]


def _log_short(text: str, limit: int = 120) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return f"{text[:limit]}..."


async def _setup_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(
                command="start",
                description="Запустить бота и получить справку",
            ),
            BotCommand(command="help", description="Показать список команд"),
            BotCommand(
                command="set_prompt",
                description="Изменить системный промпт",
            ),
            BotCommand(
                command="show_prompt",
                description="Показать текущий системный промпт",
            ),
            BotCommand(
                command="reset_context",
                description="Сбросить контекст диалога",
            ),
            BotCommand(command="cancel", description="Отменить ввод промпта"),
        ]
    )


async def cmd_start(message: Message) -> None:
    text = (
        "Привет! Я персональный LLM-ассистент.\n\n"
        "Я отвечаю на любые текстовые сообщения с учетом твоего системного промпта "
        "и короткой истории диалога.\n\n"
        "Команды:\n"
        "/set_prompt - задать или изменить системный промпт\n"
        "/show_prompt - посмотреть текущий промпт\n"
        "/reset_context - очистить контекст диалога\n"
        "/help - показать справку"
    )
    await message.answer(text, reply_markup=_main_keyboard())


async def cmd_help(message: Message) -> None:
    await message.answer(
        "Доступные команды:\n"
        "/start - запуск и приветствие\n"
        "/set_prompt - изменить системный промпт\n"
        "/show_prompt - показать текущий промпт\n"
        "/reset_context - сброс контекста\n"
        "/cancel - отменить ввод промпта\n\n"
        f"Также можно нажать кнопку '{PROMPT_BUTTON_TEXT}'."
    )


async def cmd_set_prompt(message: Message, state: FSMContext) -> None:
    await state.set_state(PromptState.waiting_for_prompt)
    await message.answer(
        "Отправьте новый системный промпт одним сообщением.\n"
        "Я сохраню его для этого чата."
    )


async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Изменение промпта отменено.",
        reply_markup=_main_keyboard(),
    )


async def cmd_show_prompt(message: Message) -> None:
    chat_id = message.chat.id
    prompt = get_system_prompt(chat_id)
    if not prompt:
        prompt = DEFAULT_SYSTEM_PROMPT
        set_system_prompt(chat_id, prompt)
    await message.answer(f"Текущий системный промпт:\n\n{prompt}")


async def cmd_reset_context(message: Message) -> None:
    chat_id = message.chat.id
    user_sessions.pop(chat_id, None)
    await message.answer("Контекст диалога очищен.")


async def save_prompt_handler(message: Message, state: FSMContext) -> None:
    chat_id = message.chat.id
    new_prompt = (message.text or "").strip()
    if not new_prompt:
        await message.answer(
            "Промпт не может быть пустым. Попробуйте еще раз."
        )
        return

    set_system_prompt(chat_id, new_prompt)
    await state.clear()
    await message.answer("Промпт сохранен.", reply_markup=_main_keyboard())


async def chat_handler(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return

    chat_id = message.chat.id
    logger.info("Входящее сообщение chat_id=%s: %s", chat_id, _log_short(text))

    system_prompt = get_system_prompt(chat_id)
    if not system_prompt:
        system_prompt = DEFAULT_SYSTEM_PROMPT
        set_system_prompt(chat_id, system_prompt)

    history = user_sessions.setdefault(chat_id, [])
    messages = [
        {"role": "system", "content": system_prompt},
        *history,
        {"role": "user", "content": text},
    ]

    llm_answer = generate_response(messages)
    logger.info("Ответ LLM chat_id=%s: %s", chat_id, _log_short(llm_answer))

    await message.answer(llm_answer)

    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": llm_answer})
    _trim_history(chat_id)


async def main() -> None:
    validate_required_settings()

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_set_prompt, Command("set_prompt"))
    dp.message.register(cmd_set_prompt, F.text == PROMPT_BUTTON_TEXT)
    dp.message.register(cmd_show_prompt, Command("show_prompt"))
    dp.message.register(cmd_reset_context, Command("reset_context"))
    dp.message.register(cmd_cancel, Command("cancel"))
    dp.message.register(
        save_prompt_handler,
        PromptState.waiting_for_prompt,
        F.text,
    )
    dp.message.register(chat_handler, F.text)

    await _setup_commands(bot)
    logger.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        logger.error("Критическая ошибка при запуске: %s", exc)
        raise
