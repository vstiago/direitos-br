"""Adaptador oficial Telegram Bot API (webhook + long polling) para o ChatEngine zero-PII."""

from __future__ import annotations

import asyncio
import hmac
import html
import logging
import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from direitos_br.bot.engine import BotButton, BotReply, ChatEngine

if TYPE_CHECKING:
    import httpx


def _require_httpx() -> Any:
    try:
        import httpx as _httpx
    except ImportError as exc:
        raise ImportError(
            "Adaptador Telegram requer o extra opcional 'http'. "
            "Instale com: pip install 'direitos-br[http]'"
        ) from exc
    return _httpx


def _optional_httpx() -> Any | None:
    try:
        import httpx as _httpx
    except ImportError:
        return None
    return _httpx


logger = logging.getLogger(__name__)

_BOLD_RE = re.compile(r"\*([^*\n]+)\*")
_CODE_RE = re.compile(r"`([^`\n]+)`")

TELEGRAM_COMMANDS: list[dict[str, str]] = [
    {"command": "menu", "description": "Abrir menu principal zero-PII (8 áreas)"},
    {"command": "familia", "description": "Check-up familiar (11 programas)"},
    {"command": "emprego", "description": "Assinar Carteira x Bolsa Família"},
    {"command": "mcmv", "description": "Simular Minha Casa, Minha Vida"},
    {"command": "reforma", "description": "Reforma Casa Brasil (MCID/Caixa)"},
    {"command": "aluguel", "description": "Lei do Inquilinato (multa e caução)"},
    {"command": "distrato", "description": "Distrato de imóvel na planta/lote"},
    {"command": "salario", "description": "Calcular Salário Líquido e IRPF 2026"},
    {"command": "rescisao", "description": "Simular Rescisão CLT (TRCT)"},
    {"command": "ferias", "description": "Calcular Férias CLT (+ 1/3)"},
    {"command": "decimo", "description": "Calcular 13º Salário CLT"},
    {"command": "seguro", "description": "Calcular Seguro-Desemprego"},
    {"command": "abono", "description": "Verificar Abono PIS/PASEP"},
    {"command": "fgts", "description": "Saque-Aniversário FGTS x Rescisão"},
    {"command": "domestico", "description": "Empregado Doméstico e Guia DAE"},
    {"command": "adicionais", "description": "Horas Extras, Noturno e Risco CLT"},
    {"command": "inss", "description": "Simular regras de transição INSS"},
    {"command": "incapacidade", "description": "Auxílio-Doença INSS"},
    {"command": "maternidade", "description": "Salário-Maternidade INSS"},
    {"command": "pensaomorte", "description": "Pensão por Morte INSS"},
    {"command": "mei", "description": "MEI (DAS mensal e teto anual)"},
    {"command": "cltpj", "description": "Comparador CLT x PJ (Simples/MEI)"},
    {"command": "acredita", "description": "Programa Acredita (microcrédito)"},
    {"command": "move", "description": "Programa Move Brasil (frota/app)"},
    {"command": "pronaf", "description": "Verificar linhas do PRONAF"},
    {"command": "paa", "description": "PAA — Venda de alimentos ao governo"},
    {"command": "prouni", "description": "ProUni e FIES / FIES Social"},
    {"command": "licenciaturas", "description": "Pé-de-Meia Licenciaturas (CAPES)"},
    {"command": "pcd", "description": "Passe Livre Interestadual PcD"},
    {"command": "veiculopcd", "description": "Isenção Veículo PcD (IPI/IOF)"},
    {"command": "prioridades", "description": "Atendimento Prioritário e Meia-Entrada"},
    {"command": "cnh", "description": "CNH Social (critério federal)"},
    {"command": "defeso", "description": "Seguro-Defeso (Pescador Artesanal)"},
    {"command": "ctb", "description": "Multas, Pontos CNH e SNE 40% (CTB)"},
    {"command": "cdc", "description": "CDC — Arrependimento, defeito e dobro"},
    {"command": "voo", "description": "Passageiro Aéreo (ANAC atraso/bagagem)"},
    {"command": "energia", "description": "Energia Elétrica (ANEEL falta/dano)"},
    {"command": "internet", "description": "Internet, Celular e TV (Anatel RGC)"},
    {"command": "planosaude", "description": "Plano de Saúde (prazos e Rol ANS)"},
    {"command": "onibus", "description": "Ônibus Interestadual (ANTT)"},
    {"command": "farmacia", "description": "Farmácia Popular (41 itens gratuitos)"},
    {"command": "sus", "description": "Onde retirar remédio no SUS (RENAME)"},
    {"command": "faltasus", "description": "Falta de medicamento no SUS (Tema 6)"},
    {"command": "pix", "description": "Golpe Pix MED 2.0 e Conta Essencial"},
    {"command": "rotativo", "description": "Teto Rotativo 100% e Consignado"},
    {"command": "dividas", "description": "Superendividamento e Mínimo Existencial"},
    {"command": "serasa", "description": "Negativação indevida SPC/Serasa"},
    {"command": "juros", "description": "Auditar juros bancários vs. BCB SGS"},
    {"command": "bancos", "description": "Ranking de reclamações BCB RDR"},
    {"command": "doencagrave", "description": "Isenção IRPF por Doença Grave"},
    {"command": "irpfanual", "description": "IRPF Anual (Simplificado x Completo)"},
    {"command": "cashback", "description": "Cashback da Reforma Tributária"},
    {"command": "justica", "description": "Gratuidade de Justiça, DPU/DPE e JEC"},
    {"command": "pensao", "description": "Pensão Alimentícia (atraso/reajuste)"},
    {"command": "privacidade", "description": "Entender a política zero-PII"},
]


