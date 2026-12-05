"""Servidor ASGI de produção (Cloud Run): MCP Streamable HTTP + API REST zero-PII + Web UI."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.datastructures import MutableHeaders
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from direitos_br import __version__
from direitos_br.engine import (
    run_abono_salarial,
    run_checkup,
    run_inss_retirement,
    run_pronaf,
    run_seguro_desemprego,
)
from direitos_br.mcp_server import mcp
from direitos_br.models import (
    AbonoSalarialInput,
    HouseholdProfile,
    InssProfile,
    PronafProfile,
    SeguroDesempregoInput,
    StrictZeroPIIModel,
)
from direitos_br.params import list_parameter_versions, load_params
from direitos_br.rules.bolsa_familia import (
    evaluate_bolsa_familia,
    simulate_bolsa_familia_job_transition,
)
from direitos_br.rules.bpc_loas import evaluate_bpc_loas

logger = logging.getLogger(__name__)

MAX_JSON_BODY_BYTES = 65_536


class _PayloadTooLargeError(Exception):
    """Exceção interna para corpos JSON acima de 64 KB."""


class JobTransitionRequest(StrictZeroPIIModel):
    """Requisição anônima para simulação de transição para emprego formal no Bolsa Família."""

    perfil: HouseholdProfile
    salario_bruto_proposto: Decimal = Field(
        ge=Decimal("0.00"),
        description="Salário bruto mensal proposto em reais (R$).",
    )
    coorte_protecao: Literal["post_2025_07", "pre_2025_07"] | None = Field(
        default=None,
        description="Sobrescrita opcional da coorte da Regra de Proteção.",
    )


class _SecurityHeadersMiddleware:
    """Adiciona cabeçalhos de segurança e desativa cache em respostas dinâmicas."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        no_store = path.startswith("/api/") or path == "/mcp" or path.startswith("/mcp/")

        async def _send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("x-content-type-options", "nosniff")
                headers.setdefault("referrer-policy", "no-referrer")
                headers.setdefault("x-frame-options", "DENY")
                if no_store:
                    headers["cache-control"] = "no-store"
            await send(message)

        await self.app(scope, receive, _send_wrapper)


def _parse_query_date(request: Request) -> date | None:
    raw = request.query_params.get("data_referencia")
    if raw is None or not raw.strip():
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValueError(
            f"Parâmetro 'data_referencia' inválido: '{raw}'. Use o formato ISO YYYY-MM-DD."
        ) from exc


async def _read_json_body(request: Request, max_bytes: int = MAX_JSON_BODY_BYTES) -> Any:
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > max_bytes:
                raise _PayloadTooLargeError(
                    f"Corpo da requisição excede o limite de {max_bytes} bytes."
                )
        except ValueError:
            pass

    chunks: list[bytes] = []
    total_size = 0
    async for chunk in request.stream():
        total_size += len(chunk)
        if total_size > max_bytes:
            raise _PayloadTooLargeError(
                f"Corpo da requisição excede o limite de {max_bytes} bytes."
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if not raw_bytes.strip():
        raise ValueError("Corpo JSON vazio.")

    try:
        return json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc


def _sanitize_validation_errors(exc: ValidationError) -> list[dict[str, Any]]:
    """Remove os valores de entrada (`input`) para jamais refletir ou vazar PII rejeitado."""
    sanitized: list[dict[str, Any]] = []
    for err in exc.errors():
        sanitized.append(
            {
                "loc": [part if isinstance(part, int) else str(part) for part in err["loc"]],
                "msg": str(err["msg"]),
                "type": str(err["type"]),
            }
        )
    return sanitized


async def _parse_model_request[ModelT: BaseModel](
    request: Request,
    model_cls: type[ModelT],
) -> tuple[ModelT, date | None]:
    ref_date = _parse_query_date(request)
    raw_data = await _read_json_body(request)
    model = model_cls.model_validate(raw_data)
    return model, ref_date


def _parse_csv_env(name: str) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _resolve_web_dir(web_dir: Path | str | None) -> Path | None:
    if web_dir is not None:
        candidate = Path(web_dir)
        return candidate if candidate.is_dir() else None

    env_dir = os.environ.get("DIREITOS_BR_WEB_DIR", "").strip()
    if env_dir:
        candidate = Path(env_dir)
        return candidate if candidate.is_dir() else None

    repo_web = Path(__file__).resolve().parents[2] / "web"
    return repo_web if repo_web.is_dir() else None


def _build_transport_security(allowed_hosts: list[str] | None) -> TransportSecuritySettings:
    hosts = (
        allowed_hosts if allowed_hosts is not None else _parse_csv_env("DIREITOS_BR_ALLOWED_HOSTS")
    )
    if hosts:
        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=hosts,
        )
    return TransportSecuritySettings(enable_dns_rebinding_protection=False)


async def _health_endpoint(_request: Request) -> Response:
    return JSONResponse(
        {
            "status": "ok",
            "service": "direitos-br",
            "version": __version__,
            "zero_pii": True,
            "mcp_endpoint": "/mcp",
        }
    )


async def _params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)

    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in list_parameter_versions()],
        }
    )


