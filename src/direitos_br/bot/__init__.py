"""Motor conversacional zero-PII e adaptadores Telegram / WhatsApp para o direitos-br."""

from direitos_br.bot.engine import BotButton, BotReply, ChatEngine, contains_possible_pii
from direitos_br.bot.telegram import (
    TelegramBotClient,
    TelegramConfig,
    build_telegram_reply_markup,
    extract_telegram_event,
    process_telegram_update,
    run_telegram_polling,
    verify_telegram_secret,
)
from direitos_br.bot.whatsapp import (
    WhatsAppCloudClient,
    WhatsAppConfig,
    WhatsAppInboundEvent,
    build_whatsapp_payload,
    extract_whatsapp_events,
    verify_whatsapp_signature,
)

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
