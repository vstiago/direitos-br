"""Geração automática de schema OpenAPI 3.1 e UI Zero-CDN (/docs) via modelos Pydantic v2."""

from __future__ import annotations

import html
from typing import Any

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from direitos_br.core.params_loader import ParameterVersionSummary
from direitos_br.domains.consumidor.catalog.models import AneelCatalogStatus
from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnacVooResult,
    AnatelTelecomInput,
    AnatelTelecomResult,
    AneelEnergiaInput,
    AneelEnergiaResult,
    AneelTarifaBrancaInput,
    AneelTarifaBrancaResult,
    AnsPlanoSaudeInput,
    AnsPlanoSaudeResult,
    CdcInput,
    CdcResult,
)
from direitos_br.domains.consumidor.params import ConsumidorParams
from direitos_br.domains.financeiro.catalog.models import BcbCatalogStatus
from direitos_br.domains.financeiro.models import (
    ConsultarInstituicaoBcbRdrInput,
    ConsultarInstituicaoBcbRdrResult,
    JurosBancariosInput,
    JurosBancariosResult,
    NegativacaoInput,
    NegativacaoResult,
    PixMedBancoInput,
    PixMedBancoResult,
    RotativoConsignadoInput,
    RotativoConsignadoResult,
    SuperendividamentoInput,
    SuperendividamentoResult,
)
from direitos_br.domains.financeiro.params import FinanceiroParams
from direitos_br.domains.justica.models import (
    GratuidadeAcessoInput,
    GratuidadeAcessoResult,
    PensaoAlimenticiaInput,
    PensaoAlimenticiaResult,
)
from direitos_br.domains.justica.params import JusticaParams
from direitos_br.domains.saude.catalog.models import (
    AnvisaGenericosInput,
    AnvisaGenericosResult,
    CnesUnidadesInput,
    CnesUnidadesResult,
    SaudeCatalogStatus,
)
from direitos_br.domains.saude.models import (
    FaltaSusInput,
    FaltaSusResult,
    FarmaciaPopularInput,
    FarmaciaPopularResult,
    RenameInput,
    RenameResult,
)
from direitos_br.domains.saude.params import SaudeParams
from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    CashbackReformaResult,
    IrDoencaGraveInput,
    IrDoencaGraveResult,
    IrpfAnualInput,
    IrpfAnualResult,
)
from direitos_br.domains.tributario.params import TributarioParams
from direitos_br.models import (
    AbonoSalarialInput,
    AbonoSalarialResult,
    AcreditaInput,
    AcreditaResult,
    AdicionaisCltInput,
    AdicionaisCltResult,
    BolsaFamiliaResult,
    BpcAndInclusaoResult,
    CheckupReport,
    CnhSocialInput,
    CnhSocialResult,
    ComparadorCltPjInput,
    ComparadorCltPjResult,
    DecimoTerceiroInput,
    DecimoTerceiroResult,
    DistratoImovelInput,
    DistratoImovelResult,
    EmpregadoDomesticoInput,
    EmpregadoDomesticoResult,
    FeriasInput,
    FeriasResult,
    FgtsSaqueAniversarioInput,
    FgtsSaqueAniversarioResult,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    IncapacidadeTemporariaResult,
    InquilinatoInput,
    InquilinatoResult,
    InssProfile,
    InssSimulationResult,
    IsencaoVeiculoPcdInput,
    IsencaoVeiculoPcdResult,
    JobTransitionSimulationResult,
    McmvInput,
    McmvResult,
    MeiInput,
    MeiResult,
    MoveBrasilInput,
    MoveBrasilResult,
    OnibusAnttInput,
    OnibusAnttResult,
    PaaInput,
    PaaResult,
    PasseLivrePcdInput,
    PasseLivrePcdResult,
    PeDeMeiaLicenciaturasInput,
    PeDeMeiaLicenciaturasResult,
    PensaoMorteInput,
    PensaoMorteResult,
    PrioridadesMeiaEntradaInput,
    PrioridadesMeiaEntradaResult,
    PronafProfile,
    PronafResult,
    ProuniFiesInput,
    ProuniFiesResult,
    ReformaCasaBrasilInput,
    ReformaCasaBrasilResult,
    RescisaoCltInput,
    RescisaoCltResult,
    SalarioLiquidoInput,
    SalarioLiquidoResult,
    SalarioMaternidadeInput,
    SalarioMaternidadeResult,
    SeguroDefesoInput,
    SeguroDefesoResult,
    SeguroDesempregoInput,
    SeguroDesempregoResult,
    TransitoCtbInput,
    TransitoCtbResult,
)
from direitos_br.params import StatutoryParams


class HealthResponse(BaseModel):
    """Metadados de saúde e disponibilidade do servidor ASGI."""

    status: str
    service: str
    version: str
    zero_pii: bool
    mcp_endpoint: str


class ParamsResponse(BaseModel):
    """Tabelas normativas vigentes e catálogo das versões embarcadas."""

    vigente: StatutoryParams
    versoes_disponiveis: list[ParameterVersionSummary]


class ConsumidorParamsResponse(BaseModel):
    """Tabelas normativas vigentes do domínio consumidor."""

    vigente: ConsumidorParams
    versoes_disponiveis: list[ParameterVersionSummary]


class SaudeParamsResponse(BaseModel):
    """Tabelas normativas vigentes do domínio saúde."""

    vigente: SaudeParams
    versoes_disponiveis: list[ParameterVersionSummary]


class FinanceiroParamsResponse(BaseModel):
    """Tabelas normativas vigentes do domínio financeiro."""

    vigente: FinanceiroParams
    versoes_disponiveis: list[ParameterVersionSummary]


class TributarioParamsResponse(BaseModel):
    """Tabelas normativas vigentes do domínio tributário."""

    vigente: TributarioParams
    versoes_disponiveis: list[ParameterVersionSummary]


class JusticaParamsResponse(BaseModel):
    """Tabelas normativas vigentes do domínio justiça."""

    vigente: JusticaParams
    versoes_disponiveis: list[ParameterVersionSummary]


class ErrorResponse(BaseModel):
    """Estrutura padrão de erros da API REST Zero-PII."""

    error: str
    detail: Any


_ERROR_RESPONSES: dict[str, Any] = {
    "400": {
        "description": "Parâmetro ou JSON inválido.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
    },
    "413": {
        "description": "Corpo da requisição excede o limite de tamanho permitido.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
    },
    "422": {
        "description": "Erro de validação (inclui rejeição automática de campos PII extras).",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
    },
}

_REF_DATE_PARAM: dict[str, Any] = {
    "name": "data_referencia",
    "in": "query",
    "required": False,
    "description": "Data normativa ISO (YYYY-MM-DD) para seleção automática da tabela TOML.",
    "schema": {"type": "string", "format": "date", "example": "2026-10-15"},
}


_CATALOG_UNAVAILABLE_RESPONSE: dict[str, Any] = {
    "description": "Catálogo offline BCB indisponível ou corrompido.",
    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}},
}


