"""Servidor MCP (Official SDK v2 MCPServer) para consulta determinística de direitos sociais."""

from __future__ import annotations

import json
import logging
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from direitos_br.engine import (
    run_abono_salarial,
    run_acredita,
    run_checkup,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_educacao_e_extras,
    run_ferias,
    run_fgts_saque_aniversario,
    run_incapacidade_temporaria,
    run_inss_retirement,
    run_isencao_veiculo_pcd,
    run_mcmv,
    run_mei,
    run_move_brasil,
    run_paa,
    run_passe_livre_pcd,
    run_pe_de_meia_licenciaturas,
    run_pensao_morte,
    run_pronaf,
    run_prouni_fies,
    run_reforma_casa_brasil,
    run_rescisao_clt,
    run_salario_liquido,
    run_salario_maternidade,
    run_seguro_defeso,
    run_seguro_desemprego,
    run_tarifas_e_gas,
)
from direitos_br.models import (
    AbonoSalarialInput,
    AcreditaInput,
    CnhSocialInput,
    ComparadorCltPjInput,
    DecimoTerceiroInput,
    FeriasInput,
    FgtsSaqueAniversarioInput,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    InssProfile,
    IsencaoVeiculoPcdInput,
    McmvInput,
    MeiInput,
    MoveBrasilInput,
    PaaInput,
    PasseLivrePcdInput,
    PeDeMeiaLicenciaturasInput,
    PensaoMorteInput,
    PronafProfile,
    ProuniFiesInput,
    ReformaCasaBrasilInput,
    RescisaoCltInput,
    SalarioLiquidoInput,
    SalarioMaternidadeInput,
    SeguroDefesoInput,
    SeguroDesempregoInput,
)
from direitos_br.params import list_parameter_versions, load_params
from direitos_br.rules.bolsa_familia import (
    evaluate_bolsa_familia,
    simulate_bolsa_familia_job_transition,
)
from direitos_br.rules.bpc_loas import evaluate_bpc_loas

logger = logging.getLogger(__name__)

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

mcp = MCPServer(
    name="direitos-br",
    title="Direitos Sociais Brasil (2026/2027)",
    description=(
        "Motor determinístico, offline e zero-PII de elegibilidade para direitos sociais, "
        "trabalhistas, previdenciários, educacionais, habitacionais, PcD e crédito no Brasil "
        "(Bolsa Família, BPC/LOAS, Luz do Povo, Água, Gás do Povo, Pé-de-Meia, Farmácia "
        "Popular, MCMV, Reforma Casa Brasil, Seguro-Desemprego, FGTS Saque-Aniversário, "
        "Abono, INSS, CLT, MEI, ProUni/FIES, PAA, Programa Acredita, Move Brasil, Passe Livre "
        "PcD, Veículo PcD, CNH Social e Seguro-Defeso)."
    ),
    instructions=(
        "Use apenas campos anônimos (idades, rendas numéricas e flags booleanas). "
        "NUNCA envie CPF, NIS, PIS/PASEP, NIT, nome, RG ou endereço — pedidos com PII serão "
        "rejeitados. Use `data_referencia` (YYYY-MM-DD) para simular datas em 2026-01, "
        "2026-10 ou o scaffold provisório 2027-01."
    ),
    version="0.13.0",
)


def _parse_reference_date(data_referencia: str | None) -> date | None:
    if data_referencia is None:
        return None
    try:
        return date.fromisoformat(data_referencia)
    except ValueError as exc:
        raise ToolError(
            f"Data de referência inválida: '{data_referencia}'. Use o formato ISO YYYY-MM-DD."
        ) from exc


