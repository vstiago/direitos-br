"""Fluxos conversacionais declarativos de Social, Moradia, Trabalho, INSS, Educação e Trânsito."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from direitos_br.bot.wizard import FlowSpec, QuestionSpec, fmt_brl_value, format_bot_result
from direitos_br.engine import (
    run_acredita,
    run_adicionais_clt,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_distrato_imovel,
    run_empregado_domestico,
    run_ferias,
    run_fgts_saque_aniversario,
    run_incapacidade_temporaria,
    run_inquilinato,
    run_isencao_veiculo_pcd,
    run_mei,
    run_move_brasil,
    run_paa,
    run_passe_livre_pcd,
    run_pe_de_meia_licenciaturas,
    run_pensao_morte,
    run_prioridades_meia_entrada,
    run_prouni_fies,
    run_reforma_casa_brasil,
    run_salario_maternidade,
    run_seguro_defeso,
    run_transito_ctb,
)
from direitos_br.models import (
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
    IsencaoVeiculoPcdInput,
    MeiInput,
    MoveBrasilInput,
    PaaInput,
    PasseLivrePcdInput,
    PeDeMeiaLicenciaturasInput,
    PensaoMorteInput,
    PersonProfile,
    PrioridadesMeiaEntradaInput,
    ProuniFiesInput,
    ReformaCasaBrasilInput,
    SalarioMaternidadeInput,
    SeguroDefesoInput,
    TransitoCtbInput,
)
from direitos_br.params import load_params
from direitos_br.rules.bolsa_familia import simulate_bolsa_familia_job_transition


def _eval_emprego(answers: dict[str, Any], ref_date: date | None) -> str:
    effective_date = ref_date if ref_date is not None else date.today()
    params = load_params(effective_date)
    num_pessoas = int(answers["num_pessoas"])
    renda_atual: Decimal = answers["renda_atual"]
    salario_clt: Decimal = answers["salario_clt"]
    coorte = str(answers["coorte"])

    membros = [PersonProfile(idade=32, renda_mensal=renda_atual)] + [
        PersonProfile(idade=25) for _ in range(num_pessoas - 1)
    ]
    profile = HouseholdProfile(
        membros=membros,
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=6,
    )
    res = simulate_bolsa_familia_job_transition(
        profile,
        salario_clt,
        params,
        coorte_protecao=coorte,  # type: ignore[arg-type]
    )
    return format_bot_result(
        "Assinar Carteira x Bolsa Família",
        res.resumo,
        [
            f"BF atual: {fmt_brl_value(res.bolsa_familia_atual)} -> "
            f"Proteção ({res.meses_duracao_regra_protecao}m): "
            f"{fmt_brl_value(res.bolsa_familia_durante_protecao)}",
            f"Renda total na proteção: {fmt_brl_value(res.renda_total_durante_protecao)} "
            f"(+{fmt_brl_value(res.ganho_liquido_mensal_durante_protecao)}/mês)",
            f"Renda após proteção: {fmt_brl_value(res.renda_total_apos_protecao)} | "
            f"Retorno garantido: {res.retorno_garantido_meses}m",
        ],
        web_slug="emprego",
        citation=res.base_legal[0] if res.base_legal else None,
    )


def _eval_reforma(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=answers["renda"],
            valor_credito_solicitado=answers["credito"],
            prazo_meses=int(answers["prazo"]),
            imovel_residencial_ou_misto_residencia_propria=bool(answers["imovel_proprio"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        f"Reforma Casa Brasil ({res.faixa_descricao})",
        f"Status: {res.status.value} | Elegível: {'Sim' if res.elegivel_programa else 'Não'}",
        [
            f"Parcela estimada: {fmt_brl_value(res.parcela_referencia_sistema)} "
            f"({res.taxa_mensal_pct}% a.m. em {res.prazo_meses}m)",
            f"Liberação inicial / final: {fmt_brl_value(res.liberacao_inicial_estimada)} / "
            f"{fmt_brl_value(res.liberacao_final_estimada)}",
            f"Crédito máx. renda: {fmt_brl_value(res.valor_credito_max_pela_renda)}",
        ],
        web_slug="reforma-casa-brasil",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_inquilinato(answers: dict[str, Any], ref_date: date | None) -> str:
    cenario = str(answers["cenario"])
    res = run_inquilinato(
        InquilinatoInput(
            cenario=cenario,  # type: ignore[arg-type]
            valor_aluguel=answers["aluguel"],
            prazo_contrato_meses=int(answers.get("prazo_meses", 30)),
            meses_cumpridos=int(answers.get("meses_cumpridos", 10)),
            numero_garantias_exigidas=int(answers.get("num_garantias", 1)),
            caucao_dinheiro_meses=answers.get("caucao_meses", Decimal("3.00")),
            tipo_despesa=answers.get("tipo_despesa", "extraordinaria_obra_estrutura_fundo_reserva"),
            valor_despesa_questionada=answers.get("valor_despesa", Decimal("0.00")),
        ),
        reference_date=ref_date,
    )
    lines = [
        f"Multa proporcional devida: {fmt_brl_value(res.multa_proporcional_devida)} "
        f"(restantes: {res.meses_restantes}m)",
        f"Teto caução dinheiro: {fmt_brl_value(res.teto_caucao_dinheiro)} | "
        f"Excesso: {fmt_brl_value(res.excesso_caucao_dinheiro)}",
        f"Responsável despesa: {res.responsavel_despesa}",
    ]
    return format_bot_result(
        "Lei do Inquilinato (Lei 8.245/91)",
        res.resumo,
        lines,
        web_slug="inquilinato",
        alert=res.alertas[0] if res.alertas else None,
        step=res.proximos_passos[0].acao if res.proximos_passos else None,
    )


def _eval_distrato(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_distrato_imovel(
        DistratoImovelInput(
            motivo_rescisao=answers["motivo"],
            tipo_empreendimento=answers["tipo"],
            valor_efetivamente_pago=answers["valor_pago"],
            dias_atraso_obra=int(answers.get("dias_atraso", 0)),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Distrato de Imóvel (Lei 13.786/18)",
        res.resumo,
        [
            f"Valor a restituir: {fmt_brl_value(res.valor_a_restituir_estimado)} "
            f"(retenção máx. {res.teto_retencao_legal_pct}%)",
            f"Retenção total estimada: {fmt_brl_value(res.total_retido_estimado)} | "
            f"Prazo: {res.prazo_devolucao_dias} dias",
            f"Indenização atraso obra: {fmt_brl_value(res.indenizacao_atraso_estimada)}",
        ],
        web_slug="distrato-imovel",
        alert=res.alertas[0] if res.alertas else None,
        step=res.proximos_passos[0].acao if res.proximos_passos else None,
    )


def _eval_ferias(answers: dict[str, Any], ref_date: date | None) -> str:
    dias_gozo = int(answers["dias_gozo"])
    vender_abono = bool(answers.get("vender_abono", False)) if dias_gozo <= 20 else False
    abono_dias = min(10, 30 - dias_gozo) if vender_abono else 0
    res = run_ferias(
        FeriasInput(
            salario_bruto=answers["salario"],
            dias_gozo=dias_gozo,
            dias_abono_pecuniario=abono_dias,
            numero_dependentes=int(answers["dependentes"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Férias CLT (+ 1/3 Constitucional)",
        f"Valor líquido estimado: {fmt_brl_value(res.valor_liquido)}",
        [
            f"Férias ({res.dias_gozo}d) + 1/3: {fmt_brl_value(res.valor_ferias_gozadas)} + "
            f"{fmt_brl_value(res.terco_ferias_gozadas)}",
            f"Abono pecuniário isento ({res.dias_abono_pecuniario}d): "
            f"{fmt_brl_value(res.total_abono_isento)}",
            f"INSS: {fmt_brl_value(res.inss_descontado)} | IRRF: {fmt_brl_value(res.irrf_devido)}",
        ],
        web_slug="rescisao",
        alert=res.alerts[0] if res.alerts else None,
    )


def _eval_decimo(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_decimo_terceiro(
        DecimoTerceiroInput(
            salario_bruto=answers["salario"],
            meses_trabalhados=int(answers["meses"]),
            numero_dependentes=int(answers["dependentes"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "13º Salário CLT",
        (
            f"Líquido total: {fmt_brl_value(res.valor_liquido_total)} "
            f"({res.meses_trabalhados}/12 avos)"
        ),
        [
            f"1ª parcela (sem descontos): {fmt_brl_value(res.primeira_parcela)}",
            f"2ª parcela líquida: {fmt_brl_value(res.segunda_parcela_liquida)}",
            f"INSS: {fmt_brl_value(res.inss_descontado)} | IRRF: {fmt_brl_value(res.irrf_devido)}",
            f"FGTS empregador: {fmt_brl_value(res.fgts_total_empregador)}",
        ],
        web_slug="rescisao",
        alert=res.alerts[0] if res.alerts else None,
    )


def _eval_fgts(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=answers["saldo"],
            mes_aniversario=int(answers["mes_aniv"]),
            cenario_demissao=answers["demissao"],
            possui_antecipacao_ativa=bool(answers["antecipacao"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Saque-Aniversário FGTS x Rescisão",
        res.janela_saque_descricao,
        [
            f"Parcela anual (faixa {res.aliquota_faixa_pct}%): "
            f"{fmt_brl_value(res.valor_saque_aniversario_anual)}",
            f"Saque na rescisão: {fmt_brl_value(res.total_no_saque_aniversario)} "
            f"(retido: {fmt_brl_value(res.saldo_retido_na_demissao)})",
            f"Multa rescisória: {fmt_brl_value(res.valor_multa_rescisoria)} | "
            f"Máx. antecipação: {res.antecipacao_max_parcelas_vigente}x",
        ],
        web_slug="fgts-saque-aniversario",
        alert=res.nota_mp_1331_2025,
    )


def _eval_domestico(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_empregado_domestico(
        EmpregadoDomesticoInput(
            salario_bruto=answers["salario"],
            dias_trabalhados_semana=int(answers["dias_semana"]),
            dependentes_irrf=int(answers["dependentes"]),
            recebe_vale_transporte=bool(answers["vt"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Empregado Doméstico & Guia DAE (LC 150)",
        res.resumo,
        [
            f"Líquido empregado: {fmt_brl_value(res.salario_liquido_empregado)} "
            f"(INSS {fmt_brl_value(res.inss_empregado)})",
            f"Total Guia DAE eSocial: {fmt_brl_value(res.total_guia_dae)}",
            f"Desembolso mensal patrão: {fmt_brl_value(res.custo_mensal_desembolso_empregador)}",
            f"Com provisão 13º/férias: {fmt_brl_value(res.custo_mensal_real_com_provisoes)}",
        ],
        web_slug="empregado-domestico",
        alert=res.alertas[0] if res.alertas else None,
        step=res.proximos_passos[0].acao if res.proximos_passos else None,
    )


def _eval_adicionais(answers: dict[str, Any], ref_date: date | None) -> str:
    risco = str(answers["risco"])
    grau_insal = risco if risco in {"minimo_10", "medio_20", "maximo_40"} else "nenhum"
    peric = risco == "periculosidade"
    res = run_adicionais_clt(
        AdicionaisCltInput(
            salario_base=answers["salario"],
            horas_extras_50=answers["he50"],
            horas_noturnas_relogio=answers["noturnas"],
            grau_insalubridade=grau_insal,  # type: ignore[arg-type]
            exposto_periculosidade=peric,
            situacao_estabilidade=answers["estabilidade"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Adicionais & Estabilidades CLT",
        res.resumo,
        [
            f"HE 50% + DSR: {fmt_brl_value(res.valor_horas_extras_50)} + "
            f"{fmt_brl_value(res.dsr_sobre_variaveis)}",
            f"Adicional noturno: {fmt_brl_value(res.valor_adicional_noturno)} | "
            f"Risco ({res.adicional_risco_aplicado}): {fmt_brl_value(res.adicional_risco_valor)}",
            f"Total adicionais: {fmt_brl_value(res.total_adicionais_mensal)} | "
            f"Remuneração bruta: {fmt_brl_value(res.remuneracao_bruta_estimada)}",
        ],
        web_slug="adicionais-clt",
        alert=res.alertas[0] if res.alertas else None,
        step=res.proximos_passos[0].acao if res.proximos_passos else None,
    )


def _eval_incapacidade(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_incapacidade_temporaria(
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=answers["media_salarios"],
            contribuicoes_carencia_meses=int(answers["carencia_meses"]),
            acidente_ou_doenca_grave_isenta_carencia=bool(answers["isento"]),
            categoria_segurado=answers["categoria"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Auxílio por Incapacidade Temporária (INSS)",
        f"Elegível: {'Sim' if res.elegivel else 'Não'} | "
        f"RMI mensal: {fmt_brl_value(res.rmi_mensal)}",
        [
            f"Carência exigida: {res.carencia_exigida_meses}m "
            f"({'isento' if res.isento_carencia else 'com carência'})",
            f"Salário de benefício: {fmt_brl_value(res.salario_beneficio_base)} | "
            f"91%: {fmt_brl_value(res.rmi_91_porcento)}",
            f"Dias INSS: {res.dias_pagos_inss}d (empresa: {res.dias_pagos_empregador}d)",
        ],
        web_slug="incapacidade",
        alert=res.motivos_inelegibilidade[0]
        if res.motivos_inelegibilidade
        else (res.alerts[0] if res.alerts else None),
    )


def _eval_maternidade(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_salario_maternidade(
        SalarioMaternidadeInput(
            categoria_segurada=answers["categoria"],
            evento=answers["evento"],
            remuneracao_ou_media_mensal=answers["remuneracao"],
            contribuicoes_meses=int(answers["contrib_meses"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Salário-Maternidade (INSS)",
        f"Elegível: {'Sim' if res.elegivel else 'Não'} | Duração: {res.duracao_dias} dias",
        [
            f"RMI mensal: {fmt_brl_value(res.rmi_mensal)} | "
            f"Total período: {fmt_brl_value(res.valor_total_estimado)}",
            f"Responsável pagamento: {res.responsavel_pagamento}",
            f"Carência exigida: {res.carencia_exigida_meses} contribuições",
        ],
        web_slug="incapacidade",
        alert=res.motivos_inelegibilidade[0]
        if res.motivos_inelegibilidade
        else (res.alerts[0] if res.alerts else None),
    )


def _eval_pensao_morte(answers: dict[str, Any], ref_date: date | None) -> str:
    inclui_conjuge = bool(answers["conjuge"])
    idade_conj = int(answers["idade_conjuge"]) if inclui_conjuge else None
    res = run_pensao_morte(
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=answers["valor_base"],
            numero_dependentes=int(answers["dependentes"]),
            inclui_conjuge_ou_companheiro=inclui_conjuge,
            idade_conjuge_no_obito=idade_conj,
            existe_dependente_invalido_ou_pcd_grave=bool(answers["pcd_grave"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Pensão por Morte (INSS · EC 103)",
        f"Elegível: {'Sim' if res.elegivel else 'Não'} | Cota: {res.cota_percentual}%",
        [
            f"Valor mensal total: {fmt_brl_value(res.valor_mensal_total)} "
            f"({fmt_brl_value(res.valor_por_dependente)}/dependente)",
            f"Duração cônjuge: {res.duracao_conjuge_descricao}",
        ],
        web_slug="incapacidade",
        alert=res.motivos_inelegibilidade[0]
        if res.motivos_inelegibilidade
        else (res.alerts[0] if res.alerts else None),
    )


def _eval_mei(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_mei(
        MeiInput(
            categoria=answers["categoria"],
            faturamento_anual_acumulado=answers["faturamento"],
            meses_atividade_no_ano=int(answers["meses"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "MEI (DAS Mensal e Limite Anual)",
        f"Enquadramento: {res.enquadramento_status} ({res.percentual_uso_limite}% do teto)",
        [
            (
                f"DAS mensal: {fmt_brl_value(res.das_mensal_total)} | "
                f"Anual: {fmt_brl_value(res.das_anual_estimado)}"
            ),
            f"Limite proporcional ({res.limite_anual_integral} integral): "
            f"{fmt_brl_value(res.limite_proporcional)}",
            f"Parcela isenta IRPF: {fmt_brl_value(res.parcela_isenta_irpf)} "
            f"({res.presuncao_isencao_percentual}%)",
        ],
        web_slug="mei",
        alert=res.alerts[0] if res.alerts else None,
    )


def _eval_clt_pj(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_comparador_clt_pj(
        ComparadorCltPjInput(
            salario_clt_bruto=answers["clt_bruto"],
            faturamento_pj_mensal=answers["pj_fat"],
            regime_pj=answers["regime"],
            beneficios_clt_mensais=answers["beneficios"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Comparador CLT x PJ",
        f"Vantagem financeira: {res.regime_mais_vantajoso} "
        f"(PJ equivale a {res.razao_pj_sobre_clt_percentual}% da CLT)",
        [
            f"CLT equiv. mensal (c/ 13º, férias e FGTS): "
            f"{fmt_brl_value(res.clt_equivalente_mensal)}",
            f"PJ líquido ({res.pj_anexo_aplicado}): {fmt_brl_value(res.pj_liquido_mensal)} "
            f"(impostos {res.pj_carga_tributaria_efetiva_percentual}%)",
            f"Diferença anual PJ - CLT: {fmt_brl_value(res.diferenca_anual_pj_menos_clt)}",
        ],
        web_slug="mei",
        alert=res.alerts[0] if res.alerts else None,
    )


def _eval_acredita(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_acredita(
        AcreditaInput(
            perfil_empreendedor=answers["perfil"],
            cadunico_ativo=bool(answers["cadunico"]),
            faturamento_bruto_anual_anterior=answers["faturamento"],
            mulher_empreendedora=bool(answers["mulher"]),
            empresa_liderada_por_mulher=bool(answers["mulher"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Programa Acredita (Lei 14.995/2024)",
        res.linha_recomendada,
        [
            f"Primeiro Passo (CadÚnico): {res.primeiro_passo_status.value} "
            f"({fmt_brl_value(res.primeiro_passo_valor_min)} a "
            f"{fmt_brl_value(res.primeiro_passo_valor_max)})",
            f"ProCred 360: {res.procred360_status.value} | Teto crédito: "
            f"{fmt_brl_value(res.procred360_limite_credito_estimado)}",
            f"Taxa máx. ProCred: {res.procred360_taxa_max_estimada_aa_pct}% a.a.",
        ],
        web_slug="acredita",
        alert=res.alerts[0] if res.alerts else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_move_brasil(answers: dict[str, Any], ref_date: date | None) -> str:
    modalidade = str(answers["modalidade"])
    default_perfis = {
        "aplicativos_taxistas": "motorista_aplicativo",
        "entregadores_motoapps": "entregador_aplicativo",
        "caminhoes_onibus": "caminhoneiro_autonomo",
    }
    res = run_move_brasil(
        MoveBrasilInput(
            modalidade=modalidade,  # type: ignore[arg-type]
            perfil=default_perfis[modalidade],  # type: ignore[arg-type]
            valor_veiculo=answers["valor_veiculo"],
            meses_atividade_mesma_plataforma_ou_empresa=int(answers["meses_atv"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Programa Move Brasil (Crédito)",
        f"Status: {res.status.value} | Habilitação: {'Sim' if res.elegivel_habilitacao else 'Não'}",
        [
            f"Teto financiamento: {fmt_brl_value(res.teto_financiamento_referencia)}",
            f"Prazo máx.: {res.prazo_max_meses}m (carência {res.carencia_max_meses}m)",
            f"Taxa máx.: {res.taxa_juros_max_am_pct}% a.m. ({res.taxa_juros_max_aa_pct}% a.a.)",
        ],
        web_slug="move-brasil",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_paa(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_paa(
        PaaInput(
            modalidade=answers["modalidade"],
            perfil_fornecedor=answers["perfil"],
            possui_caf_ativo=bool(answers["caf"]),
            valor_ja_vendido_ano=answers["vendido"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "PAA — Venda de Alimentos ao Governo",
        f"Status: {res.status.value} | Elegível: {'Sim' if res.elegivel else 'Não'}",
        [
            f"Limite anual aplicável: {fmt_brl_value(res.limite_anual_aplicavel)}",
            f"Saldo disponível no ano: {fmt_brl_value(res.saldo_disponivel_ano)}",
            f"Acréscimo orgânico máx.: {res.acrescimo_organico_max_pct}% | "
            f"Excedeu limite: {'Sim' if res.excedeu_limite else 'Não'}",
        ],
        web_slug="paa",
        alert=res.motivos[0] if res.motivos else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_prouni_fies(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=answers["renda"],
            numero_membros_familia=int(answers["membros"]),
            media_enem=answers["enem"],
            perfil_escolar_prouni=answers["perfil"],
            cadunico_ativo=bool(answers["cadunico"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "ProUni e FIES / FIES Social",
        f"Renda per capita: {fmt_brl_value(res.renda_per_capita)}",
        [
            f"ProUni: {res.prouni_status.value} ({res.prouni_bolsa_tipo}, "
            f"{res.prouni_bolsa_percentual}%)",
            f"FIES: {res.fies_status.value} ({res.fies_modalidade})",
            f"Pode combinar ProUni 50% + FIES: "
            f"{'Sim' if res.pode_combinar_prouni_parcial_com_fies else 'Não'}",
        ],
        web_slug="prouni-fies",
        alert=res.prouni_motivos[0] if res.prouni_motivos else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_licenciaturas(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_pe_de_meia_licenciaturas(
        PeDeMeiaLicenciaturasInput(
            media_enem=answers["enem"],
            nota_redacao=answers["redacao"],
            forma_ingresso=answers["ingresso"],
            curso_licenciatura_presencial=bool(answers["presencial"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Pé-de-Meia Licenciaturas (CAPES)",
        f"Status: {res.status.value} | Elegível: {'Sim' if res.elegivel else 'Não'}",
        [
            f"Total mensal: {fmt_brl_value(res.total_mensal)} "
            f"(saque livre {fmt_brl_value(res.bolsa_mensal_saque_livre)} + "
            f"poupança {fmt_brl_value(res.poupanca_mensal_retida)})",
            f"Acumulado 48 meses: {fmt_brl_value(res.total_acumulado_curso)}",
        ],
        web_slug="pe-de-meia-licenciaturas",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_passe_livre(answers: dict[str, Any], ref_date: date | None) -> str:
    precisa_acomp = bool(answers["acompanhante"])
    res = run_passe_livre_pcd(
        PasseLivrePcdInput(
            renda_familiar_bruta_mensal=answers["renda"],
            membros_familia=int(answers["membros"]),
            cadunico_ativo=bool(answers["cadunico"]),
            precisa_acompanhante=precisa_acomp,
            atestado_acompanhante_medico_cfm=precisa_acomp,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Passe Livre Interestadual PcD (Lei 8.899/94)",
        f"Status: {res.status.value} | Renda per capita: "
        f"{fmt_brl_value(res.renda_per_capita_estimada)}",
        [
            f"Elegível: {'Sim' if res.elegivel_beneficio else 'Não'} "
            f"(limite <= {fmt_brl_value(res.limite_renda_per_capita)})",
            f"Acompanhante gratuito: {'Sim' if res.acompanhante_direito_habilitado else 'Não'}",
        ],
        web_slug="passe-livre-pcd",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_veiculo_pcd(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            tipo_deficiencia=answers["deficiencia"],
            tipo_condutor=answers["condutor"],
            preco_publico_veiculo=answers["preco"],
            financiamento_bancario=bool(answers["financiado"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Isenção Veículo PcD (IPI / IOF / LC 214)",
        f"Status: {res.status.value} | Regime: {res.regime_federal}",
        [
            f"Tributo federal: {res.tributo_federal_principal} "
            f"({'Elegível' if res.elegivel_tributo_federal else 'Não elegível'})",
            f"Parcela isenta até teto ({fmt_brl_value(res.teto_preco_veiculo)}): "
            f"{fmt_brl_value(res.parcela_base_beneficio_federal_isenta)}",
            f"Isenção IOF: {'Sim' if res.elegivel_isencao_iof else 'Não'} | "
            f"Ref. ICMS: {res.icms_referencia_enquadramento}",
        ],
        web_slug="isencao-veiculo-pcd",
        alert=res.aviso_estadual_icms_ipva,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_cnh_social(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_cnh_social(
        CnhSocialInput(
            idade=int(answers["idade"]),
            renda_familiar_bruta_mensal=answers["renda"],
            membros_familia=int(answers["membros"]),
            cadunico_ativo=bool(answers["cadunico"]),
            edital_detran_uf_aberto=bool(answers["edital"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "CNH Social (Critério Federal + Detran UF)",
        f"Status: {res.status.value} | Renda per capita: "
        f"{fmt_brl_value(res.renda_per_capita_estimada)}",
        [
            f"Critério federal base: {'Sim' if res.elegivel_criterio_federal_base else 'Não'} "
            f"(limite <= {fmt_brl_value(res.limite_per_capita_cadunico)})",
            f"Depende de edital Detran UF: {'Sim' if res.depende_edital_detran_uf else 'Não'}",
        ],
        web_slug="cnh-social",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_seguro_defeso(answers: dict[str, Any], ref_date: date | None) -> str:
    reg = bool(answers["cadunico_reap"])
    res = run_seguro_defeso(
        SeguroDefesoInput(
            rgp_ativo_homologado_meses=int(answers["rgp_meses"]),
            meses_comprovacao_venda_ou_gps_12m=int(answers["vendas_meses"]),
            cadunico_ativo=reg,
            biometria_regular=reg,
            reap_regular=reg,
            meses_duracao_defeso_estimada=int(answers["duracao"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Seguro-Defeso (Pescador Artesanal · MTE)",
        f"Status: {res.status.value} | Critério federal: "
        f"{'Sim' if res.elegivel_criterio_federal_base else 'Não'}",
        [
            f"Parcela mensal: {fmt_brl_value(res.valor_parcela_mensal)} x "
            f"{res.parcelas_estimadas} parcela(s)",
            f"Total estimado no defeso: {fmt_brl_value(res.valor_total_estimado)}",
        ],
        web_slug="seguro-defeso",
        alert=res.motivos_inelegibilidade[0] if res.motivos_inelegibilidade else None,
        step=res.proximos_passos[0] if res.proximos_passos else None,
    )


def _eval_transito_ctb(answers: dict[str, Any], ref_date: date | None) -> str:
    perfil = str(answers["perfil"])
    res = run_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao=answers["gravidade"],
            pontos_acumulados_12m=int(answers["pontos_12m"]),
            exerce_atividade_remunerada_ear=(perfil == "ear"),
            cnh_provisoria_ppd=(perfil == "ppd"),
            sem_outras_infracoes_12m=bool(answers["sem_outras"]),
            dias_expedicao_na=35 if bool(answers["na_atrasada"]) else 15,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Trânsito, Multas, CNH & SNE 40% (CTB)",
        res.resumo,
        [
            f"Cheia: {fmt_brl_value(res.valor_multa_cheio)} | "
            f"20%: {fmt_brl_value(res.valor_com_desconto_20)} | "
            f"SNE 40%: {fmt_brl_value(res.valor_com_desconto_40_sne)}",
            f"Pontos: {res.pontos_apos_infracao}/{res.teto_pontos_cnh} | "
            f"Art. 267 (advertência): "
            f"{'Elegível' if res.elegivel_advertencia_obrigatoria_art267 else 'Não'}",
            f"Decadência NA (>30d): "
            f"{'Sim (arquivamento)' if res.decadencia_notificacao_autuacao else 'Não'}",
        ],
        web_slug="transito-ctb",
        alert=res.alertas[0] if res.alertas else None,
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_prioridades(answers: dict[str, Any], ref_date: date | None) -> str:
    perfil = str(answers["perfil"])
    res = run_prioridades_meia_entrada(
        PrioridadesMeiaEntradaInput(
            idade_anos=int(answers["idade"]),
            pcd=(perfil == "pcd_tea"),
            tea_autismo=(perfil == "pcd_tea"),
            gestante=(perfil == "gestante_lactante"),
            doador_sangue=(perfil == "doador_sangue"),
            doenca_grave_lei_7713=(perfil == "doenca_grave"),
            estudante_com_cie=bool(answers["meia_doc"]),
            cadunico_ativo=bool(answers["meia_doc"]),
            valor_ingresso_inteira=answers["ingresso"],
        ),
        reference_date=ref_date,
    )
    meia_val = (
        fmt_brl_value(res.valor_meia_entrada)
        if res.elegivel_meia_entrada_federal
        else "Não aplicável"
    )
    return format_bot_result(
        "Atendimento Prioritário & Meia-Entrada (PAPI)",
        res.resumo,
        [
            f"Prioridade presencial: {res.nivel_prioridade_presencial}",
            f"Meia-entrada federal: {meia_val} "
            f"(economia {fmt_brl_value(res.economia_por_ingresso)})",
            f"Tramitação prioritária judicial/adm: "
            f"{'Sim' if res.tem_prioridade_processual_judicial else 'Não'} | "
            f"Vaga CDT: {res.tipo_credencial_estacionamento or 'Não'}",
        ],
        web_slug="prioridades-meia-entrada",
        alert=res.alertas[0] if res.alertas else None,
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


SOCIAL_TRABALHO_FLOWS: tuple[FlowSpec, ...] = (
    FlowSpec(
        flow_id="emprego",
        category_id="familia",
        button_label="Emprego x Bolsa Fam.",
        title="Assinar Carteira x Bolsa Família",
        web_slug="emprego",
        commands=("/emprego",),
        questions=(
            QuestionSpec(
                "num_pessoas",
                "Quantas pessoas moram na casa (1 a 15)?",
                "int",
                options=(("2", "2 pessoas"), ("3", "3 pessoas"), ("4", "4 pessoas")),
                min_int=1,
                max_int=15,
            ),
            QuestionSpec(
                "renda_atual",
                "Qual a renda familiar mensal atual antes do novo emprego (em R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("400", "R$ 400"), ("800", "R$ 800")),
            ),
            QuestionSpec(
                "salario_clt",
                "Qual o salário bruto mensal proposto na carteira assinada (em R$)?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("2200", "R$ 2.200"), ("3000", "R$ 3.000")),
            ),
            QuestionSpec(
                "coorte",
                (
                    "A família entraria na Regra de Proteção a partir de jul/2025 (12m) "
                    "ou antes (24m)?"
                ),
                "choice",
                options=(
                    ("post_2025_07", "Pós-jul/2025 (12m)"),
                    ("pre_2025_07", "Pré-jul/2025 (24m)"),
                ),
            ),
        ),
        evaluate=_eval_emprego,
    ),
    FlowSpec(
        flow_id="reforma",
        category_id="familia",
        button_label="Reforma Casa Brasil",
        title="Reforma Casa Brasil (MCID / Caixa)",
        web_slug="reforma-casa-brasil",
        commands=("/reforma",),
        questions=(
            QuestionSpec(
                "renda",
                "Qual é a renda familiar bruta mensal em R$?",
                "decimal",
                options=(("2800", "R$ 2.800"), ("4500", "R$ 4.500"), ("7500", "R$ 7.500")),
            ),
            QuestionSpec(
                "credito",
                "Qual valor de crédito de reforma deseja solicitar (R$ 5 mil a R$ 30 mil)?",
                "decimal",
                options=(("10000", "R$ 10 mil"), ("20000", "R$ 20 mil"), ("30000", "R$ 30 mil")),
            ),
            QuestionSpec(
                "prazo",
                "Em quantos meses pretende pagar?",
                "int",
                options=(
                    ("24", "24 meses"),
                    ("36", "36 meses"),
                    ("48", "48 meses"),
                    ("60", "60 meses"),
                ),
                min_int=1,
                max_int=120,
            ),
            QuestionSpec(
                "imovel_proprio",
                "O imóvel fica em área urbana e é residência própria (sem alugar a terceiros)?",
                "yes_no",
            ),
        ),
        evaluate=_eval_reforma,
    ),
    FlowSpec(
        flow_id="inquilinato",
        category_id="familia",
        button_label="Aluguel / Inquilino",
        title="Lei do Inquilinato (Lei 8.245/91)",
        web_slug="inquilinato",
        commands=("/aluguel", "/inquilinato"),
        questions=(
            QuestionSpec(
                "cenario",
                "Qual situação do aluguel deseja verificar?",
                "choice",
                options=(
                    ("rescisao_multa_proporcional", "Multa saída antec."),
                    ("garantia_caucao", "Caução / Garantias"),
                    ("despesas_condominio", "Despesas / IPTU"),
                    ("prazo_retomada_despejo", "Prazo retomada"),
                ),
            ),
            QuestionSpec(
                "aluguel",
                "Qual o valor mensal do aluguel em R$?",
                "decimal",
                options=(("1500", "R$ 1.500"), ("2000", "R$ 2.000"), ("3000", "R$ 3.000")),
            ),
            QuestionSpec(
                "prazo_meses",
                "Qual o prazo total do contrato em meses (ex.: 30)?",
                "int",
                options=(("12", "12 meses"), ("24", "24 meses"), ("30", "30 meses")),
                min_int=1,
                max_int=240,
                condition=lambda a: a.get("cenario") == "rescisao_multa_proporcional",
            ),
            QuestionSpec(
                "meses_cumpridos",
                "Quantos meses já foram cumpridos do contrato?",
                "int",
                min_int=0,
                max_int=240,
                condition=lambda a: a.get("cenario") == "rescisao_multa_proporcional",
            ),
            QuestionSpec(
                "num_garantias",
                "Quantas modalidades de garantia foram exigidas no contrato (ex.: 1)?",
                "int",
                options=(("1", "1 garantia"), ("2", "2 garantias")),
                min_int=0,
                max_int=5,
                condition=lambda a: a.get("cenario") == "garantia_caucao",
            ),
            QuestionSpec(
                "caucao_meses",
                "Se houve caução em dinheiro, equivalia a quantos meses de aluguel?",
                "decimal",
                options=(("3", "3 meses"), ("4", "4 meses"), ("6", "6 meses")),
                condition=lambda a: a.get("cenario") == "garantia_caucao",
            ),
            QuestionSpec(
                "tipo_despesa",
                "Qual é a despesa discutida?",
                "choice",
                options=(
                    ("extraordinaria_obra_estrutura_fundo_reserva", "Obra / Fundo reserva"),
                    ("ordinaria_manutencao_consumo", "Manutenção ordinária"),
                    ("iptu_sem_previsao_contratual", "IPTU sem previsão"),
                    ("iptu_previsto_em_contrato", "IPTU em contrato"),
                ),
                condition=lambda a: a.get("cenario") == "despesas_condominio",
            ),
        ),
        evaluate=_eval_inquilinato,
    ),
    FlowSpec(
        flow_id="distrato",
        category_id="familia",
        button_label="Distrato de Imóvel",
        title="Distrato de Imóvel na Planta / Lote",
        web_slug="distrato-imovel",
        commands=("/distrato",),
        questions=(
            QuestionSpec(
                "motivo",
                "Qual o motivo do distrato / cancelamento?",
                "choice",
                options=(
                    ("desistencia_comprador", "Desistência compra"),
                    ("arrependimento_estande_7d", "Arrependimento 7d"),
                    ("atraso_obra_construtora", "Atraso obra >180d"),
                ),
            ),
            QuestionSpec(
                "tipo",
                "Qual o tipo de empreendimento?",
                "choice",
                options=(
                    ("incorporacao_com_afetacao", "Com afetação (50%)"),
                    ("incorporacao_sem_afetacao", "Sem afetação (25%)"),
                    ("loteamento", "Loteamento (10%)"),
                ),
            ),
            QuestionSpec(
                "valor_pago",
                "Quanto já foi efetivamente pago à construtora/loteadora (em R$)?",
                "decimal",
                options=(("40000", "R$ 40 mil"), ("100000", "R$ 100 mil")),
            ),
            QuestionSpec(
                "dias_atraso",
                "Quantos dias de atraso na entrega da obra (180d de tolerância)?",
                "int",
                min_int=0,
                max_int=3650,
                condition=lambda a: a.get("motivo") == "atraso_obra_construtora",
            ),
        ),
        evaluate=_eval_distrato,
    ),
    FlowSpec(
        flow_id="ferias",
        category_id="trabalho",
        button_label="Férias CLT",
        title="Férias CLT (+ 1/3 Constitucional)",
        web_slug="rescisao",
        commands=("/ferias",),
        questions=(
            QuestionSpec(
                "salario",
                "Qual o salário bruto mensal (em R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("2000", "R$ 2.000"), ("3500", "R$ 3.500"), ("6000", "R$ 6.000")),
            ),
            QuestionSpec(
                "dias_gozo",
                "Quantos dias de férias serão gozados (5 a 30)?",
                "int",
                options=(("30", "30 dias"), ("20", "20 dias"), ("15", "15 dias")),
                min_int=5,
                max_int=30,
            ),
            QuestionSpec(
                "vender_abono",
                "Deseja vender até 10 dias como abono pecuniário?",
                "yes_no",
                condition=lambda a: int(a.get("dias_gozo", 30)) <= 20,
            ),
            QuestionSpec(
                "dependentes",
                "Quantos dependentes legais para IRRF (0 a 30)?",
                "int",
                options=(("0", "0 dep."), ("1", "1 dep."), ("2", "2 dep.")),
                min_int=0,
                max_int=30,
            ),
        ),
        evaluate=_eval_ferias,
    ),
    FlowSpec(
        flow_id="decimo",
        category_id="trabalho",
        button_label="13º Salário",
        title="13º Salário CLT",
        web_slug="rescisao",
        commands=("/decimo", "/13"),
        questions=(
            QuestionSpec(
                "salario",
                "Qual o salário bruto mensal (em R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("2000", "R$ 2.000"), ("4000", "R$ 4.000"), ("7000", "R$ 7.000")),
            ),
            QuestionSpec(
                "meses",
                "Quantos meses trabalhou no ano (>= 15 dias conta como mês, 1 a 12)?",
                "int",
                options=(("12", "12 meses"), ("6", "6 meses"), ("9", "9 meses")),
                min_int=1,
                max_int=12,
            ),
            QuestionSpec(
                "dependentes",
                "Quantos dependentes no IRRF (0 a 30)?",
                "int",
                options=(("0", "0 dep."), ("1", "1 dep."), ("2", "2 dep.")),
                min_int=0,
                max_int=30,
            ),
        ),
        evaluate=_eval_decimo,
    ),
    FlowSpec(
        flow_id="fgts",
        category_id="trabalho",
        button_label="Saque FGTS",
        title="Saque-Aniversário FGTS x Rescisão",
        web_slug="fgts-saque-aniversario",
        commands=("/fgts", "/saqueaniversario"),
        questions=(
            QuestionSpec(
                "saldo",
                "Qual o saldo total aproximado do FGTS em R$?",
                "decimal",
                options=(("5000", "R$ 5 mil"), ("10000", "R$ 10 mil"), ("25000", "R$ 25 mil")),
            ),
            QuestionSpec(
                "mes_aniv",
                "Qual o número do seu mês de aniversário (1 a 12)?",
                "int",
                options=(("1", "Janeiro (1)"), ("6", "Junho (6)"), ("12", "Dezembro (12)")),
                min_int=1,
                max_int=12,
            ),
            QuestionSpec(
                "demissao",
                "Qual cenário de desligamento simular?",
                "choice",
                options=(
                    ("sem_justa_causa", "Sem justa causa"),
                    ("acordo_mutuo", "Acordo mútuo"),
                    ("pedido_demissao", "Pedido demissão"),
                ),
            ),
            QuestionSpec(
                "antecipacao",
                "Possui empréstimo/antecipação do Saque-Aniversário ativa?",
                "yes_no",
            ),
        ),
        evaluate=_eval_fgts,
    ),
    FlowSpec(
        flow_id="domestico",
        category_id="trabalho",
        button_label="Doméstico (DAE)",
        title="Empregado Doméstico & Guia DAE (LC 150)",
        web_slug="empregado-domestico",
        commands=("/domestico", "/dae"),
        questions=(
            QuestionSpec(
                "salario",
                "Qual o salário bruto mensal em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("2200", "R$ 2.200"), ("3000", "R$ 3.000")),
            ),
            QuestionSpec(
                "dias_semana",
                "Quantos dias por semana trabalha na residência (1 a 6)?",
                "int",
                options=(
                    ("5", "5 dias (>2 = CLT)"),
                    ("3", "3 dias (vínculo)"),
                    ("2", "2 dias (diarista)"),
                ),
                min_int=1,
                max_int=6,
            ),
            QuestionSpec(
                "dependentes",
                "Quantos dependentes para IRRF (0 a 20)?",
                "int",
                options=(("0", "0 dep."), ("1", "1 dep."), ("2", "2 dep.")),
                min_int=0,
                max_int=20,
            ),
            QuestionSpec("vt", "O empregado recebe vale-transporte?", "yes_no"),
        ),
        evaluate=_eval_domestico,
    ),
    FlowSpec(
        flow_id="adicionais",
        category_id="trabalho",
        button_label="Adicionais / HE CLT",
        title="Adicionais, Horas Extras & Estabilidade CLT",
        web_slug="adicionais-clt",
        commands=("/adicionais", "/horaextra"),
        questions=(
            QuestionSpec(
                "salario",
                "Qual o salário-base mensal em R$?",
                "decimal",
                options=(("2200", "R$ 2.200"), ("3000", "R$ 3.000"), ("5000", "R$ 5.000")),
            ),
            QuestionSpec(
                "he50",
                "Quantas horas extras 50% fez no mês (0 a 400)?",
                "decimal",
                max_decimal=Decimal("400.00"),
                options=(("0", "0 horas"), ("10", "10 horas"), ("20", "20 horas")),
            ),
            QuestionSpec(
                "noturnas",
                "Quantas horas noturnas de relógio trabalhou no mês (0 a 400)?",
                "decimal",
                max_decimal=Decimal("400.00"),
                options=(("0", "0 horas"), ("14", "14 horas"), ("40", "40 horas")),
            ),
            QuestionSpec(
                "risco",
                "Há adicional de insalubridade ou periculosidade?",
                "choice",
                options=(
                    ("nenhum", "Nenhum"),
                    ("minimo_10", "Insalubridade 10%"),
                    ("medio_20", "Insalubridade 20%"),
                    ("maximo_40", "Insalubridade 40%"),
                    ("periculosidade", "Periculosidade 30%"),
                ),
            ),
            QuestionSpec(
                "estabilidade",
                "Há alguma situação de estabilidade legal?",
                "choice",
                options=(
                    ("nenhuma", "Nenhuma"),
                    ("gestante", "Gestante"),
                    ("acidente_trabalho_b91", "Acidente B91"),
                    ("cipa_eleito", "CIPA eleito"),
                ),
            ),
        ),
        evaluate=_eval_adicionais,
    ),
    FlowSpec(
        flow_id="incapacidade",
        category_id="inss_renda",
        button_label="Auxílio-Doença INSS",
        title="Auxílio por Incapacidade Temporária (INSS)",
        web_slug="incapacidade",
        commands=("/incapacidade", "/auxiliodoenca"),
        questions=(
            QuestionSpec(
                "media_salarios",
                "Qual a média dos salários de contribuição ao INSS (R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("1621", "1 SM (R$ 1.621)"), ("3000", "R$ 3.000"), ("5000", "R$ 5.000")),
            ),
            QuestionSpec(
                "carencia_meses",
                "Quantas contribuições mensais possui no INSS (carência padrão: 12)?",
                "int",
                options=(("12", "12+ meses"), ("6", "6 meses"), ("24", "24 meses")),
                min_int=0,
                max_int=1000,
            ),
            QuestionSpec(
                "isento",
                "É acidente de qualquer natureza ou doença grave que isenta carência?",
                "yes_no",
            ),
            QuestionSpec(
                "categoria",
                "Qual sua categoria de segurado?",
                "choice",
                options=(
                    ("empregado_clt", "Empregado CLT"),
                    ("contribuinte_individual_mei", "MEI / Autônomo"),
                    ("domestico", "Doméstico"),
                ),
            ),
        ),
        evaluate=_eval_incapacidade,
    ),
    FlowSpec(
        flow_id="maternidade",
        category_id="inss_renda",
        button_label="Salário-Maternidade",
        title="Salário-Maternidade (INSS)",
        web_slug="incapacidade",
        commands=("/maternidade",),
        questions=(
            QuestionSpec(
                "categoria",
                "Qual a categoria no INSS?",
                "choice",
                options=(
                    ("empregada_clt", "Empregada CLT"),
                    ("mei", "MEI"),
                    ("contribuinte_individual", "Autônoma"),
                    ("desempregada_periodo_graca", "Desempregada"),
                ),
            ),
            QuestionSpec(
                "evento",
                "Qual é o evento gerador?",
                "choice",
                options=(
                    ("parto", "Parto (120d)"),
                    ("adocao_guarda", "Adoção/Guarda 120d"),
                    ("natimorto", "Natimorto (120d)"),
                    ("aborto_nao_criminoso", "Aborto legal (14d)"),
                ),
            ),
            QuestionSpec(
                "remuneracao",
                "Qual o salário/contribuição mensal médio em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("3000", "R$ 3.000")),
            ),
            QuestionSpec(
                "contrib_meses",
                "Quantos meses de contribuição possui no INSS?",
                "int",
                options=(("12", "12 meses"), ("10", "10 meses"), ("1", "1+ mês")),
                min_int=0,
                max_int=1000,
            ),
        ),
        evaluate=_eval_maternidade,
    ),
    FlowSpec(
        flow_id="pensao_morte",
        category_id="inss_renda",
        button_label="Pensão p/ Morte INSS",
        title="Pensão por Morte (INSS · EC 103)",
        web_slug="incapacidade",
        commands=("/pensaomorte",),
        questions=(
            QuestionSpec(
                "valor_base",
                "Qual era a aposentadoria ou base estimada do segurado (R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("1621", "1 SM (R$ 1.621)"), ("3500", "R$ 3.500")),
            ),
            QuestionSpec(
                "dependentes",
                "Quantos dependentes têm direito à pensão (1 a 20)?",
                "int",
                options=(("1", "1 dependente"), ("2", "2 dependentes"), ("3", "3 dependentes")),
                min_int=1,
                max_int=20,
            ),
            QuestionSpec("conjuge", "Há cônjuge/companheiro(a) entre os dependentes?", "yes_no"),
            QuestionSpec(
                "idade_conjuge",
                "Qual a idade do cônjuge/companheiro(a) na data do óbito (14 a 120)?",
                "int",
                options=(("25", "25 anos"), ("38", "38 anos"), ("48", "48+ anos (vital.)")),
                min_int=14,
                max_int=120,
                condition=lambda a: bool(a.get("conjuge")),
            ),
            QuestionSpec("pcd_grave", "Algum dependente é inválido ou PcD grave?", "yes_no"),
        ),
        evaluate=_eval_pensao_morte,
    ),
    FlowSpec(
        flow_id="mei",
        category_id="inss_renda",
        button_label="MEI (DAS e Limite)",
        title="MEI 2026/2027 (DAS e Teto Anual)",
        web_slug="mei",
        commands=("/mei",),
        questions=(
            QuestionSpec(
                "categoria",
                "Qual atividade principal do MEI?",
                "choice",
                options=(
                    ("servicos", "Serviços (ISS)"),
                    ("comercio_industria", "Comércio (ICMS)"),
                    ("comercio_e_servicos", "Comércio e Serviços"),
                    ("caminhoneiro_ambos", "MEI Caminhoneiro"),
                ),
            ),
            QuestionSpec(
                "faturamento",
                "Qual o faturamento anual acumulado no ano (em R$)?",
                "decimal",
                options=(("45000", "R$ 45 mil"), ("81000", "R$ 81 mil"), ("95000", "R$ 95 mil")),
            ),
            QuestionSpec(
                "meses",
                "Por quantos meses o CNPJ MEI esteve ativo no ano (1 a 12)?",
                "int",
                options=(("12", "12 meses"), ("6", "6 meses")),
                min_int=1,
                max_int=12,
            ),
        ),
        evaluate=_eval_mei,
    ),
    FlowSpec(
        flow_id="clt_pj",
        category_id="inss_renda",
        button_label="Comparar CLT x PJ",
        title="Comparador CLT x PJ (Simples / MEI)",
        web_slug="mei",
        commands=("/cltpj", "/pj"),
        questions=(
            QuestionSpec(
                "clt_bruto",
                "Qual o salário bruto na proposta CLT (em R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("5000", "R$ 5 mil"), ("8000", "R$ 8 mil"), ("12000", "R$ 12 mil")),
            ),
            QuestionSpec(
                "pj_fat",
                "Qual o faturamento mensal proposto como PJ (em R$ > 0)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(("7000", "R$ 7 mil"), ("10000", "R$ 10 mil"), ("15000", "R$ 15 mil")),
            ),
            QuestionSpec(
                "regime",
                "Qual regime tributário como PJ?",
                "choice",
                options=(
                    ("simples_fator_r", "Simples Fator R 6%"),
                    ("simples_anexo_3", "Simples Anexo III"),
                    ("simples_anexo_5", "Simples Anexo V"),
                    ("mei", "MEI"),
                ),
            ),
            QuestionSpec(
                "beneficios",
                "Quanto somam VR/VA/plano de saúde mensais na CLT (R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("800", "R$ 800"), ("1500", "R$ 1.500")),
            ),
        ),
        evaluate=_eval_clt_pj,
    ),
    FlowSpec(
        flow_id="acredita",
        category_id="inss_renda",
        button_label="Programa Acredita",
        title="Programa Acredita (Primeiro Passo / ProCred)",
        web_slug="acredita",
        commands=("/acredita",),
        questions=(
            QuestionSpec(
                "perfil",
                "Qual seu perfil empreendedor?",
                "choice",
                options=(
                    ("informal_pf", "Informal / PF"),
                    ("mei", "MEI"),
                    ("microempresa", "Microempresa (ME)"),
                ),
            ),
            QuestionSpec("cadunico", "Possui CadÚnico ativo e atualizado?", "yes_no"),
            QuestionSpec(
                "faturamento",
                "Qual o faturamento bruto anual anterior (em R$, 0 se informal)?",
                "decimal",
                options=(("0", "R$ 0"), ("40000", "R$ 40 mil"), ("180000", "R$ 180 mil")),
            ),
            QuestionSpec("mulher", "O negócio é liderado por mulher empreendedora?", "yes_no"),
        ),
        evaluate=_eval_acredita,
    ),
    FlowSpec(
        flow_id="move_brasil",
        category_id="inss_renda",
        button_label="Move Brasil Crédito",
        title="Programa Move Brasil (Crédito Frota/App)",
        web_slug="move-brasil",
        commands=("/move", "/movebrasil"),
        questions=(
            QuestionSpec(
                "modalidade",
                "Qual modalidade de transporte do Move Brasil?",
                "choice",
                options=(
                    ("aplicativos_taxistas", "Motorista App / Táxi"),
                    ("entregadores_motoapps", "Entregador / Moto"),
                    ("caminhoes_onibus", "Caminhão / Ônibus"),
                ),
            ),
            QuestionSpec(
                "valor_veiculo",
                "Qual o valor estimado do veículo/moto/bike elétrica em R$?",
                "decimal",
                options=(("18000", "R$ 18 mil"), ("95000", "R$ 95 mil"), ("350000", "R$ 350 mil")),
            ),
            QuestionSpec(
                "meses_atv",
                "Há quantos meses atua na plataforma/empresa (mínimo usual: 12)?",
                "int",
                options=(("12", "12+ meses"), ("6", "6 meses")),
                min_int=0,
                max_int=600,
            ),
        ),
        evaluate=_eval_move_brasil,
    ),
    FlowSpec(
        flow_id="paa",
        category_id="inss_renda",
        button_label="PAA (CAF Governo)",
        title="PAA — Compra Pública da Agricultura Familiar",
        web_slug="paa",
        commands=("/paa",),
        questions=(
            QuestionSpec(
                "modalidade",
                "Qual modalidade do PAA deseja simular?",
                "choice",
                options=(
                    ("compra_doacao_simultanea", "Doação Simultânea"),
                    ("compra_direta", "Compra Direta"),
                    ("compra_institucional", "Institucional"),
                    ("paa_leite", "PAA Leite"),
                ),
            ),
            QuestionSpec(
                "perfil",
                "Fornece individualmente (CAF/DAP familiar) ou via organização/cooperativa?",
                "choice",
                options=(
                    ("unidade_familiar", "Unidade Familiar"),
                    ("organizacao_fornecedora", "Cooperativa/Assoc."),
                ),
            ),
            QuestionSpec("caf", "Possui CAF (ou DAP) ativo e regular?", "yes_no"),
            QuestionSpec(
                "vendido",
                "Quanto já vendeu no PAA neste ano nessa modalidade (R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("5000", "R$ 5 mil")),
            ),
        ),
        evaluate=_eval_paa,
    ),
    FlowSpec(
        flow_id="prouni_fies",
        category_id="educ_cid",
        button_label="ProUni e FIES",
        title="ProUni e FIES / FIES Social",
        web_slug="prouni-fies",
        commands=("/prouni", "/fies"),
        questions=(
            QuestionSpec(
                "renda",
                "Qual a renda familiar bruta mensal total em R$?",
                "decimal",
                options=(
                    ("1621", "1 SM (R$ 1.621)"),
                    ("3242", "2 SM (R$ 3.242)"),
                    ("6000", "R$ 6 mil"),
                ),
            ),
            QuestionSpec(
                "membros",
                "Quantas pessoas moram na casa (1 a 30)?",
                "int",
                options=(("1", "1 pessoa"), ("3", "3 pessoas"), ("4", "4 pessoas")),
                min_int=1,
                max_int=30,
            ),
            QuestionSpec(
                "enem",
                "Qual foi sua média geral no ENEM (0 a 1000)?",
                "decimal",
                min_decimal=Decimal("0"),
                max_decimal=Decimal("1000"),
                options=(("450", "450 pts"), ("580", "580 pts"), ("700", "700 pts")),
            ),
            QuestionSpec(
                "perfil",
                "Qual perfil escolar no Ensino Médio?",
                "choice",
                options=(
                    ("escola_publica_integral", "Escola pública"),
                    ("particular_bolsa_integral", "Part. bolsa 100%"),
                    ("professor_rede_publica", "Prof. rede pública"),
                    ("pcd", "Pessoa c/ Defic."),
                ),
            ),
            QuestionSpec("cadunico", "Possui CadÚnico ativo (para FIES Social 100%)?", "yes_no"),
        ),
        evaluate=_eval_prouni_fies,
    ),
    FlowSpec(
        flow_id="licenciaturas",
        category_id="educ_cid",
        button_label="Pé-de-Meia Lic.",
        title="Pé-de-Meia Licenciaturas (CAPES)",
        web_slug="pe-de-meia-licenciaturas",
        commands=("/licenciaturas",),
        questions=(
            QuestionSpec(
                "enem",
                "Qual sua média geral no ENEM (nota de corte: 650)?",
                "decimal",
                min_decimal=Decimal("0"),
                max_decimal=Decimal("1000"),
                options=(("600", "600 pts"), ("660", "660 pts"), ("720", "720 pts")),
            ),
            QuestionSpec(
                "redacao",
                "Qual foi sua nota na redação (0 a 1000)?",
                "decimal",
                min_decimal=Decimal("0"),
                max_decimal=Decimal("1000"),
                options=(("600", "600"), ("780", "780"), ("900", "900")),
            ),
            QuestionSpec(
                "ingresso",
                "Qual a forma de ingresso no curso?",
                "choice",
                options=(("sisu", "SiSU"), ("prouni", "ProUni"), ("fies", "FIES")),
            ),
            QuestionSpec("presencial", "É curso presencial de licenciatura?", "yes_no"),
        ),
        evaluate=_eval_licenciaturas,
    ),
    FlowSpec(
        flow_id="passe_livre",
        category_id="educ_cid",
        button_label="Passe Livre PcD",
        title="Passe Livre Interestadual PcD",
        web_slug="passe-livre-pcd",
        commands=("/passelivre", "/pcd"),
        questions=(
            QuestionSpec(
                "renda",
                "Qual a renda familiar bruta mensal total em R$?",
                "decimal",
                options=(("0", "R$ 0"), ("1621", "1 SM (R$ 1.621)"), ("3242", "2 SM (R$ 3.242)")),
            ),
            QuestionSpec(
                "membros",
                "Quantas pessoas compõem a família (1 a 30)?",
                "int",
                options=(("1", "1 pessoa"), ("2", "2 pessoas"), ("4", "4 pessoas")),
                min_int=1,
                max_int=30,
            ),
            QuestionSpec("cadunico", "Possui CadÚnico ativo/regular?", "yes_no"),
            QuestionSpec(
                "acompanhante",
                "Há atestado médico indicando necessidade de acompanhante?",
                "yes_no",
            ),
        ),
        evaluate=_eval_passe_livre,
    ),
    FlowSpec(
        flow_id="veiculo_pcd",
        category_id="educ_cid",
        button_label="Veículo PcD (IPI)",
        title="Isenção de Veículo PcD (IPI / IOF / LC 214)",
        web_slug="isencao-veiculo-pcd",
        commands=("/veiculopcd",),
        questions=(
            QuestionSpec(
                "deficiencia",
                "Qual o enquadramento PcD / TEA?",
                "choice",
                options=(
                    ("fisica", "Física"),
                    ("visual_total", "Visual"),
                    ("auditiva", "Auditiva"),
                    ("intelectual_mental", "Intelectual/Mental"),
                    ("tea", "Autismo (TEA)"),
                ),
            ),
            QuestionSpec(
                "condutor",
                "O beneficiário será o próprio condutor ou não condutor?",
                "choice",
                options=(("condutor", "Condutor"), ("nao_condutor", "Não condutor")),
            ),
            QuestionSpec(
                "preco",
                "Qual o preço público do veículo 0 km em R$ (teto IPI: R$ 200 mil)?",
                "decimal",
                min_decimal=Decimal("1.00"),
                options=(
                    ("110000", "R$ 110 mil"),
                    ("175000", "R$ 175 mil"),
                    ("210000", "R$ 210 mil"),
                ),
            ),
            QuestionSpec(
                "financiado", "Haverá financiamento bancário (para isenção de IOF)?", "yes_no"
            ),
        ),
        evaluate=_eval_veiculo_pcd,
    ),
    FlowSpec(
        flow_id="cnh_social",
        category_id="educ_cid",
        button_label="CNH Social",
        title="CNH Social (Critério Federal + Detran UF)",
        web_slug="cnh-social",
        commands=("/cnh", "/cnhsocial"),
        questions=(
            QuestionSpec(
                "idade",
                "Qual a idade do candidato (0 a 120)?",
                "int",
                options=(("18", "18 anos"), ("25", "25 anos")),
                min_int=0,
                max_int=120,
            ),
            QuestionSpec(
                "renda",
                "Qual a renda familiar bruta mensal total em R$?",
                "decimal",
                options=(("800", "R$ 800"), ("1621", "1 SM (R$ 1.621)"), ("3242", "2 SM")),
            ),
            QuestionSpec(
                "membros",
                "Quantas pessoas moram na família (1 a 30)?",
                "int",
                options=(("2", "2 pessoas"), ("3", "3 pessoas"), ("4", "4 pessoas")),
                min_int=1,
                max_int=30,
            ),
            QuestionSpec("cadunico", "Possui CadÚnico inscrito e atualizado?", "yes_no"),
            QuestionSpec(
                "edital",
                "O Detran do seu estado está com edital da CNH Social aberto agora?",
                "yes_no",
            ),
        ),
        evaluate=_eval_cnh_social,
    ),
    FlowSpec(
        flow_id="seguro_defeso",
        category_id="educ_cid",
        button_label="Seguro-Defeso",
        title="Seguro-Defeso (Pescador Artesanal)",
        web_slug="seguro-defeso",
        commands=("/defeso", "/segurodefeso"),
        questions=(
            QuestionSpec(
                "rgp_meses",
                "Há quantos meses tem Registro Geral da Atividade Pesqueira (RGP) homologado?",
                "int",
                options=(("12", "12+ meses"), ("6", "6 meses")),
                min_int=0,
                max_int=600,
            ),
            QuestionSpec(
                "vendas_meses",
                "Em quantos dos últimos 12 meses comprovou venda/contribuição (GPS)?",
                "int",
                options=(("6", "6+ meses"), ("2", "2 meses")),
                min_int=0,
                max_int=12,
            ),
            QuestionSpec(
                "cadunico_reap",
                "CadÚnico, biometria e REAP estão regulares no município?",
                "yes_no",
            ),
            QuestionSpec(
                "duracao",
                "Quantos meses dura o defeso na sua bacia/espécie (1 a 12)?",
                "int",
                options=(("3", "3 meses"), ("4", "4 meses"), ("5", "5 meses")),
                min_int=1,
                max_int=12,
            ),
        ),
        evaluate=_eval_seguro_defeso,
    ),
    FlowSpec(
        flow_id="transito_ctb",
        category_id="consumidor",
        button_label="Multas & CNH (CTB)",
        title="Multas, Pontos CNH & SNE 40% (CTB)",
        web_slug="transito-ctb",
        commands=("/ctb", "/transito", "/multa"),
        questions=(
            QuestionSpec(
                "gravidade",
                "Qual a gravidade da infração de trânsito?",
                "choice",
                options=(
                    ("leve", "Leve (3 pts)"),
                    ("media", "Média (4 pts)"),
                    ("grave", "Grave (5 pts)"),
                    ("gravissima", "Gravíssima (7 pts)"),
                ),
            ),
            QuestionSpec(
                "pontos_12m",
                "Quantos pontos acumulados já tem nos últimos 12 meses (antes desta multa)?",
                "int",
                options=(("0", "0 pts"), ("12", "12 pts"), ("25", "25 pts"), ("35", "35 pts")),
                min_int=0,
                max_int=200,
            ),
            QuestionSpec(
                "perfil",
                "Qual o perfil da sua habilitação?",
                "choice",
                options=(
                    ("padrao", "CNH Comum"),
                    ("ear", "EAR (Profissional)"),
                    ("ppd", "PPD (Provisória)"),
                ),
            ),
            QuestionSpec(
                "sem_outras",
                "Não teve nenhuma outra infração nos últimos 12 meses (para art. 267)?",
                "yes_no",
            ),
            QuestionSpec(
                "na_atrasada",
                "A Notificação de Autuação (NA) foi expedida após 30 dias da infração?",
                "yes_no",
            ),
        ),
        evaluate=_eval_transito_ctb,
    ),
    FlowSpec(
        flow_id="prioridades",
        category_id="educ_cid",
        button_label="Prioridades & Meia",
        title="Atendimento Prioritário & Meia-Entrada (PAPI)",
        web_slug="prioridades-meia-entrada",
        commands=("/prioridades", "/meiaentrada"),
        questions=(
            QuestionSpec(
                "idade",
                "Qual a idade da pessoa (0 a 120)?",
                "int",
                options=(("22", "22 anos"), ("65", "65 anos (60+)"), ("82", "82 anos (80+)")),
                min_int=0,
                max_int=120,
            ),
            QuestionSpec(
                "perfil",
                "Enquadra-se em alguma condição especial adicional?",
                "choice",
                options=(
                    ("nenhum", "Nenhuma outra"),
                    ("pcd_tea", "PcD / TEA"),
                    ("gestante_lactante", "Gestante / Lactante"),
                    ("doador_sangue", "Doador (<120 dias)"),
                    ("doenca_grave", "Doença grave 7.713"),
                ),
            ),
            QuestionSpec(
                "meia_doc",
                "Possui Carteira de Estudante (CIE) ou ID Jovem / CadÚnico?",
                "yes_no",
            ),
            QuestionSpec(
                "ingresso",
                "Qual o valor do ingresso inteiro para simular meia-entrada (em R$)?",
                "decimal",
                options=(("60", "R$ 60"), ("120", "R$ 120")),
            ),
        ),
        evaluate=_eval_prioridades,
    ),
)