@dataclass(frozen=True)
class TelegramConfig:
    """Configuração de execução do bot do Telegram."""

    bot_token: str
    webhook_secret: str | None = None
    api_base_url: str = "https://api.telegram.org"

    @classmethod
    def from_env(cls) -> TelegramConfig | None:
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            return None
        secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip() or None
        base_url = os.environ.get("TELEGRAM_API_BASE_URL", "https://api.telegram.org").strip()
        return cls(
            bot_token=token,
            webhook_secret=secret,
            api_base_url=base_url.rstrip("/"),
        )


@dataclass(frozen=True)
class TelegramInboundEvent:
    """Evento normalizado extraído de um Update do Telegram."""

    chat_id: int
    text: str
    callback_data: str | None
    callback_query_id: str | None


def verify_telegram_secret(header_value: str | None, expected_secret: str | None) -> bool:
    """Valida X-Telegram-Bot-Api-Secret-Token usando comparação em tempo constante."""
    if not expected_secret:
        return True
    if not header_value:
        return False
    return hmac.compare_digest(header_value.strip(), expected_secret)


def build_telegram_reply_markup(
    buttons: tuple[BotButton, ...] | list[BotButton],
) -> dict[str, Any] | None:
    """Converte BotButton em InlineKeyboardMarkup do Telegram (até 2 colunas)."""
    if not buttons:
        return None
    keyboard: list[list[dict[str, str]]] = []
    current_row: list[dict[str, str]] = []
    for btn in buttons:
        item = {"text": btn.label, "callback_data": btn.id}
        if len(btn.label) > 15:
            if current_row:
                keyboard.append(current_row)
                current_row = []
            keyboard.append([item])
        else:
            current_row.append(item)
            if len(current_row) >= 2:
                keyboard.append(current_row)
                current_row = []
    if current_row:
        keyboard.append(current_row)
    return {"inline_keyboard": keyboard}


