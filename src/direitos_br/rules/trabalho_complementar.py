"""Regras deterministicas de Empregado Domestico (LC 150/DAE) e Adicionais/Estabilidades CLT."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_TRABALHO_COMPLEMENTAR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.models import (
    AdicionaisCltInput,
    AdicionaisCltResult,
    EmpregadoDomesticoInput,
    EmpregadoDomesticoResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl
from direitos_br.rules.irpf_clt import compute_inss_progressivo, compute_irrf_2026

ZERO = Decimal("0.00")
CEM = Decimal("100")

URL_LC_150 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp150.htm"
URL_ESOCIAL_DOMESTICO = (
    "https://www.gov.br/esocial/pt-br/empregador-domestico/manual-do-empregador-domestico"
)
URL_CLT = "https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm"
URL_LEI_8213 = "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"
URL_LEI_5889 = "https://www.planalto.gov.br/ccivil_03/leis/l5889.htm"


def evaluate_empregado_domestico(
    data: EmpregadoDomesticoInput,
    params: StatutoryParams,
    reference_date: date,
) -> EmpregadoDomesticoResult:
    """Calcula guia DAE mensal, descontos do empregado e custo real do empregador domestico."""
    cfg = params.empregado_domestico
    ben_cfg = params.inss_beneficios
    sm = params.salario_minimo.valor

    bruto = quantize_brl(data.salario_bruto)
    caracteriza_vinculo = data.dias_trabalhados_semana >= cfg.dias_semana_vinculo_min

    inss_emp, _inss_teto, _faixas = compute_inss_progressivo(bruto, params)
    irrf_info = compute_irrf_2026(
        rendimento_tributavel=bruto,
        inss_dedutivel=inss_emp,
        numero_dependentes=data.dependentes_irrf,
        pensao_alimenticia=data.pensao_alimenticia,
        outras_deducoes_legais=data.outras_deducoes_irrf,
        params=params,
    )
    irrf_emp = irrf_info.irrf_devido

    sf_elegivel = (
        data.dependentes_salario_familia > 0
        and bruto > ZERO
        and bruto <= ben_cfg.salario_familia_limite_renda
    )
    sf_valor = (
        quantize_brl(ben_cfg.salario_familia_cota * Decimal(data.dependentes_salario_familia))
        if sf_elegivel
        else ZERO
    )

    if data.recebe_vale_transporte and data.valor_vale_transporte_mensal > ZERO:
        vt_total = quantize_brl(data.valor_vale_transporte_mensal)
        teto_desconto_vt = quantize_brl(bruto * cfg.vale_transporte_desconto_max_pct)
        desconto_vt = min(teto_desconto_vt, vt_total)
        custo_vt_emp = max(ZERO, quantize_brl(vt_total - desconto_vt))
    else:
        desconto_vt = ZERO
        custo_vt_emp = ZERO

    pensao_val = quantize_brl(data.pensao_alimenticia)
    salario_liquido = max(
        ZERO,
        quantize_brl(bruto - inss_emp - irrf_emp - desconto_vt - pensao_val + sf_valor),
    )

    inss_patronal = quantize_brl(bruto * cfg.inss_patronal_aliquota)
    gilrat = quantize_brl(bruto * cfg.gilrat_aliquota)
    fgts_mensal = quantize_brl(bruto * cfg.fgts_mensal_aliquota)
    fgts_reserva = quantize_brl(bruto * cfg.fgts_reserva_indenizatoria_aliquota)
    total_encargos = quantize_brl(inss_patronal + gilrat + fgts_mensal + fgts_reserva)

    total_dae = max(ZERO, quantize_brl(total_encargos + inss_emp + irrf_emp - sf_valor))
    custo_desembolso = quantize_brl(bruto + total_encargos + custo_vt_emp)

    if data.incluir_provisao_mensal_ferias_13:
        dec13_prov = quantize_brl(bruto / Decimal("12"))
        ferias_terco_prov = quantize_brl(bruto / Decimal("9"))
        encargos_prov = quantize_brl((dec13_prov + ferias_terco_prov) * Decimal("0.20"))
        provisao_mensal = quantize_brl(dec13_prov + ferias_terco_prov + encargos_prov)
    else:
        provisao_mensal = ZERO

    custo_real = quantize_brl(custo_desembolso + provisao_mensal)

    if bruto < sm:
        status: Literal["enquadramento_domestico", "alerta_diarista", "abaixo_salario_minimo"] = (
            "abaixo_salario_minimo"
        )
    elif not caracteriza_vinculo:
        status = "alerta_diarista"
    else:
        status = "enquadramento_domestico"

    alertas: list[str] = []
    if not caracteriza_vinculo:
        alertas.append(
            f"Art. 1o da LC 150/2015: trabalho ate 2 dias/semana ({data.dias_trabalhados_semana} "
            "dia(s)) em regra caracteriza diarista autonoma, sem vinculo nem DAE obrigatorio."
        )
    if bruto < sm:
        alertas.append(
            f"Salario bruto informado ({format_brl(bruto)}) e inferior ao salario minimo federal "
            f"vigente ({format_brl(sm)})."
        )
    if sf_elegivel:
        alertas.append(
            f"Salario-Familia ({format_brl(sf_valor)}) pago ao empregado no contracheque e "
            "abatido integralmente do total da guia DAE mensal."
        )
    alertas.append(
        "Vencimentos legais: salario ate o dia 7 (LC 150 art. 35) e guia DAE ate o dia 20 do mes "
        "seguinte (Lei 14.438/2022), antecipando para o dia util anterior "
        "se cair em fim de semana/feriado."
    )
    if irrf_emp > ZERO:
        alertas.append(
            "IRRF no eSocial Domestico segue regime de caixa: se o salario for pago ate o dia 7 "
            "do mes seguinte, o IRRF entra na DAE da competencia do pagamento."
        )
    alertas.append(
        "A reserva de 3,2% do FGTS no DAE substitui a multa de 40% e volta ao empregador em pedido "
        "de demissao ou justa causa (art. 22 da LC 150/2015)."
    )

    citacoes = [
        LegalCitation(
            norma="Lei Complementar no 150/2015 e Lei no 14.438/2022",
            dispositivo="Arts. 1o, 22, 34 e 35 (LC 150) e art. 10, II (Lei 14.438)",
            url_oficial=URL_LC_150,
            resumo=(
                "Vinculo a partir de 3 dias/semana, DAE unificada (8% INSS + 0,8% GILRAT + 8% FGTS "
                "+ 3,2% reserva + descontos do empregado) com vencimento no dia 20."
            ),
        ),
    ]
    prazos = [
        StatutoryDeadline(
            descricao="Pagamento do salario mensal (ate o dia 7 do mes seguinte)",
            prazo_quantidade=cfg.dia_pagamento_salario,
            unidade="dias_corridos",
            data_limite=reference_date + timedelta(days=cfg.dia_pagamento_salario),
            base_legal="LC no 150/2015, art. 35",
        ),
        StatutoryDeadline(
            descricao=(
                "Vencimento mensal da guia DAE (dia 20 do mes seguinte, antecipa se nao util)"
            ),
            prazo_quantidade=cfg.dia_vencimento_dae,
            unidade="dias_corridos",
            data_limite=reference_date + timedelta(days=cfg.dia_vencimento_dae),
            base_legal="Lei no 14.438/2022, art. 10, II",
        ),
    ]
    proximos_passos = [
        ActionStep(
            ordem=1,
            canal="Portal / App eSocial Empregador Domestico (gov.br)",
            acao=(
                "Fechar a folha mensal e emitir a guia DAE unica ate o dia 20, "
                "conferindo descontos de INSS, IRRF, vale-transporte (ate 6%) e "
                "cota de Salario-Familia."
            ),
            documentos_sugeridos=[
                "Folha de ponto assinada (obrigatoria pela LC 150 art. 12)",
                "Recibo de salario e comprovantes de vale-transporte",
            ],
            url_oficial=URL_ESOCIAL_DOMESTICO,
        ),
    ]

    resumo = (
        f"Guia DAE estimada: {format_brl(total_dae)} (encargos patronais 20% = "
        f"{format_brl(total_encargos)} + INSS {format_brl(inss_emp)} + IRRF {format_brl(irrf_emp)}"
        f"{' - Salario-Familia ' + format_brl(sf_valor) if sf_elegivel else ''}); "
        f"liquido do empregado: {format_brl(salario_liquido)}."
    )

    return EmpregadoDomesticoResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        status=status,
        caracteriza_vinculo_domestico=caracteriza_vinculo,
        salario_bruto=bruto,
        inss_empregado=inss_emp,
        irrf_empregado=irrf_emp,
        metodo_deducao_irrf=irrf_info.metodo_deducao,
        salario_familia_elegivel=sf_elegivel,
        salario_familia_valor=sf_valor,
        desconto_vale_transporte=desconto_vt,
        custo_vale_transporte_empregador=custo_vt_emp,
        salario_liquido_empregado=salario_liquido,
        inss_patronal=inss_patronal,
        gilrat=gilrat,
        fgts_mensal=fgts_mensal,
        fgts_reserva_indenizatoria=fgts_reserva,
        total_encargos_patronais=total_encargos,
        total_guia_dae=total_dae,
        custo_mensal_desembolso_empregador=custo_desembolso,
        provisao_mensal_ferias_13_encargos=provisao_mensal,
        custo_mensal_real_com_provisoes=custo_real,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        proximos_passos=proximos_passos,
        aviso_legal=AVISO_LEGAL_TRABALHO_COMPLEMENTAR,
    )


def evaluate_adicionais_clt(
    data: AdicionaisCltInput,
    params: StatutoryParams,
    reference_date: date,
) -> AdicionaisCltResult:
    """Calcula horas extras, noturno, insalubridade x periculosidade e estabilidades CLT."""
    cfg = params.adicionais_clt
    sm = params.salario_minimo.valor

    salario_base = quantize_brl(data.salario_base)
    divisor = Decimal(data.divisor_mensal)
    valor_hora_normal = quantize_brl(salario_base / divisor)

    insal_pct_map: dict[str, Decimal] = {
        "nenhum": ZERO,
        "minimo_10": cfg.insalubridade_minimo_pct,
        "medio_20": cfg.insalubridade_medio_pct,
        "maximo_40": cfg.insalubridade_maximo_pct,
    }
    insal_pct = insal_pct_map[data.grau_insalubridade]
    insal_cand = quantize_brl((sm * insal_pct) / CEM) if insal_pct > ZERO else ZERO
    peric_cand = (
        quantize_brl((salario_base * cfg.periculosidade_pct) / CEM)
        if data.exposto_periculosidade
        else ZERO
    )

    nao_cumulacao = insal_cand > ZERO and peric_cand > ZERO
    if insal_cand == ZERO and peric_cand == ZERO:
        risco_aplicado: Literal["nenhum", "insalubridade", "periculosidade"] = "nenhum"
        risco_valor = ZERO
    elif peric_cand >= insal_cand:
        risco_aplicado = "periculosidade"
        risco_valor = peric_cand
    else:
        risco_aplicado = "insalubridade"
        risco_valor = insal_cand

    base_hora_extra_vh = quantize_brl((salario_base + risco_valor) / divisor)
    h50 = quantize_brl(data.horas_extras_50)
    h100 = quantize_brl(data.horas_extras_100)
    h_not_rel = quantize_brl(data.horas_noturnas_relogio)

    valor_he50 = quantize_brl(base_hora_extra_vh * Decimal("1.50") * h50)
    valor_he100 = quantize_brl(base_hora_extra_vh * Decimal("2.00") * h100)

    if data.regime_noturno == "urbano_22h_5h":
        horas_noturnas_comp = quantize_brl((h_not_rel * Decimal("8")) / Decimal("7"))
        adic_not_pct = cfg.adicional_noturno_urbano_pct
    else:
        horas_noturnas_comp = h_not_rel
        adic_not_pct = cfg.adicional_noturno_rural_pct

    valor_adic_noturno = quantize_brl(
        (base_hora_extra_vh * adic_not_pct * horas_noturnas_comp) / CEM
    )

    soma_variaveis = quantize_brl(valor_he50 + valor_he100 + valor_adic_noturno)
    dsr_variaveis = (
        quantize_brl(
            (soma_variaveis * Decimal(data.domingos_feriados_mes)) / Decimal(data.dias_uteis_mes)
        )
        if data.domingos_feriados_mes > 0 and soma_variaveis > ZERO
        else ZERO
    )

    total_adicionais = quantize_brl(risco_valor + soma_variaveis + dsr_variaveis)
    remuneracao_bruta = quantize_brl(salario_base + total_adicionais)
    fgts_adicionais = quantize_brl(total_adicionais * Decimal("0.08"))

    estabilidades_legais = {
        "gestante",
        "acidente_trabalho_b91",
        "cipa_eleito",
        "dirigente_sindical",
    }
    possui_estabilidade_legal = data.situacao_estabilidade in estabilidades_legais
    indenizacao_estab = (
        quantize_brl(remuneracao_bruta * Decimal(data.meses_restantes_estabilidade))
        if data.situacao_estabilidade != "nenhuma" and data.meses_restantes_estabilidade > 0
        else ZERO
    )

    if possui_estabilidade_legal:
        status: Literal["calculado", "estabilidade_legal", "verificar_cct"] = "estabilidade_legal"
    elif data.situacao_estabilidade == "pre_aposentadoria_cct":
        status = "verificar_cct"
    else:
        status = "calculado"

    alertas: list[str] = []
    if nao_cumulacao:
        alertas.append(
            "Art. 193, par. 2o, da CLT / Tema 17 IRR TST: e vedada a cumulacao entre "
            f"insalubridade ({format_brl(insal_cand)}) e periculosidade "
            f"({format_brl(peric_cand)}), "
            f"selecionado o mais vantajoso ({risco_aplicado}: {format_brl(risco_valor)})."
        )
    if data.regime_noturno == "urbano_22h_5h" and h_not_rel > ZERO:
        alertas.append(
            "Art. 73, par. 1o, da CLT: hora noturna urbana reduzida (52m30s) converte "
            f"{h_not_rel}h de relogio em {horas_noturnas_comp}h computadas (fator 8/7) "
            "com adicional de 20%."
        )
    elif h_not_rel > ZERO:
        alertas.append(
            "Art. 7o da Lei 5.889/1973: trabalho noturno rural tem adicional de 25% "
            "(lavoura 21h-5h / pecuaria 20h-4h), sem reducao de 52m30s."
        )
    if dsr_variaveis > ZERO:
        alertas.append(
            f"Sumula 172 do TST: reflexo no DSR sobre horas extras e adicional noturno estimado em "
            f"{format_brl(dsr_variaveis)} ({data.domingos_feriados_mes}/{data.dias_uteis_mes})."
        )

    prazos: list[StatutoryDeadline] = []
    if data.situacao_estabilidade == "gestante":
        alertas.append(
            "ADCT art. 10, II, b / Sumula 244 TST / CLT art. 391-A: estabilidade desde a "
            "confirmacao da gravidez ate 5 meses apos o parto, inclusive no contrato "
            "por prazo/experiencia."
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Estabilidade gestante pos-parto",
                prazo_quantidade=cfg.estabilidade_gestante_meses_pos_parto,
                unidade="meses",
                base_legal="CF/88 ADCT art. 10, II, b",
            )
        )
    elif data.situacao_estabilidade == "acidente_trabalho_b91":
        alertas.append(
            "Art. 118 da Lei 8.213/1991 e Sumula 378 TST: garantia de emprego por 12 meses apos "
            "cessacao do auxilio por incapacidade acidentario (B91) ou doenca ocupacional."
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Estabilidade acidentaria apos cessacao do beneficio B91",
                prazo_quantidade=cfg.estabilidade_acidentaria_meses,
                unidade="meses",
                base_legal="Lei no 8.213/1991, art. 118",
            )
        )
    elif data.situacao_estabilidade == "cipa_eleito":
        alertas.append(
            "ADCT art. 10, II, a / CLT art. 165 / Sumula 339 TST: membro eleito da CIPA (titular "
            "e suplente) tem garantia de emprego desde o registro da candidatura ate 1 ano "
            "apos o mandato."
        )
    elif data.situacao_estabilidade == "dirigente_sindical":
        alertas.append(
            "CF art. 8o, VIII / CLT art. 543, par. 3o: dirigente sindical eleito (ate 7 titulares "
            "e 7 suplentes) tem garantia do registro da candidatura ate 1 ano apos o mandato."
        )
    elif data.situacao_estabilidade == "pre_aposentadoria_cct":
        alertas.append(
            "Estabilidade pre-aposentadoria NAO decorre de lei federal geral: verifique se a "
            "Convencao Coletiva (CCT/ACT) da categoria preve o beneficio e o prazo de comunicacao."
        )

    citacoes = [
        LegalCitation(
            norma="CLT, Lei no 5.889/1973 e Lei no 8.213/1991",
            dispositivo="CLT arts. 59, 73, 165, 192, 193, 391-A e 543; Lei 8.213 art. 118",
            url_oficial=URL_CLT,
            resumo=(
                "HE 50%/100%, adicional noturno urbano (20% + 52m30s) e rural (25%), "
                "insalubridade x periculosidade (Tema 17 TST), DSR (Sumula 172) e estabilidades."
            ),
        ),
    ]
    proximos_passos = [
        ActionStep(
            ordem=1,
            canal="Holerite / RH ou Sindicato da Categoria",
            acao=(
                "Conferir divisores, integracao de insalubridade/periculosidade na base das horas "
                "extras (Sumulas 132 e 139 TST) e reflexos em DSR, ferias, 13o e FGTS."
            ),
            documentos_sugeridos=[
                "Holerites e espelhos de ponto",
                "Convencao Coletiva (CCT/ACT) para pisos ou adicionais maiores",
                "CAT/B91, certidao/atestado gestante ou ata eleitoral CIPA (se aplicavel)",
            ],
            url_oficial=URL_CLT,
        ),
    ]

    resumo = (
        f"Adicionais mensais estimados: {format_brl(total_adicionais)} "
        f"(risco {format_brl(risco_valor)} + HE "
        f"{format_brl(quantize_brl(valor_he50 + valor_he100))} "
        f"+ noturno {format_brl(valor_adic_noturno)} + DSR {format_brl(dsr_variaveis)}); "
        f"remuneracao bruta estimada: {format_brl(remuneracao_bruta)}."
    )

    return AdicionaisCltResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        status=status,
        valor_hora_normal=valor_hora_normal,
        base_hora_extra_valor_hora=base_hora_extra_vh,
        adicional_insalubridade_candidato=insal_cand,
        adicional_periculosidade_candidato=peric_cand,
        adicional_risco_aplicado=risco_aplicado,
        adicional_risco_valor=risco_valor,
        regra_nao_cumulacao_aplicada=nao_cumulacao,
        valor_horas_extras_50=valor_he50,
        valor_horas_extras_100=valor_he100,
        horas_noturnas_computadas=horas_noturnas_comp,
        adicional_noturno_percentual=adic_not_pct,
        valor_adicional_noturno=valor_adic_noturno,
        dsr_sobre_variaveis=dsr_variaveis,
        total_adicionais_mensal=total_adicionais,
        remuneracao_bruta_estimada=remuneracao_bruta,
        fgts_sobre_adicionais=fgts_adicionais,
        possui_estabilidade_legal=possui_estabilidade_legal,
        indenizacao_estabilidade_estimada=indenizacao_estab,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        proximos_passos=proximos_passos,
        aviso_legal=AVISO_LEGAL_TRABALHO_COMPLEMENTAR,
    )
