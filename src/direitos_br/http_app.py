"""Servidor ASGI de produção (Cloud Run): MCP Streamable HTTP + API REST zero-PII + Web UI."""

from __future__ import annotations

import hmac
import json
import logging
import os
from collections.abc import AsyncIterator, Sequence
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

try:
    import uvicorn
    from starlette.applications import Starlette
    from starlette.datastructures import MutableHeaders
    from starlette.middleware import Middleware
    from starlette.middleware.cors import CORSMiddleware
    from starlette.requests import Request
    from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
    from starlette.routing import BaseRoute, Mount, Route
    from starlette.staticfiles import StaticFiles
    from starlette.types import ASGIApp, Message, Receive, Scope, Send
except ImportError as exc:
    raise ImportError(
        "Servidor HTTP requer o extra opcional 'http'. Instale com: pip install 'direitos-br[http]'"
    ) from exc

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, ValidationError

from direitos_br import __version__
from direitos_br.bot.engine import ChatEngine
from direitos_br.bot.telegram import (
    TelegramBotClient,
    TelegramConfig,
    process_telegram_update,
    verify_telegram_secret,
)
from direitos_br.bot.whatsapp import (
    WhatsAppCloudClient,
    WhatsAppConfig,
    extract_whatsapp_events,
    verify_whatsapp_signature,
)
from direitos_br.domains.consumidor import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelCatalogUnavailableError,
    AneelDistribuidoraTarifa,
    AneelEnergiaInput,
    AneelTarifaBrancaInput,
    AnsPlanoSaudeInput,
    CdcInput,
    find_distribuidora_by_cnpj,
    find_distribuidora_by_sigla,
    get_aneel_catalog_status,
    list_consumidor_parameter_versions,
    list_distribuidoras_by_uf,
    load_consumidor_params,
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_aneel_tarifa_branca,
    run_ans_plano_saude,
    run_cdc,
)
from direitos_br.domains.financeiro import (
    ConsultarInstituicaoBcbRdrInput,
    JurosBancariosInput,
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
    list_financeiro_parameter_versions,
    load_financeiro_params,
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)
from direitos_br.domains.financeiro.catalog import get_bcb_catalog_status
from direitos_br.domains.justica import (
    GratuidadeAcessoInput,
    PensaoAlimenticiaInput,
    list_justica_parameter_versions,
    load_justica_params,
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.domains.saude import (
    AnvisaGenericosInput,
    CnesUnidadesInput,
    FaltaSusInput,
    FarmaciaPopularInput,
    RenameInput,
    SaudeCatalogUnavailableError,
    get_saude_catalog_status,
    is_saude_catalog_available,
    list_saude_parameter_versions,
    load_saude_params,
    query_anvisa_genericos,
    query_cnes_unidades,
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.tributario import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
    list_tributario_parameter_versions,
    load_tributario_params,
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.engine import (
    run_abono_salarial,
    run_acredita,
    run_adicionais_clt,
    run_checkup,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_distrato_imovel,
    run_empregado_domestico,
    run_ferias,
    run_fgts_saque_aniversario,
    run_incapacidade_temporaria,
    run_inquilinato,
    run_inss_retirement,
    run_isencao_veiculo_pcd,
    run_mcmv,
    run_mei,
    run_move_brasil,
    run_onibus_antt,
    run_paa,
    run_passe_livre_pcd,
    run_pe_de_meia_licenciaturas,
    run_pensao_morte,
    run_prioridades_meia_entrada,
    run_pronaf,
    run_prouni_fies,
    run_reforma_casa_brasil,
    run_rescisao_clt,
    run_salario_liquido,
    run_salario_maternidade,
    run_seguro_defeso,
    run_seguro_desemprego,
    run_transito_ctb,
)
from direitos_br.mcp_server import create_mcp_server, resolve_domains
from direitos_br.models import (
    AbonoSalarialInput,
    AcreditaInput,
    AdicionaisCltInput,
    CnhSocialInput,
    ComparadorCltPjInput,
    DecimoTerceiroInput,
    DistratoImovelInput,
    EmpregadoDomesticoInput,
    FeriasInput,
    FgtsSaqueAniversarioInput,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    InquilinatoInput,
    InssProfile,
    IsencaoVeiculoPcdInput,
    McmvInput,
    MeiInput,
    MoveBrasilInput,
    OnibusAnttInput,
    PaaInput,
    PasseLivrePcdInput,
    PeDeMeiaLicenciaturasInput,
    PensaoMorteInput,
    PrioridadesMeiaEntradaInput,
    PronafProfile,
    ProuniFiesInput,
    ReformaCasaBrasilInput,
    RescisaoCltInput,
    SalarioLiquidoInput,
    SalarioMaternidadeInput,
    SeguroDefesoInput,
    SeguroDesempregoInput,
    StrictZeroPIIModel,
    TransitoCtbInput,
)
from direitos_br.openapi_spec import build_openapi_schema, render_docs_html
from direitos_br.params import list_parameter_versions, load_params
from direitos_br.rules.bolsa_familia import (
    evaluate_bolsa_familia,
    simulate_bolsa_familia_job_transition,
)
from direitos_br.rules.bpc_loas import evaluate_bpc_loas

logger = logging.getLogger(__name__)

MAX_JSON_BODY_BYTES = 65_536
MAX_WEBHOOK_BODY_BYTES = 262_144


class _PayloadTooLargeError(Exception):
    """Exceção interna para corpos JSON acima do limite configurado."""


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
        no_store = (
            path.startswith("/api/")
            or path.startswith("/webhooks/")
            or path == "/mcp"
            or path.startswith("/mcp/")
        )

        saude_deprecated = path.startswith("/api/v1/saude/")

        async def _send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("x-content-type-options", "nosniff")
                headers.setdefault("referrer-policy", "no-referrer")
                headers.setdefault("x-frame-options", "DENY")
                headers.setdefault("x-robots-tag", "noindex, nofollow")
                if no_store:
                    headers["cache-control"] = "no-store"
                if saude_deprecated:
                    headers["Deprecation"] = "true"
                    headers["Link"] = (
                        '<https://vstiago.github.io/saude-br/>; rel="successor-version"'
                    )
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


async def _read_raw_body(request: Request, max_bytes: int = MAX_JSON_BODY_BYTES) -> bytes:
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

    return b"".join(chunks)


async def _read_json_body(request: Request, max_bytes: int = MAX_JSON_BODY_BYTES) -> Any:
    raw_bytes = await _read_raw_body(request, max_bytes=max_bytes)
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


def _build_health_payload(active_domains: tuple[str, ...]) -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "direitos-br",
        "version": __version__,
        "zero_pii": True,
        "mcp_endpoint": "/mcp",
        "mcp_domains": list(active_domains),
        "mcp_scoped_endpoints": {dom: f"/mcp/{dom}" for dom in active_domains},
        "saude_catalog_available": is_saude_catalog_available(),
    }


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


async def _mcmv_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, McmvInput)
        result = run_mcmv(profile, reference_date=ref_date)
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


