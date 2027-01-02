"""Regras determinísticas de auditoria de juros PF vs. BCB SGS (Tema 27 STJ)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_FINANCEIRO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing
from direitos_br.domains.financeiro.catalog.store import (
    BcbCatalogUnavailableError,
    lookup_sgs_rate,
)
from direitos_br.domains.financeiro.models import (
    EnquadramentoTema27,
    FinanceiroStatus,
    JurosBancariosInput,
    JurosBancariosResult,
    ModalidadeCreditoPf,
)
from direitos_br.domains.financeiro.params import FinanceiroParams

_URL_TEMA_27 = "https://processo.stj.jus.br/repetitivos/temas_repetitivos/pesquisa.jsp?novaConsulta=true&tipo_pesquisa=T&cod_tema_inicial=27&cod_tema_final=27"
_URL_CMN_4765 = (
    "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo"
    "?tipo=Resolu%C3%A7%C3%A3o&numero=4765"
)
_URL_CMN_4292 = (
    "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo"
    "?tipo=Resolu%C3%A7%C3%A3o&numero=4292"
)
_URL_CMN_4881 = (
    "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo"
    "?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=4881"
)
_URL_BCB_RDR = "https://www.bcb.gov.br/meubc/registrar_reclamacao"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"

_MODALIDADE_META: dict[
    ModalidadeCreditoPf, tuple[str, int, int, Literal["price_prefixado", "rotativo"]]
] = {
    "veiculos_pf": ("Aquisição de veículos (PF)", 25471, 20749, "price_prefixado"),
    "outros_bens_pf": (
        "Aquisição de outros bens / crediário (PF)",
        25472,
        20750,
        "price_prefixado",
    ),
    "pessoal_nao_consignado": (
        "Crédito pessoal não consignado (PF)",
        25464,
        20742,
        "price_prefixado",
    ),
    "composicao_dividas": (
        "Crédito pessoal — composição de dívidas (PF)",
        25465,
        20743,
        "price_prefixado",
    ),
    "consignado_inss": (
        "Crédito consignado — INSS (aposentados e pensionistas)",
        25468,
        20746,
        "price_prefixado",
    ),
    "consignado_publico": ("Crédito consignado — setor público", 25467, 20745, "price_prefixado"),
    "consignado_privado": (
        "Crédito consignado — setor privado (CLT)",
        25466,
        20744,
        "price_prefixado",
    ),
    "cheque_especial": ("Cheque especial (PF)", 25463, 20741, "rotativo"),
    "cartao_rotativo": ("Cartão de crédito rotativo (PF)", 25477, 22022, "rotativo"),
    "cartao_parcelado": ("Cartão de crédito parcelado (PF)", 25478, 22023, "price_prefixado"),
}


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dec_pow(base: Decimal, exp: Decimal) -> Decimal:
    """Exponenciação precisa via `exp(exp * ln(base))` com alta precisão Decimal."""
    with localcontext() as ctx:
        ctx.prec = 34
        if base <= Decimal("0"):
            return Decimal("0")
        return (exp * base.ln()).exp()


def _am_pct_to_aa_pct(am_pct: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        i_m = am_pct / Decimal("100")
        return ((Decimal("1") + i_m) ** 12 - Decimal("1")) * Decimal("100")


def _aa_pct_to_am_pct(aa_pct: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        i_a = aa_pct / Decimal("100")
        return (
            _dec_pow(Decimal("1") + i_a, Decimal("1") / Decimal("12")) - Decimal("1")
        ) * Decimal("100")


def _price_payment(pv: Decimal, rate_am_pct: Decimal, n: int, dias_1a: int = 30) -> Decimal:
    """Calcula prestação fixa pela Tabela Price com ajuste opcional de carência na 1ª parcela."""
    if pv <= Decimal("0") or n <= 0:
        return Decimal("0.00")
    with localcontext() as ctx:
        ctx.prec = 28
        i = rate_am_pct / Decimal("100")
        if dias_1a != 30 and i > Decimal("0"):
            pv_eff = pv * _dec_pow(Decimal("1") + i, Decimal(dias_1a - 30) / Decimal("30"))
        else:
            pv_eff = pv
        if i == Decimal("0"):
            return pv_eff / Decimal(n)
        factor = (Decimal("1") + i) ** n
        return pv_eff * (i * factor) / (factor - Decimal("1"))


def _solve_implied_rate_am_pct(
    pv: Decimal,
    pmt: Decimal,
    n: int,
    dias_1a: int = 30,
) -> Decimal | None:
    """Estima taxa mensal (% a.m.) via bissecção determinística (80 iterações)."""
    if pv <= Decimal("0") or pmt <= Decimal("0") or n <= 0:
        return None
    if pmt * Decimal(n) < pv:
        return Decimal("0.00")
    lo = Decimal("0")
    hi = Decimal("100")  # até 100% a.m.
    if _price_payment(pv, hi, n, dias_1a) < pmt:
        return None
    for _ in range(80):
        mid = (lo + hi) / Decimal("2")
        est = _price_payment(pv, mid, n, dias_1a)
        if est < pmt:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / Decimal("2")


def _build_steps(
    *,
    violacao_teto: bool,
    enquadramento: EnquadramentoTema27,
    is_preliminar: bool,
    modalidade: ModalidadeCreditoPf,
) -> list[ActionStep]:
    steps: list[ActionStep] = []
    ordem = 1
    if is_preliminar:
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="App do Banco / Cópia da CCB (CDC art. 52)",
                acao=(
                    "Solicitar a Cédula de Crédito Bancário (CCB) ou demonstrativo completo para "
                    "obter a 'Taxa de Juros Efetiva (% a.m.)' separada do CET, IOF e seguros."
                ),
                documentos_sugeridos=["CCB / Contrato assinado", "Planilha de evolução do saldo"],
                url_oficial=_URL_CMN_4881,
            )
        )
        ordem += 1
    if violacao_teto:
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="SAC / Ouvidoria do Banco",
                acao=(
                    "Exigir adequação imediata ao teto regulatório legal e restituição/estorno dos "
                    "encargos cobrados acima do limite."
                ),
                documentos_sugeridos=["Extratos ou CCB", "Protocolo de atendimento"],
                url_oficial=_URL_CMN_4765 if modalidade == "cheque_especial" else _URL_BCB_RDR,
            )
        )
        ordem += 1
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="Banco Central (RDR) — Prioritário",
                acao=(
                    "Protocolar reclamação regulatória no BCB caso o banco não corrija a cobrança "
                    "acima do teto legal em prazo razoável."
                ),
                documentos_sugeridos=["Contrato/fatura", "Resposta da Ouvidoria"],
                url_oficial=_URL_BCB_RDR,
            )
        )
        ordem += 1
    elif enquadramento in ("acima_media_faixa_comum", "discrepancia_relevante"):
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="Portabilidade de Crédito / Ouvidoria",
                acao=(
                    "Comparar propostas de portabilidade de dívida em outras instituições "
                    "(Res. CMN nº 4.292/2013) e negociar redução da taxa diretamente na Ouvidoria."
                ),
                documentos_sugeridos=["Saldo devedor atualizado", "CET de proposta concorrente"],
                url_oficial=_URL_CMN_4292,
            )
        )
        ordem += 1
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="Consumidor.gov.br (mediação)",
                acao=(
                    "Em divergências de taxa livre (Tema 27 STJ), o BCB não fixa preços: use o "
                    "Consumidor.gov.br para tentar acordo ou revisão administrativa."
                ),
                documentos_sugeridos=["CCB", "Comparativo da média BCB na data do contrato"],
                url_oficial=_URL_CONSUMIDOR_GOV,
            )
        )
        ordem += 1
    elif enquadramento == "discrepancia_substancial":
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="Ouvidoria + Consumidor.gov.br",
                acao=(
                    "Registrar pedido formal de revisão contratual e cópia integral do contrato "
                    "apontando a diferença frente à série oficial BCB SGS na data da assinatura."
                ),
                documentos_sugeridos=["CCB completa", "Demonstrativo das parcelas pagas"],
                url_oficial=_URL_CONSUMIDOR_GOV,
            )
        )
        ordem += 1
        if not is_preliminar:
            steps.append(
                ActionStep(
                    ordem=ordem,
                    canal="Defensoria Pública / Procon / Perícia Contábil",
                    acao=(
                        "Avaliar viabilidade de ação revisional com análise do caso concreto "
                        "(garantias, risco, seguros e tarifas — Tema 27 e Tema 972 STJ)."
                    ),
                    documentos_sugeridos=["CCB", "Comprovantes de pagamento", "Parecer técnico"],
                )
            )
            ordem += 1
    else:
        steps.append(
            ActionStep(
                ordem=ordem,
                canal="Conferência de Contrato / Portabilidade",
                acao=(
                    "Manter acompanhamento do contrato e verificar apenas eventual cobrança de "
                    "seguros ou tarifas não solicitadas."
                ),
                documentos_sugeridos=["CCB / demonstrativo de encargos"],
                url_oficial=_URL_CMN_4292,
            )
        )
    return steps


def evaluate_juros_bancarios(
    inp: JurosBancariosInput,
    params: FinanceiroParams,
    *,
    salario_minimo: Decimal,
    data_dir: Path | None = None,
) -> JurosBancariosResult:
    """Audita taxa de juros PF contra a série BCB SGS na data da contratação (Tema 27 STJ)."""
    jb = params.juros_bancarios
    rc = params.rotativo_consignado
    label, sgs_am, sgs_aa, tipo_amort = _MODALIDADE_META[inp.modalidade]
    mes_contratacao = inp.data_contratacao.strftime("%Y-%m")

    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="STJ Tema 27 (REsp 1.061.530/RS)",
            dispositivo="Tese repetitiva — juros remuneratórios",
            url_oficial=_URL_TEMA_27,
            resumo=(
                "A revisão de juros remuneratórios exige relação de consumo e comprovação cabal "
                "de abusividade frente à média de mercado BCB na época do contrato, avaliada no "
                "caso concreto (a mera superação da média não basta)."
            ),
        ),
        LegalCitation(
            norma="Resolução CMN nº 3.517/2007 e nº 4.881/2020",
            dispositivo="Custo Efetivo Total (CET) e transparência",
            url_oficial=_URL_CMN_4881,
            resumo=(
                "Diferencia a taxa de juros remuneratórios (benchmark SGS) do CET, que inclui "
                "IOF, tarifas e seguros financiados."
            ),
        ),
        LegalCitation(
            norma="Súmulas 382, 530, 539 e 541 do STJ",
            dispositivo="Juros acima de 12% a.a., taxa ausente e capitalização",
            url_oficial=_URL_TEMA_27,
            resumo=(
                "Juros > 12% a.a. não são abusivos por si (Súmula 382); sem taxa expressa vale "
                "a média BCB (Súmula 530); capitalização mensal é lícita se pactuada com taxa "
                "anual > 12x a mensal (Súmulas 539 e 541)."
            ),
        ),
    ]
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao="Prazo prescricional de referência para pretensão revisional/CDC",
            prazo_quantidade=5,
            unidade="anos",
            base_legal="CDC art. 27 (prazo geral de contratos: até 10 anos, CC art. 205)",
        )
    ]
    direitos: list[str] = []
    ressalvas: list[str] = []

    # 1. Lookup da série oficial BCB SGS (offline-first).
    fonte_dados: Literal[
        "catalogo_local",
        "manual",
        "catalogo_nao_baixado",
        "fora_da_janela_bcb",
    ]
    mes_ref_bcb: str | None = None
    usou_fallback = False
    bcb_am_pct: Decimal | None = None
    bcb_aa_pct: Decimal | None = None

    if inp.taxa_media_bcb_manual_am_pct is not None:
        fonte_dados = "manual"
        mes_ref_bcb = mes_contratacao
        bcb_am_pct = _q2(inp.taxa_media_bcb_manual_am_pct)
        bcb_aa_pct = _q2(_am_pct_to_aa_pct(inp.taxa_media_bcb_manual_am_pct))
    else:
        try:
            lookup = lookup_sgs_rate(inp.modalidade, mes_contratacao, data_dir=data_dir)
        except BcbCatalogUnavailableError:
            fonte_dados = "catalogo_nao_baixado"
            lookup = None
            ressalvas.append(
                "Catálogo offline BCB não encontrado. Execute `direitos-br data sync bcb` ou "
                "informe `taxa_media_bcb_manual_am_pct` para comparação exata."
            )
        else:
            if lookup is None:
                fonte_dados = "fora_da_janela_bcb"
                ressalvas.append(
                    f"Data de contratação ({mes_contratacao}) anterior à janela histórica "
                    "padronizada do BCB SGS (2011-03)."
                )
            else:
                fonte_dados = "catalogo_local"
                mes_ref_bcb = lookup.mes_referencia_usado
                usou_fallback = lookup.fallback_ultimo_mes
                bcb_am_pct = lookup.taxa_am_pct
                bcb_aa_pct = lookup.taxa_aa_pct
                if bcb_aa_pct is None and bcb_am_pct is not None:
                    bcb_aa_pct = _q2(_am_pct_to_aa_pct(bcb_am_pct))
                if bcb_am_pct is None and bcb_aa_pct is not None:
                    bcb_am_pct = _q2(_aa_pct_to_am_pct(bcb_aa_pct))
                if usou_fallback:
                    ressalvas.append(
                        f"A competência {mes_contratacao} ainda não foi publicada pelo BCB; "
                        f"foi usada a última referência disponível ({mes_ref_bcb})."
                    )

    # 2. Apuração da taxa do contrato na mesma base composta (% a.m. e % a.a.).
    taxa_c_am_raw: Decimal | None = None
    taxa_c_aa_raw: Decimal | None = None
    if inp.contrato_sem_taxa_expressa:
        ressalvas.append(
            "Contrato sem taxa expressa pactuada: conforme a Súmula 530 do STJ, aplica-se a taxa "
            "média de mercado divulgada pelo BCB na época (salvo se a cobrada for mais favorável)."
        )
    elif inp.tipo_taxa_informada == "estimada_pela_parcela":
        assert inp.parcela_real_contrato is not None
        solved = _solve_implied_rate_am_pct(
            inp.valor_financiado,
            inp.parcela_real_contrato,
            inp.numero_parcelas,
            inp.dias_ate_primeira_parcela,
        )
        if solved is not None:
            taxa_c_am_raw = solved
            taxa_c_aa_raw = _am_pct_to_aa_pct(solved)
            if inp.parcela_real_contrato * Decimal(inp.numero_parcelas) < inp.valor_financiado:
                ressalvas.append(
                    "A soma das parcelas informadas é inferior ao valor financiado "
                    "(juros totais negativos/nulos); a taxa implícita foi limitada a 0,00% a.m. — "
                    "confira entrada, desconto ou subsídio na CCB."
                )
        else:
            ressalvas.append(
                "Não foi possível estimar a taxa implícita pela parcela (exige taxa > 100,00% "
                "a.m. ou dados inconsistentes); confira valor financiado, prazo e juros puros "
                "diretamente na CCB."
            )
        ressalvas.append(
            "Taxa estimada a partir do valor da parcela (TIR): inclui IOF, seguros e tarifas "
            "eventualmente financiados. A média do BCB SGS mede apenas juros remuneratórios puros."
        )
    elif inp.taxa_informada_pct is not None:
        if inp.periodicidade_taxa == "mensal":
            taxa_c_am_raw = inp.taxa_informada_pct
            taxa_c_aa_raw = _am_pct_to_aa_pct(inp.taxa_informada_pct)
        else:
            taxa_c_aa_raw = inp.taxa_informada_pct
            taxa_c_am_raw = _aa_pct_to_am_pct(inp.taxa_informada_pct)
        if inp.tipo_taxa_informada == "cet":
            ressalvas.append(
                "Atenção CET vs. BCB: você informou o CET (Custo Efetivo Total), que soma IOF "
                f"(alíquota PF ref.: {jb.iof_aliquota_fixa_pct}% fixo + "
                f"{jb.iof_aliquota_diaria_pct}%/dia até {jb.iof_max_dias}d), seguros e tarifas. "
                "A média do BCB SGS exclui esses encargos — compare sempre com a 'Taxa de Juros "
                "Efetiva (% a.m.)' da CCB para evitar falso positivo."
            )

    # 3. Súmula 541 STJ (capitalização mensal quando taxa anual > 12x mensal).
    # Restrito a juros remuneratórios puros para não misturar CET com taxa anual contratada.
    cap_mensal_s541: bool | None = None
    if (
        inp.tipo_taxa_informada == "juros_remuneratorios"
        and inp.taxa_anual_contrato_pct is not None
        and taxa_c_am_raw is not None
        and not inp.contrato_sem_taxa_expressa
    ):
        duodecuplo = taxa_c_am_raw * Decimal("12")
        cap_mensal_s541 = inp.taxa_anual_contrato_pct > duodecuplo
        if cap_mensal_s541:
            ressalvas.append(
                "Súmula 541 STJ: a taxa anual contratada supera 12x a taxa mensal, o que basta "
                "para comprovar a pactuação expressa da capitalização mensal."
            )

    # 4. Tetos regulatórios objetivos (cheque especial 8% e consignado INSS).
    teto_reg_am: Decimal | None = None
    violacao_teto = False
    if (
        inp.modalidade == "cheque_especial"
        and inp.data_contratacao >= jb.cheque_especial_teto_vigencia
    ):
        teto_reg_am = jb.cheque_especial_teto_am
        citacoes.append(
            LegalCitation(
                norma="Resolução CMN nº 4.765/2019",
                dispositivo="Art. 3º (vigência em 06/01/2020 conforme art. 7º)",
                url_oficial=_URL_CMN_4765,
                resumo="Limita os juros remuneratórios do cheque especial PF a 8,00% ao mês.",
            )
        )
        excede_teto_cheque = False
        if taxa_c_am_raw is not None:
            if (
                inp.periodicidade_taxa == "anual"
                and inp.tipo_taxa_informada != "estimada_pela_parcela"
                and inp.taxa_informada_pct is not None
            ):
                excede_teto_cheque = inp.taxa_informada_pct > jb.cheque_especial_teto_aa
            else:
                excede_teto_cheque = taxa_c_am_raw > teto_reg_am
        if excede_teto_cheque and inp.tipo_taxa_informada == "juros_remuneratorios":
            violacao_teto = True
        elif excede_teto_cheque:
            ressalvas.append(
                "O valor informado supera 8,00% a.m., mas como se trata de CET/estimativa confirme "
                "a taxa de juros pura (o limite da Res. CMN 4.765 aplica-se aos juros)."
            )
    elif inp.modalidade == "consignado_inss":
        # Guarda não retroativa: aplica o teto CNPS/INSS apenas quando a contratação ocorre
        # na vigência da tabela carregada (`data_contratacao >= params.meta.effective_from`).
        if inp.data_contratacao >= params.meta.effective_from:
            teto_reg_am = rc.inss_teto_juros_emprestimo_am
            if (
                taxa_c_am_raw is not None
                and inp.tipo_taxa_informada == "juros_remuneratorios"
                and taxa_c_am_raw > teto_reg_am
            ):
                violacao_teto = True
            elif taxa_c_am_raw is not None and taxa_c_am_raw <= teto_reg_am:
                ressalvas.append(
                    f"No consignado INSS, taxas dentro do teto regulamentar ({teto_reg_am}% a.m.) "
                    "dificilmente são consideradas abusivas pelo Judiciário."
                )
        else:
            ressalvas.append(
                f"Contrato anterior à vigência da tabela CNPS/INSS carregada "
                f"({params.meta.effective_from.isoformat()}); não foi aplicado retroativamente o "
                f"teto vigente ({rc.inss_teto_juros_emprestimo_am}% a.m.). Verifique o teto "
                "CNPS/INSS em vigor na data da contratação."
            )
    elif inp.modalidade in ("cartao_rotativo", "cartao_parcelado"):
        ressalvas.append(
            "Para faturas de cartão de crédito a partir de 01/2024, verifique também o teto "
            "legal acumulado de 100% sobre o principal (Lei nº 14.690/2023) na ferramenta "
            "`avaliar_rotativo_consignado`."
        )

    # 5. Confiança da comparação e enquadramento prudente (Tema 27 STJ).
    if inp.contrato_sem_taxa_expressa:
        confianca: Literal[
            "alta_juros_remuneratorios",
            "preliminar_cet_ou_estimada",
            "sem_taxa_expressa_sumula_530",
            "sem_referencia_bcb",
        ] = "sem_taxa_expressa_sumula_530"
    elif bcb_am_pct is None or bcb_am_pct <= Decimal("0"):
        confianca = "sem_referencia_bcb"
    elif inp.tipo_taxa_informada == "juros_remuneratorios":
        confianca = "alta_juros_remuneratorios"
    else:
        confianca = "preliminar_cet_ou_estimada"

    razao: Decimal | None = None
    excesso_pp: Decimal | None = None
    if taxa_c_am_raw is not None and bcb_am_pct is not None and bcb_am_pct > Decimal("0"):
        # Decisão intencional (M-037): as faixas Tema 27 são avaliadas sobre `razao` já
        # arredondada em 2 casas para alinhar exatamente a classificação ao número exibido.
        razao = _q2(taxa_c_am_raw / bcb_am_pct)
        excesso_pp = _q2(taxa_c_am_raw - bcb_am_pct)

    enquadramento: EnquadramentoTema27
    if violacao_teto:
        enquadramento = "teto_regulatorio_excedido"
    elif razao is None:
        enquadramento = "indeterminado_sem_referencia"
    elif razao <= Decimal("1.00"):
        enquadramento = "dentro_ou_abaixo_media"
    elif razao < jb.faixa_discrepancia_relevante_mult:
        enquadramento = "acima_media_faixa_comum"
    elif razao < jb.faixa_discrepancia_substancial_mult:
        enquadramento = "discrepancia_relevante"
    else:
        enquadramento = "discrepancia_substancial"

    # Rebaixa severidade se a taxa for CET/estimativa para evitar induzir falsos positivos.
    is_preliminar = confianca == "preliminar_cet_ou_estimada"
    if enquadramento == "teto_regulatorio_excedido":
        status = FinanceiroStatus.DIREITO_CONFIGURADO
        direitos.append(
            f"Possível violação objetiva de teto regulatório ({teto_reg_am}% a.m.): direito a "
            "revisão e estorno do excesso diretamente no banco e via BCB RDR."
        )
    elif inp.contrato_sem_taxa_expressa and bcb_am_pct is not None:
        status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        direitos.append(
            f"Súmula 530 STJ: na ausência de taxa expressa pactuada, aplica-se a média BCB de "
            f"{bcb_am_pct}% a.m. em {mes_ref_bcb}."
        )
    elif enquadramento == "discrepancia_substancial" and not is_preliminar:
        status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        direitos.append(
            "Forte indício empírico de discrepância substancial frente à média BCB (≥ 2,0x). "
            "A abusividade jurídica ainda depende das circunstâncias concretas (Tema 27 STJ)."
        )
    elif enquadramento == "discrepancia_relevante":
        status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        direitos.append(
            "Discrepância relevante (entre 1,5x e 2,0x a média BCB). Priorize portabilidade e "
            "negociação administrativa; análise jurídica do caso concreto é indispensável."
        )
    elif enquadramento == "acima_media_faixa_comum":
        status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        direitos.append(
            "Taxa acima da média BCB, mas dentro de variação usual de mercado (< 1,5x). "
            "Pelo Tema 27 STJ, raramente justifica ação judicial; prefira portabilidade."
        )
    elif enquadramento == "dentro_ou_abaixo_media":
        status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        direitos.append("Taxa igual ou abaixo da média de mercado do BCB na competência informada.")
    else:
        status = FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
        if is_preliminar:
            direitos.append(
                "Auditoria preliminar: obtenha a taxa de juros remuneratórios pura na CCB."
            )

    if is_preliminar and enquadramento == "discrepancia_substancial":
        status = FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
        direitos.append(
            "Sinal preliminar elevado, mas bloqueado para conclusão forte porque o valor "
            "informado é CET ou estimativa pela parcela (inclui IOF/seguros/tarifas)."
        )

    # 6. Cálculo de impacto financeiro em reais (Price para parcelados; custo mensal p/ rotativos).
    parcela_teorica: Decimal | None = None
    parcela_bcb: Decimal | None = None
    economia_mensal = Decimal("0.00")
    diff_pagas = Decimal("0.00")
    econ_vincendas = Decimal("0.00")
    econ_total = Decimal("0.00")
    divergencia_parcela = False
    diff_real_vs_teorica: Decimal | None = None

    if tipo_amort == "price_prefixado":
        if inp.valor_financiado > Decimal("0") and inp.numero_parcelas >= 1:
            if taxa_c_am_raw is not None:
                p_c = _price_payment(
                    inp.valor_financiado,
                    taxa_c_am_raw,
                    inp.numero_parcelas,
                    inp.dias_ate_primeira_parcela,
                )
                parcela_teorica = quantize_brl(p_c)
            if bcb_am_pct is not None:
                p_b = _price_payment(
                    inp.valor_financiado,
                    bcb_am_pct,
                    inp.numero_parcelas,
                    inp.dias_ate_primeira_parcela,
                )
                parcela_bcb = quantize_brl(p_b)
            if parcela_teorica is not None and parcela_bcb is not None:
                economia_mensal = quantize_brl(max(Decimal("0.00"), parcela_teorica - parcela_bcb))
                restantes = inp.numero_parcelas - inp.parcelas_pagas
                diff_pagas = quantize_brl(economia_mensal * Decimal(inp.parcelas_pagas))
                econ_vincendas = quantize_brl(economia_mensal * Decimal(restantes))
                econ_total = quantize_brl(diff_pagas + econ_vincendas)
                if econ_total > Decimal("0.00"):
                    ressalvas.append(
                        "Impacto estimado em valores NOMINAIS pela Tabela Price (mantendo "
                        "capitalização composta). Não inclui correção monetária nem presume "
                        "devolução em dobro (exige prova de má-fé — art. 42 par. único CDC)."
                    )
            if (
                inp.parcela_real_contrato is not None
                and parcela_teorica is not None
                and parcela_teorica > Decimal("0.00")
                and inp.tipo_taxa_informada != "estimada_pela_parcela"
            ):
                diff_real = quantize_brl(inp.parcela_real_contrato - parcela_teorica)
                diff_real_vs_teorica = diff_real
                pct_diff = (abs(diff_real) / parcela_teorica) * Decimal("100")
                if pct_diff > jb.tolerancia_parcela_divergencia_pct:
                    divergencia_parcela = True
                    ressalvas.append(
                        f"A parcela real ({format_brl(inp.parcela_real_contrato)}) diverge em "
                        f"{format_brl(diff_real)} da teórica ({format_brl(parcela_teorica)}): "
                        "verifique possível financiamento de IOF, tarifas ou seguro prestamista "
                        "(venda casada vedada — Tema 972 STJ)."
                    )
    else:
        # Modalidades rotativas: proibido simular Tabela Price em N parcelas fixas.
        if (
            inp.valor_financiado > Decimal("0")
            and taxa_c_am_raw is not None
            and bcb_am_pct is not None
        ):
            excesso_frac = max(Decimal("0"), taxa_c_am_raw - bcb_am_pct) / Decimal("100")
            economia_mensal = quantize_brl(inp.valor_financiado * excesso_frac)
            econ_total = economia_mensal
        ressalvas.append(
            "Modalidade rotativa sem prazo fixo: a Tabela Price não é aplicável. O valor exibido "
            "reflete apenas a diferença mensal de carregamento sobre o saldo informado."
        )

    valor_causa = econ_total if econ_total > Decimal("0.00") else inp.valor_financiado
    jec = evaluate_jec_routing(
        valor_causa if valor_causa > Decimal("0.00") else None,
        salario_minimo=salario_minimo,
        jec_params=params.jec,
    )

    taxa_c_am_out = _q2(taxa_c_am_raw) if taxa_c_am_raw is not None else None
    taxa_c_aa_out = _q2(taxa_c_aa_raw) if taxa_c_aa_raw is not None else None

    if violacao_teto:
        resumo = (
            f"{label}: taxa informada ({taxa_c_am_out}% a.m.) excede o teto regulatório legal "
            f"de {teto_reg_am}% a.m."
        )
    elif razao is not None and mes_ref_bcb is not None:
        prefixo = "[PRELIMINAR — CET/Estimativa] " if is_preliminar else ""
        resumo = (
            f"{prefixo}{label} em {mes_ref_bcb}: {taxa_c_am_out}% a.m. vs. média BCB "
            f"{bcb_am_pct}% a.m. ({razao}x a média) — classificação: {enquadramento}."
        )
    else:
        resumo = f"{label} ({mes_contratacao}): comparação sem referência completa do BCB SGS."

    return JurosBancariosResult(
        versao_parametros=params.meta.version,
        status=status,
        modalidade=inp.modalidade,
        modalidade_label=label,
        tipo_amortizacao=tipo_amort,
        data_contratacao=inp.data_contratacao,
        mes_referencia_bcb=mes_ref_bcb,
        usou_fallback_ultimo_mes_bcb=usou_fallback,
        fonte_dados_bcb=fonte_dados,
        sgs_codigo_am=sgs_am,
        sgs_codigo_aa=sgs_aa,
        tipo_taxa_informada=inp.tipo_taxa_informada,
        confianca_comparacao=confianca,
        taxa_contrato_am_pct=taxa_c_am_out,
        taxa_contrato_aa_pct=taxa_c_aa_out,
        taxa_media_bcb_am_pct=bcb_am_pct,
        taxa_media_bcb_aa_pct=bcb_aa_pct,
        razao_sobre_media_bcb=razao,
        excesso_pontos_percentuais_am=excesso_pp,
        enquadramento_tema_27=enquadramento,
        violacao_teto_regulatorio=violacao_teto,
        teto_regulatorio_am_pct=teto_reg_am,
        capitalizacao_mensal_sumula_541=cap_mensal_s541,
        parcela_teorica_contrato=parcela_teorica,
        parcela_referencia_bcb=parcela_bcb,
        economia_mensal_estimada=economia_mensal,
        diferenca_nominal_pagas=diff_pagas,
        economia_estimada_vincendas=econ_vincendas,
        economia_total_nominal_estimada=econ_total,
        divergencia_parcela_detectada=divergencia_parcela,
        diferenca_parcela_real_vs_teorica=diff_real_vs_teorica,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_build_steps(
            violacao_teto=violacao_teto,
            enquadramento=enquadramento,
            is_preliminar=is_preliminar,
            modalidade=inp.modalidade,
        ),
        juizado_especial=jec,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = ["evaluate_juros_bancarios"]
