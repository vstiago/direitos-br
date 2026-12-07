"""Regras determinísticas de Pensão Alimentícia (Execução CPC 528, Reajuste e Súmulas STJ)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_JUSTICA,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.justica.models import (
    JusticaStatus,
    PensaoAlimenticiaInput,
    PensaoAlimenticiaResult,
)
from direitos_br.domains.justica.params import JusticaParams

_URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm"
_URL_CC = "https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm"
_URL_SUMULAS_STJ = (
    "https://scon.stj.jus.br/SCON/pesquisar.jsp?b=SUMU&"
    "livre=%40num%3D%22309%22+ou+%40num%3D%22358%22+ou+%40num%3D%22621%22"
)


def evaluate_pensao_alimenticia(
    inp: PensaoAlimenticiaInput,
    params: JusticaParams,
) -> PensaoAlimenticiaResult:
    """Avalia rito de execução (CPC 528/529), reajuste, maioridade (Súmula 358) e revisão."""
    pa = params.pensao_alimenticia
    parcela = quantize_brl(inp.valor_parcela_mensal)
    ganhos_liq = quantize_brl(inp.ganhos_liquidos_alimentante)

    teto_folha = quantize_brl(
        (ganhos_liq * pa.limite_desconto_folha_pct_ganhos_liquidos) / Decimal("100.00")
    )
    margem_atrasados = max(Decimal("0.00"), quantize_brl(teto_folha - parcela))

    # Reajuste anual (calculado em qualquer cenário quando aplicável)
    if inp.base_reajuste == "salario_minimo":
        valor_anterior_sm = quantize_brl(
            (pa.salario_minimo_anterior * inp.percentual_salario_minimo) / Decimal("100.00")
        )
        valor_reajustado = quantize_brl(
            (pa.salario_minimo * inp.percentual_salario_minimo) / Decimal("100.00")
        )
        base_anterior_dif = parcela if parcela > Decimal("0.00") else valor_anterior_sm
    else:
        valor_reajustado = quantize_brl(
            (parcela * (Decimal("100.00") + inp.indice_reajuste_pct)) / Decimal("100.00")
        )
        base_anterior_dif = parcela
    diferenca_reajuste = quantize_brl(valor_reajustado - base_anterior_dif)

    # Execução em atraso (divisão entre rito da prisão 3 meses e penhora)
    parcelas_prisao = 0
    parcelas_penhora = 0
    valor_prisao = Decimal("0.00")
    valor_penhora = Decimal("0.00")
    valor_total_atraso = Decimal("0.00")
    rito_prisao_aplicavel = False
    exoneracao_proibida = inp.idade_alimentando >= pa.idade_maioridade_civil

    direitos: list[str] = []
    ressalvas: list[str] = []
    prazos: list[StatutoryDeadline] = []
    passos: list[ActionStep] = []

    if inp.cenario == "execucao_atraso":
        parcelas_prisao = min(inp.parcelas_atrasadas_total, pa.max_parcelas_anteriores_rito_prisao)
        parcelas_penhora = max(
            0, inp.parcelas_atrasadas_total - pa.max_parcelas_anteriores_rito_prisao
        )
        valor_prisao = quantize_brl(parcela * Decimal(parcelas_prisao))
        valor_penhora = quantize_brl(parcela * Decimal(parcelas_penhora))
        valor_total_atraso = quantize_brl(valor_prisao + valor_penhora)
        rito_prisao_aplicavel = (
            inp.possui_titulo_judicial_ou_acordo_homologado and parcelas_prisao > 0
        )

        prazos.extend(
            [
                StatutoryDeadline(
                    descricao=(
                        "Prazo para o devedor pagar, provar quitação ou justificar "
                        "impossibilidade absoluta"
                    ),
                    prazo_quantidade=pa.prazo_pagamento_ou_justificativa_dias,
                    unidade="dias_corridos",
                    base_legal="CPC, art. 528, caput e §§ 1º-3º (protesto + prisão de 1 a 3 meses)",
                ),
                StatutoryDeadline(
                    descricao=(
                        "Prescrição das prestações alimentícias vencidas (não corre contra "
                        "absolutamente incapaz < 16 anos)"
                    ),
                    prazo_quantidade=pa.prescricao_parcelas_vencidas_anos,
                    unidade="anos",
                    base_legal="Código Civil, art. 206, § 2º e art. 198, I",
                ),
            ]
        )

        if not inp.possui_titulo_judicial_ou_acordo_homologado:
            status = JusticaStatus.ATENCAO_PROCEDIMENTO
            direitos.append(
                "Sem decisão judicial ou acordo homologado prévio, é necessário primeiro ajuizar "
                "Ação de Alimentos (com pedido liminar de alimentos provisórios — Lei 5.478/68)."
            )
            ressalvas.append(
                "Acordo apenas verbal não autoriza cumprimento de sentença nem prisão civil no "
                "art. 528 do CPC."
            )
            passos.append(
                ActionStep(
                    ordem=1,
                    canal="DPE / Vara de Família",
                    acao=(
                        "Ingressar com Ação de Alimentos para constituir título judicial exequível."
                    ),
                    documentos_sugeridos=["Certidão do alimentando", "Despesas mensais e renda"],
                )
            )
            resumo = (
                "Atenção procedimental: acordo informal não permite executar sob o rito da prisão "
                "(CPC art. 528). É necessário fixar alimentos judicialmente."
            )
        elif inp.parcelas_atrasadas_total == 0:
            status = JusticaStatus.NAO_APLICAVEL
            direitos.append(
                "Não há parcelas em atraso declaradas para execução imediata; mantenha "
                "comprovantes."
            )
            resumo = "Nenhuma parcela em atraso informada para execução."
        else:
            status = (
                JusticaStatus.ELEGIVEL_COM_RESSALVAS
                if parcelas_penhora > 0
                else JusticaStatus.DIREITO_CONFIGURADO
            )
            direitos.append(
                f"Rito da prisão civil e protesto (CPC art. 528 § 7º + Súmula 309 STJ): abrange as "
                f"{parcelas_prisao} prestação(ões) mais recente(s) ({format_brl(valor_prisao)}) "
                f"mais as que vencerem no curso (prisão de {pa.prisao_civil_min_meses} a "
                f"{pa.prisao_civil_max_meses} meses em regime fechado + protesto)."
            )
            if parcelas_penhora > 0:
                direitos.append(
                    f"Rito patrimonial / penhora (CPC art. 528 § 8º e art. 523): as "
                    f"{parcelas_penhora} parcela(s) mais antiga(s) ({format_brl(valor_penhora)}) "
                    "devem ser cobradas separadamente com multa 10% + honorários 10% (SISBAJUD, "
                    "RENAJUD e penhora de bens/salário pelo art. 833, § 2º)."
                )
            if ganhos_liq > Decimal("0.00"):
                direitos.append(
                    f"Desconto em folha de parcelas vincendas + atrasadas (CPC art. 529, § 3º): "
                    f"teto total de {format_brl(teto_folha)}/mês (50% dos ganhos líquidos), "
                    f"deixando até {format_brl(margem_atrasados)}/mês para abater atrasados."
                )
            ressalvas.append(
                "Valores principais calculados sem juros legais (1% a.m.) e correção monetária "
                "(IPCA/INPC), que incidem sobre cada parcela desde o vencimento no cálculo."
            )
            ressalvas.append(
                "Conforme a Súmula 309 STJ / art. 528 § 7º, pagar integralmente apenas parte das 3 "
                "últimas não quita as que vencerem no curso do processo."
            )
            passos.extend(
                [
                    ActionStep(
                        ordem=1,
                        canal="Vara de Família (via DPE ou Advogado)",
                        acao=(
                            f"Protocolar cumprimento de sentença pelo art. 528 (prisão/protesto) "
                            f"para as últimas {parcelas_prisao} parcela(s)"
                            + (
                                f" e pedido separado pelo rito de penhora (art. 528 § 8º) para "
                                f"as {parcelas_penhora} parcela(s) anteriores."
                                if parcelas_penhora > 0
                                else "."
                            )
                        ),
                        documentos_sugeridos=[
                            "Cópia da sentença ou acordo homologado",
                            "Planilha discriminada mês a mês + extratos bancários dos pagamentos",
                        ],
                    )
                ]
            )
            penhora_suffix = (
                f" e {parcelas_penhora} no rito patrimonial/penhora ({format_brl(valor_penhora)})."
                if parcelas_penhora > 0
                else "."
            )
            resumo = (
                f"Atraso de {inp.parcelas_atrasadas_total} parcela(s) "
                f"({format_brl(valor_total_atraso)} principal): {parcelas_prisao} no rito de "
                f"prisão/protesto ({format_brl(valor_prisao)})" + penhora_suffix
            )
    elif inp.cenario == "reajuste_anual":
        status = JusticaStatus.DIREITO_CONFIGURADO
        prazos.append(
            StatutoryDeadline(
                descricao="Cobrança de diferenças retroativas de reajuste não pago em até 2 anos",
                prazo_quantidade=pa.prescricao_parcelas_vencidas_anos,
                unidade="anos",
                base_legal="Código Civil, art. 206, § 2º e art. 198, I",
            )
        )
        if inp.base_reajuste == "salario_minimo":
            direitos.append(
                f"Quando vinculada a {inp.percentual_salario_minimo}% do salário mínimo, a pensão "
                f"passa para {format_brl(valor_reajustado)}/mês com SM de "
                f"{format_brl(pa.salario_minimo)} (diferença de {format_brl(diferenca_reajuste)})."
            )
        else:
            direitos.append(
                f"Aplicado reajuste de {inp.indice_reajuste_pct}% sobre {format_brl(parcela)}, o "
                f"novo valor mensal é {format_brl(valor_reajustado)} "
                f"(acréscimo de {format_brl(diferenca_reajuste)})."
            )
        ressalvas.append(
            "O reajuste anual segue estritamente o indexador fixado na sentença/acordo (salário "
            "mínimo, INPC/IPCA ou percentual do salário líquido do alimentante)."
        )
        passos.append(
            ActionStep(
                ordem=1,
                canal="Notificação formal / Ofício ao empregador (desconto em folha)",
                acao=(
                    "Comunicar formalmente o novo valor ao pagador ou requerer ofício ao "
                    "RH/INSS nos próprios autos; diferenças não pagas podem ser executadas."
                ),
                documentos_sugeridos=["Sentença/acordo com cláusula de reajuste", "Comprovantes"],
            )
        )
        resumo = (
            f"Valor reajustado da pensão: {format_brl(valor_reajustado)}/mês "
            f"(variação mensal de {format_brl(diferenca_reajuste)})."
        )
    elif inp.cenario == "maioridade_exoneracao":
        if exoneracao_proibida:
            if (
                inp.alimentando_tem_renda_propria_suficiente
                and not inp.alimentando_estudante_tecnico_ou_superior
            ):
                status = JusticaStatus.ELEGIVEL_COM_RESSALVAS
            else:
                status = JusticaStatus.ATENCAO_PROCEDIMENTO
            direitos.append(
                "Súmula 358 do STJ: o atingimento da maioridade civil (18 anos) NÃO autoriza a "
                "interrupção automática do pagamento da pensão alimentícia; é obrigatória decisão "
                "judicial prévia com contraditório."
            )
            direitos.append(
                "Interromper o pagamento por conta própria após os 18 anos configura "
                "inadimplemento executável judicialmente (podendo gerar protesto e penhora)."
            )
            if inp.alimentando_estudante_tecnico_ou_superior:
                direitos.append(
                    "Jurisprudência consolidada do STJ estende a obrigação alimentar quando o "
                    "filho maior comprova matrícula e necessidade em curso técnico ou "
                    "universitário (em regra até a conclusão da graduação ou cerca de 24 anos)."
                )
            ressalvas.append(
                "Súmula 621 do STJ: eventual sentença de exoneração retroage à data da citação, "
                "vedada a devolução (irrepetibilidade) ou compensação das parcelas já pagas."
            )
            passos.append(
                ActionStep(
                    ordem=1,
                    canal="Vara de Família (Ação de Exoneração ou nos próprios autos)",
                    acao=(
                        "O alimentante deve continuar pagando até decisão judicial ou acordo "
                        "homologado e pleitear a exoneração mediante contraditório; o alimentando "
                        "estudante deve juntar comprovante de matrícula e despesas."
                    ),
                    documentos_sugeridos=[
                        "Comprovante de matrícula escolar/universitária (se estudante)",
                        "Comprovantes de renda própria ou mudança fática",
                    ],
                )
            )
            resumo = (
                f"Alimentando com {inp.idade_alimentando} anos (>= 18): cancelamento automático é "
                "PROIBIDO pela Súmula 358 do STJ — exige decisão judicial com contraditório."
            )
        else:
            status = JusticaStatus.DIREITO_CONFIGURADO
            direitos.append(
                f"Alimentando menor de {pa.idade_maioridade_civil} anos "
                f"({inp.idade_alimentando} anos): presume-se necessidade alimentar "
                "(CC arts. 1.694-1.696)."
            )
            resumo = (
                f"Menor de 18 anos ({inp.idade_alimentando} anos): obrigação alimentar mantida com "
                "presunção legal de necessidade."
            )
    else:  # revisao_valor
        status = JusticaStatus.ELEGIVEL_COM_RESSALVAS
        direitos.extend(
            [
                "Binômio necessidade x possibilidade (CC art. 1.694, § 1º): a lei NÃO fixa teto ou "
                "percentual obrigatório de '30% do salário mínimo' — o juiz pondera as despesas do "
                "alimentando e a capacidade econômica real de quem paga.",
                "Ação Revisional de Alimentos (CC art. 1.699): cabível a qualquer tempo para "
                "aumentar ou reduzir quando houver mudança comprovada na situação financeira.",
                "Súmula 621 do STJ: os efeitos da sentença revisional retroagem à citação, "
                "vedada a compensação ou devolução de valores já pagos.",
            ]
        )
        if ganhos_liq > Decimal("0.00"):
            direitos.append(
                f"Limite máximo de desconto direto em folha para alimentos + atrasados parcelados "
                f"(CPC art. 529, § 3º): 50% dos ganhos líquidos = {format_brl(teto_folha)}/mês."
            )
        ressalvas.append(
            "Desemprego ou redução salarial não autoriza redução unilateral: é necessário requerer "
            "revisional com pedido de tutela de urgência ou acordo homologado em juízo."
        )
        passos.append(
            ActionStep(
                ordem=1,
                canal="Vara de Família / CEJUSC / DPE",
                acao=(
                    "Reunir planilha atualizada de necessidades do alimentando e provas da "
                    "capacidade do alimentante para revisão ou homologação de acordo."
                ),
                documentos_sugeridos=[
                    "Comprovantes de renda/despesas atuais",
                    "Sentença ou acordo anterior",
                ],
            )
        )
        resumo = (
            "Revisão segue o binômio necessidade x possibilidade (CC art. 1.699; não existe regra "
            "legal fixa de 30%), com efeitos retroativos à citação pela Súmula 621 do STJ."
        )

    citacoes = [
        LegalCitation(
            norma="CPC (Lei nº 13.105/2015)",
            dispositivo="Arts. 523, 528 (§§ 1º-8º), 529 (§ 3º) e 833 (§ 2º)",
            url_oficial=_URL_CPC,
            resumo=(
                "Define cumprimento de alimentos sob prisão/protesto (3 parcelas), rito de penhora "
                "e desconto em folha até o teto de 50% dos ganhos líquidos."
            ),
        ),
        LegalCitation(
            norma="Súmulas 309, 358 e 621 do STJ / Código Civil",
            dispositivo="CC arts. 198, 206 § 2º, 1.694 e 1.699; Súmulas 309, 358 e 621 STJ",
            url_oficial=_URL_SUMULAS_STJ,
            resumo=(
                "Prisão pelas 3 últimas prestações (309), exigência de decisão judicial na "
                "maioridade (358) e retroatividade à citação sem repetibilidade (621)."
            ),
        ),
    ]

    return PensaoAlimenticiaResult(
        versao_parametros=params.meta.version,
        status=status,
        cenario=inp.cenario,
        rito_prisao_aplicavel=rito_prisao_aplicavel,
        parcelas_rito_prisao=parcelas_prisao,
        parcelas_rito_penhora=parcelas_penhora,
        valor_principal_rito_prisao=valor_prisao,
        valor_principal_rito_penhora=valor_penhora,
        valor_total_principal_atraso=valor_total_atraso,
        valor_parcela_reajustada=valor_reajustado,
        diferenca_reajuste_mensal=diferenca_reajuste,
        teto_desconto_folha_mensal=teto_folha,
        margem_adicional_atrasados_folha=margem_atrasados,
        exoneracao_automatica_proibida=exoneracao_proibida,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=passos,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_JUSTICA,
    )


__all__ = ["evaluate_pensao_alimenticia"]
