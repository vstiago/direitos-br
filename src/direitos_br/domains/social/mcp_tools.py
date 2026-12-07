"""Registradores de ferramentas MCP (SDK v2) para os domínios `social` e `trabalho`."""

from __future__ import annotations

import json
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
    run_adicionais_clt,
    run_checkup,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_distrato_imovel,
    run_educacao_e_extras,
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
    run_tarifas_e_gas,
    run_transito_ctb,
)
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
    TransitoCtbInput,
)
from direitos_br.params import list_parameter_versions, load_params
from direitos_br.rules.bolsa_familia import (
    evaluate_bolsa_familia,
    simulate_bolsa_familia_job_transition,
)
from direitos_br.rules.bpc_loas import evaluate_bpc_loas

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

SOCIAL_TOOL_NAMES: tuple[str, ...] = (
    "checkup_direitos_familia",
    "calcular_bolsa_familia",
    "simular_transicao_emprego_bolsa_familia",
    "auditar_bpc_loas",
    "verificar_tarifas_e_gas",
    "verificar_educacao_e_direitos_extras",
    "verificar_pronaf",
    "simular_minha_casa_minha_vida",
    "avaliar_prouni_fies",
    "simular_pe_de_meia_licenciaturas",
    "simular_paa",
    "avaliar_programa_acredita",
    "avaliar_move_brasil",
    "simular_reforma_casa_brasil",
    "simular_passe_livre_pcd",
    "simular_isencao_veiculo_pcd",
    "avaliar_cnh_social",
    "avaliar_seguro_defeso",
    "avaliar_inquilinato",
    "avaliar_distrato_imovel",
    "avaliar_onibus_antt",
    "avaliar_transito_ctb",
    "avaliar_prioridades_meia_entrada",
)

TRABALHO_TOOL_NAMES: tuple[str, ...] = (
    "calcular_seguro_desemprego",
    "verificar_abono_salarial_pis_pasep",
    "simular_aposentadoria_inss",
    "calcular_salario_liquido_irrf",
    "simular_rescisao_clt",
    "calcular_ferias_clt",
    "calcular_decimo_terceiro",
    "simular_mei",
    "comparar_clt_pj",
    "simular_auxilio_incapacidade",
    "simular_salario_maternidade",
    "simular_pensao_morte",
    "simular_saque_aniversario_fgts",
    "simular_empregado_domestico",
    "avaliar_adicionais_clt",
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


def register_social_tools(server: MCPServer) -> int:
    """Registra as 18 ferramentas MCP do domínio `social` no servidor informado."""

    @server.tool(
        title="Check-up Completo de Direitos da Família",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def checkup_direitos_familia(
        perfil: HouseholdProfile,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia os 11 programas sociais federais para um grupo familiar anônimo (zero-PII)."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            report = run_checkup(perfil, reference_date=ref_date)
            return report.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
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

    @server.tool(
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

    @server.tool(
        title="Auditar BPC/LOAS (INSS vs Judicial) e Auxílio-Inclusão",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def auditar_bpc_loas(
        perfil: HouseholdProfile,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Audita BPC/LOAS em trilha dupla (INSS vs. judicial) e Auxílio-Inclusão."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            params = load_params(ref_date)
            result = evaluate_bpc_loas(perfil, params)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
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

    @server.tool(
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

    @server.tool(
        title="Verificar Enquadramento e Linhas do PRONAF (Plano Safra)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def verificar_pronaf(
        perfil: PronafProfile,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia enquadramento no PRONAF (CAF, módulos fiscais, RBAF) e linhas 2026/27."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_pronaf(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
        title="Avaliar Programa Acredita (Primeiro Passo CadÚnico e ProCred 360 MEI/ME)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_programa_acredita(
        perfil: AcreditaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Roteia entre microcrédito Acredita 1º Passo e ProCred 360 (Lei nº 14.995/2024)."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_acredita(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
        title="Avaliar CNH Social (Lei nº 15.153/2025)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_cnh_social(
        perfil: CnhSocialInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia piso federal da CNH Social (CadÚnico + toxicológico) e edital Detran."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_cnh_social(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Seguro-Defeso ao Pescador Artesanal",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_seguro_defeso(
        perfil: SeguroDefesoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia Seguro-Defeso (1 SM, teto 5 parcelas, gestão MTE) e defeso regional."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_seguro_defeso(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Lei do Inquilinato (Multa Proporcional, Garantias e Condomínio)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_inquilinato(
        perfil: InquilinatoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia multa proporcional (art. 4o), dupla garantia/caucao e rateio na Lei 8.245/91."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_inquilinato(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Distrato de Imóvel na Planta ou Loteamento (Lei nº 13.786/2018)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_distrato_imovel(
        perfil: DistratoImovelInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Calcula retencao maxima (25%/50%/10%), tolerancia 180d e restituicao no distrato."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_distrato_imovel(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Direitos no Ônibus Interestadual (ANTT Res. nº 6.033/2023)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_onibus_antt(
        perfil: OnibusAnttInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia gratuidade/50% idoso e ID Jovem, cancelamento 3h/5%, atraso e bagagem ANTT."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_onibus_antt(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Multas, Pontos CNH, SNE 40% e Decadência (CTB)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_transito_ctb(
        perfil: TransitoCtbInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia teto 20/30/40 pts (EAR), SNE 40%, advertência art. 267 e decadência 30d/180d."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_transito_ctb(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Atendimento Prioritário, Meia-Entrada e Tramitação (60+/80+)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_prioridades_meia_entrada(
        perfil: PrioridadesMeiaEntradaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia prioridade presencial (10.048/14.626), meia-entrada (12.933) e CPC 1.048."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_prioridades_meia_entrada(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    return len(SOCIAL_TOOL_NAMES)


def register_trabalho_tools(server: MCPServer) -> int:
    """Registra as 15 ferramentas MCP do domínio `trabalho` no servidor informado."""

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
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

    @server.tool(
        title="Simular Empregado Doméstico & Guia DAE eSocial (LC nº 150/2015)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def simular_empregado_domestico(
        perfil: EmpregadoDomesticoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Calcula guia DAE mensal (20% patronal + INSS/IRRF), liquido e provisao 13o/ferias."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_empregado_domestico(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Adicionais, DSR e Estabilidades CLT (HE, Noturno, Risco)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_adicionais_clt(
        perfil: AdicionaisCltInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Calcula horas extras 50%/100%, noturno, risco (Tema 17 TST), DSR e estabilidade."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_adicionais_clt(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    return len(TRABALHO_TOOL_NAMES)


def register_shared_params_resource(server: MCPServer) -> None:
    """Registra o recurso compartilhado `direitos://parametros/vigente` no servidor MCP."""

    @server.resource(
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


__all__ = [
    "READ_ONLY_ANNOTATIONS",
    "SOCIAL_TOOL_NAMES",
    "TRABALHO_TOOL_NAMES",
    "register_shared_params_resource",
    "register_social_tools",
    "register_trabalho_tools",
]
