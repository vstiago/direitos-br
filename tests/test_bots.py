"""Testes do ChatEngine zero-PII, adaptadores Telegram/WhatsApp e webhooks ASGI."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import date
from typing import Any

import anyio
import httpx
import pytest
from starlette.testclient import TestClient

from direitos_br.bot.engine import BotButton, BotReply, ChatEngine, contains_possible_pii
from direitos_br.bot.telegram import (
    TELEGRAM_COMMANDS,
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
    build_whatsapp_payload,
    extract_whatsapp_events,
    verify_whatsapp_signature,
)
from direitos_br.http_app import create_http_app


def _fixed_ref_date() -> date:
    return date(2026, 10, 15)


def test_bot_button_max_20_chars_and_pii_detection() -> None:
    btn = BotButton("id1", "12345678901234567890")
    assert len(btn.label) == 20
    with pytest.raises(ValueError, match="20"):
        BotButton("id2", "Esta etiqueta é longa demais!")

    assert contains_possible_pii("123.456.789-00") is not None
    assert contains_possible_pii("12345678901") is not None
    assert contains_possible_pii("cidadao@exemplo.com.br") is not None
    assert contains_possible_pii("meu cpf e 123") is not None
    assert contains_possible_pii("meu nome João") is not None
    assert contains_possible_pii("R$ 2.800,00") is None
    assert contains_possible_pii("220000") is None


def test_chat_engine_ephemeral_hmac_ttl_and_max_sessions() -> None:
    now = [100.0]
    engine = ChatEngine(
        ttl_seconds=900.0,
        max_sessions=2,
        clock=lambda: now[0],
        reference_date_provider=_fixed_ref_date,
    )

    key = engine.session_key("telegram", "99887766")
    assert "99887766" not in key
    assert len(key) == 64

    # Outro processo/instância gera segredo efêmero distinto
    other_engine = ChatEngine()
    assert other_engine.session_key("telegram", "99887766") != key

    engine.handle_event(channel="telegram", raw_user_id="u1", text="/start")
    engine.handle_event(channel="telegram", raw_user_id="u1", callback_data="flow:mcmv")
    assert engine.active_session_count == 1

    # PII deve ser rejeitado sem destruir o passo atual
    pii_reply = engine.handle_event(
        channel="telegram",
        raw_user_id="u1",
        text="meu cpf é 123.456.789-00",
    )
    assert "descartada" in pii_reply.text

    # Ainda continua no passo 1 do MCMV
    cont_reply = engine.handle_event(
        channel="telegram",
        raw_user_id="u1",
        callback_data="mcmv_area:urbana",
    )
    assert "Pergunta 2/6" in cont_reply.text

    # Evicção por max_sessions=2
    now[0] = 105.0
    engine.handle_event(channel="telegram", raw_user_id="u2", text="/start")
    now[0] = 110.0
    engine.handle_event(channel="telegram", raw_user_id="u3", text="/start")
    assert engine.active_session_count == 2

    # Expiração por TTL (> 900s)
    now[0] = 1200.0
    assert engine.active_session_count == 0


def test_chat_engine_all_six_flows_and_privacy_command() -> None:
    engine = ChatEngine(reference_date_provider=_fixed_ref_date)

    priv = engine.handle_event(channel="telegram", raw_user_id="c0", text="/privacidade")
    assert "Zero-PII" in priv.text
    assert len(priv.buttons) == 8

    # 1. Família
    for args in [
        {"text": "/familia"},
        {"text": "4"},
        {"text": "400"},
        {"callback_data": "fam_c:2"},
        {"callback_data": "fam_grp:estudante"},
        {"callback_data": "fam_cad:sim"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="fam1", **args)
    assert "Resultado Familiar" in reply.text
    assert "Bolsa Família" in reply.text

    # 2. MCMV
    for args in [
        {"callback_data": "flow:mcmv"},
        {"callback_data": "mcmv_area:urbana"},
        {"callback_data": "mcmv_reg:nordeste"},
        {"text": "2800"},
        {"callback_data": "mcmv_flag:cotista"},
        {"text": "200000"},
        {"text": "20000"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="mcmv1", **args)
    assert "Faixa 1 Urbana" in reply.text
    assert "55.000,00" in reply.text

    # 3. Seguro-Desemprego
    for args in [
        {"text": "/seguro"},
        {"callback_data": "seg_sjc:sim"},
        {"callback_data": "seg_sol:1"},
        {"text": "14"},
        {"text": "2500"},
    ]:
        reply = engine.handle_event(channel="whatsapp", raw_user_id="5511900000001", **args)
    assert "Seguro-Desemprego" in reply.text
    assert "parcelas" in reply.text.lower()

    # 4. Abono PIS/PASEP
    for args in [
        {"text": "/abono"},
        {"callback_data": "abono_anos:5"},
        {"text": "6"},
        {"text": "2200"},
        {"callback_data": "abono_pj:sim"},
    ]:
        reply = engine.handle_event(channel="whatsapp", raw_user_id="5511900000002", **args)
    assert "Abono Salarial" in reply.text
    assert "811,00" in reply.text

    # 5. INSS
    for args in [
        {"text": "/inss"},
        {"callback_data": "inss_sexo:F"},
        {"text": "62"},
        {"text": "31"},
        {"callback_data": "inss_pre:sim"},
        {"callback_data": "inss_med:pular"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="inss1", **args)
    assert "Simulação INSS" in reply.text
    assert "93" in reply.text

    # 6. PRONAF
    for args in [
        {"text": "/pronaf"},
        {"text": "45000"},
        {"text": "1.5"},
        {"callback_data": "pr_caf:sim"},
        {"callback_data": "pr_perf:alim"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="pr1", **args)
    assert "PRONAF Rural" in reply.text
    assert "PRONAF B" in reply.text

    # 7. Salário Líquido & IRPF 2026 (/salario e /irrf + rejeição PII no meio do fluxo)
    for args in [
        {"text": "/salario"},
        {"text": "5000"},
        {"callback_data": "irrf_dep:0"},
        {"callback_data": "irrf_pensao:0"},
        {"callback_data": "irrf_desc:0"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="irrf1", **args)
    assert "Salário Líquido CLT & IRPF" in reply.text
    assert "4.498,49" in reply.text
    assert "501,51" in reply.text
    assert "0,00" in reply.text
    assert "312,89" in reply.text
    assert "400,00" in reply.text

    start_irrf = engine.handle_event(channel="whatsapp", raw_user_id="5511900000003", text="/irrf")
    assert "Pergunta 1/4" in start_irrf.text
    pii_mid = engine.handle_event(
        channel="whatsapp",
        raw_user_id="5511900000003",
        text="meu cpf é 123.456.789-00",
    )
    assert "descartada" in pii_mid.text
    for args in [
        {"text": "6500"},
        {"text": "0"},
        {"text": "0"},
        {"text": "0"},
    ]:
        reply = engine.handle_event(channel="whatsapp", raw_user_id="5511900000003", **args)
    assert "5.218,57" in reply.text
    assert "711,51" in reply.text
    assert "569,92" in reply.text
    assert "113,18" in reply.text

    # 8. Rescisão CLT (/rescisao)
    for args in [
        {"text": "/rescisao"},
        {"text": "6000"},
        {"callback_data": "resc_tipo:sem_justa"},
        {"callback_data": "resc_anos:5"},
        {"text": "20000"},
    ]:
        reply = engine.handle_event(channel="telegram", raw_user_id="resc1", **args)
    assert "Rescisão CLT" in reply.text
    assert "Líquido TRCT" in reply.text
    assert "Multa FGTS" in reply.text
    assert "Seguro-Desemprego" in reply.text


def test_telegram_adapter_helpers_and_polling_roundtrip() -> None:
    assert verify_telegram_secret("meu-segredo", "meu-segredo") is True
    assert verify_telegram_secret("errado", "meu-segredo") is False
    assert verify_telegram_secret(None, "meu-segredo") is False
    assert verify_telegram_secret(None, None) is True

    markup = build_telegram_reply_markup(
        (BotButton("a", "Curto"), BotButton("b", "Botão"), BotButton("c", "Etiqueta longa 16+"))
    )
    assert markup is not None
    assert len(markup["inline_keyboard"]) == 2

    # Ignora grupo e payloads não-dict
    assert extract_telegram_event("invalido") is None
    assert (
        extract_telegram_event(
            {"message": {"chat": {"id": -100123, "type": "supergroup"}, "text": "oi"}}
        )
        is None
    )

    ev_msg = extract_telegram_event(
        {"message": {"chat": {"id": 42, "type": "private"}, "text": "/menu"}}
    )
    assert ev_msg is not None and ev_msg.chat_id == 42 and ev_msg.text == "/menu"

    ev_cb = extract_telegram_event(
        {
            "callback_query": {
                "id": "cb-1",
                "data": "flow:mcmv",
                "message": {"chat": {"id": 42}},
            }
        }
    )
    assert ev_cb is not None and ev_cb.callback_data == "flow:mcmv"

    sent_calls: list[tuple[str, dict[str, Any]]] = []

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content.decode("utf-8"))
        sent_calls.append((method, body))
        if method == "getUpdates":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": [
                        {
                            "update_id": 700,
                            "message": {"chat": {"id": 42, "type": "private"}, "text": "/mcmv"},
                        }
                    ],
                },
            )
        return httpx.Response(200, json={"ok": True, "result": True})

    cfg = TelegramConfig(bot_token="12345:FAKE_TOKEN", api_base_url="https://api.telegram.test")

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(_mock_handler)) as raw_client:
            tg = TelegramBotClient(cfg, client=raw_client)
            engine = ChatEngine(reference_date_provider=_fixed_ref_date)
            await run_telegram_polling(
                cfg,
                engine=engine,
                client=tg,
                stop_after_iterations=1,
                poll_timeout=1,
            )
            processed = await process_telegram_update(
                {
                    "callback_query": {
                        "id": "cb-9",
                        "data": "mcmv_area:urbana",
                        "message": {"chat": {"id": 42}},
                    }
                },
                engine,
                tg,
            )
            assert processed is True

    anyio.run(_run)
    methods = [m for m, _ in sent_calls]
    assert "setMyCommands" in methods
    assert "getUpdates" in methods
    assert "answerCallbackQuery" in methods
    assert methods.count("sendMessage") == 2
    first_send = next(b for m, b in sent_calls if m == "sendMessage")
    assert first_send["parse_mode"] == "HTML"
    assert "<b>Minha Casa, Minha Vida" in first_send["text"]


def test_whatsapp_adapter_signature_payloads_and_client() -> None:
    secret = "app-secret-xyz"
    raw = b'{"entry":[]}'
    valid_sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    assert verify_whatsapp_signature(raw, valid_sig, secret) is True
    assert verify_whatsapp_signature(raw, "sha256=deadbeef", secret) is False
    assert verify_whatsapp_signature(raw, None, secret) is False

    assert extract_whatsapp_events("nao-dict") == []
    events = extract_whatsapp_events(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {
                                        "from": "5511988887777",
                                        "id": "wamid.1",
                                        "type": "text",
                                        "text": {"body": "oi"},
                                    },
                                    {
                                        "from": "5511988887777",
                                        "id": "wamid.2",
                                        "type": "interactive",
                                        "interactive": {"button_reply": {"id": "flow:mcmv"}},
                                    },
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    )
    assert len(events) == 2
    assert events[0].text == "oi"
    assert events[1].callback_data == "flow:mcmv"

    p_text = build_whatsapp_payload(to_wa_id="123", reply=BotReply("Olá"))
    assert p_text["type"] == "text"

    p_btns = build_whatsapp_payload(
        to_wa_id="123",
        reply=BotReply("Escolha", buttons=(BotButton("a", "Sim"), BotButton("b", "Não"))),
    )
    assert p_btns["type"] == "interactive"
    assert p_btns["interactive"]["type"] == "button"

    p_list = build_whatsapp_payload(
        to_wa_id="123",
        reply=BotReply(
            "Menu",
            buttons=(
                BotButton("1", "Um"),
                BotButton("2", "Dois"),
                BotButton("3", "Três"),
                BotButton("4", "Quatro"),
            ),
        ),
    )
    assert p_list["interactive"]["type"] == "list"
    assert len(p_list["interactive"]["action"]["sections"][0]["rows"]) == 4

    captured: list[dict[str, Any]] = []

    def _wa_mock(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"messages": [{"id": "wamid.out"}]})

    cfg = WhatsAppConfig(
        access_token="wa-tok",
        phone_number_id="100200",
        verify_token="verif",
        app_secret=secret,
        graph_base_url="https://graph.test",
    )

    async def _send() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(_wa_mock)) as raw_http:
            wa = WhatsAppCloudClient(cfg, client=raw_http)
            await wa.send_reply("5511988887777", BotReply("Teste"))

    anyio.run(_send)
    assert captured[0]["text"]["body"] == "Teste"


def test_http_webhooks_telegram_and_whatsapp(monkeypatch: pytest.MonkeyPatch) -> None:
    # Sem credenciais configuradas -> 503 no-store em ambos webhooks
    for var in [
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_WEBHOOK_SECRET",
        "WHATSAPP_ACCESS_TOKEN",
        "WHATSAPP_PHONE_NUMBER_ID",
        "WHATSAPP_VERIFY_TOKEN",
        "WHATSAPP_APP_SECRET",
    ]:
        monkeypatch.delenv(var, raising=False)

    app_unconf = create_http_app(serve_web=False)
    with TestClient(app_unconf) as client:
        r_tg_503 = client.post("/webhooks/telegram", json={"update_id": 1})
        assert r_tg_503.status_code == 503
        assert r_tg_503.headers["cache-control"] == "no-store"

        r_wa_get_503 = client.get("/webhooks/whatsapp")
        assert r_wa_get_503.status_code == 503

        r_wa_post_503 = client.post("/webhooks/whatsapp", json={"entry": []})
        assert r_wa_post_503.status_code == 503

    # Configurado com mocks de rede
    tg_calls: list[tuple[str, dict[str, Any]]] = []
    wa_sent: list[dict[str, Any]] = []

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:TEST")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "tg-secret")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "wa-token")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "999")
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "meta-verify")
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "meta-secret")

    def _tg_handler(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        tg_calls.append((method, json.loads(request.content.decode("utf-8"))))
        return httpx.Response(200, json={"ok": True, "result": True})

    def _wa_handler(request: httpx.Request) -> httpx.Response:
        wa_sent.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"messages": [{"id": "wamid.ok"}]})

    async def _run_webhook_tests() -> None:
        async with (
            httpx.AsyncClient(transport=httpx.MockTransport(_tg_handler)) as tg_http,
            httpx.AsyncClient(transport=httpx.MockTransport(_wa_handler)) as wa_http,
        ):
            tg_client = TelegramBotClient(TelegramConfig("123:TEST"), client=tg_http)
            wa_client = WhatsAppCloudClient(
                WhatsAppConfig("wa-token", "999", "meta-verify", "meta-secret"),
                client=wa_http,
            )
            app = create_http_app(
                serve_web=False,
                bot_engine=ChatEngine(reference_date_provider=_fixed_ref_date),
                telegram_client=tg_client,
                whatsapp_client=wa_client,
            )
            with TestClient(app) as client:
                # Telegram segredo errado -> 403
                bad_tg = client.post(
                    "/webhooks/telegram",
                    headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
                    json={"update_id": 1},
                )
                assert bad_tg.status_code == 403

                # Telegram segredo correto -> 200 e responde no mock
                ok_tg = client.post(
                    "/webhooks/telegram",
                    headers={"X-Telegram-Bot-Api-Secret-Token": "tg-secret"},
                    json={
                        "update_id": 2,
                        "message": {"chat": {"id": 1001, "type": "private"}, "text": "/mcmv"},
                    },
                )
                assert ok_tg.status_code == 200
                assert ok_tg.json()["processed"] is True

                # WhatsApp GET handshake
                bad_get = client.get(
                    "/webhooks/whatsapp",
                    params={
                        "hub.mode": "subscribe",
                        "hub.verify_token": "wrong",
                        "hub.challenge": "12345",
                    },
                )
                assert bad_get.status_code == 403

                ok_get = client.get(
                    "/webhooks/whatsapp",
                    params={
                        "hub.mode": "subscribe",
                        "hub.verify_token": "meta-verify",
                        "hub.challenge": "CHALLENGE_OK",
                    },
                )
                assert ok_get.status_code == 200
                assert ok_get.text == "CHALLENGE_OK"

                # WhatsApp POST com assinatura HMAC-SHA256
                wa_body = json.dumps(
                    {
                        "entry": [
                            {
                                "changes": [
                                    {
                                        "value": {
                                            "messages": [
                                                {
                                                    "from": "5511999990000",
                                                    "id": "m1",
                                                    "type": "text",
                                                    "text": {"body": "/mcmv"},
                                                }
                                            ]
                                        }
                                    }
                                ]
                            }
                        ]
                    }
                ).encode("utf-8")

                bad_wa = client.post(
                    "/webhooks/whatsapp",
                    content=wa_body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Hub-Signature-256": "sha256=invalido",
                    },
                )
                assert bad_wa.status_code == 403

                good_sig = "sha256=" + hmac.new(b"meta-secret", wa_body, hashlib.sha256).hexdigest()
                ok_wa = client.post(
                    "/webhooks/whatsapp",
                    content=wa_body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Hub-Signature-256": good_sig,
                    },
                )
                assert ok_wa.status_code == 200
                assert ok_wa.json()["processed"] == 1

    anyio.run(_run_webhook_tests)
    cmd_calls = [payload for method, payload in tg_calls if method == "setMyCommands"]
    msg_calls = [payload for method, payload in tg_calls if method == "sendMessage"]
    assert len(cmd_calls) == 1
    assert cmd_calls[0]["commands"] == TELEGRAM_COMMANDS
    assert len(msg_calls) == 1
    assert msg_calls[0]["chat_id"] == 1001
    assert len(wa_sent) == 1
    assert wa_sent[0]["to"] == "5511999990000"
    assert wa_sent[0]["interactive"]["type"] == "button"


def test_telegram_client_silences_httpx_and_hides_token_on_error() -> None:
    cmds = {item["command"] for item in TELEGRAM_COMMANDS}
    assert {"salario", "rescisao"}.issubset(cmds)

    secret_token = "999999:SECRET_TOKEN_SHOULD_NOT_LEAK"
    transport = httpx.MockTransport(
        lambda _req: httpx.Response(401, json={"ok": False, "description": "Unauthorized"})
    )

    async def _run() -> None:
        async with (
            httpx.AsyncClient(transport=transport) as raw_client,
            TelegramBotClient(TelegramConfig(secret_token), client=raw_client) as tg,
        ):
            assert logging.getLogger("httpx").level >= logging.WARNING
            assert logging.getLogger("httpcore").level >= logging.WARNING
            with pytest.raises(RuntimeError) as exc_info:
                await tg.get_webhook_info()
            assert exc_info.value.__cause__ is None
            assert secret_token not in str(exc_info.value)

    anyio.run(_run)


def test_bot_categories_submenus_and_telegram_commands() -> None:
    import re

    from direitos_br.bot.engine import (
        _LEGACY_FLOWS,
        CATEGORIES,
        DECLARATIVE_FLOWS,
        SUBMENU_INSS_BENEF,
        ChatEngine,
        contains_possible_pii,
    )
    from direitos_br.bot.telegram import TELEGRAM_COMMANDS

    engine = ChatEngine(hmac_key=b"test-cats-and-commands-key")
    menu = engine.handle_event(channel="telegram", raw_user_id="u_menu", text="/menu")
    assert len(menu.buttons) == 8
    assert [b.id for b in menu.buttons] == [f"cat:{cid}" for cid in CATEGORIES]

    seen_flows: set[str] = set()
    for cid in CATEGORIES:
        cat_reply = engine.handle_event(
            channel="telegram",
            raw_user_id="u_menu",
            callback_data=f"cat:{cid}",
        )
        assert 1 <= len(cat_reply.buttons) <= 10
        assert cat_reply.buttons[-1].id == "menu"
        for btn in cat_reply.buttons:
            assert 1 <= len(btn.label) <= 20
            assert len(btn.id.encode("utf-8")) <= 64
            if btn.id.startswith("flow:"):
                seen_flows.add(btn.id.split(":", 1)[1])

    sub_reply = engine.handle_event(
        channel="telegram",
        raw_user_id="u_menu",
        callback_data="sub:inss_benef",
    )
    assert sub_reply.buttons == SUBMENU_INSS_BENEF
    assert 1 <= len(sub_reply.buttons) <= 10
    for btn in sub_reply.buttons:
        if btn.id.startswith("flow:"):
            seen_flows.add(btn.id.split(":", 1)[1])

    all_expected_flows = _LEGACY_FLOWS | set(DECLARATIVE_FLOWS)
    assert len(all_expected_flows) == 53
    assert seen_flows == all_expected_flows

    seen_cmds: set[str] = set()
    for idx, entry in enumerate(TELEGRAM_COMMANDS):
        cmd = entry["command"]
        assert re.fullmatch(r"[a-z0-9_]{1,32}", cmd), cmd
        assert cmd not in seen_cmds, cmd
        seen_cmds.add(cmd)

        reply = engine.handle_event(
            channel="telegram",
            raw_user_id=f"u_cmd_{idx}",
            text=f"/{cmd}",
        )
        if cmd == "menu":
            assert len(reply.buttons) == 8
        elif cmd == "privacidade":
            assert "Zero-PII" in reply.text
        else:
            assert "Pergunta 1/" in reply.text, (cmd, reply.text)

    mention_reply = engine.handle_event(
        channel="telegram",
        raw_user_id="u_mention",
        text="/ferias@direitos_br_bot",
    )
    assert "Pergunta 1/" in mention_reply.text

    for pii_sample in (
        "minha cnh 123456",
        "chave pix: abc",
        "placa: ABC1D23",
        "cns: 123",
        "agencia: 0001",
    ):
        assert contains_possible_pii(pii_sample) is not None, pii_sample
        blocked = engine.handle_event(
            channel="telegram",
            raw_user_id="u_pii",
            text=pii_sample,
        )
        assert "descartada imediatamente" in blocked.text


def test_chat_engine_all_43_new_flows_end_to_end() -> None:
    from decimal import Decimal

    from direitos_br.bot.engine import DECLARATIVE_FLOWS, ChatEngine
    from direitos_br.bot.telegram import build_telegram_reply_markup
    from direitos_br.bot.whatsapp import build_whatsapp_payload

    assert len(DECLARATIVE_FLOWS) == 45

    def _run_declarative(
        flow_id: str,
        overrides: dict[str, str] | None = None,
        *,
        user_suffix: str = "default",
    ) -> None:
        engine = ChatEngine(hmac_key=b"test-43-flows-key")
        flow = DECLARATIVE_FLOWS[flow_id]
        uid = f"u_{flow_id}_{user_suffix}"
        reply = engine.handle_event(
            channel="telegram",
            raw_user_id=uid,
            callback_data=f"flow:{flow_id}",
        )
        wanted = dict(overrides or {})

        for _step_guard in range(25):
            if [b.id for b in reply.buttons] == [
                f"flow:{flow.flow_id}",
                f"cat:{flow.category_id}",
                "menu",
            ]:
                break

            q_btns = [b for b in reply.buttons if b.id.startswith("q:")]
            matched_q = next(
                (q for q in flow.questions if q.prompt in reply.text),
                None,
            )

            if matched_q is not None and matched_q.key in wanted:
                ans = wanted[matched_q.key]
                matching_btn = next(
                    (b for b in q_btns if b.id.endswith(f":{ans}")),
                    None,
                )
                if matching_btn is not None:
                    reply = engine.handle_event(
                        channel="telegram",
                        raw_user_id=uid,
                        callback_data=matching_btn.id,
                    )
                else:
                    reply = engine.handle_event(
                        channel="telegram",
                        raw_user_id=uid,
                        text=ans,
                    )
            elif q_btns:
                reply = engine.handle_event(
                    channel="telegram",
                    raw_user_id=uid,
                    callback_data=q_btns[0].id,
                )
            elif matched_q is not None:
                if matched_q.kind == "decimal":
                    fallback = str(max(matched_q.min_decimal or Decimal("0"), Decimal("1000")))
                else:
                    fallback = str(max(matched_q.min_int, 1))
                reply = engine.handle_event(
                    channel="telegram",
                    raw_user_id=uid,
                    text=fallback,
                )
            else:
                raise AssertionError(f"Could not determine next input for {flow_id}: {reply}")
        else:
            raise AssertionError(f"Flow {flow_id} exceeded max steps without completing")

        assert len(reply.text) <= 1024, (flow_id, len(reply.text), reply.text)
        assert f"https://vstiago.github.io/direitos-br/{flow.web_slug}/" in reply.text, flow_id
        assert [b.id for b in reply.buttons] == [
            f"flow:{flow.flow_id}",
            f"cat:{flow.category_id}",
            "menu",
        ]

        tg_markup = build_telegram_reply_markup(reply.buttons)
        assert tg_markup is not None and len(tg_markup["inline_keyboard"]) >= 1
        wa_payload = build_whatsapp_payload(to_wa_id="5511999999999", reply=reply)
        assert len(wa_payload["interactive"]["body"]["text"]) <= 1024

        # Garante que sessão voltou ao menu após finalizar o fluxo
        next_menu = engine.handle_event(channel="telegram", raw_user_id=uid, text="oi")
        assert len(next_menu.buttons) == 8

    tested_flows: set[str] = set()
    for fid in DECLARATIVE_FLOWS:
        _run_declarative(fid)
        tested_flows.add(fid)

    assert tested_flows == set(DECLARATIVE_FLOWS)

    # Cobre ramificações condicionais extras dos fluxos com submenus/perguntas dinâmicas
    _run_declarative("rotativo", {"modalidade": "margem_consignavel"}, user_suffix="consig")
    _run_declarative(
        "pensao",
        {"cenario": "reajuste_anual", "base_reaj": "percentual_indice"},
        user_suffix="reaj",
    )
    _run_declarative("pensao", {"cenario": "maioridade_exoneracao"}, user_suffix="maior")
    _run_declarative("pensao", {"cenario": "revisao_valor"}, user_suffix="rev")
    _run_declarative("aneel", {"ocorrencia": "interrupcao_continuidade"}, user_suffix="interr")
    _run_declarative("anatel", {"ocorrencia": "cancelamento"}, user_suffix="canc")
    _run_declarative("anatel", {"ocorrencia": "interrupcao_servico"}, user_suffix="interr")
    _run_declarative("farmacia", {"solicitacao": "dignidade_menstrual"}, user_suffix="menst")


def test_bot_declarative_flow_validation_pii_and_cancel() -> None:
    from direitos_br.bot.engine import CATEGORIES, ChatEngine

    engine = ChatEngine(hmac_key=b"test-val-pii-cancel-key")
    uid = "u_ferias_val"

    q1 = engine.handle_event(channel="telegram", raw_user_id=uid, text="/ferias")
    assert "Pergunta 1/" in q1.text

    bad_text = engine.handle_event(channel="telegram", raw_user_id=uid, text="abc")
    assert bad_text.text.startswith("❌")
    assert "Pergunta 1/" in bad_text.text

    bad_zero = engine.handle_event(channel="telegram", raw_user_id=uid, text="0")
    assert bad_zero.text.startswith("❌")
    assert "Pergunta 1/" in bad_zero.text

    q2 = engine.handle_event(channel="telegram", raw_user_id=uid, text="4000")
    assert "Pergunta 2/" in q2.text

    # PII enviada no meio do fluxo é bloqueada sem perder o passo atual
    pii_mid = engine.handle_event(
        channel="telegram",
        raw_user_id=uid,
        text="meu cpf 123.456.789-00",
    )
    assert "política zero-PII" in pii_mid.text

    q3 = engine.handle_event(channel="telegram", raw_user_id=uid, text="20")
    assert "Pergunta 3/" in q3.text

    cancelled = engine.handle_event(channel="telegram", raw_user_id=uid, callback_data="menu")
    assert [b.id for b in cancelled.buttons] == [f"cat:{cid}" for cid in CATEGORIES]


def test_http_app_telegram_command_sync_controls_and_resilience(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_token = "999:SECRET_NO_LEAK"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", secret_token)

    calls: list[str] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(200, json={"ok": True, "result": True})

    def _err_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(500, json={"ok": False, "description": "Telegram error"})

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(_ok_handler)) as ok_http:
            ok_client = TelegramBotClient(TelegramConfig(secret_token), client=ok_http)

            # 1) Opt-out via env var
            monkeypatch.setenv("TELEGRAM_SYNC_COMMANDS_ON_STARTUP", "false")
            app_env_off = create_http_app(serve_web=False, telegram_client=ok_client)
            with TestClient(app_env_off) as client:
                assert client.get("/health").status_code == 200
            assert calls == []

            # 2) Opt-out via explicit parameter
            monkeypatch.delenv("TELEGRAM_SYNC_COMMANDS_ON_STARTUP", raising=False)
            app_param_off = create_http_app(
                serve_web=False,
                telegram_client=ok_client,
                sync_telegram_commands=False,
            )
            with TestClient(app_param_off) as client:
                assert client.get("/health").status_code == 200
            assert calls == []

        # 3) Falha HTTP não derruba startup nem vaza token em logs
        async with httpx.AsyncClient(transport=httpx.MockTransport(_err_handler)) as err_http:
            err_client = TelegramBotClient(TelegramConfig(secret_token), client=err_http)
            app_resilient = create_http_app(serve_web=False, telegram_client=err_client)
            with caplog.at_level(logging.WARNING), TestClient(app_resilient) as client:
                assert client.get("/health").status_code == 200
            assert calls == ["setMyCommands"]
            assert "Não foi possível sincronizar comandos do Telegram no startup." in caplog.text
            assert secret_token not in caplog.text

    anyio.run(_run)


def test_cli_telegram_set_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    from click.testing import CliRunner

    from direitos_br.cli import main

    called: list[str] = []

    async def _fake_set_my_commands(self: TelegramBotClient) -> bool:
        called.append(self._config.bot_token)
        return True

    monkeypatch.setattr(TelegramBotClient, "set_my_commands", _fake_set_my_commands)
    runner = CliRunner()
    res = runner.invoke(main, ["telegram", "set-commands", "--token", "123:TEST"])
    assert res.exit_code == 0, res.output
    assert called == ["123:TEST"]
    assert str(len(TELEGRAM_COMMANDS)) in res.output


def test_juros_bancarios_and_bcb_rdr_bot_flows(monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    from direitos_br.domains.financeiro import (
        run_consultar_instituicao_bcb_rdr as real_run_rdr,
    )
    from direitos_br.domains.financeiro import (
        run_juros_bancarios as real_run_juros,
    )

    engine = ChatEngine()

    # /juros happy path (CET guard)
    r1 = engine.handle_event(channel="telegram", raw_user_id="u_j1", text="/juros")
    assert "Pergunta 1/" in r1.text
    r2 = engine.handle_event(
        channel="telegram", raw_user_id="u_j1", callback_data="q:0:veiculos_pf"
    )
    assert "Pergunta 2/" in r2.text
    for bad_mes in ("2026-13", "06/2026", "junho"):
        bad_reply = engine.handle_event(channel="telegram", raw_user_id="u_j1", text=bad_mes)
        assert "Pergunta 2/" in bad_reply.text
        assert "AAAA-MM" in bad_reply.text
        assert "numérico" not in bad_reply.text
    r3 = engine.handle_event(channel="telegram", raw_user_id="u_j1", text="2026-06")
    assert "Pergunta 3/" in r3.text
    r4 = engine.handle_event(channel="telegram", raw_user_id="u_j1", text="4,5")
    assert "Pergunta 4/" in r4.text
    final_j = engine.handle_event(
        channel="telegram", raw_user_id="u_j1", callback_data="q:3:cet_ou_estimada"
    )
    assert "Tema 27" in final_j.text
    assert "CET" in final_j.text
    assert "https://vstiago.github.io/direitos-br/juros-bancarios/" in final_j.text

    # Alias command routing & explicit padrao button label
    assert (
        "Pergunta 1/"
        in engine.handle_event(channel="telegram", raw_user_id="u_j2", text="/juros-bancarios").text
    )
    engine.handle_event(channel="telegram", raw_user_id="u_j2", callback_data="q:0:veiculos_pf")
    engine.handle_event(channel="telegram", raw_user_id="u_j2", callback_data="q:1:padrao")
    engine.handle_event(channel="telegram", raw_user_id="u_j2", text="2,5")
    padrao_final = engine.handle_event(
        channel="telegram", raw_user_id="u_j2", callback_data="q:3:juros_puros"
    )
    assert "(padrão)" in padrao_final.text

    # /bancos happy path + Zero-PII reminder + text hint + mandatory notices
    b1 = engine.handle_event(channel="telegram", raw_user_id="u_b1", text="/bancos")
    assert "Zero-PII" in b1.text
    assert "CPF" in b1.text
    bad_b = engine.handle_event(channel="telegram", raw_user_id="u_b1", text="a")
    assert "texto válido" in bad_b.text
    assert "numérico" not in bad_b.text
    final_b = engine.handle_event(channel="telegram", raw_user_id="u_b1", text="itau")
    assert "BCB RDR" in final_b.text
    assert "NÃO faz recomendação comercial" in final_b.text
    assert "NÃO taxa de solução" in final_b.text
    assert "voluntária" in final_b.text
    assert "sem denominador de clientes" in final_b.text
    assert "20 dias" in final_b.text
    assert "https://vstiago.github.io/direitos-br/ranking-bancos-bcb/" in final_b.text

    for cmd in ("/bcb", "/rdr"):
        rb = engine.handle_event(channel="telegram", raw_user_id=f"u_{cmd}", text=cmd)
        assert "Pergunta 1/" in rb.text

    # Graceful unavailable catalog handling
    missing_dir = Path("/tmp/direitos-br-missing-bcb-catalog-bot-test")
    monkeypatch.setattr(
        "direitos_br.bot.flows_domains.run_juros_bancarios",
        lambda inp, reference_date=None: real_run_juros(
            inp, reference_date=reference_date, data_dir=missing_dir
        ),
    )
    monkeypatch.setattr(
        "direitos_br.bot.flows_domains.run_consultar_instituicao_bcb_rdr",
        lambda inp: real_run_rdr(inp, data_dir=missing_dir),
    )
    engine.handle_event(channel="telegram", raw_user_id="u_jm", text="/juros")
    engine.handle_event(channel="telegram", raw_user_id="u_jm", callback_data="q:0:veiculos_pf")
    engine.handle_event(channel="telegram", raw_user_id="u_jm", text="2026-06")
    engine.handle_event(channel="telegram", raw_user_id="u_jm", text="2,5")
    jm_final = engine.handle_event(
        channel="telegram", raw_user_id="u_jm", callback_data="q:3:juros_puros"
    )
    assert "indisponível" in jm_final.text
    assert "direitos-br data sync bcb" in jm_final.text

    engine.handle_event(channel="telegram", raw_user_id="u_bm", text="/bancos")
    bm_final = engine.handle_event(channel="telegram", raw_user_id="u_bm", text="itau")
    assert "indisponível" in bm_final.text
    assert "direitos-br data sync bcb" in bm_final.text


def test_juros_and_bancos_bot_edge_cases_and_pii_rejection() -> None:
    engine = ChatEngine()

    # M-066: direct CPF and email in /bancos text step rejected without echoing PII
    for secret in ("123.456.789-00", "joao.silva@example.com"):
        engine.handle_event(channel="telegram", raw_user_id=f"u_pii_{secret}", text="/bancos")
        reply = engine.handle_event(channel="telegram", raw_user_id=f"u_pii_{secret}", text=secret)
        assert secret not in reply.text
        assert "Zero-PII" in reply.text or "pesso" in reply.text.lower()

    # M-071: consulta="x" (minLength=2) rejected with text hint (not numeric)
    engine.handle_event(channel="telegram", raw_user_id="u_short", text="/bancos")
    short_reply = engine.handle_event(channel="telegram", raw_user_id="u_short", text="x")
    assert "texto válido" in short_reply.text
    assert "numérico" not in short_reply.text

    # M-068 + M-071: fora_da_janela_bcb ("2010-06") never prints "None", plus dot decimal "2.5"
    engine.handle_event(channel="telegram", raw_user_id="u_pre", text="/juros")
    engine.handle_event(channel="telegram", raw_user_id="u_pre", callback_data="q:0:veiculos_pf")
    engine.handle_event(channel="telegram", raw_user_id="u_pre", text="2010-06")
    engine.handle_event(channel="telegram", raw_user_id="u_pre", text="2.5")
    pre_final = engine.handle_event(
        channel="telegram", raw_user_id="u_pre", callback_data="q:3:juros_puros"
    )
    assert "None" not in pre_final.text
    assert "2011-03" in pre_final.text
    # M-069: veiculos_pf must NOT cite Res. CMN 4.765/2019 (cheque especial only)
    assert "4.765" not in pre_final.text

    # M-069 + M-068: cheque_especial cites CMN 4.765 and renders PT-BR Tema 27 label
    engine.handle_event(channel="telegram", raw_user_id="u_ce", text="/juros")
    engine.handle_event(channel="telegram", raw_user_id="u_ce", callback_data="q:0:cheque_especial")
    engine.handle_event(channel="telegram", raw_user_id="u_ce", text="2026-06")
    engine.handle_event(channel="telegram", raw_user_id="u_ce", text="9.5")
    ce_final = engine.handle_event(
        channel="telegram", raw_user_id="u_ce", callback_data="q:3:juros_puros"
    )
    assert "4.765/2019" in ce_final.text
    assert "Acima do teto legal/regulatório" in ce_final.text
    assert "teto_regulatorio_excedido" not in ce_final.text