async def _salario_liquido_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, SalarioLiquidoInput)
        result = run_salario_liquido(profile, reference_date=ref_date)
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


async def _rescisao_clt_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, RescisaoCltInput)
        result = run_rescisao_clt(profile, reference_date=ref_date)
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


async def _ferias_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, FeriasInput)
        result = run_ferias(profile, reference_date=ref_date)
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


async def _decimo_terceiro_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, DecimoTerceiroInput)
        result = run_decimo_terceiro(profile, reference_date=ref_date)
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


async def _mei_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, MeiInput)
        result = run_mei(profile, reference_date=ref_date)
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


async def _comparador_clt_pj_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, ComparadorCltPjInput)
        result = run_comparador_clt_pj(profile, reference_date=ref_date)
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


async def _inss_incapacidade_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, IncapacidadeTemporariaInput)
        result = run_incapacidade_temporaria(profile, reference_date=ref_date)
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


async def _inss_maternidade_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, SalarioMaternidadeInput)
        result = run_salario_maternidade(profile, reference_date=ref_date)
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


async def _inss_pensao_morte_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PensaoMorteInput)
        result = run_pensao_morte(profile, reference_date=ref_date)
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


async def _prouni_fies_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, ProuniFiesInput)
        result = run_prouni_fies(profile, reference_date=ref_date)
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


async def _pe_de_meia_licenciaturas_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PeDeMeiaLicenciaturasInput)
        result = run_pe_de_meia_licenciaturas(profile, reference_date=ref_date)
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


async def _paa_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PaaInput)
        result = run_paa(profile, reference_date=ref_date)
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


async def _acredita_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AcreditaInput)
        result = run_acredita(profile, reference_date=ref_date)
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


async def _move_brasil_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, MoveBrasilInput)
        result = run_move_brasil(profile, reference_date=ref_date)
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


async def _reforma_casa_brasil_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, ReformaCasaBrasilInput)
        result = run_reforma_casa_brasil(profile, reference_date=ref_date)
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


async def _fgts_saque_aniversario_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, FgtsSaqueAniversarioInput)
        result = run_fgts_saque_aniversario(profile, reference_date=ref_date)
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


async def _inquilinato_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, InquilinatoInput)
        result = run_inquilinato(profile, reference_date=ref_date)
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


async def _distrato_imovel_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, DistratoImovelInput)
        result = run_distrato_imovel(profile, reference_date=ref_date)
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


async def _empregado_domestico_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, EmpregadoDomesticoInput)
        result = run_empregado_domestico(profile, reference_date=ref_date)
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


