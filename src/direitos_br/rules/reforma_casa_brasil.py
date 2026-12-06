"""Regras determinísticas de elegibilidade e parcelas do Programa Reforma Casa Brasil."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import (
    EligibilityStatus,
    ReformaCasaBrasilInput,
    ReformaCasaBrasilResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl
from direitos_br.rules.mcmv import SCALE18, _pow_scaled_18

DATA_EXPANSAO_MAIO_2026 = date(2026, 5, 11)
LIMITE_OPERACIONAL_PAUSA_CAIXA = Decimal("5000.00")


def _simulate_monthly_rate_installments(
    *,
    principal: Decimal,
    monthly_rate_pct: Decimal,
    prazo_meses: int,
) -> tuple[Decimal, Decimal, Decimal]:
    """Calcula 1ª parcela SAC, parcela fixa Price e taxa anual equivalente (ponto fixo 1e-18)."""
    taxa_milli = int(monthly_rate_pct * Decimal("1000"))
    i_scaled = (taxa_milli * SCALE18) // 100_000

    factor_12 = _pow_scaled_18(SCALE18 + i_scaled, 12)
    annual_bp = ((factor_12 - SCALE18) * 10_000 + SCALE18 // 2) // SCALE18
    annual_equiv_pct = quantize_brl(Decimal(annual_bp) / Decimal("100"))

    principal_cents = int(quantize_brl(principal) * 100)
    if principal_cents <= 0 or prazo_meses <= 0:
        zero = Decimal("0.00")
        return zero, zero, annual_equiv_pct

    if i_scaled == 0:
        uniform_cents = (principal_cents + prazo_meses // 2) // prazo_meses
        val = quantize_brl(Decimal(uniform_cents) / Decimal("100"))
        return val, val, annual_equiv_pct

    # 1ª parcela SAC: P/n + P*i
    sac_num = principal_cents * (SCALE18 + prazo_meses * i_scaled)
    sac_den = prazo_meses * SCALE18
    sac_cents = (sac_num + sac_den // 2) // sac_den

    # Parcela fixa Price: P * i * (1+i)^n / ((1+i)^n - 1)
    factor_n = _pow_scaled_18(SCALE18 + i_scaled, prazo_meses)
    price_num = principal_cents * i_scaled * factor_n
    price_den = (factor_n - SCALE18) * SCALE18
    price_cents = (price_num + price_den // 2) // price_den

    return (
        quantize_brl(Decimal(sac_cents) / Decimal("100")),
        quantize_brl(Decimal(price_cents) / Decimal("100")),
        annual_equiv_pct,
    )


def _max_principal_for_payment(
    *,
    parcela_max: Decimal,
    monthly_rate_pct: Decimal,
    prazo_meses: int,
    sistema_amortizacao: str,
    valor_credito_max: Decimal,
) -> Decimal:
    """Inverte SAC/Price para obter o crédito máximo comportado por 25% da renda."""
    parcela_max_cents = int(quantize_brl(parcela_max) * 100)
    cap_cents = int(quantize_brl(valor_credito_max) * 100)
    if parcela_max_cents <= 0 or prazo_meses <= 0:
        return Decimal("0.00")

    taxa_milli = int(monthly_rate_pct * Decimal("1000"))
    i_scaled = (taxa_milli * SCALE18) // 100_000
    if i_scaled == 0:
        max_cents = min(cap_cents, parcela_max_cents * prazo_meses)
        return quantize_brl(Decimal(max_cents) / Decimal("100"))

    if sistema_amortizacao == "sac":
        max_cents = (parcela_max_cents * prazo_meses * SCALE18) // (
            SCALE18 + prazo_meses * i_scaled
        )
    else:
        factor_n = _pow_scaled_18(SCALE18 + i_scaled, prazo_meses)
        max_cents = (parcela_max_cents * (factor_n - SCALE18) * SCALE18) // (i_scaled * factor_n)

    capped_cents = min(cap_cents, max(0, max_cents))
    return quantize_brl(Decimal(capped_cents) / Decimal("100"))


def evaluate_reforma_casa_brasil(
    inp: ReformaCasaBrasilInput,
    params: StatutoryParams,
    reference_date: date,
) -> ReformaCasaBrasilResult:
    """Avalia enquadramento, juros, parcelas e regras operacionais do Reforma Casa Brasil."""
    r = params.reforma_casa_brasil
    renda = quantize_brl(inp.renda_familiar_bruta_mensal)
    credito = quantize_brl(inp.valor_credito_solicitado)

    if r.faixa_unica:
        if renda <= r.renda_maxima_mensal:
            faixa = "faixa_unica"
            faixa_descricao = (
                f"Faixa Única (Portaria MCID nº 499/2026: até "
                f"{format_brl(r.renda_maxima_mensal)}/mês)"
            )
            taxa_mensal: Decimal | None = r.taxa_mensal_faixa_1_pct
            elegivel_fghab = r.permite_fghab_todas_faixas
        else:
            faixa = "fora_da_faixa"
            faixa_descricao = (
                f"Acima do teto de renda familiar ({format_brl(r.renda_maxima_mensal)}/mês)"
            )
            taxa_mensal = None
            elegivel_fghab = False
    else:
        if renda <= r.faixa_1_renda_max:
            faixa = "faixa_1"
            faixa_descricao = f"Faixa 1 (até {format_brl(r.faixa_1_renda_max)}/mês)"
            taxa_mensal = r.taxa_mensal_faixa_1_pct
            elegivel_fghab = True
        elif renda <= r.faixa_2_renda_max:
            faixa = "faixa_2"
            faixa_descricao = (
                f"Faixa 2 (de {format_brl(r.faixa_1_renda_max + Decimal('0.01'))} até "
                f"{format_brl(r.faixa_2_renda_max)}/mês)"
            )
            taxa_mensal = r.taxa_mensal_faixa_2_pct
            elegivel_fghab = r.permite_fghab_todas_faixas
        else:
            faixa = "fora_da_faixa"
            faixa_descricao = (
                f"Acima do teto de renda familiar ({format_brl(r.faixa_2_renda_max)}/mês)"
            )
            taxa_mensal = None
            elegivel_fghab = False

    comprometimento_max = quantize_brl(renda * r.comprometimento_renda_max_pct / Decimal("100"))
    liberacao_inicial = quantize_brl(credito * r.liberacao_inicial_pct / Decimal("100"))
    liberacao_final = quantize_brl(credito - liberacao_inicial)

    prazo_max_por_idade_meses = max(0, (r.idade_mais_prazo_max_anos - inp.idade_anos) * 12)
    soma_idade_prazo_anos = quantize_brl(
        Decimal(inp.idade_anos) + Decimal(inp.prazo_meses) / Decimal("12")
    )

    taxa_anual_equiv: Decimal | None = None
    sac_parcela: Decimal | None = None
    price_parcela: Decimal | None = None
    parcela_referencia: Decimal | None = None
    credito_max_pela_renda: Decimal | None = None

    if taxa_mensal is not None:
        sac_parcela, price_parcela, taxa_anual_equiv = _simulate_monthly_rate_installments(
            principal=credito,
            monthly_rate_pct=taxa_mensal,
            prazo_meses=inp.prazo_meses,
        )
        parcela_referencia = sac_parcela if inp.sistema_amortizacao == "sac" else price_parcela
        credito_max_pela_renda = _max_principal_for_payment(
            parcela_max=comprometimento_max,
            monthly_rate_pct=taxa_mensal,
            prazo_meses=inp.prazo_meses,
            sistema_amortizacao=inp.sistema_amortizacao,
            valor_credito_max=r.valor_credito_max,
        )

    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []

    if faixa == "fora_da_faixa":
        motivos.append(
            f"Renda familiar ({format_brl(renda)}/mês) supera o teto vigente de "
            f"{format_brl(r.renda_maxima_mensal)}/mês."
        )
    if not inp.area_urbana:
        motivos.append(
            "O Reforma Casa Brasil aplica-se a imóveis localizados em área urbana ou "
            "região metropolitana."
        )
    if not inp.imovel_residencial_ou_misto_residencia_propria:
        motivos.append(
            "O imóvel deve ser residencial ou misto e constituir moradia efetiva do(a) proponente."
        )
    if inp.imovel_alugado_para_terceiros:
        motivos.append(
            "Imóveis alugados exclusivamente para terceiros são inelegíveis no Reforma Casa Brasil."
        )
    if inp.area_risco_app_ou_embargada:
        motivos.append(
            "Imóvel situado em área de risco geológico, APP ou sob embargo ambiental é inelegível."
        )
    if inp.contrato_ativo_reforma_mesmo_cpf:
        motivos.append(
            "É permitido apenas um contrato ativo por CPF no Programa Reforma Casa Brasil."
        )
    if inp.quantidade_servicos_selecionados > r.max_servicos_por_contrato:
        motivos.append(
            f"Quantidade de serviços ({inp.quantidade_servicos_selecionados}) excede o limite de "
            f"{r.max_servicos_por_contrato} serviços por contrato."
        )
    if credito < r.valor_credito_min or credito > r.valor_credito_max:
        motivos.append(
            f"Valor do crédito ({format_brl(credito)}) fora da faixa vigente de "
            f"{format_brl(r.valor_credito_min)} a {format_brl(r.valor_credito_max)}."
        )
    if inp.prazo_meses < r.prazo_min_meses or inp.prazo_meses > r.prazo_max_meses:
        motivos.append(
            f"Prazo solicitado ({inp.prazo_meses} meses) fora da faixa permitida de "
            f"{r.prazo_min_meses} a {r.prazo_max_meses} meses."
        )
    if (inp.idade_anos * 12 + inp.prazo_meses) > (r.idade_mais_prazo_max_anos * 12):
        motivos.append(
            f"Soma da idade ({inp.idade_anos} anos) com o prazo ({inp.prazo_meses} meses = "
            f"{soma_idade_prazo_anos} anos) ultrapassa o limite de "
            f"{r.idade_mais_prazo_max_anos} anos "
            f"(prazo máximo por idade: {prazo_max_por_idade_meses} meses)."
        )
    if parcela_referencia is not None and parcela_referencia > comprometimento_max:
        cap_msg = (
            f" (crédito máximo comportado nesse prazo/sistema: "
            f"{format_brl(credito_max_pela_renda)})"
            if credito_max_pela_renda is not None
            else ""
        )
        motivos.append(
            f"Parcela estimada ({format_brl(parcela_referencia)}) supera o limite de "
            f"{r.comprometimento_renda_max_pct}% da renda ({format_brl(comprometimento_max)})"
            f"{cap_msg}."
        )

    canal_recomendado = inp.canal_solicitacao
    if inp.composicao_renda_familiar and inp.canal_solicitacao == "digital_caixa_tem":
        canal_recomendado = "agencia_caixa"
        pendencias.append(
            "Composição de renda familiar exige contratação presencial em agência Caixa "
            "(o canal digital atende apenas proponente individual)."
        )
    if not inp.possui_conta_gov_br and canal_recomendado == "digital_caixa_tem":
        pendencias.append(
            "Necessário ativar conta gov.br para solicitar a reforma pelos canais digitais."
        )
    if inp.imovel_alugado_pelo_proponente:
        pendencias.append(
            "Para morador(a) inquilino(a), manter anuência formal do proprietário e "
            "comprovante de residência atual no endereço reformado."
        )

    if not inp.possui_matricula_registro:
        alerts.append(
            "A ausência de escritura/matrícula registrada não impede a contratação quando o(a) "
            "proponente reside no imóvel, bastando comprovação de posse e moradia."
        )
    alerts.append(
        "FGTS: os saldos de contas vinculadas do FGTS não podem ser utilizados para "
        "amortização ou quitação das parcelas do Reforma Casa Brasil."
    )
    alerts.append(
        f"Liberação em 2 etapas: {r.liberacao_inicial_pct}% ({format_brl(liberacao_inicial)}) "
        f"na contratação e {r.liberacao_final_pct}% ({format_brl(liberacao_final)}) após "
        f"comprovação fotográfica da conclusão dos serviços em até {r.prazo_execucao_obra_dias} "
        "dias."
    )
    if r.faixa_unica:
        alerts.append(
            f"Nota operacional Caixa (maio/2026): embora a Portaria MCID nº 499/2026 e a "
            f"Resolução CMN nº 5.301/2026 unifiquem o teto em {format_brl(r.valor_credito_max)} "
            f"a {r.taxa_mensal_faixa_1_pct}% a.m., a Caixa comunicou adequação gradual para "
            f"operações acima de {format_brl(LIMITE_OPERACIONAL_PAUSA_CAIXA)} vinculada à "
            "regulamentação da MP nº 1.382/2026."
        )

    elegivel_programa = len(motivos) == 0
    if not elegivel_programa:
        status = EligibilityStatus.INELIGIBLE
    elif pendencias:
        status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    else:
        status = EligibilityStatus.ELIGIBLE

    aviso_analise_bancaria = (
        "Simulação informativa sem vínculo contratual. A aprovação final depende de análise "
        "de crédito, consulta cadastral (CADIN/SCR/Serasa) pela Caixa Econômica Federal e "
        f"envio das fotos georreferenciadas da reforma no prazo de {r.prazo_execucao_obra_dias} "
        "dias após a liberação da 1ª parcela."
    )

    proximos_passos = [
        (
            "Selecionar até 3 serviços elegíveis dentre os 12 previstos e registrar fotos "
            "do 'antes' de cada ambiente."
        ),
        (
            "Contratar pelo app Caixa Tem / web Caixa (individual) ou em agência Caixa "
            "(se houver composição de renda familiar)."
        ),
        (
            f"Concluir a reforma e enviar as fotos finais em até {r.prazo_execucao_obra_dias} "
            f"dias para liberar os {r.liberacao_final_pct}% restantes e manter os juros "
            "subsidiados."
        ),
    ]

    audit_trail = [
        (
            f"Versão normativa: {params.meta.version} (data ref. {reference_date.isoformat()}); "
            f"regra {'faixa única pós-mai/2026' if r.faixa_unica else 'lançamento 2 faixas'}."
        ),
        f"Enquadramento: {faixa_descricao}.",
        (
            f"Margem 25% da renda: {format_brl(comprometimento_max)}/mês; prazo "
            f"{inp.prazo_meses}m (teto idade+prazo {r.idade_mais_prazo_max_anos} anos = "
            f"{soma_idade_prazo_anos} anos)."
        ),
        (
            f"Parcela Price={format_brl(price_parcela)} | 1ª SAC={format_brl(sac_parcela)} "
            f"(taxa {taxa_mensal}% a.m. / equiv. {taxa_anual_equiv}% a.a.)."
            if taxa_mensal is not None
            and price_parcela is not None
            and sac_parcela is not None
            and taxa_anual_equiv is not None
            else "Taxa e parcelas não simuladas porque a renda supera o teto do programa."
        ),
    ]

    return ReformaCasaBrasilResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        status=status,
        elegivel_programa=elegivel_programa,
        faixa=faixa,
        faixa_descricao=faixa_descricao,
        taxa_mensal_pct=taxa_mensal,
        taxa_anual_equivalente_pct=taxa_anual_equiv,
        sistema_amortizacao=inp.sistema_amortizacao,
        prazo_meses=inp.prazo_meses,
        prazo_min_meses=r.prazo_min_meses,
        prazo_max_meses=r.prazo_max_meses,
        prazo_max_por_idade_meses=prazo_max_por_idade_meses,
        soma_idade_mais_prazo_anos=soma_idade_prazo_anos,
        idade_mais_prazo_max_anos=r.idade_mais_prazo_max_anos,
        valor_credito_solicitado=credito,
        valor_credito_min=r.valor_credito_min,
        valor_credito_max=r.valor_credito_max,
        valor_credito_max_pela_renda=credito_max_pela_renda,
        comprometimento_max_mensal=comprometimento_max,
        comprometimento_renda_max_pct=r.comprometimento_renda_max_pct,
        parcela_price_estimada=price_parcela,
        primeira_parcela_sac_estimada=sac_parcela,
        parcela_referencia_sistema=parcela_referencia,
        liberacao_inicial_estimada=liberacao_inicial,
        liberacao_final_estimada=liberacao_final,
        prazo_execucao_obra_dias=r.prazo_execucao_obra_dias,
        elegivel_fghab=elegivel_fghab,
        dispensa_matricula_escritura=True,
        canal_recomendado=canal_recomendado,
        fgts_amortizacao_permitida=False,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        aviso_analise_bancaria=aviso_analise_bancaria,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=r.legal_basis,
    )
