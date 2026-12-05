"""Regras determinísticas e simulação financeira do Minha Casa, Minha Vida."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.models import EligibilityStatus, McmvInput, McmvResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

SCALE18 = 10**18


def _pow_scaled_18(base_scaled: int, exp: int) -> int:
    """Exponenciação binária em ponto fixo (10^18), idêntica ao BigInt no JS."""
    result = SCALE18
    power = base_scaled
    remaining = exp
    while remaining > 0:
        if remaining & 1:
            result = (result * power) // SCALE18
        power = (power * power) // SCALE18
        remaining >>= 1
    return result


def _simulate_installments(
    *,
    principal: Decimal,
    annual_rate_pct: Decimal,
    prazo_meses: int,
) -> tuple[Decimal, Decimal]:
    """Calcula 1ª parcela SAC e parcela constante Price com aritmética inteira exata."""
    principal_cents = int(quantize_brl(principal) * 100)
    if principal_cents <= 0:
        zero = Decimal("0.00")
        return zero, zero

    taxa_milli = int(annual_rate_pct * Decimal("1000"))
    i_scaled = (taxa_milli * SCALE18) // 1_200_000

    if i_scaled == 0:
        uniform_cents = (principal_cents + prazo_meses // 2) // prazo_meses
        val = quantize_brl(Decimal(uniform_cents) / Decimal("100"))
        return val, val

    # 1ª parcela SAC: P/n + P*i
    sac_num = principal_cents * (SCALE18 + prazo_meses * i_scaled)
    sac_den = prazo_meses * SCALE18
    sac_cents = (sac_num + sac_den // 2) // sac_den

    # Parcela Price: P * i * (1+i)^n / ((1+i)^n - 1)
    factor_scaled = _pow_scaled_18(SCALE18 + i_scaled, prazo_meses)
    price_num = principal_cents * i_scaled * factor_scaled
    price_den = (factor_scaled - SCALE18) * SCALE18
    price_cents = (price_num + price_den // 2) // price_den

    sac_brl = quantize_brl(Decimal(sac_cents) / Decimal("100"))
    price_brl = quantize_brl(Decimal(price_cents) / Decimal("100"))
    return sac_brl, price_brl


def _midpoint_rate(taxa_min: Decimal, taxa_max: Decimal) -> Decimal:
    """Calcula ponto médio mantendo 2 casas decimais exatas quando divisível por 0,02."""
    total_cents = int((taxa_min + taxa_max) * Decimal("100"))
    mid = (taxa_min + taxa_max) / Decimal("2")
    if total_cents % 2 == 0:
        return mid.quantize(Decimal("0.01"))
    return mid.quantize(Decimal("0.001"))


def evaluate_mcmv(profile: McmvInput, params: StatutoryParams) -> McmvResult:
    """Avalia faixa, subsídio, isenção BF/BPC, juros FGTS e parcelas no MCMV."""
    m = params.mcmv
    excl_mensal = quantize_brl(profile.valor_beneficios_excluidos_mensal)

    if profile.area == "urbana":
        bruta_mensal = quantize_brl(profile.renda_familiar_bruta_mensal)
        renda_mensal = quantize_brl(max(Decimal("0.00"), bruta_mensal - excl_mensal))
        renda_anual = quantize_brl(renda_mensal * Decimal("12"))
    else:
        if profile.renda_familiar_bruta_anual is not None:
            bruta_anual = quantize_brl(profile.renda_familiar_bruta_anual)
        else:
            bruta_anual = quantize_brl(profile.renda_familiar_bruta_mensal * Decimal("12"))
        renda_anual = quantize_brl(max(Decimal("0.00"), bruta_anual - excl_mensal * Decimal("12")))
        renda_mensal = quantize_brl(renda_anual / Decimal("12"))

    # Classificação da faixa
    if profile.area == "urbana":
        if renda_mensal <= m.urbano_faixa_1_limite:
            faixa = "faixa_1"
            faixa_desc = f"Faixa 1 Urbana (até {format_brl(m.urbano_faixa_1_limite)}/mês)"
        elif renda_mensal <= m.urbano_faixa_2_limite:
            faixa = "faixa_2"
            faixa_desc = f"Faixa 2 Urbana (até {format_brl(m.urbano_faixa_2_limite)}/mês)"
        elif renda_mensal <= m.urbano_faixa_3_limite:
            faixa = "faixa_3"
            faixa_desc = f"Faixa 3 Urbana (até {format_brl(m.urbano_faixa_3_limite)}/mês)"
        elif renda_mensal <= m.urbano_faixa_4_limite:
            faixa = "faixa_4"
            faixa_desc = (
                f"Faixa 4 Urbana — Classe Média (até {format_brl(m.urbano_faixa_4_limite)}/mês)"
            )
        else:
            faixa = "fora_das_faixas"
            faixa_desc = f"Acima do teto urbano do MCMV ({format_brl(m.urbano_faixa_4_limite)}/mês)"
    else:
        if renda_anual <= m.rural_faixa_1_limite_anual:
            faixa = "rural_1"
            faixa_desc = f"Faixa Rural 1 (até {format_brl(m.rural_faixa_1_limite_anual)}/ano)"
        elif renda_anual <= m.rural_faixa_2_limite_anual:
            faixa = "rural_2"
            faixa_desc = f"Faixa Rural 2 (até {format_brl(m.rural_faixa_2_limite_anual)}/ano)"
        elif renda_anual <= m.rural_faixa_3_limite_anual:
            faixa = "rural_3"
            faixa_desc = f"Faixa Rural 3 (até {format_brl(m.rural_faixa_3_limite_anual)}/ano)"
        else:
            faixa = "fora_das_faixas"
            faixa_desc = (
                f"Acima do teto rural do MCMV ({format_brl(m.rural_faixa_3_limite_anual)}/ano)"
            )

    is_no_ne = profile.regiao in ("norte", "nordeste")
    subsidio_regiao = (
        m.subsidio_teto_norte if profile.regiao == "norte" else m.subsidio_teto_demais_regioes
    )

    teto_min: Decimal | None = None
    teto_max: Decimal | None = None
    taxa_min: Decimal | None = None
    taxa_max: Decimal | None = None
    subsidio_max = Decimal("0.00")
    isencao_bf_bpc = False

    if faixa in ("faixa_1", "rural_1"):
        teto_min = m.teto_imovel_f1_f2_min
        teto_max = m.teto_imovel_f1_f2_max
        subsidio_max = subsidio_regiao
        if is_no_ne:
            taxa_min = (
                m.juros_f1_no_ne_cotista
                if profile.cotista_fgts_36_meses
                else m.juros_f1_no_ne_nao_cotista
            )
        else:
            taxa_min = (
                m.juros_f1_demais_cotista
                if profile.cotista_fgts_36_meses
                else m.juros_f1_demais_nao_cotista
            )
        taxa_max = taxa_min
        isencao_bf_bpc = profile.possui_bolsa_familia_ou_bpc and profile.primeiro_imovel
    elif faixa in ("faixa_2", "rural_2"):
        teto_min = m.teto_imovel_f1_f2_min
        teto_max = m.teto_imovel_f1_f2_max
        subsidio_max = subsidio_regiao
        base_min = m.juros_f2_no_ne_cotista_min if is_no_ne else m.juros_f2_demais_cotista_min
        base_max = m.juros_f2_no_ne_cotista_max if is_no_ne else m.juros_f2_demais_cotista_max
        add = Decimal("0.00") if profile.cotista_fgts_36_meses else m.adicional_nao_cotista
        taxa_min = quantize_brl(base_min + add)
        taxa_max = quantize_brl(base_max + add)
    elif faixa in ("faixa_3", "rural_3"):
        teto_min = m.teto_imovel_f3
        teto_max = m.teto_imovel_f3
        taxa_min = m.juros_f3_cotista if profile.cotista_fgts_36_meses else m.juros_f3_nao_cotista
        taxa_max = taxa_min
    elif faixa == "faixa_4":
        teto_min = m.teto_imovel_f4
        teto_max = m.teto_imovel_f4
        taxa_min = m.juros_f4_padrao
        taxa_max = m.juros_f4_padrao

    imovel_val = quantize_brl(profile.valor_imovel)
    entrada_val = quantize_brl(profile.valor_entrada_e_fgts)
    valor_financiado = quantize_brl(max(Decimal("0.00"), imovel_val - entrada_val))
    parcela_max_30 = quantize_brl(
        renda_mensal * m.comprometimento_max_renda_percentual / Decimal("100")
    )

    enquadrado_renda = faixa != "fora_das_faixas"
    imovel_dentro_teto = teto_max is not None and imovel_val <= teto_max

    motivos: list[str] = []
    if not profile.primeiro_imovel:
        motivos.append(
            "O MCMV exige que o comprador não possua imóvel residencial nem financiamento "
            "habitacional ativo."
        )
    if not enquadrado_renda:
        if profile.area == "urbana":
            motivos.append(
                f"Renda considerada ({format_brl(renda_mensal)}/mês) supera o teto da Faixa 4 "
                f"({format_brl(m.urbano_faixa_4_limite)}/mês)."
            )
        else:
            motivos.append(
                f"Renda considerada ({format_brl(renda_anual)}/ano) supera o teto Rural 3 "
                f"({format_brl(m.rural_faixa_3_limite_anual)}/ano)."
            )
    if enquadrado_renda and teto_max is not None and not imovel_dentro_teto:
        motivos.append(
            f"Valor do imóvel ({format_brl(imovel_val)}) excede o teto máximo da {faixa_desc} "
            f"({format_brl(teto_max)})."
        )

    taxa_sim: Decimal | None = None
    if taxa_min is not None and taxa_max is not None:
        taxa_sim = _midpoint_rate(taxa_min, taxa_max)

    alertas: list[str] = []
    if excl_mensal > Decimal("0.00"):
        alertas.append(
            f"Excluídos {format_brl(excl_mensal)}/mês de benefícios "
            "(Bolsa Família/BPC/Seguro-Desemprego/Auxílio-Doença), conforme Lei nº 14.620/2023."
        )

    eligible = profile.primeiro_imovel and enquadrado_renda and imovel_dentro_teto

    sac_primeira: Decimal | None = None
    price_parcela: Decimal | None = None
    cabe_30: bool | None = None

    if eligible and taxa_sim is not None:
        if isencao_bf_bpc:
            zero = Decimal("0.00")
            sac_primeira = zero
            price_parcela = zero
            cabe_30 = True
            alertas.append(
                "Beneficiários de Bolsa Família ou BPC têm 100% de isenção das parcelas nas "
                "linhas subsidiadas da Faixa 1 (FAR, FDS ou MCMV Rural)."
            )
        else:
            sac_primeira, price_parcela = _simulate_installments(
                principal=valor_financiado,
                annual_rate_pct=taxa_sim,
                prazo_meses=profile.prazo_meses,
            )
            cabe_30 = price_parcela <= parcela_max_30
            if not cabe_30:
                alertas.append(
                    f"Parcela Price estimada ({format_brl(price_parcela)}) supera o limite de 30% "
                    f"da renda ({format_brl(parcela_max_30)}/mês); aumente a entrada/FGTS ou o "
                    "prazo."
                )

        max_fin_80 = quantize_brl(
            imovel_val * m.percentual_financiamento_tipico_max / Decimal("100")
        )
        if not isencao_bf_bpc and valor_financiado > max_fin_80:
            alertas.append(
                f"Financiamento base ({format_brl(valor_financiado)}) supera 80% do imóvel "
                f"({format_brl(max_fin_80)}); a análise da Caixa pode exigir entrada, FGTS ou "
                "subsídio maior."
            )

        if teto_min is not None and teto_max is not None and teto_min < imovel_val <= teto_max:
            alertas.append(
                f"Imóvel entre {format_brl(teto_min)} e {format_brl(teto_max)}: enquadramento "
                "sujeito ao porte populacional do município/região metropolitana."
            )

    if eligible:
        status = EligibilityStatus.ELIGIBLE
        if isencao_bf_bpc:
            resumo = (
                f"Enquadrado na {faixa_desc} com isenção total de parcelas na modalidade "
                f"subsidiada (Bolsa Família/BPC) ou financiamento FGTS de até {taxa_sim}% a.a."
            )
        else:
            taxa_str = (
                f"{taxa_min}% a.a." if taxa_min == taxa_max else f"{taxa_min}% a {taxa_max}% a.a."
            )
            price_str = format_brl(price_parcela) if price_parcela is not None else "-"
            resumo = (
                f"Enquadrado na {faixa_desc}. Juros nominais estimados: {taxa_str} "
                f"(simulação em {taxa_sim}% a.a.); parcela Price estimada: "
                f"{price_str}/mês em {profile.prazo_meses}x."
            )
    else:
        status = EligibilityStatus.INELIGIBLE
        resumo = f"Não elegível ao MCMV pelos critérios atuais: {' '.join(motivos)}"

    proximos_passos = (
        [
            "Para Faixa 1 subsidiada (FAR/FDS/Rural), realizar inscrição na prefeitura local, "
            "CRAS ou entidade organizadora.",
            "Para financiamento via FGTS (Faixas 1 a 4), reunir comprovante de renda, extrato de "
            "FGTS e simular oficialmente em um correspondente Caixa.",
        ]
        if eligible
        else [
            "Revisar o valor do imóvel pretendido ou aguardar atualização de renda/faixas "
            "habitacionais locais.",
        ]
    )

    return McmvResult(
        versao_parametros=params.meta.version,
        provisional=params.meta.provisional,
        status=status,
        area=profile.area,
        regiao=profile.regiao,
        faixa=faixa,
        faixa_descricao=faixa_desc,
        renda_considerada_mensal=renda_mensal,
        renda_considerada_anual=renda_anual,
        valor_beneficios_excluidos_mensal=excl_mensal,
        imovel_dentro_teto=imovel_dentro_teto,
        teto_imovel_min=teto_min,
        teto_imovel_max=teto_max,
        subsidio_maximo_regiao=subsidio_max,
        isencao_parcelas_faixa_1_subsidiada=isencao_bf_bpc,
        taxa_juros_anual_min=taxa_min,
        taxa_juros_anual_max=taxa_max,
        taxa_juros_anual_simulacao=taxa_sim,
        valor_imovel=imovel_val,
        valor_entrada_e_fgts=entrada_val,
        valor_financiado_base=valor_financiado,
        prazo_meses=profile.prazo_meses,
        primeira_parcela_sac=sac_primeira,
        parcela_price=price_parcela,
        parcela_maxima_renda_30=parcela_max_30,
        cabe_na_renda_30=cabe_30,
        alertas=alertas,
        motivos_inelegibilidade=motivos,
        base_legal=m.legal_basis,
        resumo=resumo,
        proximos_passos=proximos_passos,
    )