async def _adicionais_clt_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AdicionaisCltInput)
        result = run_adicionais_clt(profile, reference_date=ref_date)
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


async def _passe_livre_pcd_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PasseLivrePcdInput)
        result = run_passe_livre_pcd(profile, reference_date=ref_date)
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


async def _isencao_veiculo_pcd_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, IsencaoVeiculoPcdInput)
        result = run_isencao_veiculo_pcd(profile, reference_date=ref_date)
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


async def _cnh_social_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, CnhSocialInput)
        result = run_cnh_social(profile, reference_date=ref_date)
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


async def _seguro_defeso_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, SeguroDefesoInput)
        result = run_seguro_defeso(profile, reference_date=ref_date)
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


async def _onibus_antt_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, OnibusAnttInput)
        result = run_onibus_antt(profile, reference_date=ref_date)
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


async def _transito_ctb_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, TransitoCtbInput)
        result = run_transito_ctb(profile, reference_date=ref_date)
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


async def _prioridades_meia_entrada_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PrioridadesMeiaEntradaInput)
        result = run_prioridades_meia_entrada(profile, reference_date=ref_date)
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


async def _consumidor_params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_consumidor_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)

    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_consumidor_parameter_versions()
            ],
        }
    )


async def _consumidor_cdc_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, CdcInput)
        result = run_cdc(profile, reference_date=ref_date)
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


async def _consumidor_anac_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AnacVooInput)
        result = run_anac_voo(profile, reference_date=ref_date)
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


async def _consumidor_aneel_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AneelEnergiaInput)
        result = run_aneel_energia(profile, reference_date=ref_date)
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


async def _consumidor_aneel_tarifa_branca_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AneelTarifaBrancaInput)
        result = run_aneel_tarifa_branca(profile, reference_date=ref_date)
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


async def _consumidor_aneel_catalogo_status_endpoint(_request: Request) -> Response:
    status = get_aneel_catalog_status()
    payload = status.model_dump(mode="json")
    payload["data_dir"] = "[local]"
    if payload.get("erro_integridade") is not None:
        payload["erro_integridade"] = "Catálogo offline ANEEL ausente ou inválido."
    return JSONResponse(payload)


async def _consumidor_aneel_tarifas_endpoint(request: Request) -> Response:
    uf = request.query_params.get("uf", "").strip()
    sigla = request.query_params.get("sigla", "").strip()
    cnpj = request.query_params.get("cnpj", "").strip()
    if not uf and not sigla and not cnpj:
        return JSONResponse(
            {
                "error": "bad_request",
                "detail": "Informe ao menos um filtro de consulta: uf, sigla ou cnpj.",
            },
            status_code=400,
        )
    try:
        items: list[AneelDistribuidoraTarifa]
        if cnpj:
            found = find_distribuidora_by_cnpj(cnpj)
            if found is None:
                return JSONResponse(
                    {"error": "not_found", "detail": "Distribuidora não encontrada para o CNPJ."},
                    status_code=404,
                )
            items = [found]
        elif sigla:
            found = find_distribuidora_by_sigla(sigla)
            if found is None:
                return JSONResponse(
                    {"error": "not_found", "detail": "Distribuidora não encontrada para a sigla."},
                    status_code=404,
                )
            items = [found]
        else:
            items = list_distribuidoras_by_uf(uf)
        st = get_aneel_catalog_status()
    except AneelCatalogUnavailableError:
        return JSONResponse(
            {
                "error": "catalog_unavailable",
                "detail": "Catálogo offline ANEEL indisponível ou corrompido.",
            },
            status_code=503,
        )
    except ValueError as exc:
        detail = (
            "Parâmetro CNPJ inválido (informe 14 dígitos numéricos; CPF é rejeitado)."
            if cnpj
            else str(exc)
        )
        return JSONResponse({"error": "bad_request", "detail": detail}, status_code=400)

    return JSONResponse(
        {
            "total": len(items),
            "license": st.license or "ODbL",
            "snapshot_tag": st.snapshot_tag,
            "as_of": st.as_of,
            "nota_tributos": "Valores homologados sem tributos (ICMS, PIS/COFINS e COSIP).",
            "nota_cde": "b1.cde reflete apenas TUSD_CDE exato (piso conservador).",
            "nota_a4": (
                "No Grupo A4 do snapshot v1, a4.*.fio_b representa apenas energia (R$/kWh); "
                "TUSD_FioB em A4 incide em demanda (R$/kW)."
            ),
            "distribuidoras": [d.model_dump(mode="json") for d in items],
        }
    )


async def _consumidor_anatel_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AnatelTelecomInput)
        result = run_anatel_telecom(profile, reference_date=ref_date)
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


