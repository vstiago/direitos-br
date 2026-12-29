"""Adaptador WhatsApp Business Cloud API (webhooks verificados por HMAC-SHA256)."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from direitos_br.bot.engine import BotReply

if TYPE_CHECKING:
    import httpx


def _require_httpx() -> Any:
    try:
        import httpx as _httpx
    except ImportError as exc:
        raise ImportError(
            "Adaptador WhatsApp requer o extra opcional 'http'. "
            "Instale com: pip install 'direitos-br[http]'"
        ) from exc
    return _httpx


def _optional_httpx() -> Any | None:
    try:
        import httpx as _httpx
    except ImportError:
        return None
    return _httpx


@dataclass(frozen=True)
class WhatsAppConfig:
    """Credenciais e parâmetros da WhatsApp Business Cloud API."""

    access_token: str
    phone_number_id: str
    verify_token: str
    app_secret: str
    api_version: str = "v22.0"
    graph_base_url: str = "https://graph.facebook.com"

    @classmethod
    def from_env(cls) -> WhatsAppConfig | None:
        access_token = os.environ.get("WHATSAPP_ACCESS_TOKEN", "").strip()
        phone_number_id = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN", "").strip()
        app_secret = os.environ.get("WHATSAPP_APP_SECRET", "").strip()
        if not (access_token and phone_number_id and verify_token and app_secret):
            return None
        api_version = os.environ.get("WHATSAPP_API_VERSION", "v22.0").strip() or "v22.0"
        graph_base_url = (
            os.environ.get("WHATSAPP_GRAPH_BASE_URL", "https://graph.facebook.com").strip()
            or "https://graph.facebook.com"
        )
        return cls(
            access_token=access_token,
            phone_number_id=phone_number_id,
            verify_token=verify_token,
            app_secret=app_secret,
            api_version=api_version,
            graph_base_url=graph_base_url.rstrip("/"),
        )


@dataclass(frozen=True)
class WhatsAppInboundEvent:
    """Evento normalizado de entrada no webhook do WhatsApp (nunca persistido)."""

    wa_id: str
    message_id: str
    text: str
    callback_data: str | None


def verify_whatsapp_signature(
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Valida cabeçalho X-Hub-Signature-256 ('sha256=<hex>') da Meta."""
    if not app_secret or not signature_header:
        return False
    header = signature_header.strip()
    if not header.startswith("sha256="):
        return False
    expected = (
        "sha256=" + hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    )
    return hmac.compare_digest(header, expected)


def extract_whatsapp_events(payload: Any) -> list[WhatsAppInboundEvent]:
    """Extrai mensagens de texto e respostas interativas do payload da Meta Cloud API."""
    if not isinstance(payload, dict):
        return []
    entries = payload.get("entry")
    if not isinstance(entries, list):
        return []

    events: list[WhatsAppInboundEvent] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes")
        if not isinstance(changes, list):
            continue
        for change in changes:
            if not isinstance(change, dict):
                continue
            value = change.get("value")
            if not isinstance(value, dict):
                continue
            messages = value.get("messages")
            if not isinstance(messages, list):
                continue
            for msg in messages:
                if not isinstance(msg, dict):
                    continue
                wa_id = str(msg.get("from", "")).strip()
                msg_id = str(msg.get("id", "")).strip()
                if not wa_id:
                    continue
                msg_type = str(msg.get("type", "")).strip()
                if msg_type == "text":
                    body = (
                        msg.get("text", {}).get("body")
                        if isinstance(msg.get("text"), dict)
                        else None
                    )
                    if isinstance(body, str):
                        events.append(
                            WhatsAppInboundEvent(
                                wa_id=wa_id,
                                message_id=msg_id,
                                text=body,
                                callback_data=None,
                            )
                        )
                elif msg_type == "interactive":
                    inter = msg.get("interactive")
                    if isinstance(inter, dict):
                        cb_id: str | None = None
                        btn_rep = inter.get("button_reply")
                        list_rep = inter.get("list_reply")
                        if isinstance(btn_rep, dict) and btn_rep.get("id"):
                            cb_id = str(btn_rep["id"])
                        elif isinstance(list_rep, dict) and list_rep.get("id"):
                            cb_id = str(list_rep["id"])
                        if cb_id is not None:
                            events.append(
                                WhatsAppInboundEvent(
                                    wa_id=wa_id,
                                    message_id=msg_id,
                                    text="",
                                    callback_data=cb_id,
                                )
                            )
                elif msg_type == "button":
                    btn = msg.get("button")
                    if isinstance(btn, dict):
                        payload_str = str(btn.get("payload") or btn.get("text") or "").strip()
                        if payload_str:
                            events.append(
                                WhatsAppInboundEvent(
                                    wa_id=wa_id,
                                    message_id=msg_id,
                                    text="",
                                    callback_data=payload_str,
                                )
                            )
    return events


def build_whatsapp_payload(*, to_wa_id: str, reply: BotReply) -> dict[str, Any]:
    """Formata BotReply como mensagem de texto, reply buttons (<=3) ou interactive list (>3)."""
    base: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_wa_id,
    }
    if not reply.buttons:
        return {
            **base,
            "type": "text",
            "text": {"preview_url": False, "body": reply.text[:4096]},
        }

    if len(reply.buttons) <= 3:
        return {
            **base,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": reply.text[:1024]},
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {"id": btn.id, "title": btn.label},
                        }
                        for btn in reply.buttons
                    ]
                },
            },
        }

    return {
        **base,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": reply.text[:1024]},
            "action": {
                "button": "Escolher opção",
                "sections": [
                    {
                        "title": "Módulos disponíveis",
                        "rows": [
                            {
                                "id": btn.id,
                                "title": btn.label[:24],
                            }
                            for btn in reply.buttons[:10]
                        ],
                    }
                ],
            },
        },
    }


class WhatsAppCloudClient:
    """Cliente assíncrono mínimo para envio de respostas na Meta WhatsApp Cloud API."""

    def __init__(
        self,
        config: WhatsAppConfig,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = 20.0,
    ) -> None:
        self._config = config
        self._owns_client = client is None
        if client is None:
            httpx_mod = _require_httpx()
            self._client: httpx.AsyncClient = httpx_mod.AsyncClient(
                timeout=httpx_mod.Timeout(timeout)
            )
        else:
            self._client = client

    async def __aenter__(self) -> WhatsAppCloudClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def send_reply(self, to_wa_id: str, reply: BotReply) -> dict[str, Any]:
        url = (
            f"{self._config.graph_base_url}/{self._config.api_version}/"
            f"{self._config.phone_number_id}/messages"
        )
        payload = build_whatsapp_payload(to_wa_id=to_wa_id, reply=reply)
        headers = {
            "Authorization": f"Bearer {self._config.access_token}",
            "Content-Type": "application/json",
        }
        try:
            resp = await self._client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            httpx_mod = _optional_httpx()
            if httpx_mod is not None and isinstance(exc, httpx_mod.HTTPError):
                raise RuntimeError("Falha HTTP ao enviar mensagem na WhatsApp Cloud API.") from exc
            raise
        return data if isinstance(data, dict) else {}