@mcp.tool(
    title="Check-up Completo de Direitos da Família",
    annotations=READ_ONLY_ANNOTATIONS,
)
def checkup_direitos_familia(
    perfil: HouseholdProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia todos os 11 programas sociais federais para um grupo familiar anônimo (zero-PII)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        report = run_checkup(perfil, reference_date=ref_date)
        return report.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Calcular Bolsa Família (Pré e Pós-Out/2026)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def calcular_bolsa_familia(
    perfil: HouseholdProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula BRC, BCO, BPI, BVF, Regra de Proteção e Retorno Garantido do Bolsa Família."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        params = load_params(ref_date)
        result = evaluate_bolsa_familia(perfil, params)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Transição de Emprego Formal no Bolsa Família",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_transicao_emprego_bolsa_familia(
    perfil: HouseholdProfile,
    salario_bruto_proposto: Decimal,
    coorte_protecao: Literal["post_2025_07", "pre_2025_07"] | None = None,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Simula ganho líquido na Regra de Proteção e impactos ao aceitar emprego formal."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        params = load_params(ref_date)
        result = simulate_bolsa_familia_job_transition(
            profile=perfil,
            salario_bruto_proposto=salario_bruto_proposto,
            params=params,
            coorte_protecao=coorte_protecao,
        )
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Auditar BPC/LOAS (INSS vs Judicial) e Auxílio-Inclusão",
    annotations=READ_ONLY_ANNOTATIONS,
)
def auditar_bpc_loas(
    perfil: HouseholdProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Audita BPC/LOAS em trilha dupla (INSS vs judicial) e elegibilidade ao Auxílio-Inclusão."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        params = load_params(ref_date)
        result = evaluate_bpc_loas(perfil, params)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Verificar Tarifas Sociais (Energia e Água) e Gás do Povo",
    annotations=READ_ONLY_ANNOTATIONS,
)
def verificar_tarifas_e_gas(
    perfil: HouseholdProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia TSEE / Desconto Social (Lei 15.235/2025), Água Social e Programa Gás do Povo."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_tarifas_e_gas(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Verificar Pé-de-Meia e Direitos Complementares",
    annotations=READ_ONLY_ANNOTATIONS,
)
def verificar_educacao_e_direitos_extras(
    perfil: HouseholdProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia Pé-de-Meia (Regular/EJA), Farmácia Popular, ID Jovem, Carteira e Isenção ENEM."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_educacao_e_extras(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Calcular Seguro-Desemprego (CLT, Doméstico e Resgatado)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def calcular_seguro_desemprego(
    perfil: SeguroDesempregoInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula elegibilidade, quantidade de parcelas e valor (piso/faixas/teto) do benefício."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_seguro_desemprego(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Verificar Abono Salarial PIS/PASEP",
    annotations=READ_ONLY_ANNOTATIONS,
)
def verificar_abono_salarial_pis_pasep(
    perfil: AbonoSalarialInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Verifica elegibilidade e calcula valor proporcional (1/12 com teto) do Abono Salarial."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_abono_salarial(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Regras de Transição e Aposentadoria do INSS",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_aposentadoria_inss(
    perfil: InssProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Simula elegibilidade e RMI estimada nas 6 regras do INSS (2026 e transição 2027)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_inss_retirement(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Verificar Enquadramento e Linhas do PRONAF (Plano Safra)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def verificar_pronaf(
    perfil: PronafProfile,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia enquadramento no PRONAF (CAF, módulos fiscais, RBAF) e linhas compatíveis 2026/27."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_pronaf(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Minha Casa, Minha Vida (MCMV 2026)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_minha_casa_minha_vida(
    perfil: McmvInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula faixa (Urbana 1-4 / Rural 1-3), teto, juros, subsídio e parcelas SAC/Price."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_mcmv(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Calcular Salário Líquido CLT, INSS Progressivo e IRRF (Lei 15.270/2025)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def calcular_salario_liquido_irrf(
    perfil: SalarioLiquidoInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula INSS progressivo, IRRF 2026 (isenção até R$ 5 mil), FGTS e salário líquido."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_salario_liquido(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Rescisão CLT, Aviso Prévio, Tributos e Multa/Saque FGTS",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_rescisao_clt(
    perfil: RescisaoCltInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula TRCT CLT completo, projeção do aviso prévio, INSS/IRRF exclusivos e FGTS."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_rescisao_clt(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Calcular Férias CLT, Abono Pecuniário Isento e 1ª Parcela do 13º",
    annotations=READ_ONLY_ANNOTATIONS,
)
def calcular_ferias_clt(
    perfil: FeriasInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula férias CLT + 1/3, abono pecuniário isento (art. 143 CLT), INSS e IRRF 2026."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_ferias(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Calcular 13º Salário CLT (1ª e 2ª Parcelas, Tributação Exclusiva)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def calcular_decimo_terceiro(
    perfil: DecimoTerceiroInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula 1ª e 2ª parcelas do 13º salário com INSS/IRRF exclusivos e Lei 15.270/2025."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_decimo_terceiro(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular MEI (DAS, Limite Proporcional, Excesso 20%, Parcela Isenta IRPF)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_mei(
    perfil: MeiInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Simula DAS mensal do MEI, teto proporcional, excesso de 20% e parcela isenta de IRPF."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_mei(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Comparar CLT x PJ (Simples Anexo III/V, Fator R, MEI, FGTS, 13º e Férias)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def comparar_clt_pj(
    perfil: ComparadorCltPjInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Compara ganho líquido anual entre CLT (com 13º, férias e FGTS) e PJ (Simples ou MEI)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_comparador_clt_pj(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Auxílio por Incapacidade Temporária INSS (Auxílio-Doença)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_auxilio_incapacidade(
    perfil: IncapacidadeTemporariaInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula auxílio por incapacidade (91% média, trava 12 últimas e carência/acidente)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_incapacidade_temporaria(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Salário-Maternidade INSS (120/180 Dias, ADI 2.110 MEI/CI)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_salario_maternidade(
    perfil: SalarioMaternidadeInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula Salário-Maternidade para CLT, MEI/CI (carência ADI 2.110) e rural."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_salario_maternidade(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Pensão por Morte INSS (EC 103/2019 e Portaria ME 424/2020)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_pensao_morte(
    perfil: PensaoMorteInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula cotas da pensão por morte (50% + 10%/dep.) e duração do cônjuge por idade."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_pensao_morte(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Avaliar ProUni (100%/50%) e FIES / FIES Social 2026",
    annotations=READ_ONLY_ANNOTATIONS,
)
def avaliar_prouni_fies(
    perfil: ProuniFiesInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Verifica elegibilidade ao ProUni, FIES regular e FIES Social (CadÚnico <= 0,5 SM)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_prouni_fies(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Pé-de-Meia Licenciaturas (CAPES / MEC)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_pe_de_meia_licenciaturas(
    perfil: PeDeMeiaLicenciaturasInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Simula elegibilidade e valores (R$ 1.050/mês) do Pé-de-Meia Licenciaturas."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_pe_de_meia_licenciaturas(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular PAA — Programa de Aquisição de Alimentos (Agricultura Familiar / CAF)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_paa(
    perfil: PaaInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia modalidades, limites anuais, prioridades e CAF no PAA (Decreto nº 11.802/2023)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_paa(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Avaliar Programa Acredita (Primeiro Passo CadÚnico e ProCred 360 MEI/ME)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def avaliar_programa_acredita(
    perfil: AcreditaInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Roteia entre microcrédito Acredita no Primeiro Passo e ProCred 360 (Lei nº 14.995/2024)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_acredita(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Avaliar Move Brasil (Caminhões/Ônibus, Aplicativos/Táxi e Entregadores)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def avaliar_move_brasil(
    perfil: MoveBrasilInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia critérios, teto, prazos, juros e checklist de documentos no Move Brasil."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_move_brasil(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Reforma Casa Brasil (MCID / Caixa / Fundo Social)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_reforma_casa_brasil(
    perfil: ReformaCasaBrasilInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Simula enquadramento, taxas, parcelas Price/SAC e regras do Reforma Casa Brasil."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_reforma_casa_brasil(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular FGTS Saque-Aniversário vs. Saque-Rescisão (Lei nº 8.036/1990)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_saque_aniversario_fgts(
    perfil: FgtsSaqueAniversarioInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula cota das 7 faixas, impacto na demissão e carência de 25 meses do FGTS."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_fgts_saque_aniversario(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Passe Livre Interestadual Digital PcD",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_passe_livre_pcd(
    perfil: PasseLivrePcdInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia Passe Livre Digital PcD (1 SM per capita, CadÚnico/INSS API e acompanhantes)."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_passe_livre_pcd(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Simular Isenção Tributária de Veículo PcD",
    annotations=READ_ONLY_ANNOTATIONS,
)
def simular_isencao_veiculo_pcd(
    perfil: IsencaoVeiculoPcdInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Calcula isenção federal PcD (IPI / LC 214 + IOF) e alerta ICMS/IPVA estadual."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_isencao_veiculo_pcd(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Avaliar CNH Social (Lei nº 15.153/2025)",
    annotations=READ_ONLY_ANNOTATIONS,
)
def avaliar_cnh_social(
    perfil: CnhSocialInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia piso federal da CNH Social (CadÚnico + toxicológico) com ressalva de edital Detran."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_cnh_social(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    title="Avaliar Seguro-Defeso ao Pescador Artesanal",
    annotations=READ_ONLY_ANNOTATIONS,
)
def avaliar_seguro_defeso(
    perfil: SeguroDefesoInput,
    data_referencia: str | None = None,
) -> dict[str, Any]:
    """Avalia Seguro-Defeso (1 SM, teto 5 parcelas, gestão MTE) com alerta de defeso regional."""
    try:
        ref_date = _parse_reference_date(data_referencia)
        result = run_seguro_defeso(perfil, reference_date=ref_date)
        return result.model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.resource(
    "direitos://parametros/vigente",
    name="parametros_vigentes",
    title="Parâmetros Legais Vigentes (direitos-br)",
    description=(
        "Tabela oficial de valores, tetos e versões normativas (2026-01, 2026-10 e 2027-01) "
        "em JSON."
    ),
    mime_type="application/json",
)
def get_parametros_vigentes() -> str:
    """Retorna os parâmetros legais vigentes na data atual e o índice de versões embarcadas."""
    active = load_params()
    payload = {
        "vigente": active.model_dump(mode="json"),
        "versoes_disponiveis": [v.model_dump(mode="json") for v in list_parameter_versions()],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def run_stdio() -> None:
    """Inicia o servidor MCP no transporte stdio (sem escrita em stdout fora do JSON-RPC)."""
    logging.basicConfig(level=logging.WARNING)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_stdio()
