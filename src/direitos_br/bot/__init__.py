"""Motor conversacional zero-PII e adaptadores Telegram / WhatsApp para o direitos-br."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from direitos_br.bot.engine import BotButton, BotReply, ChatEngine, contains_possible_pii
from direitos_br.bot.whatsapp import (
    WhatsAppCloudClient,
    WhatsAppConfig,
    WhatsAppInboundEvent,
    build_whatsapp_payload,
    extract_whatsapp_events,
    verify_whatsapp_signature,
)

if TYPE_CHECKING:
    from direitos_br.bot.telegram import (
        TelegramBotClient,
        TelegramConfig,
        build_telegram_reply_markup,
        extract_telegram_event,
        process_telegram_update,
        run_telegram_polling,
        verify_telegram_secret,
    )

_TELEGRAM_EXPORTS = frozenset(
    {
        "TelegramBotClient",
        "TelegramConfig",
        "build_telegram_reply_markup",
        "extract_telegram_event",
        "process_telegram_update",
        "run_telegram_polling",
        "verify_telegram_secret",
    }
)


def __getattr__(name: str) -> Any:
    if name in _TELEGRAM_EXPORTS:
        from direitos_br.bot import telegram

        return getattr(telegram, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "BotButton",
    "BotReply",
    "ChatEngine",
    "TelegramBotClient",
    "TelegramConfig",
    "WhatsAppCloudClient",
    "WhatsAppConfig",
    "WhatsAppInboundEvent",
    "build_telegram_reply_markup",
    "build_whatsapp_payload",
    "contains_possible_pii",
    "extract_telegram_event",
    "extract_whatsapp_events",
    "process_telegram_update",
    "run_telegram_polling",
    "verify_telegram_secret",
    "verify_whatsapp_signature",
]