def _to_telegram_html(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = _BOLD_RE.sub(r"<b>\1</b>", escaped)
    escaped = _CODE_RE.sub(r"<code>\1</code>", escaped)
    return escaped


def extract_telegram_event(update: Any) -> TelegramInboundEvent | None:
    """Extrai mensagem ou clique de botão inline de um Update do Telegram sem reter PII."""
    if not isinstance(update, dict):
        return None

    callback_query = update.get("callback_query")
    if isinstance(callback_query, dict):
        cb_id = str(callback_query.get("id", "")).strip() or None
        data = str(callback_query.get("data", "")).strip() or None
        msg_obj = callback_query.get("message")
        if isinstance(msg_obj, dict):
            chat = msg_obj.get("chat")
            if isinstance(chat, dict) and isinstance(chat.get("id"), int):
                return TelegramInboundEvent(
                    chat_id=int(chat["id"]),
                    text="",
                    callback_data=data,
                    callback_query_id=cb_id,
                )
        return None

    message = update.get("message")
    if not isinstance(message, dict):
        return None
    chat = message.get("chat")
    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        return None
    chat_type = str(chat.get("type", "private"))
    if chat_type not in {"private"}:
        return None
    text = message.get("text")
    if not isinstance(text, str):
        return None
    return TelegramInboundEvent(
        chat_id=int(chat["id"]),
        text=text,
        callback_data=None,
        callback_query_id=None,
    )


def _silence_httpx_token_logs() -> None:
    """Impede que httpx/httpcore registrem URLs com o token do bot em INFO."""
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


class TelegramBotClient:
    """Cliente assíncrono mínimo para a Telegram Bot API (sem logging de tokens ou chat_id)."""

    def __init__(
        self,
        config: TelegramConfig,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = 40.0,
    ) -> None:
        _silence_httpx_token_logs()
        self._config = config
        self._owns_client = client is None
        if client is None:
            httpx_mod = _require_httpx()
            self._client: httpx.AsyncClient = httpx_mod.AsyncClient(
                timeout=httpx_mod.Timeout(timeout)
            )
        else:
            self._client = client

    async def __aenter__(self) -> TelegramBotClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _method_url(self, method: str) -> str:
        return f"{self._config.api_base_url}/bot{self._config.bot_token}/{method}"

    async def _call(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        try:
            resp = await self._client.post(self._method_url(method), json=payload or {})
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            httpx_mod = _optional_httpx()
            if httpx_mod is not None and isinstance(exc, httpx_mod.HTTPStatusError):
                raise RuntimeError(
                    f"Falha HTTP ({exc.response.status_code}) na chamada Telegram '{method}'."
                ) from None
            if httpx_mod is not None and isinstance(exc, httpx_mod.HTTPError):
                raise RuntimeError(
                    f"Falha HTTP ({type(exc).__name__}) na chamada Telegram '{method}'."
                ) from None
            raise

        if not isinstance(data, dict) or not data.get("ok"):
            desc = data.get("description") if isinstance(data, dict) else "resposta inválida"
            raise RuntimeError(f"Telegram API recusou '{method}': {desc}")
        return data.get("result")

    async def send_message(self, chat_id: int, reply: BotReply) -> Any:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": _to_telegram_html(reply.text),
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        markup = build_telegram_reply_markup(reply.buttons)
        if markup is not None:
            payload["reply_markup"] = markup
        return await self._call("sendMessage", payload)

    async def answer_callback_query(self, callback_query_id: str) -> None:
        await self._call("answerCallbackQuery", {"callback_query_id": callback_query_id})

    async def get_updates(
        self,
        *,
        offset: int | None = None,
        timeout: int = 30,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": timeout,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        result = await self._call("getUpdates", payload)
        return result if isinstance(result, list) else []

    async def set_webhook(self, url: str, *, secret_token: str | None = None) -> Any:
        payload: dict[str, Any] = {
            "url": url,
            "allowed_updates": ["message", "callback_query"],
        }
        if secret_token:
            payload["secret_token"] = secret_token
        return await self._call("setWebhook", payload)

    async def delete_webhook(self, *, drop_pending_updates: bool = False) -> Any:
        return await self._call("deleteWebhook", {"drop_pending_updates": drop_pending_updates})

    async def get_webhook_info(self) -> dict[str, Any]:
        res = await self._call("getWebhookInfo", {})
        return res if isinstance(res, dict) else {}

    async def set_my_commands(self) -> Any:
        return await self._call("setMyCommands", {"commands": TELEGRAM_COMMANDS})


async def process_telegram_update(
    update: dict[str, Any],
    engine: ChatEngine,
    client: TelegramBotClient,
) -> bool:
    """Processa um Update do Telegram com o ChatEngine e responde ao usuário."""
    event = extract_telegram_event(update)
    if event is None:
        return False

    if event.callback_query_id:
        try:
            await client.answer_callback_query(event.callback_query_id)
        except RuntimeError:
            logger.warning("Não foi possível confirmar callback_query do Telegram.")

    reply = engine.handle_event(
        channel="telegram",
        raw_user_id=str(event.chat_id),
        text=event.text,
        callback_data=event.callback_data,
    )
    await client.send_message(event.chat_id, reply)
    return True


async def run_telegram_polling(
    config: TelegramConfig,
    *,
    engine: ChatEngine | None = None,
    client: TelegramBotClient | None = None,
    stop_after_iterations: int | None = None,
    poll_timeout: int = 30,
    register_commands: bool = True,
) -> None:
    """Executa loop de long polling do Telegram (custo zero, sem precisar de domínio HTTPS)."""
    active_engine = engine if engine is not None else ChatEngine()
    active_client = client if client is not None else TelegramBotClient(config)
    owns_client = client is None

    try:
        if register_commands:
            try:
                await active_client.set_my_commands()
            except RuntimeError:
                logger.warning("Não foi possível registrar comandos no Telegram.")

        offset: int | None = None
        iterations = 0
        while stop_after_iterations is None or iterations < stop_after_iterations:
            iterations += 1
            try:
                updates = await active_client.get_updates(offset=offset, timeout=poll_timeout)
            except RuntimeError:
                logger.warning("Erro transitório em getUpdates; aguardando nova tentativa.")
                await asyncio.sleep(2.0)
                continue

            for upd in updates:
                upd_id = upd.get("update_id")
                if isinstance(upd_id, int):
                    offset = upd_id + 1
                try:
                    await process_telegram_update(upd, active_engine, active_client)
                except RuntimeError:
                    logger.warning("Erro ao enviar resposta no Telegram.")
    finally:
        if owns_client:
            await active_client.aclose()