async def _checkup_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, HouseholdProfile)
        result = run_checkup(profile, reference_date=ref_date)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _bolsa_familia_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, HouseholdProfile)
        params = load_params(ref_date)
        result = evaluate_bolsa_familia(profile, params)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _bpc_loas_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, HouseholdProfile)
        params = load_params(ref_date)
        result = evaluate_bpc_loas(profile, params)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _simular_emprego_bf_endpoint(request: Request) -> Response:
    try:
        payload, ref_date = await _parse_model_request(request, JobTransitionRequest)
        params = load_params(ref_date)
        result = simulate_bolsa_familia_job_transition(
            profile=payload.perfil,
            salario_bruto_proposto=payload.salario_bruto_proposto,
            params=params,
            coorte_protecao=payload.coorte_protecao,
        )
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _seguro_desemprego_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, SeguroDesempregoInput)
        result = run_seguro_desemprego(profile, reference_date=ref_date)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _abono_salarial_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AbonoSalarialInput)
        result = run_abono_salarial(profile, reference_date=ref_date)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _inss_aposentadoria_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, InssProfile)
        result = run_inss_retirement(profile, reference_date=ref_date)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _pronaf_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PronafProfile)
        result = run_pronaf(profile, reference_date=ref_date)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _root_discovery_endpoint(_request: Request) -> Response:
    return JSONResponse(
        {
            "service": "direitos-br",
            "version": __version__,
            "zero_pii": True,
            "endpoints": {
                "health": "/health",
                "mcp_streamable_http": "/mcp",
                "params": "/api/v1/params",
                "checkup": "/api/v1/checkup",
                "bolsa_familia": "/api/v1/bolsa-familia",
                "bpc_loas": "/api/v1/bpc-loas",
                "simular_emprego_bf": "/api/v1/simular-emprego-bf",
                "seguro_desemprego": "/api/v1/seguro-desemprego",
                "abono_salarial": "/api/v1/abono-salarial",
                "inss_aposentadoria": "/api/v1/inss-aposentadoria",
                "pronaf": "/api/v1/pronaf",
            },
        }
    )


def create_http_app(
    *,
    serve_web: bool = True,
    web_dir: Path | str | None = None,
    allowed_hosts: list[str] | None = None,
) -> Starlette:
    """Constrói a aplicação ASGI Starlette com MCP Streamable HTTP, API REST e Web UI."""
    transport_security = _build_transport_security(allowed_hosts)
    mcp_starlette = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=transport_security,
        host="0.0.0.0",
    )
    session_manager = mcp.session_manager

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        async with session_manager.run():
            yield

    routes: list[BaseRoute] = [
        Route("/health", endpoint=_health_endpoint, methods=["GET"]),
        Route("/api/v1/params", endpoint=_params_endpoint, methods=["GET"]),
        Route("/api/v1/checkup", endpoint=_checkup_endpoint, methods=["POST"]),
        Route("/api/v1/bolsa-familia", endpoint=_bolsa_familia_endpoint, methods=["POST"]),
        Route("/api/v1/bpc-loas", endpoint=_bpc_loas_endpoint, methods=["POST"]),
        Route(
            "/api/v1/simular-emprego-bf",
            endpoint=_simular_emprego_bf_endpoint,
            methods=["POST"],
        ),
        Route("/api/v1/seguro-desemprego", endpoint=_seguro_desemprego_endpoint, methods=["POST"]),
        Route("/api/v1/abono-salarial", endpoint=_abono_salarial_endpoint, methods=["POST"]),
        Route(
            "/api/v1/inss-aposentadoria",
            endpoint=_inss_aposentadoria_endpoint,
            methods=["POST"],
        ),
        Route("/api/v1/pronaf", endpoint=_pronaf_endpoint, methods=["POST"]),
    ]
    routes.extend(mcp_starlette.routes)

    resolved_web_dir = _resolve_web_dir(web_dir) if serve_web else None
    if resolved_web_dir is not None:
        routes.append(
            Mount(
                "/",
                app=StaticFiles(directory=str(resolved_web_dir), html=True),
                name="web_static",
            )
        )
    else:
        routes.append(Route("/", endpoint=_root_discovery_endpoint, methods=["GET"]))

    cors_origins = _parse_csv_env("DIREITOS_BR_CORS_ORIGINS") or ["*"]
    middleware: list[Middleware] = [
        Middleware(_SecurityHeadersMiddleware),
        Middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
            allow_headers=["*"],
            expose_headers=["Mcp-Session-Id"],
        ),
    ]

    return Starlette(
        routes=routes,
        middleware=middleware,
        lifespan=lifespan,
    )


def run_http(host: str = "0.0.0.0", port: int = 8080) -> None:
    """Inicia o servidor Uvicorn (zero access log para não registrar payloads ou URLs)."""
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(
        create_http_app(),
        host=host,
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
        access_log=False,
    )


def run_http_cli() -> None:
    """Ponto de entrada CLI `direitos-br-http` lendo `HOST` e `PORT` do ambiente."""
    host = os.environ.get("HOST", "0.0.0.0")
    raw_port = os.environ.get("PORT", "8080")
    port = int(raw_port)
    run_http(host=host, port=port)


app = create_http_app()