async def _consumidor_ans_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, AnsPlanoSaudeInput)
        result = run_ans_plano_saude(profile, reference_date=ref_date)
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


async def _saude_params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_saude_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)
    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_saude_parameter_versions()
            ],
        }
    )


async def _saude_farmacia_popular_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, FarmaciaPopularInput)
        result = run_farmacia_popular(profile, reference_date=ref_date)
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


async def _saude_rename_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, RenameInput)
        result = run_rename_componente(profile, reference_date=ref_date)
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


async def _saude_falta_sus_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, FaltaSusInput)
        result = run_falta_sus(profile, reference_date=ref_date)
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


async def _saude_catalogo_status_endpoint(_request: Request) -> Response:
    status = get_saude_catalog_status()
    return JSONResponse(status.model_dump(mode="json"))


async def _saude_anvisa_genericos_endpoint(request: Request) -> Response:
    try:
        model, _ = await _parse_model_request(request, AnvisaGenericosInput)
        result = query_anvisa_genericos(model)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except SaudeCatalogUnavailableError as exc:
        return JSONResponse({"error": "catalog_unavailable", "detail": str(exc)}, status_code=503)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _saude_cnes_unidades_endpoint(request: Request) -> Response:
    try:
        model, _ = await _parse_model_request(request, CnesUnidadesInput)
        result = query_cnes_unidades(model)
        return JSONResponse(result.model_dump(mode="json"))
    except _PayloadTooLargeError as exc:
        return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
    except SaudeCatalogUnavailableError as exc:
        return JSONResponse({"error": "catalog_unavailable", "detail": str(exc)}, status_code=503)
    except ValidationError as exc:
        return JSONResponse(
            {"error": "validation_error", "detail": _sanitize_validation_errors(exc)},
            status_code=422,
        )
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)


async def _financeiro_params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_financeiro_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)
    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_financeiro_parameter_versions()
            ],
        }
    )


async def _financeiro_pix_med_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PixMedBancoInput)
        result = run_pix_med_banco(profile, reference_date=ref_date)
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


async def _financeiro_rotativo_consignado_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, RotativoConsignadoInput)
        result = run_rotativo_consignado(profile, reference_date=ref_date)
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


async def _financeiro_superendividamento_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, SuperendividamentoInput)
        result = run_superendividamento(profile, reference_date=ref_date)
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


async def _financeiro_negativacao_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, NegativacaoInput)
        result = run_negativacao_spc_serasa(profile, reference_date=ref_date)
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


async def _financeiro_juros_bancarios_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, JurosBancariosInput)
        result = run_juros_bancarios(profile, reference_date=ref_date)
        if (
            result.fonte_dados_bcb == "catalogo_nao_baixado"
            and profile.taxa_media_bcb_manual_am_pct is None
        ):
            return JSONResponse(
                {
                    "error": "catalog_unavailable",
                    "detail": "Catálogo offline BCB indisponível ou corrompido.",
                },
                status_code=503,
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


async def _financeiro_bcb_rdr_endpoint(request: Request) -> Response:
    try:
        profile, _ref_date = await _parse_model_request(request, ConsultarInstituicaoBcbRdrInput)
        result = run_consultar_instituicao_bcb_rdr(profile)
        if result.fonte_dados == "catalogo_nao_baixado":
            return JSONResponse(
                {
                    "error": "catalog_unavailable",
                    "detail": "Catálogo offline BCB indisponível ou corrompido.",
                },
                status_code=503,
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


async def _financeiro_bcb_status_endpoint(_request: Request) -> Response:
    status = get_bcb_catalog_status()
    payload = status.model_dump(mode="json")
    payload["data_dir"] = "[local]"
    if payload.get("erro_integridade") is not None:
        payload["erro_integridade"] = "Catálogo offline BCB ausente ou inválido."
    return JSONResponse(payload)


async def _tributario_params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_tributario_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)
    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_tributario_parameter_versions()
            ],
        }
    )


async def _tributario_ir_doenca_grave_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, IrDoencaGraveInput)
        result = run_ir_doenca_grave(profile, reference_date=ref_date)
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


async def _tributario_irpf_anual_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, IrpfAnualInput)
        result = run_irpf_anual(profile, reference_date=ref_date)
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


async def _tributario_cashback_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, CashbackReformaInput)
        result = run_cashback_reforma(profile, reference_date=ref_date)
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


async def _justica_params_endpoint(request: Request) -> Response:
    try:
        ref_date = _parse_query_date(request)
        active = load_justica_params(ref_date)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)
    return JSONResponse(
        {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_justica_parameter_versions()
            ],
        }
    )


async def _justica_gratuidade_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, GratuidadeAcessoInput)
        result = run_gratuidade_acesso(profile, reference_date=ref_date)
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


