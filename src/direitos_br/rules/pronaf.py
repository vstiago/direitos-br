"""Regras do PRONAF — Plano Safra da Agricultura Familiar 2026/2027."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.models import (
    EligibilityStatus,
    PronafLineMatch,
    PronafProfile,
    PronafResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl


def evaluate_pronaf(
    profile: PronafProfile,
    params: StatutoryParams,
) -> PronafResult:
    """Avalia enquadramento geral no PRONAF e lista linhas compatíveis do Plano Safra 2026/2027."""
    pr = params.pronaf
    motivos: list[str] = []
    pendencias: list[str] = []

    if profile.area_modulos_fiscais > pr.max_modulos_fiscais:
        motivos.append(
            f"Área de {profile.area_modulos_fiscais} módulos fiscais excede o limite de "
            f"{pr.max_modulos_fiscais} módulos fiscais (Lei nº 11.326/2006)."
        )
    if not profile.mao_de_obra_predominantemente_familiar:
        motivos.append("Mão de obra precisa ser predominantemente da própria família.")
    if profile.percentual_renda_rural < pr.min_percentual_renda_rural:
        motivos.append(
            f"Percentual da renda familiar vinda do estabelecimento "
            f"({profile.percentual_renda_rural}%) "
            f"inferior ao mínimo de {pr.min_percentual_renda_rural}%."
        )
    if profile.renda_bruta_anual_familiar > pr.limite_renda_bruta_anual_geral:
        motivos.append(
            f"Renda Bruta Anual Familiar ({format_brl(profile.renda_bruta_anual_familiar)}) "
            f"supera o teto do PRONAF ({format_brl(pr.limite_renda_bruta_anual_geral)})."
        )

    if not profile.possui_caf_ativo:
        pendencias.append(
            "CAF (Cadastro Nacional da Agricultura Familiar) ativo é obrigatório para contratar."
        )

    if motivos:
        return PronafResult(
            versao_parametros=params.meta.version,
            provisional=params.meta.provisional,
            status=EligibilityStatus.INELIGIBLE,
            elegivel_enquadramento_geral=False,
            linhas_elegiveis=[],
            motivos_inelegibilidade=motivos,
            pendencias=pendencias,
            base_legal=pr.legal_basis,
            resumo="Não enquadrado nos critérios gerais do PRONAF: " + " ".join(motivos),
            proximos_passos=[],
        )

    linhas: list[PronafLineMatch] = []

    # PRONAF B (Microcrédito Produtivo Rural)
    if (
        profile.renda_bruta_anual_familiar <= pr.pronaf_b_limite_renda_bruta_anual
        and profile.empregados_permanentes == 0
    ):
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_b",
                nome="PRONAF B (Microcrédito Rural)",
                elegivel=True,
                taxa_juros_anual=pr.pronaf_b_juros_anual,
                teto_financiamento=pr.pronaf_b_limite_familia,
                observacao=(
                    f"RBAF <= {format_brl(pr.pronaf_b_limite_renda_bruta_anual)} sem empregados "
                    f"permanentes; juros de {pr.pronaf_b_juros_anual}% a.a. e bônus de adimplência."
                ),
            )
        )

    # PRONAF A / A-C (Reforma Agrária, Crédito Fundiário, Indígenas/Quilombolas)
    if profile.beneficiario_reforma_agraria_ou_credito_fundiario or profile.indigena_ou_quilombola:
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_a_ac",
                nome="PRONAF A / A-C",
                elegivel=True,
                taxa_juros_anual=Decimal("0.50"),
                teto_financiamento=None,
                observacao=(
                    "Linha estruturante para assentados PNRA/PNCF/PCRF, indígenas e quilombolas."
                ),
            )
        )

    # PRONAF Custeio (Alimentos Cesta Básica / Orgânicos vs Geral)
    if profile.producao_alimentos_cesta_basica_ou_organicos:
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_custeio_alimentos",
                nome="PRONAF Custeio — Alimentos da Cesta Básica / Orgânicos",
                elegivel=True,
                taxa_juros_anual=pr.pronaf_custeio_alimentos_juros_anual,
                teto_financiamento=pr.pronaf_custeio_alimentos_limite,
                observacao=(
                    f"Taxa reduzida de {pr.pronaf_custeio_alimentos_juros_anual}% a.a. para arroz, "
                    "feijão, mandioca, hortaliças, leite, orgânicos e sociobiodiversidade."
                ),
            )
        )
    else:
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_custeio_geral",
                nome="PRONAF Custeio Geral",
                elegivel=True,
                taxa_juros_anual=pr.pronaf_custeio_geral_juros_anual,
                teto_financiamento=pr.pronaf_custeio_alimentos_limite,
                observacao=(
                    f"Custeio agrícola/pecuário com taxa de "
                    f"{pr.pronaf_custeio_geral_juros_anual}% a.a."
                ),
            )
        )

    # PRONAF Mais Alimentos (Investimento / Mecanização)
    taxa_mais = (
        pr.pronaf_mais_alimentos_maquinas_pequenas_juros_anual
        if profile.aquisicao_maquinas_pequenas
        else pr.pronaf_mais_alimentos_geral_juros_anual
    )
    linhas.append(
        PronafLineMatch(
            linha_id="pronaf_mais_alimentos",
            nome="PRONAF Mais Alimentos (Investimento)",
            elegivel=True,
            taxa_juros_anual=taxa_mais,
            teto_financiamento=None,
            observacao=(
                f"Taxa de {taxa_mais}% a.a."
                + (
                    " (reduzida para máquinas/implementos de pequeno porte)."
                    if profile.aquisicao_maquinas_pequenas
                    else " para modernização, irrigação e infraestrutura."
                )
            ),
        )
    )

    # PRONAF Jovem
    if pr.pronaf_jovem_idade_min <= profile.proponente_idade <= pr.pronaf_jovem_idade_max:
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_jovem",
                nome="PRONAF Jovem",
                elegivel=True,
                taxa_juros_anual=pr.pronaf_jovem_juros_anual,
                teto_financiamento=pr.pronaf_jovem_limite,
                observacao=(
                    f"Jovem rural ({pr.pronaf_jovem_idade_min}-{pr.pronaf_jovem_idade_max} anos): "
                    f"juros de {pr.pronaf_jovem_juros_anual}% a.a. até "
                    f"{format_brl(pr.pronaf_jovem_limite)}."
                ),
            )
        )

    # PRONAF Mulher
    if profile.proponente_mulher:
        linhas.append(
            PronafLineMatch(
                linha_id="pronaf_mulher",
                nome="PRONAF Mulher",
                elegivel=True,
                taxa_juros_anual=pr.pronaf_custeio_alimentos_juros_anual,
                teto_financiamento=None,
                observacao=(
                    "Linha específica para investimento/autonomia econômica de agricultoras."
                ),
            )
        )

    status = (
        EligibilityStatus.ELIGIBLE
        if profile.possui_caf_ativo
        else EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    )
    passos = [
        "Procurar instituição financeira credenciada (Banco do Brasil, BNB, BASA, Caixa ou "
        "cooperativa de crédito rural) com CAF ativo e projeto técnico/proposta."
    ]
    if not profile.possui_caf_ativo:
        passos.insert(
            0,
            "Emitir o CAF gratuitamente via entidade emissora (EMATER/sindicato/INCRA) "
            "no portal MDA.",
        )

    resumo = (
        f"Enquadramento geral PRONAF atendido ({len(linhas)} linha(s) compatível(is): "
        f"{', '.join(linha.nome for linha in linhas)})."
    )
    return PronafResult(
        versao_parametros=params.meta.version,
        provisional=params.meta.provisional,
        status=status,
        elegivel_enquadramento_geral=True,
        linhas_elegiveis=linhas,
        motivos_inelegibilidade=[],
        pendencias=pendencias,
        base_legal=pr.legal_basis,
        resumo=resumo,
        proximos_passos=passos,
    )