def _post_operation(
    *,
    operation_id: str,
    summary: str,
    description: str,
    tag: str,
    request_model: str,
    response_model: str,
    extra_responses: dict[str, Any] | None = None,
) -> dict[str, Any]:
    responses: dict[str, Any] = {
        "200": {
            "description": "Resultado determinístico calculado sem persistência nem PII.",
            "content": {
                "application/json": {"schema": {"$ref": f"#/components/schemas/{response_model}"}}
            },
        },
        **_ERROR_RESPONSES,
    }
    if extra_responses:
        responses.update(extra_responses)
    return {
        "post": {
            "operationId": operation_id,
            "summary": summary,
            "description": description,
            "tags": [tag],
            "parameters": [_REF_DATE_PARAM],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": f"#/components/schemas/{request_model}"}
                    }
                },
            },
            "responses": responses,
        }
    }


def build_openapi_schema(
    version: str,
    *,
    job_transition_model: type[BaseModel],
) -> dict[str, Any]:
    """Constrói especificação OpenAPI 3.1.0 completa a partir dos modelos Pydantic v2."""
    validation_models: list[type[BaseModel]] = [
        HouseholdProfile,
        job_transition_model,
        SeguroDesempregoInput,
        AbonoSalarialInput,
        InssProfile,
        IncapacidadeTemporariaInput,
        SalarioMaternidadeInput,
        PensaoMorteInput,
        PronafProfile,
        McmvInput,
        SalarioLiquidoInput,
        RescisaoCltInput,
        FeriasInput,
        DecimoTerceiroInput,
        MeiInput,
        ComparadorCltPjInput,
        ProuniFiesInput,
        PeDeMeiaLicenciaturasInput,
        PaaInput,
        AcreditaInput,
        MoveBrasilInput,
        ReformaCasaBrasilInput,
        FgtsSaqueAniversarioInput,
        PasseLivrePcdInput,
        IsencaoVeiculoPcdInput,
        CnhSocialInput,
        SeguroDefesoInput,
        CdcInput,
        AnacVooInput,
        AneelEnergiaInput,
        AneelTarifaBrancaInput,
        AnatelTelecomInput,
        AnsPlanoSaudeInput,
        FarmaciaPopularInput,
        RenameInput,
        FaltaSusInput,
        AnvisaGenericosInput,
        CnesUnidadesInput,
        PixMedBancoInput,
        RotativoConsignadoInput,
        SuperendividamentoInput,
        NegativacaoInput,
        JurosBancariosInput,
        ConsultarInstituicaoBcbRdrInput,
        IrDoencaGraveInput,
        IrpfAnualInput,
        CashbackReformaInput,
        GratuidadeAcessoInput,
        PensaoAlimenticiaInput,
        InquilinatoInput,
        DistratoImovelInput,
        EmpregadoDomesticoInput,
        AdicionaisCltInput,
        OnibusAnttInput,
        TransitoCtbInput,
        PrioridadesMeiaEntradaInput,
    ]
    serialization_models: list[type[BaseModel]] = [
        HealthResponse,
        ParamsResponse,
        ConsumidorParamsResponse,
        SaudeParamsResponse,
        FinanceiroParamsResponse,
        TributarioParamsResponse,
        JusticaParamsResponse,
        AneelCatalogStatus,
        BcbCatalogStatus,
        SaudeCatalogStatus,
        ErrorResponse,
        CheckupReport,
        BolsaFamiliaResult,
        BpcAndInclusaoResult,
        JobTransitionSimulationResult,
        SeguroDesempregoResult,
        AbonoSalarialResult,
        InssSimulationResult,
        IncapacidadeTemporariaResult,
        SalarioMaternidadeResult,
        PensaoMorteResult,
        PronafResult,
        McmvResult,
        SalarioLiquidoResult,
        RescisaoCltResult,
        FeriasResult,
        DecimoTerceiroResult,
        MeiResult,
        ComparadorCltPjResult,
        ProuniFiesResult,
        PeDeMeiaLicenciaturasResult,
        PaaResult,
        AcreditaResult,
        MoveBrasilResult,
        ReformaCasaBrasilResult,
        FgtsSaqueAniversarioResult,
        PasseLivrePcdResult,
        IsencaoVeiculoPcdResult,
        CnhSocialResult,
        SeguroDefesoResult,
        CdcResult,
        AnacVooResult,
        AneelEnergiaResult,
        AneelTarifaBrancaResult,
        AnatelTelecomResult,
        AnsPlanoSaudeResult,
        FarmaciaPopularResult,
        RenameResult,
        FaltaSusResult,
        AnvisaGenericosResult,
        CnesUnidadesResult,
        PixMedBancoResult,
        RotativoConsignadoResult,
        SuperendividamentoResult,
        NegativacaoResult,
        JurosBancariosResult,
        ConsultarInstituicaoBcbRdrResult,
        IrDoencaGraveResult,
        IrpfAnualResult,
        CashbackReformaResult,
        GratuidadeAcessoResult,
        PensaoAlimenticiaResult,
        InquilinatoResult,
        DistratoImovelResult,
        EmpregadoDomesticoResult,
        AdicionaisCltResult,
        OnibusAnttResult,
        TransitoCtbResult,
        PrioridadesMeiaEntradaResult,
    ]

    model_specs: list[tuple[type[BaseModel], str]] = [
        *((model, "validation") for model in validation_models),
        *((model, "serialization") for model in serialization_models),
    ]
    _, top_level = models_json_schema(
        model_specs,  # type: ignore[arg-type]
        ref_template="#/components/schemas/{model}",
    )
    schemas: dict[str, Any] = dict(top_level.get("$defs", {}))

    job_req_name = job_transition_model.__name__

    paths: dict[str, Any] = {
        "/health": {
            "get": {
                "operationId": "getHealth",
                "summary": "Health check e metadados do serviço",
                "tags": ["Sistema"],
                "responses": {
                    "200": {
                        "description": "Serviço operacional.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/HealthResponse"}
                            }
                        },
                    }
                },
            }
        },
        "/api/v1/params": {
            "get": {
                "operationId": "getParams",
                "summary": "Parâmetros normativos vigentes e histórico TOML",
                "tags": ["Parâmetros"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e catálogo de versões.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/checkup": _post_operation(
            operation_id="postCheckup",
            summary="Check-up completo nos 11 programas sociais federais",
            description=(
                "Avalia simultaneamente Bolsa Família, BPC/LOAS, Auxílio-Inclusão, Luz do Povo, "
                "Água Social, Gás do Povo, Pé-de-Meia, Farmácia Popular, ID Jovem, "
                "Carteira do Idoso e isenção ENEM/concursos sem coletar PII."
            ),
            tag="Programas Sociais",
            request_model="HouseholdProfile",
            response_model="CheckupReport",
        ),
        "/api/v1/bolsa-familia": _post_operation(
            operation_id="postBolsaFamilia",
            summary="Cálculo detalhado do Bolsa Família e Regra de Proteção",
            description="Calcula BRC, piso familiar, BPI, BVF e faixas de Regra de Proteção.",
            tag="Programas Sociais",
            request_model="HouseholdProfile",
            response_model="BolsaFamiliaResult",
        ),
        "/api/v1/bpc-loas": _post_operation(
            operation_id="postBpcLoas",
            summary="Auditoria em trilha dupla do BPC/LOAS e Auxílio-Inclusão",
            description=(
                "Compara regra administrativa do INSS vs. critério judicial e Auxílio-Inclusão."
            ),
            tag="Programas Sociais",
            request_model="HouseholdProfile",
            response_model="BpcAndInclusaoResult",
        ),
        "/api/v1/simular-emprego-bf": _post_operation(
            operation_id="postSimularEmpregoBf",
            summary="Simulador de transição de emprego formal no Bolsa Família",
            description=(
                "Simula ganho líquido domiciliar ao aceitar emprego formal e alertas de "
                "cruzamento de faixas em outros benefícios."
            ),
            tag="Programas Sociais",
            request_model=job_req_name,
            response_model="JobTransitionSimulationResult",
        ),
        "/api/v1/seguro-desemprego": _post_operation(
            operation_id="postSeguroDesemprego",
            summary="Cálculo do Seguro-Desemprego 2026/2027",
            description="Calcula parcelas e faixas para CLT formal, doméstico e resgatado.",
            tag="Trabalhista & Renda",
            request_model="SeguroDesempregoInput",
            response_model="SeguroDesempregoResult",
        ),
        "/api/v1/abono-salarial": _post_operation(
            operation_id="postAbonoSalarial",
            summary="Verificação e valor do Abono Salarial PIS/PASEP",
            description=(
                "Avalia elegibilidade, carência de 5 anos e valor proporcional (1/12 avos)."
            ),
            tag="Trabalhista & Renda",
            request_model="AbonoSalarialInput",
            response_model="AbonoSalarialResult",
        ),
        "/api/v1/inss-aposentadoria": _post_operation(
            operation_id="postInssAposentadoria",
            summary="Simulação das 6 regras do RGPS / Transição INSS (EC 103/2019)",
            description=(
                "Avalia regra urbana, pontos, idade progressiva, pedágios 50%/100% e rural."
            ),
            tag="Previdência",
            request_model="InssProfile",
            response_model="InssSimulationResult",
        ),
        "/api/v1/pronaf": _post_operation(
            operation_id="postPronaf",
            summary="Enquadramento e linhas de crédito PRONAF (Plano Safra 2026/2027)",
            description=(
                "Avalia elegibilidade CAF, módulos fiscais e taxas anuais por perfil rural."
            ),
            tag="Rural",
            request_model="PronafProfile",
            response_model="PronafResult",
        ),
        "/api/v1/mcmv": _post_operation(
            operation_id="postMcmv",
            summary="Simulador Minha Casa, Minha Vida (Faixas Urbanas 1-4 e Rurais 1-3)",
            description=(
                "Calcula enquadramento, subsídio FGTS, juros nominais e parcelas SAC/Price."
            ),
            tag="Habitação",
            request_model="McmvInput",
            response_model="McmvResult",
        ),
        "/api/v1/salario-liquido": _post_operation(
            operation_id="postSalarioLiquido",
            summary="Salário Líquido CLT, INSS Progressivo, IRRF 2026 (Lei 15.270) e FGTS",
            description=(
                "Aplica tabela progressiva INSS (Portaria MPS/MF nº 13/2026), comparação "
                "simplificado vs. legal, redução Lei nº 15.270/2025 até R$ 7.350 e FGTS 8%."
            ),
            tag="Trabalhista & Renda",
            request_model="SalarioLiquidoInput",
            response_model="SalarioLiquidoResult",
        ),
        "/api/v1/rescisao-clt": _post_operation(
            operation_id="postRescisaoClt",
            summary="Rescisão CLT, Aviso Prévio (Lei 12.506/2011), Tributos e Multa/Saque FGTS",
            description=(
                "Calcula TRCT CLT por modalidade, projeção do aviso prévio indenizado (OJ 82 "
                "SDI-1 TST), tributação separada INSS/IRRF (saldo e 13º) e multa/saque FGTS."
            ),
            tag="Trabalhista & Renda",
            request_model="RescisaoCltInput",
            response_model="RescisaoCltResult",
        ),
        "/api/v1/ferias": _post_operation(
            operation_id="postFerias",
            summary="Férias CLT + 1/3, Abono Pecuniário Isento e 1ª Parcela do 13º",
            description=(
                "Calcula férias proporcionais ou integrais com 1/3 constitucional, abono "
                "pecuniário isento (art. 143 CLT), adiantamento do 13º, INSS e IRRF Lei 15.270."
            ),
            tag="Trabalhista & Renda",
            request_model="FeriasInput",
            response_model="FeriasResult",
        ),
        "/api/v1/decimo-terceiro": _post_operation(
            operation_id="postDecimoTerceiro",
            summary="13º Salário CLT (1ª e 2ª Parcelas, Tributação Exclusiva na Fonte)",
            description=(
                "Calcula 1ª e 2ª parcelas do 13º salário com INSS e IRRF exclusivos na fonte "
                "(Lei nº 4.090/1962 e redução Lei nº 15.270/2025) e depósito mensal FGTS 8%."
            ),
            tag="Trabalhista & Renda",
            request_model="DecimoTerceiroInput",
            response_model="DecimoTerceiroResult",
        ),
        "/api/v1/mei": _post_operation(
            operation_id="postMei",
            summary="Simulador MEI 2026/2027 (DAS, Teto Proporcional, Excesso 20%, IRPF Isento)",
            description=(
                "Calcula DAS mensal do MEI por categoria, limite anual proporcional, regras de "
                "excesso ate 20% ou desenquadramento e parcela isenta/tributavel no IRPF."
            ),
            tag="Empreendedor & PJ",
            request_model="MeiInput",
            response_model="MeiResult",
        ),
        "/api/v1/clt-vs-pj": _post_operation(
            operation_id="postCltVsPj",
            summary="Comparador CLT x PJ (Simples Anexo III/V, Fator R, MEI, FGTS, 13º e Férias)",
            description=(
                "Compara ganho líquido anual entre CLT (incluindo 13º, férias e FGTS) e PJ "
                "(Simples Nacional Anexo III/V por Fator R ou MEI com pró-labore, INSS e IRPF)."
            ),
            tag="Empreendedor & PJ",
            request_model="ComparadorCltPjInput",
            response_model="ComparadorCltPjResult",
        ),
        "/api/v1/inss-incapacidade": _post_operation(
            operation_id="postInssIncapacidade",
            summary="Auxílio por Incapacidade Temporária INSS (91% e Trava das 12 Últimas)",
            description=(
                "Calcula Auxílio por Incapacidade Temporária RGPS (91% do SB, trava art. 29 "
                "par. 10 Lei 8.213/1991, carência 12m vs. acidente e dias empresa/INSS)."
            ),
            tag="Previdência (INSS)",
            request_model="IncapacidadeTemporariaInput",
            response_model="IncapacidadeTemporariaResult",
        ),
        "/api/v1/inss-maternidade": _post_operation(
            operation_id="postInssMaternidade",
            summary="Salário-Maternidade INSS (120/180 Dias e ADI 2.110 MEI/CI)",
            description=(
                "Calcula Salário-Maternidade CLT, Empresa Cidadã (180d), MEI/CI pós-ADI "
                "2.110/STF (carência de 1 contribuição), rural e eventos parto/adoção/aborto."
            ),
            tag="Previdência (INSS)",
            request_model="SalarioMaternidadeInput",
            response_model="SalarioMaternidadeResult",
        ),
        "/api/v1/inss-pensao-morte": _post_operation(
            operation_id="postInssPensaoMorte",
            summary="Pensão por Morte INSS (Cotas EC 103/2019 e Portaria ME 424/2020)",
            description=(
                "Calcula cotas da pensão por morte (50% + 10%/dep. ou 100% PcD) e duração "
                "do benefício para cônjuge/companheiro conforme Portaria ME nº 424/2020."
            ),
            tag="Previdência (INSS)",
            request_model="PensaoMorteInput",
            response_model="PensaoMorteResult",
        ),
        "/api/v1/prouni-fies": _post_operation(
            operation_id="postProuniFies",
            summary="ProUni (100%/50%) e FIES / FIES Social 2026",
            description=(
                "Avalia enquadramento por renda familiar per capita, notas do ENEM e "
                "reserva do FIES Social (CadÚnico <= 0,5 SM até 100%)."
            ),
            tag="Educação Superior",
            request_model="ProuniFiesInput",
            response_model="ProuniFiesResult",
        ),
        "/api/v1/pe-de-meia-licenciaturas": _post_operation(
            operation_id="postPeDeMeiaLicenciaturas",
            summary="Pé-de-Meia Licenciaturas (CAPES / MEC — R$ 1.050/mês)",
            description=(
                "Calcula elegibilidade (ENEM >= 650 via Sisu/ProUni/FIES presencial) e "
                "acumulação de bolsa + poupança docente por até 48 meses."
            ),
            tag="Educação Superior",
            request_model="PeDeMeiaLicenciaturasInput",
            response_model="PeDeMeiaLicenciaturasResult",
        ),
        "/api/v1/paa": _post_operation(
            operation_id="postPaa",
            summary="Programa de Aquisição de Alimentos — PAA (CAF, Modalidades e Limites)",
            description=(
                "Calcula limites anuais por unidade familiar ou organização nas 5 modalidades do "
                "PAA (Decreto nº 11.802/2023), adicional orgânico (+30%) e prioridades GGPAA."
            ),
            tag="Rural",
            request_model="PaaInput",
            response_model="PaaResult",
        ),
        "/api/v1/acredita": _post_operation(
            operation_id="postAcredita",
            summary="Programa Acredita (Acredita no Primeiro Passo e ProCred 360)",
            description=(
                "Roteia entre microcrédito com garantia FGO no CadÚnico (até R$ 21 mil) e ProCred "
                "360 (MEI/ME até 30% ou 50% do faturamento anual, teto R$ 150 mil, SELIC + 5%)."
            ),
            tag="Empreendedor & PJ",
            request_model="AcreditaInput",
            response_model="AcreditaResult",
        ),
        "/api/v1/move-brasil": _post_operation(
            operation_id="postMoveBrasil",
            summary="Move Brasil (Caminhões/Ônibus, Aplicativos/Táxi e Entregadores)",
            description=(
                "Avalia enquadramento temporal (MP nº 1.359/2026 vs. Lei nº 15.503/2026), taxas, "
                "prazos, garantias FGI/FGO e checklist documental com ressalva de análise bancária."
            ),
            tag="Empreendedor & PJ",
            request_model="MoveBrasilInput",
            response_model="MoveBrasilResult",
        ),
        "/api/v1/reforma-casa-brasil": _post_operation(
            operation_id="postReformaCasaBrasil",
            summary="Reforma Casa Brasil (MCID / Caixa — 2026/2027)",
            description=(
                "Simula enquadramento (regras de lançamento vs. Portaria MCID nº 499/2026), "
                "juros mensais, parcelas Price/SAC, liberação 90%/10%, regra idade+prazo <= 80 e "
                "travas de elegibilidade."
            ),
            tag="Habitação",
            request_model="ReformaCasaBrasilInput",
            response_model="ReformaCasaBrasilResult",
        ),
        "/api/v1/inquilinato": _post_operation(
            operation_id="postInquilinato",
            summary="Lei do Inquilinato (Multa Proporcional, Garantias e Condomínio)",
            description=(
                "Avalia multa rescisoria proporcional (art. 4o), isencao por transferencia ou "
                "prazo indeterminado, dupla garantia/caucao (arts. 37/38) e denuncia vazia."
            ),
            tag="Habitação",
            request_model="InquilinatoInput",
            response_model="InquilinatoResult",
        ),
        "/api/v1/distrato-imovel": _post_operation(
            operation_id="postDistratoImovel",
            summary="Distrato de Imóvel na Planta / Loteamento (Lei nº 13.786/2018)",
            description=(
                "Simula retencao maxima (25%/50% na incorporacao; 10% no loteamento), tolerancia "
                "de 180 dias (art. 43-A), arrependimento 7 dias e prazos legais de restituicao."
            ),
            tag="Habitação",
            request_model="DistratoImovelInput",
            response_model="DistratoImovelResult",
        ),
        "/api/v1/fgts-saque-aniversario": _post_operation(
            operation_id="postFgtsSaqueAniversario",
            summary="FGTS Saque-Aniversário vs. Saque-Rescisão (Lei nº 8.036/1990)",
            description=(
                "Calcula cota pelas 7 faixas do Anexo da Lei nº 8.036/1990, janela de saque, "
                "impacto na demissão (40% / acordo 80%), retorno de 25 meses e antecipação."
            ),
            tag="Trabalho CLT",
            request_model="FgtsSaqueAniversarioInput",
            response_model="FgtsSaqueAniversarioResult",
        ),
        "/api/v1/empregado-domestico": _post_operation(
            operation_id="postEmpregadoDomestico",
            summary="Empregado Doméstico & Guia DAE eSocial (LC nº 150/2015)",
            description=(
                "Calcula Guia DAE mensal (INSS patronal 8%, GILRAT 0,8%, FGTS 8%, reserva 3,2%, "
                "INSS/IRRF empregado e Salario-Familia), VT e custo real com provisoes."
            ),
            tag="Trabalho CLT",
            request_model="EmpregadoDomesticoInput",
            response_model="EmpregadoDomesticoResult",
        ),
        "/api/v1/adicionais-clt": _post_operation(
            operation_id="postAdicionaisClt",
            summary="Adicionais, DSR e Estabilidades CLT (HE, Noturno, Risco)",
            description=(
                "Calcula HE 50%/100%, adicional noturno urbano (20% + 52m30s) e rural (25%), "
                "insalubridade x periculosidade (Tema 17 TST), DSR (Sumula 172) e estabilidades."
            ),
            tag="Trabalho CLT",
            request_model="AdicionaisCltInput",
            response_model="AdicionaisCltResult",
        ),
        "/api/v1/passe-livre-pcd": _post_operation(
            operation_id="postPasseLivrePcd",
            summary="Passe Livre Interestadual Digital PcD (Lei nº 8.899/1994)",
            description=(
                "Avalia elegibilidade ao Passe Livre Digital interestadual (até 1 SM per capita, "
                "CadÚnico ou API de renda INSS, acompanhantes e prazos das Portarias 2026)."
            ),
            tag="Direitos PcD",
            request_model="PasseLivrePcdInput",
            response_model="PasseLivrePcdResult",
        ),
        "/api/v1/isencao-veiculo-pcd": _post_operation(
            operation_id="postIsencaoVeiculoPcd",
            summary="Isenção de Veículo PcD (IPI / LC nº 214/2025 + IOF)",
            description=(
                "Simula isenção federal de IPI (2026) ou CBS/IBS/IS (2027, LC nº 214/2025) e "
                "IOF (até 127 cv), separando claramente a referência estadual de ICMS/IPVA."
            ),
            tag="Direitos PcD",
            request_model="IsencaoVeiculoPcdInput",
            response_model="IsencaoVeiculoPcdResult",
        ),
        "/api/v1/cnh-social": _post_operation(
            operation_id="postCnhSocial",
            summary="CNH Social - Critério Federal (Lei nº 15.153/2025)",
            description=(
                "Avalia o piso federal da CNH Social (CadÚnico e exame toxicológico CTB art. "
                "148-A § 10), com ressalva explícita de abertura de edital no Detran da UF."
            ),
            tag="Programas Regionais",
            request_model="CnhSocialInput",
            response_model="CnhSocialResult",
        ),
        "/api/v1/seguro-defeso": _post_operation(
            operation_id="postSeguroDefeso",
            summary="Seguro-Defeso do Pescador Artesanal (MTE - Lei nº 15.399/2026)",
            description=(
                "Avalia critérios federais do Seguro-Defeso (1 SM, teto 5 parcelas, gestão MTE, "
                "CadÚnico sem teto de renda), alertando para o calendário regional de defeso."
            ),
            tag="Programas Regionais",
            request_model="SeguroDefesoInput",
            response_model="SeguroDefesoResult",
        ),
        "/api/v1/onibus-antt": _post_operation(
            operation_id="postOnibusAntt",
            summary="Passageiro de Ônibus Interestadual (ANTT Res. nº 6.033/2023)",
            description=(
                "Avalia gratuidade/50% (Idoso, ID Jovem, Passe Livre, crianca ate 5 anos), "
                "cancelamento/reembolso (3h / 5% / 20% / 1 ano), atrasos (>1h / >3h) e bagagem."
            ),
            tag="Mobilidade & Cidadania",
            request_model="OnibusAnttInput",
            response_model="OnibusAnttResult",
        ),
        "/api/v1/transito-ctb": _post_operation(
            operation_id="postTransitoCtb",
            summary="Multas, Pontos CNH, SNE 40%, Art. 267 e Decadência (CTB)",
            description=(
                "Avalia valor e descontos (20% / 40% SNE), teto 20/30/40 pts (EAR + reciclagem "
                "aos 30 pts), advertencia obrigatoria (art. 267), PPD e decadencia 30d/180d/360d."
            ),
            tag="Mobilidade & Cidadania",
            request_model="TransitoCtbInput",
            response_model="TransitoCtbResult",
        ),
        "/api/v1/prioridades-meia-entrada": _post_operation(
            operation_id="postPrioridadesMeiaEntrada",
            summary="Prioridades Legais (60+/80+), Meia-Entrada e Tramitação (PAPI)",
            description=(
                "Avalia prioridade presencial (Lei 10.048/14.626), superprioridade 80+, "
                "meia-entrada (Lei 12.933/Estatuto), vagas CDT e CPC art. 1.048."
            ),
            tag="Mobilidade & Cidadania",
            request_model="PrioridadesMeiaEntradaInput",
            response_model="PrioridadesMeiaEntradaResult",
        ),
        "/api/v1/consumidor/params": {
            "get": {
                "operationId": "getConsumidorParams",
                "summary": "Parâmetros normativos vigentes do domínio consumidor",
                "tags": ["Consumidor"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e versões consumidor.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ConsumidorParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/consumidor/cdc": _post_operation(
            operation_id="postConsumidorCdc",
            summary="CDC: arrependimento (art. 49), vícios (18/20/26) e cobrança indevida (42)",
            description=(
                "Calcula prazos legais/contratuais, restituição simples ou em dobro "
                "(EAREsp 676.608/STJ) e roteamento JEC (Lei 9.099/95)."
            ),
            tag="Consumidor",
            request_model="CdcInput",
            response_model="CdcResult",
        ),
        "/api/v1/consumidor/anac": _post_operation(
            operation_id="postConsumidorAnac",
            summary="Passageiro aéreo (ANAC Res. 400/2016 + Res. 813 e 819/2026)",
            description=(
                "Avalia assistência material por data (26/10/2026), preterição (250/500 DES), "
                "reacomodação/reembolso, alteração programada, 24h/7d e bagagem."
            ),
            tag="Consumidor",
            request_model="AnacVooInput",
            response_model="AnacVooResult",
        ),
        "/api/v1/consumidor/aneel": _post_operation(
            operation_id="postConsumidorAneel",
            summary="Energia elétrica: dano elétrico PID e interrupção (ANEEL REN 1.000/2021)",
            description=(
                "Avalia prazos de vistoria (1/10d), resposta (15d), ressarcimento (20d), "
                "continuidade 24h/48h/DIC/FIC/DMIC/DICRI/DISE, corte indevido e religação."
            ),
            tag="Consumidor",
            request_model="AneelEnergiaInput",
            response_model="AneelEnergiaResult",
        ),
        "/api/v1/consumidor/aneel/tarifa-branca": _post_operation(
            operation_id="postConsumidorAneelTarifaBranca",
            summary="Simulador conservador de Tarifa Branca e aviso Tarifa Hora Certa",
            description=(
                "Compara Convencional vs. Branca em até 3 cenários (piso art. 291), "
                "break-even, tributos opcionais (ICMS por dentro + PIS/COFINS + COSIP), "
                "bloqueio TSEE e transição Tarifa Hora Certa (CP 46/2025)."
            ),
            tag="Consumidor",
            request_model="AneelTarifaBrancaInput",
            response_model="AneelTarifaBrancaResult",
        ),
        "/api/v1/consumidor/aneel/catalogo/status": {
            "get": {
                "operationId": "getConsumidorAneelCatalogoStatus",
                "summary": "Status e integridade do catálogo offline ANEEL (ODbL)",
                "tags": ["Consumidor"],
                "responses": {
                    "200": {
                        "description": "Metadados do catálogo local (sem expor caminho de disco).",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/AneelCatalogStatus"}
                            }
                        },
                    }
                },
            }
        },
        "/api/v1/consumidor/aneel/tarifas": {
            "get": {
                "operationId": "getConsumidorAneelTarifas",
                "summary": "Consulta tarifas homologadas ANEEL (catálogo offline ODbL)",
                "tags": ["Consumidor"],
                "parameters": [
                    {
                        "name": "uf",
                        "in": "query",
                        "required": False,
                        "schema": {"type": "string"},
                        "description": "Sigla UF brasileira (ex.: SP).",
                    },
                    {
                        "name": "sigla",
                        "in": "query",
                        "required": False,
                        "schema": {"type": "string"},
                        "description": "Sigla normalizada da distribuidora.",
                    },
                    {
                        "name": "cnpj",
                        "in": "query",
                        "required": False,
                        "schema": {"type": "string"},
                        "description": "CNPJ público da distribuidora (14 dígitos).",
                    },
                ],
                "responses": {
                    "200": {"description": "Distribuidoras encontradas (ODbL)."},
                    "400": {"description": "Parâmetro ausente ou inválido."},
                    "404": {"description": "Distribuidora não encontrada."},
                    "503": {"description": "Catálogo offline ANEEL indisponível ou corrompido."},
                },
            }
        },
        "/api/v1/consumidor/anatel": _post_operation(
            operation_id="postConsumidorAnatel",
            summary="Telecomunicações: fatura, cancelamento e interrupção (Novo RGC Res. 765/2023)",
            description=(
                "Avalia contestação em 3 anos, resposta em 30d com suspensão da cobrança, "
                "cancelamento imediato/2d úteis, fidelidade proporcional e corte."
            ),
            tag="Consumidor",
            request_model="AnatelTelecomInput",
            response_model="AnatelTelecomResult",
        ),
        "/api/v1/consumidor/ans": _post_operation(
            operation_id="postConsumidorAns",
            summary="Planos de saúde: prazos RN 566, respostas RN 623 e ADI 7.265/STF",
            description=(
                "Avalia prazos máximos em dias úteis (0/3/7/10/14/21), negativa no Rol, "
                "5 critérios cumulativos da ADI 7.265 e reembolso em 30 dias."
            ),
            tag="Consumidor",
            request_model="AnsPlanoSaudeInput",
            response_model="AnsPlanoSaudeResult",
        ),
        "/api/v1/saude/params": {
            "get": {
                "operationId": "getSaudeParams",
                "summary": "Parâmetros normativos vigentes do domínio saúde",
                "tags": ["Saúde & SUS"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e versões saúde/SUS.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/SaudeParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/saude/farmacia-popular": _post_operation(
            operation_id="postSaudeFarmaciaPopular",
            summary="Farmácia Popular (41 itens gratuitos, fraldas e Dignidade Menstrual)",
            description=(
                "Avalia gratuidade de medicamentos, dapagliflozina DM2+DCV, fraldas geriátricas "
                "(60+/PcD) e absorventes pelo Dignidade Menstrual (validades e limites exatos)."
            ),
            tag="Saúde & SUS",
            request_model="FarmaciaPopularInput",
            response_model="FarmaciaPopularResult",
        ),
        "/api/v1/saude/rename": _post_operation(
            operation_id="postSaudeRename",
            summary="RENAME / SUS: roteamento CBAF, CESAF, CEAF (1A/1B/2/3), CACON e CONITEC",
            description=(
                "Identifica onde retirar medicamento no SUS, verifica validade de 90 dias e "
                "vigência de 6 meses do LME/PCDT e orienta alternativa no Farmácia Popular."
            ),
            tag="Saúde & SUS",
            request_model="RenameInput",
            response_model="RenameResult",
        ),
        "/api/v1/saude/falta-sus": _post_operation(
            operation_id="postSaudeFaltaSus",
            summary="Falta de medicamento no SUS: Ouvidoria 136, Defensoria e STF (SVs 60/61)",
            description=(
                "Avalia protocolo por desabastecimento/negativa no SUS, competência Estadual vs. "
                "Federal (>= 210 SM / Tema 1.234), 6 requisitos do Tema 6/STF e Juizados (60 SM)."
            ),
            tag="Saúde & SUS",
            request_model="FaltaSusInput",
            response_model="FaltaSusResult",
        ),
        "/api/v1/saude/catalogo/status": {
            "get": {
                "operationId": "getSaudeCatalogoStatus",
                "summary": "Status e integridade do catálogo offline ANVISA/CNES",
                "tags": ["Saúde & SUS"],
                "responses": {
                    "200": {
                        "description": "Metadados do catálogo local (sem expor caminho de disco).",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/SaudeCatalogStatus"}
                            }
                        },
                    }
                },
            }
        },
        "/api/v1/saude/anvisa/genericos": {
            "post": {
                "operationId": "postSaudeAnvisaGenericos",
                "summary": "Busca equivalentes genéricos e similares no catálogo ANVISA",
                "description": (
                    "Consulta offline Zero-PII (apenas princípio ativo ou nome comercial) no "
                    "SQLite local compilado de DADOS_ABERTOS_MEDICAMENTOS."
                ),
                "tags": ["Saúde & SUS"],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/AnvisaGenericosInput"}
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Equivalentes genéricos e similares identificados.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/AnvisaGenericosResult"}
                            }
                        },
                    },
                    "503": {
                        "description": "Catálogo offline ainda não sincronizado neste servidor.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ErrorResponse"}
                            }
                        },
                    },
                    **_ERROR_RESPONSES,
                },
            }
        },
        "/api/v1/saude/cnes/unidades": {
            "post": {
                "operationId": "postSaudeCnesUnidades",
                "summary": "Busca unidades públicas/SUS (UBS, UPA, CAPS, Farmácia) no CNES",
                "description": (
                    "Localização offline Zero-PII por UF, IBGE ou coordenadas aproximadas "
                    "(arredondadas a 0,01 grau) no SQLite CNES."
                ),
                "tags": ["Saúde & SUS"],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/CnesUnidadesInput"}
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Unidades públicas/SUS ativas encontradas.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/CnesUnidadesResult"}
                            }
                        },
                    },
                    "503": {
                        "description": "Catálogo offline ainda não sincronizado neste servidor.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ErrorResponse"}
                            }
                        },
                    },
                    **_ERROR_RESPONSES,
                },
            }
        },
        "/api/v1/financeiro/params": {
            "get": {
                "operationId": "getFinanceiroParams",
                "summary": "Parâmetros normativos vigentes do domínio financeiro",
                "tags": ["Financeiro & Bancos"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e versões financeiras.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/FinanceiroParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/financeiro/pix-med": _post_operation(
            operation_id="postFinanceiroPixMed",
            summary="Pix MED 2.0, fraude bancária (Súmula 479 STJ) e Pacote Essencial",
            description=(
                "Avalia prazo do MED (80d vítima, 30d/80d contestação), rastreio multicamadas "
                "MED 2.0, fortuito interno bancário e Serviços Essenciais gratuitos (CMN 3.919)."
            ),
            tag="Financeiro & Bancos",
            request_model="PixMedBancoInput",
            response_model="PixMedBancoResult",
        ),
        "/api/v1/financeiro/rotativo-consignado": _post_operation(
            operation_id="postFinanceiroRotativoConsignado",
            summary="Teto de 100% no rotativo e margem consignável (INSS/BPC/CLT)",
            description=(
                "Verifica violação do teto legal do rotativo (Lei 14.690/2023) e apura margem e "
                "teto de juros no consignado INSS (45%), BPC (35%) e CLT (40%)."
            ),
            tag="Financeiro & Bancos",
            request_model="RotativoConsignadoInput",
            response_model="RotativoConsignadoResult",
        ),
        "/api/v1/financeiro/superendividamento": _post_operation(
            operation_id="postFinanceiroSuperendividamento",
            summary="Lei do Superendividamento (Lei 14.181/2021) e mínimo existencial",
            description=(
                "Calcula comprometimento da renda, déficit frente ao mínimo existencial "
                "(Decreto 11.567/2023) e parcela máxima para repactuação em até 5 anos."
            ),
            tag="Financeiro & Bancos",
            request_model="SuperendividamentoInput",
            response_model="SuperendividamentoResult",
        ),
        "/api/v1/financeiro/negativacao": _post_operation(
            operation_id="postFinanceiroNegativacao",
            summary="Negativação indevida e prescrição (SPC/Serasa — Súmulas STJ)",
            description=(
                "Avalia baixa em 5 dias úteis pós-quitação (Súmula 548), ausência de notificação "
                "prévia (Súmula 359), prazo quinquenal (Súmula 323) e Súmula 385 STJ."
            ),
            tag="Financeiro & Bancos",
            request_model="NegativacaoInput",
            response_model="NegativacaoResult",
        ),
        "/api/v1/financeiro/juros-bancarios": _post_operation(
            operation_id="postFinanceiroJurosBancarios",
            summary="Auditoria de juros bancários PF vs. média BCB SGS (Tema 27 STJ)",
            description=(
                "Compara taxa contratada (10 modalidades SGS PF desde 2011-03) com a média BCB "
                "da competência, separando juros remuneratórios puros de CET/TIR "
                "(guarda preliminar_cet_ou_estimada), Tabela Price com carência, Súmulas "
                "382/530/539/541, Tema 972 e teto de 8% a.m. no cheque especial (Res. CMN nº "
                "4.765/2019, art. 3º; vigência em 06/01/2020 conforme art. 7º). Zero-PII; sem "
                "DataJud/CNJ."
            ),
            tag="Financeiro & Bancos",
            request_model="JurosBancariosInput",
            response_model="JurosBancariosResult",
            extra_responses={"503": _CATALOG_UNAVAILABLE_RESPONSE},
        ),
        "/api/v1/financeiro/bcb-rdr": _post_operation(
            operation_id="postFinanceiroBcbRdr",
            summary="Consulta ranking público BCB RDR (+ Consumidor.gov.br opcional)",
            description=(
                "Consulta offline por nome, alias curado ou CNPJ8 no ranking trimestral BCB RDR "
                "(reclamações reguladas procedentes por milhão de clientes CCS/SCR — NÃO é taxa "
                "de solução) e, quando disponível, indicadores de 365 dias do Consumidor.gov.br "
                "(adesão voluntária, sem denominador de clientes, regra de 20 dias). "
                "Aviso não comercial obrigatório; Zero-PII."
            ),
            tag="Financeiro & Bancos",
            request_model="ConsultarInstituicaoBcbRdrInput",
            response_model="ConsultarInstituicaoBcbRdrResult",
            extra_responses={"503": _CATALOG_UNAVAILABLE_RESPONSE},
        ),
        "/api/v1/financeiro/bcb/status": {
            "get": {
                "operationId": "getFinanceiroBcbStatus",
                "summary": "Status e integridade do catálogo offline BCB Crédito PF (ODbL)",
                "tags": ["Financeiro & Bancos"],
                "responses": {
                    "200": {
                        "description": "Metadados do catálogo local (sem expor caminho de disco).",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/BcbCatalogStatus"}
                            }
                        },
                    }
                },
            }
        },
        "/api/v1/tributario/params": {
            "get": {
                "operationId": "getTributarioParams",
                "summary": "Parâmetros normativos vigentes do domínio tributário",
                "tags": ["Tributário"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e versões tributárias.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/TributarioParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/tributario/ir-doenca-grave": _post_operation(
            operation_id="postTributarioIrDoencaGrave",
            summary="Isenção de IRPF por doença grave (Lei nº 7.713/88)",
            description=(
                "Avalia rol taxativo (18 condições), exigência de inatividade (ADI 6.025 / Tema "
                "1.037), laudo (Súmula 598 STJ), remissão (Súmula 627) e restituição de 5 anos."
            ),
            tag="Tributário",
            request_model="IrDoencaGraveInput",
            response_model="IrDoencaGraveResult",
        ),
        "/api/v1/tributario/irpf-anual": _post_operation(
            operation_id="postTributarioIrpfAnual",
            summary="Comparativo IRPF Anual (Simplificada x Completa + Lei nº 15.270/2025)",
            description=(
                "Compara Desconto Simplificado (R$ 17.640) x Deduções Legais com o redutor anual "
                "art. 11-A (até R$ 60 mil / transição até R$ 88,2 mil) e alerta de altas rendas."
            ),
            tag="Tributário",
            request_model="IrpfAnualInput",
            response_model="IrpfAnualResult",
        ),
        "/api/v1/tributario/cashback": _post_operation(
            operation_id="postTributarioCashback",
            summary="Simulador de Cashback da Reforma Tributária (LC nº 214/2025)",
            description=(
                "Avalia critério CadÚnico <= 0,5 SM e calcula estimativa de devolução de 100% "
                "CBS / 20% IBS em utilidades e gás e 20% nos demais bens (2027+ e 2029+)."
            ),
            tag="Tributário",
            request_model="CashbackReformaInput",
            response_model="CashbackReformaResult",
        ),
        "/api/v1/justica/params": {
            "get": {
                "operationId": "getJusticaParams",
                "summary": "Parâmetros normativos vigentes do domínio justiça",
                "tags": ["Justiça & Pensão"],
                "parameters": [_REF_DATE_PARAM],
                "responses": {
                    "200": {
                        "description": "Tabela normativa selecionada e versões do domínio justiça.",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/JusticaParamsResponse"}
                            }
                        },
                    },
                    "400": _ERROR_RESPONSES["400"],
                },
            }
        },
        "/api/v1/justica/gratuidade": _post_operation(
            operation_id="postJusticaGratuidade",
            summary="Gratuidade de Justiça (CPC), DPU (Res. CSDPU 240/25), DPE e Juizados",
            description=(
                "Avalia presunção objetiva na DPU (2 SM / 5 SM saúde), referencial DPE, gratuidade "
                "judicial do CPC (arts. 98-99) e alçada de JEC (20/40 SM), JEF e JEFP (60 SM)."
            ),
            tag="Justiça & Pensão",
            request_model="GratuidadeAcessoInput",
            response_model="GratuidadeAcessoResult",
        ),
        "/api/v1/justica/pensao": _post_operation(
            operation_id="postJusticaPensao",
            summary="Pensão Alimentícia (Execução 3 Parcelas CPC 528, Reajuste e Súmula 358)",
            description=(
                "Divide atrasados entre rito da prisão (até 3 parcelas) e penhora, calcula teto "
                "de 50% em folha (art. 529 § 3º), reajuste e regras das Súmulas 309/358/621 STJ."
            ),
            tag="Justiça & Pensão",
            request_model="PensaoAlimenticiaInput",
            response_model="PensaoAlimenticiaResult",
        ),
    }

    return {
        "openapi": "3.1.0",
        "info": {
            "title": "direitos-br API (Zero-PII)",
            "version": version,
            "summary": "API determinística e estritamente zero-PII para direitos brasileiros.",
            "description": (
                "Motor determinístico em Decimal exato para benefícios sociais federais, "
                "direitos PcD (Passe Livre Digital e isenção veicular IPI/LC 214 + IOF), "
                "programas com execução regional (CNH Social e Seguro-Defeso), educação "
                "superior (ProUni/FIES/Pé-de-Meia Licenciaturas), habitação (MCMV e Reforma "
                "Casa Brasil), CLT (incl. FGTS Saque-Aniversário), MEI 2026/2027, comparador "
                "CLT x PJ, previdência INSS, PRONAF, PAA, Programa Acredita, Move Brasil, "
                "Consumidor (CDC..ANS), Saúde & SUS, Bancos & Dívidas (Pix MED, Rotativo, "
                "Consignado, Superendividamento, SPC/Serasa), Tributário (IR Doença Grave, IRPF "
                "Anual e Cashback Reforma) e Acesso à Justiça (Gratuidade, DPU/DPE, Juizados e "
                "Pensão). Enforça `additionalProperties: false` sem PII."
            ),
            "license": {"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
            "contact": {"name": "direitos-br", "url": "https://github.com/vstiago/direitos-br"},
        },
        "servers": [{"url": "/", "description": "Instância atual"}],
        "paths": paths,
        "components": {"schemas": schemas},
    }


def render_docs_html(version: str) -> str:
    """Renderiza página interativa leve e 100% Zero-CDN consumindo `./openapi.json`."""
    safe_ver = html.escape(version)
    return f"""<!doctype html>
<html lang="pt-BR">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>direitos-br API v{safe_ver} - OpenAPI 3.1 Docs (Zero-PII)</title>
    <style>
      :root {{
        --bg: #faf8f3;
        --surface: #ffffff;
        --subtle: #f3efe6;
        --ink: #182430;
        --muted: #4a5a6a;
        --green: #146341;
        --green-soft: #eaf5ef;
        --blue: #184e8c;
        --blue-soft: #eaf1fa;
        --border: #e2dacb;
        --code-bg: #141c24;
        --code-ink: #edf2f7;
      }}
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        background: var(--bg);
        color: var(--ink);
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        line-height: 1.5;
      }}
      .wrap {{ max-width: 1040px; margin: 0 auto; padding: 28px 20px 60px; }}
      header {{
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 20px 24px;
        margin-bottom: 20px;
      }}
      h1 {{ margin: 0 0 8px; font-size: 1.55rem; }}
      .meta {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 10px; }}
      .pill {{
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        background: var(--green-soft);
        color: var(--green);
        font-size: 0.82rem;
        font-weight: 600;
      }}
      a.btn {{
        display: inline-block;
        padding: 5px 12px;
        border-radius: 6px;
        border: 1px solid var(--border);
        background: var(--subtle);
        color: var(--ink);
        text-decoration: none;
        font-size: 0.85rem;
        font-weight: 600;
      }}
      .endpoint {{
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 10px;
        margin-bottom: 12px;
        overflow: hidden;
      }}
      .endpoint summary {{
        cursor: pointer;
        padding: 13px 18px;
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: center;
        list-style: none;
      }}
      .endpoint summary::-webkit-details-marker {{ display: none; }}
      .method {{
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 6px;
        text-transform: uppercase;
      }}
      .method-get {{ background: var(--blue-soft); color: var(--blue); }}
      .method-post {{ background: var(--green-soft); color: var(--green); }}
      .path {{
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-weight: 600;
        font-size: 0.94rem;
      }}
      .summary-txt {{ color: var(--muted); font-size: 0.9rem; }}
      .details-body {{
        border-top: 1px solid var(--border);
        padding: 14px 18px;
        background: #fcfbf8;
      }}
      pre {{
        margin: 8px 0 0;
        padding: 12px;
        border-radius: 8px;
        background: var(--code-bg);
        color: var(--code-ink);
        overflow-x: auto;
        font-size: 0.8rem;
      }}
      .tag {{
        margin-left: auto;
        font-size: 0.78rem;
        color: var(--muted);
      }}
    </style>
  </head>
  <body>
    <div class="wrap">
      <header>
        <h1>direitos-br API (Zero-PII)</h1>
        <p style="margin: 0; color: var(--muted)" id="api-desc">
          Carregando especificação OpenAPI 3.1...
        </p>
        <div class="meta">
          <span class="pill">v{safe_ver} · OpenAPI 3.1 · Zero-PII</span>
          <a class="btn" href="./openapi.json">Baixar /openapi.json</a>
          <a class="btn" href="./">Calculadora Web</a>
          <a class="btn" href="./llms.txt">llms.txt</a>
        </div>
      </header>
      <main id="endpoints"></main>
    </div>
    <script>
      function escapeHtml(text) {{
        return String(text)
          .replaceAll("&", "&amp;")
          .replaceAll("<", "&lt;")
          .replaceAll(">", "&gt;");
      }}

      function resolveRef(doc, schema) {{
        if (!schema || !schema.$ref) return schema;
        const name = schema.$ref.replace("#/components/schemas/", "");
        return (
          (doc.components && doc.components.schemas && doc.components.schemas[name]) || schema
        );
      }}

      fetch("./openapi.json")
        .then((r) => r.json())
        .then((doc) => {{
          document.getElementById("api-desc").textContent = doc.info.description || "";
          const container = document.getElementById("endpoints");
          const origin = window.location.origin;

          Object.entries(doc.paths || {{}}).forEach(([path, methods]) => {{
            Object.entries(methods).forEach(([method, op]) => {{
              const details = document.createElement("details");
              details.className = "endpoint";

              const reqRef =
                op.requestBody &&
                op.requestBody.content &&
                op.requestBody.content["application/json"] &&
                op.requestBody.content["application/json"].schema;
              const reqSchema = resolveRef(doc, reqRef);
              const resRef =
                op.responses &&
                op.responses["200"] &&
                op.responses["200"].content &&
                op.responses["200"].content["application/json"] &&
                op.responses["200"].content["application/json"].schema;
              const resSchema = resolveRef(doc, resRef);

              const postCmd =
                'curl -sS -X POST "' +
                origin +
                path +
                '?data_referencia=2026-10-15" \\\n' +
                '  -H "Content-Type: application/json" \\\n' +
                "  -d '{{}}'";
              const curlCmd = method === "get" ? `curl -sS "${{origin}}${{path}}"` : postCmd;

              const reqBlock = reqSchema
                ? '<strong style="display:block;margin-top:12px;font-size:0.82rem">' +
                  "Request Schema (Zero-PII):</strong><pre>" +
                  escapeHtml(JSON.stringify(reqSchema, null, 2)) +
                  "</pre>"
                : "";
              const resBlock = resSchema
                ? '<strong style="display:block;margin-top:12px;font-size:0.82rem">' +
                  "Response Schema (200 OK):</strong><pre>" +
                  escapeHtml(JSON.stringify(resSchema, null, 2)) +
                  "</pre>"
                : "";

              const tag = (op.tags && op.tags[0]) || "API";
              details.innerHTML = `
                <summary>
                  <span class="method method-${{escapeHtml(method)}}">
                    ${{escapeHtml(method)}}
                  </span>
                  <span class="path">${{escapeHtml(path)}}</span>
                  <span class="summary-txt">${{escapeHtml(op.summary || "")}}</span>
                  <span class="tag">${{escapeHtml(tag)}}</span>
                </summary>
                <div class="details-body">
                  <p style="margin:0 0 8px;font-size:0.9rem">
                    ${{escapeHtml(op.description || "")}}
                  </p>
                  <strong style="font-size:0.82rem">Exemplo cURL:</strong>
                  <pre>${{escapeHtml(curlCmd)}}</pre>
                  ${{reqBlock}}
                  ${{resBlock}}
                </div>
              `;
              container.appendChild(details);
            }});
          }});
        }})
        .catch((err) => {{
          document.getElementById("endpoints").innerHTML =
            `<p style="color:#9f2626">Erro ao carregar OpenAPI: ${{escapeHtml(err.message)}}</p>`;
        }});
    </script>
  </body>
</html>
"""
