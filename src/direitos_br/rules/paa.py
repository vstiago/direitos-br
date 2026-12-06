"""Regras determinísticas do Programa de Aquisição de Alimentos (PAA)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, PaaInput, PaaResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")

MODALIDADE_LABELS: dict[str, str] = {
    "compra_doacao_simultanea": "Compra com Doação Simultânea (CDS)",
    "compra_direta": "Compra Direta da Agricultura Familiar (CDAF)",
    "formacao_estoques": "Apoio à Formação de Estoques",
    "paa_leite": "PAA-Leite (Incentivo à Produção e Consumo de Leite)",
    "compra_institucional": "Compra Institucional",
}


def evaluate_paa(
    inp: PaaInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> PaaResult:
    """Avalia elegibilidade, limites anuais e prioridades no PAA (Decreto nº 11.802/2023)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    p = params.paa
    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    prioridades: list[str] = []
    proximos_passos: list[str] = []

    if inp.mulher_agricultora:
        prioridades.append(
            f"Prioridade de gênero e reserva mínima de {p.percentual_minimo_mulheres_pct}% "
            "de participação feminina no conjunto do PAA (art. 8º, parágrafo único)."
        )
    if inp.jovem_rural_18_29:
        prioridades.append("Critério de pontuação/desempate para juventude rural (18 a 29 anos).")
    if inp.povo_indigena_ou_comunidade_tradicional:
        prioridades.append(
            "Critério prioritário para povos indígenas, quilombolas e povos e comunidades "
            "tradicionais."
        )
    if inp.assentado_reforma_agraria:
        prioridades.append("Pontuação prioritária para assentados(as) da reforma agrária.")
    if inp.cadunico_ativo:
        prioridades.append("Público prioritário inscrito no Cadastro Único (CadÚnico).")
    if inp.producao_organica_ou_agroecologica:
        prioridades.append(
            f"Produção orgânica/agroecológica permite preço de referência até "
            f"{p.acrescimo_max_organicos_pct}% superior ao convencional."
        )
    if inp.fornecimento_cozinha_solidaria:
        prioridades.append(
            "Fornecimento a Cozinhas Solidárias conta com critérios diferenciados do GGPAA "
            "(Decreto nº 13.099/2026)."
        )

    acrescimo_org = (
        p.acrescimo_max_organicos_pct if inp.producao_organica_ou_agroecologica else ZERO
    )

    if not inp.agricultor_familiar_lei_11326:
        motivos.append(
            "É necessário enquadramento como agricultor(a) familiar, empreendedor(a) familiar "
            "rural, agricultor(a) urbano/periurbano habilitado(a) ou beneficiário(a) do art. 3º "
            "da Lei nº 11.326/2006."
        )
        return PaaResult(
            parameter_version=params.meta.version,
            provisional=params.meta.provisional,
            reference_date=ref_date,
            status=EligibilityStatus.INELIGIBLE,
            elegivel=False,
            modalidade=inp.modalidade,
            perfil_fornecedor=inp.perfil_fornecedor,
            limite_anual_base=ZERO,
            limite_anual_aplicavel=ZERO,
            saldo_disponivel_ano=ZERO,
            excedeu_limite=False,
            acrescimo_organico_max_pct=acrescimo_org,
            prioridades_selecao=prioridades,
            motivos=motivos,
            pendencias=pendencias,
            alerts=alerts,
            proximos_passos=[
                "Verificar os critérios de enquadramento da Lei nº 11.326/2006 junto à "
                "extensão rural ou sindicato para emissão do CAF."
            ],
            audit_trail=[
                f"Modalidade={inp.modalidade}, perfil={inp.perfil_fornecedor}: "
                "enquadramento na Lei 11.326/2006 não atendido."
            ],
            legal_basis=p.legal_basis,
        )

    # Cálculo do limite anual conforme modalidade e perfil (art. 6º do Decreto nº 11.802/2023)
    if inp.perfil_fornecedor == "unidade_familiar":
        if inp.modalidade == "compra_doacao_simultanea":
            limite_base = p.limite_familia_cds
            canal_teto = (
                p.limite_familia_emergencial_cds_cd
                if inp.situacao_emergencial_ou_especial
                else p.limite_familia_cds
            )
            limite_aplicavel = (
                quantize_brl(canal_teto * Decimal("2"))
                if inp.participacao_dupla_cds
                else canal_teto
            )
            if inp.participacao_dupla_cds:
                alerts.append(
                    "Na CDS, a participação individual e via organização fornecedora possui "
                    "limites independentes (art. 6º, § 4º do Decreto nº 11.802/2023)."
                )
        elif inp.modalidade == "compra_direta":
            limite_base = p.limite_familia_compra_direta
            limite_aplicavel = (
                p.limite_familia_emergencial_cds_cd
                if inp.situacao_emergencial_ou_especial
                else p.limite_familia_compra_direta
            )
        elif inp.modalidade == "formacao_estoques":
            limite_base = p.limite_familia_formacao_estoques
            limite_aplicavel = p.limite_familia_formacao_estoques
            alerts.append(
                "A modalidade Apoio à Formação de Estoques exige intermediação de cooperativa ou "
                "associação formal (organização fornecedora), respeitado o teto por unidade "
                "familiar participante."
            )
        elif inp.modalidade == "paa_leite":
            limite_base = p.limite_familia_paa_leite
            limite_aplicavel = p.limite_familia_paa_leite
            alerts.append(
                "O PAA-Leite opera via termo de adesão estadual com laticínios cadastrados, "
                "com foco prioritário no Semiárido/Nordeste e Norte de MG."
            )
        else:  # compra_institucional
            limite_base = p.limite_familia_compra_institucional
            limite_aplicavel = quantize_brl(
                p.limite_familia_compra_institucional * Decimal(inp.numero_orgaos_compradores)
            )
            alerts.append(
                f"Compra Institucional: teto de {format_brl(limite_base)}/ano é contado por "
                f"órgão comprador; órgãos federais devem destinar ao menos "
                f"{p.percentual_minimo_compra_institucional_federal_pct}% do orçamento alimentar "
                "para agricultura familiar (art. 4º)."
            )
    else:  # organizacao_fornecedora
        if inp.modalidade == "compra_doacao_simultanea":
            limite_base = p.limite_org_cds
            limite_aplicavel = (
                p.limite_org_emergencial_cds_cd
                if inp.situacao_emergencial_ou_especial
                else p.limite_org_cds
            )
        elif inp.modalidade == "compra_direta":
            limite_base = p.limite_org_compra_direta
            limite_aplicavel = (
                p.limite_org_emergencial_cds_cd
                if inp.situacao_emergencial_ou_especial
                else p.limite_org_compra_direta
            )
        elif inp.modalidade == "formacao_estoques":
            limite_base = p.limite_org_formacao_estoques
            limite_aplicavel = (
                p.limite_org_formacao_estoques_primeira_op
                if inp.primeira_operacao_estoques
                else p.limite_org_formacao_estoques
            )
            if inp.primeira_operacao_estoques:
                alerts.append(
                    f"Na primeira operação de Formação de Estoques, o teto da organização é "
                    f"limitado a {format_brl(p.limite_org_formacao_estoques_primeira_op)} "
                    "(art. 6º, § 1º), sem acumulação simultânea na modalidade."
                )
        elif inp.modalidade == "paa_leite":
            limite_base = p.limite_familia_paa_leite
            limite_aplicavel = p.limite_familia_paa_leite
            alerts.append(
                "No PAA-Leite, o Decreto nº 11.802/2023 fixa o limite anual por unidade familiar "
                f"fornecedora ({format_brl(limite_base)}), vinculado ao cadastramento prévio "
                "do laticínio/cooperativa no termo de adesão estadual."
            )
        else:  # compra_institucional
            limite_base = p.limite_org_compra_institucional
            limite_aplicavel = quantize_brl(
                p.limite_org_compra_institucional * Decimal(inp.numero_orgaos_compradores)
            )
            alerts.append(
                f"Órgãos federais devem destinar no mínimo "
                f"{p.percentual_minimo_compra_institucional_federal_pct}% das compras de "
                "alimentos à agricultura familiar com chamada pública (art. 4º)."
            )

    dispensa_cpf_coletiva = (
        inp.perfil_fornecedor == "organizacao_fornecedora"
        and inp.povo_indigena_ou_comunidade_tradicional
    )
    if dispensa_cpf_coletiva:
        alerts.append(
            "Organizações de povos indígenas e povos/comunidades tradicionais podem operar "
            "coletivamente com dispensa de identificação individual por CPF e teto proporcional "
            "ao número de famílias participantes (art. 2º § 2º e art. 6º § 5º)."
        )

    saldo = max(ZERO, quantize_brl(limite_aplicavel - inp.valor_ja_vendido_ano))
    excedeu = inp.valor_ja_vendido_ano >= limite_aplicavel

    if excedeu:
        alerts.append(
            f"O valor já comercializado no ano ({format_brl(inp.valor_ja_vendido_ano)}) atingiu "
            f"ou superou o limite de {format_brl(limite_aplicavel)} nesta modalidade. Os limites "
            "das demais modalidades do PAA são independentes entre si (art. 6º, § 3º)."
        )

    if inp.situacao_emergencial_ou_especial and inp.modalidade in {
        "compra_doacao_simultanea",
        "compra_direta",
    }:
        alerts.append(
            "Teto ampliado/emergencial (até R$ 30 mil por família / R$ 6 milhões por organização) "
            "depende de ato específico e justificado do GGPAA (art. 6º, § 6º, III-IV)."
        )

    alerts.append(
        "Os tetos são apurados no ano-calendário (1º de janeiro a 31 de dezembro) e são "
        "independentes entre modalidades diferentes (art. 6º, §§ 3º e 7º)."
    )

    if not inp.possui_caf_ativo and not inp.possui_dap_ativa and not dispensa_cpf_coletiva:
        status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        elegivel = False
        pendencias.append(
            "É obrigatório apresentar CAF ativo (ou DAP vigente) para celebrar a venda ao PAA."
        )
        proximos_passos = [
            "Solicitar ou atualizar o CAF na Emater, sindicato rural ou entidade do MDA.",
            "Acompanhar chamadas públicas da Conab, prefeituras (SISAN) ou órgãos compradores.",
        ]
    else:
        status = EligibilityStatus.ELIGIBLE
        elegivel = True
        doc_msg = (
            "participação coletiva indígena/tradicional"
            if dispensa_cpf_coletiva
            else ("CAF ativo" if inp.possui_caf_ativo else "DAP vigente")
        )
        motivos.append(
            f"Enquadrado(a) na modalidade {MODALIDADE_LABELS[inp.modalidade]} com {doc_msg} e "
            f"limite anual aplicável de {format_brl(limite_aplicavel)}."
        )
        proximos_passos = [
            "Consultar editais/chamadas públicas vigentes no Portal da Conab, prefeitura (SISAN) "
            "ou Portal de Compras da Agricultura Familiar.",
            "Guardar notas fiscais e termos de recebimento/aceitabilidade após cada entrega.",
        ]

    return PaaResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        status=status,
        elegivel=elegivel,
        modalidade=inp.modalidade,
        perfil_fornecedor=inp.perfil_fornecedor,
        limite_anual_base=limite_base,
        limite_anual_aplicavel=limite_aplicavel,
        saldo_disponivel_ano=saldo,
        excedeu_limite=excedeu,
        acrescimo_organico_max_pct=acrescimo_org,
        prioridades_selecao=prioridades,
        motivos=motivos,
        pendencias=pendencias,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=[
            f"Modalidade={inp.modalidade}, perfil={inp.perfil_fornecedor}, "
            f"limite_base={format_brl(limite_base)}, "
            f"limite_aplicavel={format_brl(limite_aplicavel)}, "
            f"vendido_ano={format_brl(inp.valor_ja_vendido_ano)}, "
            f"saldo={format_brl(saldo)}, org_acrescimo={acrescimo_org}%."
        ],
        legal_basis=p.legal_basis,
    )