async def _justica_pensao_endpoint(request: Request) -> Response:
    try:
        profile, ref_date = await _parse_model_request(request, PensaoAlimenticiaInput)
        result = run_pensao_alimenticia(profile, reference_date=ref_date)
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


def _build_root_discovery_payload(active_domains: tuple[str, ...]) -> dict[str, Any]:
    return {
        "service": "direitos-br",
        "version": __version__,
        "zero_pii": True,
        "mcp_domains": list(active_domains),
        "mcp_scoped_endpoints": {dom: f"/mcp/{dom}" for dom in active_domains},
        "saude_catalog_available": is_saude_catalog_available(),
        "endpoints": {
            "health": "/health",
            "openapi": "/openapi.json",
            "docs": "/docs",
            "mcp_streamable_http": "/mcp",
            "params": "/api/v1/params",
            "checkup": "/api/v1/checkup",
            "bolsa_familia": "/api/v1/bolsa-familia",
            "bpc_loas": "/api/v1/bpc-loas",
            "simular_emprego_bf": "/api/v1/simular-emprego-bf",
            "seguro_desemprego": "/api/v1/seguro-desemprego",
            "abono_salarial": "/api/v1/abono-salarial",
            "inss_aposentadoria": "/api/v1/inss-aposentadoria",
            "inss_incapacidade": "/api/v1/inss-incapacidade",
            "inss_maternidade": "/api/v1/inss-maternidade",
            "inss_pensao_morte": "/api/v1/inss-pensao-morte",
            "pronaf": "/api/v1/pronaf",
            "mcmv": "/api/v1/mcmv",
            "reforma_casa_brasil": "/api/v1/reforma-casa-brasil",
            "inquilinato": "/api/v1/inquilinato",
            "distrato_imovel": "/api/v1/distrato-imovel",
            "salario_liquido": "/api/v1/salario-liquido",
            "rescisao_clt": "/api/v1/rescisao-clt",
            "fgts_saque_aniversario": "/api/v1/fgts-saque-aniversario",
            "empregado_domestico": "/api/v1/empregado-domestico",
            "adicionais_clt": "/api/v1/adicionais-clt",
            "ferias": "/api/v1/ferias",
            "decimo_terceiro": "/api/v1/decimo-terceiro",
            "mei": "/api/v1/mei",
            "clt_vs_pj": "/api/v1/clt-vs-pj",
            "prouni_fies": "/api/v1/prouni-fies",
            "pe_de_meia_licenciaturas": "/api/v1/pe-de-meia-licenciaturas",
            "paa": "/api/v1/paa",
            "acredita": "/api/v1/acredita",
            "move_brasil": "/api/v1/move-brasil",
            "passe_livre_pcd": "/api/v1/passe-livre-pcd",
            "isencao_veiculo_pcd": "/api/v1/isencao-veiculo-pcd",
            "cnh_social": "/api/v1/cnh-social",
            "seguro_defeso": "/api/v1/seguro-defeso",
            "consumidor_params": "/api/v1/consumidor/params",
            "consumidor_cdc": "/api/v1/consumidor/cdc",
            "consumidor_anac": "/api/v1/consumidor/anac",
            "consumidor_aneel": "/api/v1/consumidor/aneel",
            "consumidor_aneel_tarifa_branca": "/api/v1/consumidor/aneel/tarifa-branca",
            "consumidor_aneel_catalogo_status": "/api/v1/consumidor/aneel/catalogo/status",
            "consumidor_aneel_tarifas": "/api/v1/consumidor/aneel/tarifas",
            "consumidor_anatel": "/api/v1/consumidor/anatel",
            "consumidor_ans": "/api/v1/consumidor/ans",
            "saude_params": "/api/v1/saude/params",
            "saude_farmacia_popular": "/api/v1/saude/farmacia-popular",
            "saude_rename": "/api/v1/saude/rename",
            "saude_falta_sus": "/api/v1/saude/falta-sus",
            "saude_catalogo_status": "/api/v1/saude/catalogo/status",
            "saude_anvisa_genericos": "/api/v1/saude/anvisa/genericos",
            "saude_cnes_unidades": "/api/v1/saude/cnes/unidades",
            "financeiro_params": "/api/v1/financeiro/params",
            "financeiro_pix_med": "/api/v1/financeiro/pix-med",
            "financeiro_rotativo_consignado": "/api/v1/financeiro/rotativo-consignado",
            "financeiro_superendividamento": "/api/v1/financeiro/superendividamento",
            "financeiro_negativacao": "/api/v1/financeiro/negativacao",
            "financeiro_juros_bancarios": "/api/v1/financeiro/juros-bancarios",
            "financeiro_bcb_rdr": "/api/v1/financeiro/bcb-rdr",
            "financeiro_bcb_status": "/api/v1/financeiro/bcb/status",
            "tributario_params": "/api/v1/tributario/params",
            "tributario_ir_doenca_grave": "/api/v1/tributario/ir-doenca-grave",
            "tributario_irpf_anual": "/api/v1/tributario/irpf-anual",
            "tributario_cashback": "/api/v1/tributario/cashback",
            "justica_params": "/api/v1/justica/params",
            "justica_gratuidade": "/api/v1/justica/gratuidade",
            "justica_pensao": "/api/v1/justica/pensao",
            "telegram_webhook": "/webhooks/telegram",
            "whatsapp_webhook": "/webhooks/whatsapp",
        },
    }


