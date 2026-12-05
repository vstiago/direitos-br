"""Simulador determinístico das regras de transição e gerais do INSS (EC nº 103/2019)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.models import InssProfile, InssRuleEvaluation, InssSimulationResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl


def _clamp_rmi(
    media: Decimal | None,
    coeficiente: Decimal,
    piso: Decimal,
    teto: Decimal,
) -> Decimal | None:
    if media is None:
        return None
    bruto = quantize_brl(media * coeficiente)
    return max(piso, min(teto, bruto))


def _format_meses(total_meses: int) -> str:
    anos, meses = divmod(total_meses, 12)
    return f"{anos} anos e {meses} meses" if meses else f"{anos} anos"


def evaluate_inss_retirement(
    profile: InssProfile,
    params: StatutoryParams,
) -> InssSimulationResult:
    """Avalia as 6 regras do RGPS (urbana, pontos, idade progressiva, pedágios 50/100 e rural)."""
    inss = params.inss_aposentadoria
    idade_meses = profile.idade_anos * 12 + profile.idade_meses_adicionais
    idade_dec = quantize_brl(Decimal(idade_meses) / Decimal(12))
    tempo = profile.tempo_contribuicao_anos
    pontos = quantize_brl(idade_dec + tempo)

    base_tempo_coef = Decimal(15) if profile.sexo == "F" else Decimal(20)
    anos_excedentes = max(0, int(tempo - base_tempo_coef))
    coef_padrao = Decimal("0.60") + Decimal(anos_excedentes) * Decimal("0.02")

    redutor_prof = inss.redutor_professor_anos if profile.professor_educacao_basica else 0
    regras: list[InssRuleEvaluation] = []

    # 1. Regra Geral Urbana (Idade + Tempo mínimo)
    idade_min_urbana = inss.idade_urbana_mulher if profile.sexo == "F" else inss.idade_urbana_homem
    if profile.sexo == "F":
        tempo_min_urbana = inss.tempo_urbana_mulher_anos
    elif profile.filiado_antes_reforma_2019:
        tempo_min_urbana = inss.tempo_urbana_homem_pre_reforma_anos
    else:
        tempo_min_urbana = inss.tempo_urbana_homem_pos_reforma_anos

    falt_urb: list[str] = []
    if idade_meses < idade_min_urbana * 12:
        falt_urb.append(f"Idade mínima de {idade_min_urbana} anos.")
    if tempo < Decimal(tempo_min_urbana):
        falt_urb.append(f"Tempo mínimo de contribuição de {tempo_min_urbana} anos.")
    if profile.carencia_meses < inss.carencia_meses:
        falt_urb.append(f"Carência mínima de {inss.carencia_meses} contribuições.")

    urb_ok = not falt_urb
    urb_rmi = _clamp_rmi(profile.media_salarial_desde_1994, coef_padrao, inss.piso, inss.teto)
    regras.append(
        InssRuleEvaluation(
            regra_id="aposentadoria_idade_urbana",
            nome="Aposentadoria Programada / Idade Urbana",
            aplicavel=True,
            elegivel=urb_ok,
            requisitos_faltantes=falt_urb,
            percentual_calculo=quantize_brl(coef_padrao * Decimal(100)),
            rmi_estimada=urb_rmi if urb_ok else None,
            observacao=(
                f"Exige {idade_min_urbana} anos de idade, {tempo_min_urbana} anos de contribuição "
                f"e {inss.carencia_meses} meses de carência."
            ),
        )
    )

    # 2. Transição por Pontos (art. 15)
    min_pontos = (inss.pontos_mulher if profile.sexo == "F" else inss.pontos_homem) - redutor_prof
    min_tempo_trans = (
        inss.tempo_min_mulher_anos if profile.sexo == "F" else inss.tempo_min_homem_anos
    ) - redutor_prof

    falt_pts: list[str] = []
    if not profile.filiado_antes_reforma_2019:
        falt_pts.append("Exclusiva para filiados ao RGPS até 13/11/2019.")
    else:
        if tempo < Decimal(min_tempo_trans):
            falt_pts.append(f"Tempo mínimo de {min_tempo_trans} anos.")
        if Decimal(idade_meses) + tempo * Decimal(12) < Decimal(min_pontos * 12):
            falt_pts.append(f"Mínimo de {min_pontos} pontos (idade + contribuição).")
        if profile.carencia_meses < inss.carencia_meses:
            falt_pts.append(f"Carência mínima de {inss.carencia_meses} meses.")

    pts_ok = profile.filiado_antes_reforma_2019 and not falt_pts
    pts_rmi = _clamp_rmi(profile.media_salarial_desde_1994, coef_padrao, inss.piso, inss.teto)
    regras.append(
        InssRuleEvaluation(
            regra_id="transicao_pontos",
            nome="Regra de Transição por Pontos (EC 103/2019, art. 15)",
            aplicavel=profile.filiado_antes_reforma_2019,
            elegivel=pts_ok,
            requisitos_faltantes=falt_pts,
            percentual_calculo=quantize_brl(coef_padrao * Decimal(100)),
            rmi_estimada=pts_rmi if pts_ok else None,
            observacao=(
                f"Em {params.meta.effective_from.year}: exige {min_pontos} pontos e "
                f"{min_tempo_trans} anos de contribuição"
                + (" (redutor de professor aplicado)." if redutor_prof else ".")
            ),
        )
    )

    # 3. Transição por Idade Mínima Progressiva (art. 16)
    min_idade_prog_meses = (
        inss.idade_progressiva_mulher_meses
        if profile.sexo == "F"
        else inss.idade_progressiva_homem_meses
    ) - (redutor_prof * 12)

    falt_prog: list[str] = []
    if not profile.filiado_antes_reforma_2019:
        falt_prog.append("Exclusiva para filiados ao RGPS até 13/11/2019.")
    else:
        if idade_meses < min_idade_prog_meses:
            falt_prog.append(f"Idade mínima progressiva de {_format_meses(min_idade_prog_meses)}.")
        if tempo < Decimal(min_tempo_trans):
            falt_prog.append(f"Tempo mínimo de {min_tempo_trans} anos.")
        if profile.carencia_meses < inss.carencia_meses:
            falt_prog.append(f"Carência mínima de {inss.carencia_meses} meses.")

    prog_ok = profile.filiado_antes_reforma_2019 and not falt_prog
    prog_rmi = _clamp_rmi(profile.media_salarial_desde_1994, coef_padrao, inss.piso, inss.teto)
    regras.append(
        InssRuleEvaluation(
            regra_id="transicao_idade_progressiva",
            nome="Regra de Transição da Idade Mínima Progressiva (art. 16)",
            aplicavel=profile.filiado_antes_reforma_2019,
            elegivel=prog_ok,
            requisitos_faltantes=falt_prog,
            percentual_calculo=quantize_brl(coef_padrao * Decimal(100)),
            rmi_estimada=prog_rmi if prog_ok else None,
            observacao=(
                f"Em {params.meta.effective_from.year}: exige "
                f"{_format_meses(min_idade_prog_meses)} "
                f"e {min_tempo_trans} anos de contribuição."
            ),
        )
    )

    # 4. Transição Pedágio de 50% (art. 17 - sem redutor de professor)
    base_tempo_50 = Decimal(
        inss.tempo_min_mulher_anos if profile.sexo == "F" else inss.tempo_min_homem_anos
    )
    falt_p50: list[str] = []
    aplicavel_p50 = profile.filiado_antes_reforma_2019
    if not profile.filiado_antes_reforma_2019:
        falt_p50.append("Exclusiva para filiados ao RGPS até 13/11/2019.")
    elif profile.tempo_contribuicao_ate_2019_11_anos is None:
        aplicavel_p50 = False
        falt_p50.append("Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 50%.")
    else:
        faltava_2019 = max(
            Decimal("0.0"), base_tempo_50 - profile.tempo_contribuicao_ate_2019_11_anos
        )
        if faltava_2019 == Decimal("0.0"):
            aplicavel_p50 = False
            falt_p50.append("Tempo completo antes de 13/11/2019 (verificar direito adquirido).")
        elif faltava_2019 > Decimal("2.0"):
            aplicavel_p50 = False
            falt_p50.append(
                f"Em 13/11/2019 faltavam {quantize_brl(faltava_2019)} anos (limite máximo: 2 anos)."
            )
        else:
            exigido_p50 = quantize_brl(base_tempo_50 + faltava_2019 * Decimal("0.5"))
            if tempo < exigido_p50:
                falt_p50.append(f"Tempo exigido com pedágio de 50%: {exigido_p50} anos.")
            if profile.carencia_meses < inss.carencia_meses:
                falt_p50.append(f"Carência mínima de {inss.carencia_meses} meses.")

    p50_ok = aplicavel_p50 and not falt_p50
    regras.append(
        InssRuleEvaluation(
            regra_id="transicao_pedagio_50",
            nome="Regra de Transição do Pedágio de 50% (art. 17)",
            aplicavel=aplicavel_p50,
            elegivel=p50_ok,
            requisitos_faltantes=falt_p50,
            percentual_calculo=None,
            rmi_estimada=None,
            observacao=(
                "Não exige idade mínima, mas aplica o fator previdenciário sobre a média "
                "salarial desde 07/1994."
            ),
        )
    )

    # 5. Transição Pedágio de 100% (art. 20 - 100% da média)
    idade_min_p100 = (
        inss.pedagio_100_idade_mulher if profile.sexo == "F" else inss.pedagio_100_idade_homem
    ) - redutor_prof
    base_tempo_100 = Decimal(min_tempo_trans)
    falt_p100: list[str] = []
    aplicavel_p100 = profile.filiado_antes_reforma_2019

    if not profile.filiado_antes_reforma_2019:
        falt_p100.append("Exclusiva para filiados ao RGPS até 13/11/2019.")
    elif profile.tempo_contribuicao_ate_2019_11_anos is None:
        aplicavel_p100 = False
        falt_p100.append(
            "Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 100%."
        )
    else:
        faltava_100 = max(
            Decimal("0.0"), base_tempo_100 - profile.tempo_contribuicao_ate_2019_11_anos
        )
        exigido_100 = quantize_brl(base_tempo_100 + faltava_100)
        if idade_meses < idade_min_p100 * 12:
            falt_p100.append(f"Idade mínima de {idade_min_p100} anos.")
        if tempo < exigido_100:
            falt_p100.append(f"Tempo exigido com pedágio de 100%: {exigido_100} anos.")
        if profile.carencia_meses < inss.carencia_meses:
            falt_p100.append(f"Carência mínima de {inss.carencia_meses} meses.")

    p100_ok = aplicavel_p100 and not falt_p100
    p100_rmi = _clamp_rmi(profile.media_salarial_desde_1994, Decimal("1.00"), inss.piso, inss.teto)
    regras.append(
        InssRuleEvaluation(
            regra_id="transicao_pedagio_100",
            nome="Regra de Transição do Pedágio de 100% (art. 20)",
            aplicavel=aplicavel_p100,
            elegivel=p100_ok,
            requisitos_faltantes=falt_p100,
            percentual_calculo=Decimal("100.00"),
            rmi_estimada=p100_rmi if p100_ok else None,
            observacao=(
                f"Exige {idade_min_p100} anos de idade e o dobro do tempo que faltava em "
                "13/11/2019; garante 100% da média salarial."
            ),
        )
    )

    # 6. Aposentadoria por Idade Rural / Segurado Especial
    idade_min_rural = inss.idade_rural_mulher if profile.sexo == "F" else inss.idade_rural_homem
    falt_rural: list[str] = []
    if not profile.trabalhador_rural_segurado_especial:
        falt_rural.append("Aplicável apenas com comprovação de atividade rural.")
    else:
        if idade_meses < idade_min_rural * 12:
            falt_rural.append(f"Idade mínima rural de {idade_min_rural} anos.")
        if tempo < Decimal(inss.tempo_rural_anos) and profile.carencia_meses < inss.carencia_meses:
            falt_rural.append(
                f"Mínimo de {inss.tempo_rural_anos} anos ({inss.carencia_meses} meses) rurais."
            )

    rural_ok = profile.trabalhador_rural_segurado_especial and not falt_rural
    rural_rmi = (
        inss.piso
        if profile.media_salarial_desde_1994 is None
        else _clamp_rmi(profile.media_salarial_desde_1994, coef_padrao, inss.piso, inss.teto)
    )
    regras.append(
        InssRuleEvaluation(
            regra_id="aposentadoria_idade_rural",
            nome="Aposentadoria por Idade Rural / Segurado Especial",
            aplicavel=profile.trabalhador_rural_segurado_especial,
            elegivel=rural_ok,
            requisitos_faltantes=falt_rural,
            percentual_calculo=quantize_brl(coef_padrao * Decimal(100)),
            rmi_estimada=rural_rmi if rural_ok else None,
            observacao=(
                f"Exige {idade_min_rural} anos e {inss.tempo_rural_anos} anos de atividade rural "
                f"(piso de {format_brl(inss.piso)} para segurado especial)."
            ),
        )
    )

    elegiveis = [r for r in regras if r.elegivel]
    melhor_nome: str | None = None
    melhor_rmi: Decimal | None = None
    if elegiveis:
        com_rmi = [r for r in elegiveis if r.rmi_estimada is not None]
        if com_rmi:
            melhor = max(com_rmi, key=lambda r: r.rmi_estimada or Decimal("0.00"))
            melhor_nome = melhor.nome
            melhor_rmi = melhor.rmi_estimada
        else:
            melhor_nome = elegiveis[0].nome

    if elegiveis:
        rmi_txt = (
            f" Melhor RMI estimada: {format_brl(melhor_rmi)}." if melhor_rmi is not None else ""
        )
        resumo = (
            f"Elegível em {len(elegiveis)} regra(s) na tabela {params.meta.version}: "
            f"{', '.join(r.nome for r in elegiveis)}.{rmi_txt}"
        )
        passos = [
            "Conferir vínculos e contribuições no CNIS pelo Meu INSS antes de protocolar o pedido "
            "da regra mais vantajosa."
        ]
    else:
        resumo = (
            f"Ainda não atende aos requisitos completos nas regras avaliadas "
            f"(pontos atuais: {pontos}, contribuição: {tempo} anos)."
        )
        passos = [
            "Verificar no Meu INSS eventuais períodos não averbados no CNIS (rural, especial, "
            "militar ou tempo concomitante) e acompanhar a regra mais próxima."
        ]

    return InssSimulationResult(
        versao_parametros=params.meta.version,
        provisional=params.meta.provisional,
        sexo=profile.sexo,
        idade_anos_decimal=idade_dec,
        tempo_contribuicao_anos=tempo,
        pontos_atuais=pontos,
        regras=regras,
        melhor_regra_elegivel=melhor_nome,
        melhor_rmi_estimada=melhor_rmi,
        base_legal=inss.legal_basis,
        resumo=resumo,
        proximos_passos=passos,
    )
