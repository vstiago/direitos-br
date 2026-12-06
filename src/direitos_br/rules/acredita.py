"""Regras determinísticas do Programa Acredita (Primeiro Passo e ProCred 360)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import AcreditaInput, AcreditaResult, EligibilityStatus
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")

AVISO_ANALISE_BANCARIA = (
    "A elegibilidade às diretrizes da Lei nº 14.995/2024 e à cobertura garantidora do FGO não "
    "substitui a análise cadastral e de risco da instituição financeira parceira, que define "
    "aprovação final, taxa efetiva, carência e prazo."
)


def evaluate_acredita(
    inp: AcreditaInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> AcreditaResult:
    """Roteia entre Acredita no Primeiro Passo (CadÚnico) e ProCred 360 (MEI/ME)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    a = params.acredita
    pp_motivos: list[str] = []
    pc_motivos: list[str] = []
    alerts: list[str] = []
    prioridades: list[str] = []
    proximos_passos: list[str] = []

    if inp.empresa_liderada_por_mulher or inp.mulher_empreendedora:
        prioridades.append(
            f"Público prioritário: ao menos {a.primeiro_passo_cota_mulheres_min_pct}% das "
            "operações do Primeiro Passo são destinadas a mulheres e o ProCred 360 eleva o "
            f"teto de {a.procred360_percentual_geral_pct}% para "
            f"{a.procred360_percentual_mulher_pct}% do faturamento anual."
        )
    if inp.beneficiario_bolsa_familia:
        prioridades.append("Beneficiário(a) do Bolsa Família tem prioridade no Acredita.")
    if inp.agricultor_familiar_ou_tradicional:
        prioridades.append("Prioridade para agricultura familiar e povos tradicionais.")
    if inp.pessoa_com_deficiencia:
        prioridades.append("Prioridade de inclusão produtiva para pessoa com deficiência (PcD).")

    # --- Eixo 1: Acredita no Primeiro Passo (CadÚnico + FGO Acredita) ---
    pp_vmin = ZERO
    pp_vmax = ZERO
    if not inp.cadunico_ativo:
        pp_status = EligibilityStatus.INELIGIBLE
        pp_motivos.append(
            "O Acredita no Primeiro Passo exige inscrição ativa no Cadastro Único (CadÚnico)."
        )
    elif inp.perfil_empreendedor not in {"informal_pf", "mei"}:
        pp_status = EligibilityStatus.INELIGIBLE
        pp_motivos.append(
            "Microcrédito orientado do Primeiro Passo destina-se a inscritos no CadÚnico que "
            "empreendem na informalidade ou como MEI."
        )
    elif inp.idade < a.primeiro_passo_idade_min or inp.idade > a.primeiro_passo_idade_max:
        pp_status = EligibilityStatus.INELIGIBLE
        pp_motivos.append(
            f"Faixa etária do Primeiro Passo é de {a.primeiro_passo_idade_min} a "
            f"{a.primeiro_passo_idade_max} anos (informada: {inp.idade})."
        )
    elif not inp.cadunico_atualizado_24m:
        pp_status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        pp_vmin = a.primeiro_passo_valor_min
        pp_vmax = a.primeiro_passo_valor_max
        pp_motivos.append(
            "Perfil no CadÚnico compatível, mas o cadastro está desatualizado (há 24 meses ou "
            "mais); atualize no CRAS para liberar a operação."
        )
    elif inp.idade < a.primeiro_passo_idade_min_credito:
        pp_status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        pp_motivos.append(
            f"Com {inp.idade} anos já há acesso aos cursos de qualificação e emprego do "
            f"Primeiro Passo; o microcrédito exige {a.primeiro_passo_idade_min_credito} anos "
            "ou emancipação civil."
        )
    else:
        pp_status = EligibilityStatus.ELIGIBLE
        pp_vmin = a.primeiro_passo_valor_min
        pp_vmax = a.primeiro_passo_valor_max
        pp_motivos.append(
            f"CadÚnico ativo e atualizado ({inp.idade} anos): elegível ao microcrédito produtivo "
            f"orientado de {format_brl(pp_vmin)} a {format_brl(pp_vmax)} com garantia FGO de até "
            f"{a.primeiro_passo_garantia_fgo_max_pct}%."
        )

    if inp.beneficiario_bolsa_familia and pp_status in {
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
        EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION,
    }:
        alerts.append(
            "Contratar microcrédito ou formalizar-se como MEI NÃO cancela automaticamente o "
            "Bolsa Família: só há impacto se a renda per capita registrada ultrapassar o limite "
            "do programa (caso em que incide a Regra de Proteção)."
        )

    # --- Eixo 2: ProCred 360 (Art. 12-A da Lei nº 13.999/2020) ---
    taxa_max_est = (
        quantize_brl(inp.taxa_selic_referencia_aa_pct + a.procred360_spread_max_aa_pct)
        if inp.taxa_selic_referencia_aa_pct is not None
        else None
    )
    taxa_formula = f"SELIC + até {a.procred360_spread_max_aa_pct}% a.a."
    pc_pct = ZERO
    pc_limite = ZERO

    if inp.perfil_empreendedor == "informal_pf":
        pc_status = EligibilityStatus.INELIGIBLE
        pc_motivos.append("ProCred 360 exige CNPJ ativo como MEI ou Microempresa (ME).")
    elif inp.perfil_empreendedor == "epp_ou_maior":
        pc_status = EligibilityStatus.INELIGIBLE
        pc_motivos.append(
            "ProCred 360 limita-se a MEI e Microempresas com receita bruta anual até "
            f"{format_brl(a.procred360_faturamento_max_anual)}. Para faturamento maior até "
            "R$ 4,8 milhões (EPP), verifique o Pronampe."
        )
    elif inp.faturamento_bruto_anual_anterior > a.procred360_faturamento_max_anual:
        pc_status = EligibilityStatus.INELIGIBLE
        pc_motivos.append(
            f"Faturamento anual ({format_brl(inp.faturamento_bruto_anual_anterior)}) supera o "
            f"teto de {format_brl(a.procred360_faturamento_max_anual)} do ProCred 360; "
            "considere o Pronampe (até R$ 4,8 milhões)."
        )
    else:
        tem_bonus_mulher = inp.empresa_liderada_por_mulher or (
            inp.perfil_empreendedor == "mei" and inp.mulher_empreendedora
        )
        pc_pct = (
            a.procred360_percentual_mulher_pct
            if tem_bonus_mulher
            else a.procred360_percentual_geral_pct
        )
        calculado = quantize_brl(inp.faturamento_bruto_anual_anterior * pc_pct / Decimal("100"))
        pc_limite = min(calculado, a.procred360_teto_por_cnpj)

        if inp.faturamento_bruto_anual_anterior == ZERO:
            pc_status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
            pc_limite = ZERO
            pc_motivos.append(
                "MEI ou Microempresa sem faturamento anual anterior informado (recém-aberta): "
                "verifique com o banco parceiro regras proporcionais ou o Acredita no Primeiro "
                "Passo (se inscrito no CadÚnico)."
            )
        elif not inp.cnpj_regular_e_declaracao_entregue:
            pc_status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
            pc_motivos.append(
                f"Limite estimado de {format_brl(pc_limite)} ({pc_pct}% do faturamento, teto "
                f"{format_brl(a.procred360_teto_por_cnpj)}), condicionado à entrega e "
                "compartilhamento do faturamento na Receita Federal (e-CAC / DASN-SIMEI)."
            )
        else:
            pc_status = EligibilityStatus.ELIGIBLE
            pc_motivos.append(
                f"Elegível ao ProCred 360 com limite estimado de até {format_brl(pc_limite)} "
                f"({pc_pct}% do faturamento anterior, teto "
                f"{format_brl(a.procred360_teto_por_cnpj)} por CNPJ), juros máximos de "
                f"{taxa_formula} e até {a.procred360_prazo_max_meses} meses."
            )

    # Roteamento recomendado
    pp_ok = pp_status == EligibilityStatus.ELIGIBLE
    pc_ok = pc_status == EligibilityStatus.ELIGIBLE
    linha_rec: Literal[
        "ambas",
        "primeiro_passo",
        "procred_360",
        "pronampe_alternativo",
        "nenhuma",
    ]
    if pp_ok and pc_ok:
        linha_rec = "ambas"
    elif pp_ok:
        linha_rec = "primeiro_passo"
    elif pc_ok:
        linha_rec = "procred_360"
    elif (
        inp.perfil_empreendedor == "epp_ou_maior"
        or inp.faturamento_bruto_anual_anterior > a.procred360_faturamento_max_anual
    ):
        linha_rec = "pronampe_alternativo"
    else:
        linha_rec = "nenhuma"

    alerts.append(AVISO_ANALISE_BANCARIA)
    if pc_status in {
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION,
    }:
        alerts.append(
            f"No ProCred 360, o FGO pode garantir até {a.procred360_garantia_fgo_op_max_pct}% de "
            f"cada operação (com limite de {a.procred360_garantia_fgo_carteira_max_pct}% da "
            "carteira do banco participante)."
        )

    if pp_status in {
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
    }:
        proximos_passos.append(
            "Acessar o Portal Acredita no Primeiro Passo ou procurar agente de microcrédito "
            "orientado (Caixa/Conquista+, Banco do Nordeste/Crediamigo, BDMG ou PNMPO)."
        )
    if pc_status in {
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION,
    }:
        proximos_passos.append(
            "Autorizar o compartilhamento de dados de faturamento no e-CAC (Receita Federal) "
            "para o banco habilitado no ProCred 360."
        )
    if linha_rec == "pronampe_alternativo":
        proximos_passos.append(
            "Consultar a linha Pronampe (EPP até R$ 4,8 milhões/ano) em instituição financeira "
            "habilitada com autorização de faturamento no e-CAC."
        )
    if not proximos_passos:
        proximos_passos.append(
            "Verificar inscrição no CadÚnico no CRAS (se família de baixa renda) ou regularização "
            "do CNPJ para acessar as linhas do Programa Acredita."
        )

    return AcreditaResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        primeiro_passo_status=pp_status,
        primeiro_passo_valor_min=pp_vmin,
        primeiro_passo_valor_max=pp_vmax,
        primeiro_passo_garantia_fgo_max_pct=a.primeiro_passo_garantia_fgo_max_pct,
        primeiro_passo_motivos=pp_motivos,
        procred360_status=pc_status,
        procred360_percentual_faturamento_pct=pc_pct,
        procred360_limite_credito_estimado=pc_limite,
        procred360_taxa_juros_formula=taxa_formula,
        procred360_taxa_max_estimada_aa_pct=taxa_max_est,
        procred360_prazo_max_meses=a.procred360_prazo_max_meses,
        procred360_carencia_max_meses=a.procred360_carencia_max_meses,
        procred360_motivos=pc_motivos,
        linha_recomendada=linha_rec,
        prioridades=prioridades,
        aviso_analise_bancaria=AVISO_ANALISE_BANCARIA,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=[
            f"Perfil={inp.perfil_empreendedor}, cadunico={inp.cadunico_ativo} "
            f"(atualizado={inp.cadunico_atualizado_24m}), "
            f"faturamento={format_brl(inp.faturamento_bruto_anual_anterior)}.",
            f"PrimeiroPasso={pp_status.value} ({format_brl(pp_vmin)}..{format_brl(pp_vmax)}) | "
            f"ProCred360={pc_status.value} ({pc_pct}% -> {format_brl(pc_limite)}).",
        ],
        legal_basis=a.legal_basis,
    )