def _telegram_sync_commands_enabled(explicit: bool | None) -> bool:
    if explicit is not None:
        return explicit
    raw = os.environ.get("TELEGRAM_SYNC_COMMANDS_ON_STARTUP", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def create_http_app(
    *,
    serve_web: bool = True,
    web_dir: Path | str | None = None,
    allowed_hosts: list[str] | None = None,
    domains: Sequence[str] | str | None = None,
    bot_engine: ChatEngine | None = None,
    telegram_client: TelegramBotClient | None = None,
    whatsapp_client: WhatsAppCloudClient | None = None,
    sync_telegram_commands: bool | None = None,
) -> Starlette:
    """Constrói a aplicação ASGI Starlette com MCP Streamable HTTP, API REST, Web UI e Bots."""
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    active_domains = resolve_domains(domains)
    active_bot_engine = bot_engine if bot_engine is not None else ChatEngine()
    openapi_doc = build_openapi_schema(__version__, job_transition_model=JobTransitionRequest)
    docs_html = render_docs_html(__version__)

    async def _health_endpoint(_request: Request) -> Response:
        return JSONResponse(_build_health_payload(active_domains))

    async def _root_discovery_endpoint(_request: Request) -> Response:
        return JSONResponse(_build_root_discovery_payload(active_domains))

    async def _openapi_endpoint(_request: Request) -> Response:
        return JSONResponse(openapi_doc)

    async def _docs_endpoint(_request: Request) -> Response:
        return HTMLResponse(docs_html)

    async def _telegram_webhook_endpoint(request: Request) -> Response:
        cfg = TelegramConfig.from_env()
        if cfg is None:
            return JSONResponse(
                {
                    "error": "service_unavailable",
                    "detail": "Bot do Telegram não configurado (defina TELEGRAM_BOT_TOKEN).",
                },
                status_code=503,
            )

        secret_hdr = request.headers.get("x-telegram-bot-api-secret-token")
        if not verify_telegram_secret(secret_hdr, cfg.webhook_secret):
            return JSONResponse(
                {"error": "forbidden", "detail": "Secret inválido."}, status_code=403
            )

        try:
            payload = await _read_json_body(request, max_bytes=MAX_WEBHOOK_BODY_BYTES)
        except _PayloadTooLargeError as exc:
            return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)
        except ValueError as exc:
            return JSONResponse({"error": "bad_request", "detail": str(exc)}, status_code=400)

        if not isinstance(payload, dict):
            return JSONResponse(
                {"error": "bad_request", "detail": "Update do Telegram deve ser objeto JSON."},
                status_code=400,
            )

        if telegram_client is not None:
            processed = await process_telegram_update(payload, active_bot_engine, telegram_client)
        else:
            async with TelegramBotClient(cfg) as client:
                processed = await process_telegram_update(payload, active_bot_engine, client)

        return JSONResponse({"ok": True, "processed": processed})

    async def _whatsapp_webhook_get(request: Request) -> Response:
        verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN", "").strip()
        if not verify_token:
            return JSONResponse(
                {
                    "error": "service_unavailable",
                    "detail": "Webhook WhatsApp não configurado (defina WHATSAPP_VERIFY_TOKEN).",
                },
                status_code=503,
            )

        mode = request.query_params.get("hub.mode", "")
        token_param = request.query_params.get("hub.verify_token", "")
        challenge = request.query_params.get("hub.challenge", "")
        if mode == "subscribe" and hmac.compare_digest(token_param, verify_token):
            return PlainTextResponse(challenge, status_code=200)
        return JSONResponse(
            {"error": "forbidden", "detail": "Verify token inválido."}, status_code=403
        )

    async def _whatsapp_webhook_post(request: Request) -> Response:
        cfg = WhatsAppConfig.from_env()
        if cfg is None:
            return JSONResponse(
                {
                    "error": "service_unavailable",
                    "detail": "WhatsApp Cloud API não configurada neste servidor.",
                },
                status_code=503,
            )

        try:
            raw_body = await _read_raw_body(request, max_bytes=MAX_WEBHOOK_BODY_BYTES)
        except _PayloadTooLargeError as exc:
            return JSONResponse({"error": "payload_too_large", "detail": str(exc)}, status_code=413)

        signature = request.headers.get("x-hub-signature-256")
        if not verify_whatsapp_signature(raw_body, signature, cfg.app_secret):
            return JSONResponse(
                {"error": "forbidden", "detail": "Assinatura X-Hub-Signature-256 inválida."},
                status_code=403,
            )

        if not raw_body.strip():
            return JSONResponse({"error": "bad_request", "detail": "Corpo vazio."}, status_code=400)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return JSONResponse(
                {"error": "bad_request", "detail": f"JSON inválido: {exc}"}, status_code=400
            )

        if not isinstance(payload, dict):
            return JSONResponse(
                {"error": "bad_request", "detail": "Payload inválido."}, status_code=400
            )

        events = extract_whatsapp_events(payload)
        if not events:
            return JSONResponse({"ok": True, "processed": 0})

        if whatsapp_client is not None:
            for event in events:
                reply = active_bot_engine.handle_event(
                    channel="whatsapp",
                    raw_user_id=event.wa_id,
                    text=event.text,
                    callback_data=event.callback_data,
                )
                await whatsapp_client.send_reply(event.wa_id, reply)
        else:
            async with WhatsAppCloudClient(cfg) as client:
                for event in events:
                    reply = active_bot_engine.handle_event(
                        channel="whatsapp",
                        raw_user_id=event.wa_id,
                        text=event.text,
                        callback_data=event.callback_data,
                    )
                    await client.send_reply(event.wa_id, reply)

        return JSONResponse({"ok": True, "processed": len(events)})

    transport_security = _build_transport_security(allowed_hosts)
    root_mcp = create_mcp_server(domains=active_domains)
    root_mcp_app = root_mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=transport_security,
        host="0.0.0.0",
    )
    scoped_mcps: dict[str, MCPServer] = {
        dom: create_mcp_server(domains=[dom]) for dom in active_domains
    }
    scoped_apps = [
        srv.streamable_http_app(
            streamable_http_path=f"/mcp/{dom}",
            stateless_http=True,
            json_response=True,
            transport_security=transport_security,
            host="0.0.0.0",
        )
        for dom, srv in scoped_mcps.items()
    ]
    session_managers = [
        root_mcp.session_manager,
        *(srv.session_manager for srv in scoped_mcps.values()),
    ]

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            for manager in session_managers:
                await stack.enter_async_context(manager.run())
            if _telegram_sync_commands_enabled(sync_telegram_commands):
                cfg = TelegramConfig.from_env()
                if cfg is not None:
                    try:
                        if telegram_client is not None:
                            await telegram_client.set_my_commands()
                        else:
                            async with TelegramBotClient(cfg, timeout=5.0) as client:
                                await client.set_my_commands()
                    except RuntimeError:
                        logger.warning(
                            "Não foi possível sincronizar comandos do Telegram no startup."
                        )
            yield

    routes: list[BaseRoute] = [
        Route("/health", endpoint=_health_endpoint, methods=["GET"]),
        Route("/openapi.json", endpoint=_openapi_endpoint, methods=["GET"]),
        Route("/docs", endpoint=_docs_endpoint, methods=["GET"]),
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
        Route(
            "/api/v1/inss-incapacidade",
            endpoint=_inss_incapacidade_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/inss-maternidade",
            endpoint=_inss_maternidade_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/inss-pensao-morte",
            endpoint=_inss_pensao_morte_endpoint,
            methods=["POST"],
        ),
        Route("/api/v1/pronaf", endpoint=_pronaf_endpoint, methods=["POST"]),
        Route("/api/v1/mcmv", endpoint=_mcmv_endpoint, methods=["POST"]),
        Route("/api/v1/salario-liquido", endpoint=_salario_liquido_endpoint, methods=["POST"]),
        Route("/api/v1/rescisao-clt", endpoint=_rescisao_clt_endpoint, methods=["POST"]),
        Route("/api/v1/ferias", endpoint=_ferias_endpoint, methods=["POST"]),
        Route("/api/v1/decimo-terceiro", endpoint=_decimo_terceiro_endpoint, methods=["POST"]),
        Route("/api/v1/mei", endpoint=_mei_endpoint, methods=["POST"]),
        Route("/api/v1/clt-vs-pj", endpoint=_comparador_clt_pj_endpoint, methods=["POST"]),
        Route("/api/v1/prouni-fies", endpoint=_prouni_fies_endpoint, methods=["POST"]),
        Route(
            "/api/v1/pe-de-meia-licenciaturas",
            endpoint=_pe_de_meia_licenciaturas_endpoint,
            methods=["POST"],
        ),
        Route("/api/v1/paa", endpoint=_paa_endpoint, methods=["POST"]),
        Route("/api/v1/acredita", endpoint=_acredita_endpoint, methods=["POST"]),
        Route("/api/v1/move-brasil", endpoint=_move_brasil_endpoint, methods=["POST"]),
        Route(
            "/api/v1/reforma-casa-brasil",
            endpoint=_reforma_casa_brasil_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/inquilinato",
            endpoint=_inquilinato_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/distrato-imovel",
            endpoint=_distrato_imovel_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/fgts-saque-aniversario",
            endpoint=_fgts_saque_aniversario_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/empregado-domestico",
            endpoint=_empregado_domestico_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/adicionais-clt",
            endpoint=_adicionais_clt_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/passe-livre-pcd",
            endpoint=_passe_livre_pcd_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/isencao-veiculo-pcd",
            endpoint=_isencao_veiculo_pcd_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/cnh-social",
            endpoint=_cnh_social_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/seguro-defeso",
            endpoint=_seguro_defeso_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/onibus-antt",
            endpoint=_onibus_antt_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/transito-ctb",
            endpoint=_transito_ctb_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/prioridades-meia-entrada",
            endpoint=_prioridades_meia_entrada_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/params",
            endpoint=_consumidor_params_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/consumidor/cdc",
            endpoint=_consumidor_cdc_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/anac",
            endpoint=_consumidor_anac_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/aneel",
            endpoint=_consumidor_aneel_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/aneel/tarifa-branca",
            endpoint=_consumidor_aneel_tarifa_branca_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/aneel/catalogo/status",
            endpoint=_consumidor_aneel_catalogo_status_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/consumidor/aneel/tarifas",
            endpoint=_consumidor_aneel_tarifas_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/consumidor/anatel",
            endpoint=_consumidor_anatel_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/consumidor/ans",
            endpoint=_consumidor_ans_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/saude/params",
            endpoint=_saude_params_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/saude/farmacia-popular",
            endpoint=_saude_farmacia_popular_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/saude/rename",
            endpoint=_saude_rename_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/saude/falta-sus",
            endpoint=_saude_falta_sus_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/saude/catalogo/status",
            endpoint=_saude_catalogo_status_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/saude/anvisa/genericos",
            endpoint=_saude_anvisa_genericos_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/saude/cnes/unidades",
            endpoint=_saude_cnes_unidades_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/params",
            endpoint=_financeiro_params_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/financeiro/pix-med",
            endpoint=_financeiro_pix_med_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/rotativo-consignado",
            endpoint=_financeiro_rotativo_consignado_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/superendividamento",
            endpoint=_financeiro_superendividamento_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/negativacao",
            endpoint=_financeiro_negativacao_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/juros-bancarios",
            endpoint=_financeiro_juros_bancarios_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/bcb-rdr",
            endpoint=_financeiro_bcb_rdr_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/financeiro/bcb/status",
            endpoint=_financeiro_bcb_status_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/tributario/params",
            endpoint=_tributario_params_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/tributario/ir-doenca-grave",
            endpoint=_tributario_ir_doenca_grave_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/tributario/irpf-anual",
            endpoint=_tributario_irpf_anual_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/tributario/cashback",
            endpoint=_tributario_cashback_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/justica/params",
            endpoint=_justica_params_endpoint,
            methods=["GET"],
        ),
        Route(
            "/api/v1/justica/gratuidade",
            endpoint=_justica_gratuidade_endpoint,
            methods=["POST"],
        ),
        Route(
            "/api/v1/justica/pensao",
            endpoint=_justica_pensao_endpoint,
            methods=["POST"],
        ),
        Route("/webhooks/telegram", endpoint=_telegram_webhook_endpoint, methods=["POST"]),
        Route("/webhooks/whatsapp", endpoint=_whatsapp_webhook_get, methods=["GET"]),
        Route("/webhooks/whatsapp", endpoint=_whatsapp_webhook_post, methods=["POST"]),
    ]
    routes.extend(root_mcp_app.routes)
    for scoped_app in scoped_apps:
        routes.extend(scoped_app.routes)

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


def run_http(
    host: str = "0.0.0.0",
    port: int = 8080,
    domains: Sequence[str] | str | None = None,
) -> None:
    """Inicia o servidor Uvicorn (zero access log para não registrar payloads ou URLs)."""
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    uvicorn.run(
        create_http_app(domains=domains),
        host=host,
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
        access_log=False,
    )


def run_http_cli() -> None:
    """Ponto de entrada CLI `direitos-br-http` lendo `HOST`, `PORT` e `DIREITOS_BR_DOMAINS`."""
    host = os.environ.get("HOST", "0.0.0.0")
    raw_port = os.environ.get("PORT", "8080")
    port = int(raw_port)
    domains_env = os.environ.get("DIREITOS_BR_DOMAINS")
    run_http(host=host, port=port, domains=domains_env)


app = create_http_app()
