"""Regras determinísticas de energia elétrica (REN ANEEL nº 1.000/2021 e PRODIST Mód. 8 v14)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import quantize_brl
from direitos_br.domains.consumidor.models import (
    AneelEnergiaInput,
    AneelEnergiaResult,
    AneelTarifaBrancaCenario,
    AneelTarifaBrancaInput,
    AneelTarifaBrancaResult,
    ConsumidorStatus,
    ProdistCompensacaoInput,
    ProdistCompensacaoResult,
)
from direitos_br.domains.consumidor.params import ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_ANEEL_REN1000 = "https://www2.aneel.gov.br/cedoc/ren20211000.html"
_URL_ANEEL_OUVIDORIA = "https://www.gov.br/aneel/pt-br/canais_atendimento/ouvidoria"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"

_ZERO = Decimal("0.00")
# Proxy explícita e aproximada (não normativa) usada apenas quando fatura_media_brl é o único dado.
_APROX_FIO_B_FATURA_RATIO = Decimal("0.30")


def _aneel_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Atendimento da Distribuidora (SAC / Portal / PID)",
            acao=(
                "Protocolar a ocorrência na distribuidora informando data/hora aproximada do "
                "evento e os equipamentos ou períodos afetados (sem enviar dados sensíveis)."
            ),
            documentos_sugeridos=[
                "Número de protocolo",
                "Fotos, laudos e até 2 orçamentos (se PID em oficina não credenciada)",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="Ouvidoria da Distribuidora e Ouvidoria ANEEL (167)",
            acao=(
                "Recorrer à Ouvidoria da distribuidora e registrar demanda na ANEEL (167) caso "
                "haja negativa imotivada ou estouro de prazo."
            ),
            documentos_sugeridos=[
                "Protocolo do pedido inicial",
                "Resposta formal da distribuidora",
            ],
            url_oficial=_URL_ANEEL_OUVIDORIA,
        ),
        ActionStep(
            ordem=3,
            canal="Consumidor.gov.br / Procon / Juizado Especial Cível",
            acao="Acionar vias de defesa do consumidor ou JEC para ressarcimento ou danos extras.",
            documentos_sugeridos=["Faturas, notas fiscais e comprovantes de reparo"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
    ]


def _resolve_eusdb(
    inp: ProdistCompensacaoInput,
    ressalvas: list[str],
) -> tuple[
    Literal["direto", "calculado_kwh", "calculado_a4", "estimativa_fatura", "indisponivel"],
    Decimal | None,
    bool,
]:
    if inp.eusdb_medio_brl is not None:
        return "direto", quantize_brl(inp.eusdb_medio_brl), False
    if inp.demanda_contratada_kw is not None and inp.tusd_fio_b_kw is not None:
        energia_fio_b = (
            inp.consumo_medio_kwh * inp.tusd_fio_b_kwh
            if inp.consumo_medio_kwh is not None and inp.tusd_fio_b_kwh is not None
            else _ZERO
        )
        demanda_fio_b = inp.demanda_contratada_kw * inp.tusd_fio_b_kw
        return "calculado_a4", quantize_brl(demanda_fio_b + energia_fio_b), False
    if inp.consumo_medio_kwh is not None and inp.tusd_fio_b_kwh is not None:
        return "calculado_kwh", quantize_brl(inp.consumo_medio_kwh * inp.tusd_fio_b_kwh), False
    if inp.fatura_media_brl is not None:
        ressalvas.append(
            "Estimativa aproximada de EUSDBmédio (30% da fatura média como proxy não normativa "
            "de TUSD Fio B); informe o EUSDB ou TUSD Fio B real da fatura para cálculo preciso."
        )
        return (
            "estimativa_fatura",
            quantize_brl(inp.fatura_media_brl * _APROX_FIO_B_FATURA_RATIO),
            True,
        )
    ressalvas.append(
        "EUSDBmédio indisponível: informe eusdb_medio_brl, consumo_medio_kwh + tusd_fio_b_kwh "
        "(ou demanda/consumo A4) ou fatura_media_brl para calcular valores em R$."
    )
    return "indisponivel", None, False


def _zero_prodist_result(
    inp: ProdistCompensacaoInput,
    *,
    modo: Literal["direto", "calculado_kwh", "calculado_a4", "estimativa_fatura", "indisponivel"],
    eusdb: Decimal | None,
    aproximado: bool,
    expurgado: bool,
    ressalvas: list[str],
    compensacao_dise_brl: Decimal | None = _ZERO,
) -> ProdistCompensacaoResult:
    return ProdistCompensacaoResult(
        modo_eusdb=modo,
        eusdb_aproximado=aproximado,
        eusdb_medio_utilizado_brl=eusdb,
        janela=inp.janela,
        grupo_tensao=inp.grupo_tensao,
        compensacao_dic_brl=_ZERO,
        compensacao_fic_brl=_ZERO,
        compensacao_dmic_brl=_ZERO,
        indicador_vencedor_janela="nenhum",
        maior_indicador_janela_brl=_ZERO,
        ja_compensado_descontado_brl=_ZERO,
        compensacao_janela_liquida_brl=_ZERO,
        compensacao_dicri_brl=_ZERO,
        compensacao_dise_brl=compensacao_dise_brl,
        teto_18x_eusdb_brl=None,
        total_compensacao_estimada_brl=_ZERO,
        abaixo_piso_minimo=False,
        teto_18x_atingido=False,
        expurgado=expurgado,
        ressalvas=ressalvas,
    )


def calculate_prodist_compensation(
    inp: ProdistCompensacaoInput,
    params: ConsumidorParams,
    *,
    zona: Literal["urbana", "rural"] = "urbana",
    origem_externa_distribuicao: bool = False,
    reference_date: date | None = None,
) -> ProdistCompensacaoResult:
    """Calcula compensações DIC/FIC/DMIC/DICRI/DISE conforme PRODIST Módulo 8 v14."""
    aneel = params.aneel
    prodist = aneel.prodist
    ressalvas: list[str] = []

    if inp.tsee_consumo_ate_80kwh:
        ressalvas.append(
            "Unidade TSEE <= 80 kWh: critério de base do EUSDBmédio (pré-subsídio CDE vs. "
            "valor faturado) pendente de conferência literal no PDF oficial PRODIST Módulo 8 v14."
        )

    modo, eusdb, eusdb_aproximado = _resolve_eusdb(inp, ressalvas)
    if eusdb is None:
        limite_emerg_pre = Decimal(
            aneel.emergencia_compensacao_urbana_horas
            if zona == "urbana"
            else aneel.emergencia_compensacao_rural_horas
        )
        dise_at_no_eusdb = False
        if inp.grupo_tensao == "at" and prodist.kei_dise_at is None:
            for ev in inp.eventos:
                if (
                    ev.situacao_emergencia
                    and not origem_externa_distribuicao
                    and not ev.expurgo_item_178_180a
                    and ev.duracao_horas > limite_emerg_pre
                ):
                    ev_d = ev.data_evento if ev.data_evento is not None else reference_date
                    if ev_d is None or ev_d >= prodist.dise_efeitos_retroativos_inicio:
                        dise_at_no_eusdb = True
                        break
        if dise_at_no_eusdb:
            ressalvas.append(
                "DISE em Alta Tensão (AT): coeficiente kei_dise_at (Eq. 52) pendente de "
                "conferência literal no PDF PRODIST Módulo 8 v14 — valor monetário omitido (None)."
            )
        return _zero_prodist_result(
            inp,
            modo=modo,
            eusdb=None,
            aproximado=eusdb_aproximado,
            expurgado=origem_externa_distribuicao or inp.expurgo_item_178_180a,
            ressalvas=ressalvas,
            compensacao_dise_brl=None if dise_at_no_eusdb else _ZERO,
        )

    if inp.janela == "mensal":
        divisor_t = prodist.horas_mes_referencia
    elif inp.janela == "trimestral":
        divisor_t = prodist.horas_trimestre
    else:
        divisor_t = prodist.horas_ano
    if divisor_t <= 0:
        raise ValueError("Divisor de janela PRODIST deve ser estritamente positivo.")

    if inp.grupo_tensao == "bt":
        kei_normal = prodist.kei_normal_bt
        kei_dise: int | None = prodist.kei_dise_bt
    elif inp.grupo_tensao == "mt":
        kei_normal = prodist.kei_normal_mt
        kei_dise = prodist.kei_dise_mt
    else:
        kei_normal = prodist.kei_normal_at
        kei_dise = prodist.kei_dise_at

    divisor_mes = Decimal(prodist.horas_mes_referencia)
    if divisor_mes <= _ZERO:
        raise ValueError("Divisor mensal PRODIST deve ser estritamente positivo.")

    expurgo_janela = origem_externa_distribuicao or inp.expurgo_item_178_180a
    if expurgo_janela:
        ressalvas.append(
            "Janela DIC/FIC/DMIC zerada por expurgo (itens 178/180-A PRODIST Mód. 8 v14 — "
            "redação literal pendente no PDF oficial); eventos DISE de emergência seguem regra "
            "própria salvo expurgo externo/individual."
        )

    comp_dic = _ZERO
    comp_fic = _ZERO
    comp_dmic = _ZERO
    window_sub_cent = False

    if not expurgo_janela:
        if (
            inp.dic_limite_horas is not None
            and inp.dic_limite_horas > _ZERO
            and inp.dic_apurado_horas > inp.dic_limite_horas
        ):
            raw_dic = (inp.dic_apurado_horas * eusdb * Decimal(kei_normal)) / Decimal(divisor_t)
            comp_dic = quantize_brl(raw_dic)
            if raw_dic > _ZERO and comp_dic == _ZERO:
                window_sub_cent = True
        if (
            inp.dmic_limite_horas is not None
            and inp.dmic_limite_horas > _ZERO
            and inp.dmic_apurado_horas > inp.dmic_limite_horas
        ):
            raw_dmic = (inp.dmic_apurado_horas * eusdb * Decimal(kei_normal)) / Decimal(divisor_t)
            comp_dmic = quantize_brl(raw_dmic)
            if raw_dmic > _ZERO and comp_dmic == _ZERO:
                window_sub_cent = True
        if (
            inp.fic_apurado is not None
            and inp.fic_limite is not None
            and inp.fic_limite > 0
            and inp.fic_apurado > inp.fic_limite
        ):
            if inp.dic_limite_horas is None or inp.dic_limite_horas <= _ZERO:
                ressalvas.append(
                    "Violação de FIC informada sem dic_limite_horas: a fórmula dimensional "
                    "(FICv / FICp) * (DICp / T) * EUSDBmédio * kei exige DICp positivo."
                )
            else:
                raw_fic = (
                    Decimal(inp.fic_apurado) * inp.dic_limite_horas * eusdb * Decimal(kei_normal)
                ) / (Decimal(inp.fic_limite) * Decimal(divisor_t))
                comp_fic = quantize_brl(raw_fic)
                if raw_fic > _ZERO and comp_fic == _ZERO:
                    window_sub_cent = True

    vencedor: Literal["dic", "fic", "dmic", "nenhum"] = "nenhum"
    maior = _ZERO
    candidatos: tuple[tuple[Literal["dic", "fic", "dmic"], Decimal], ...] = (
        ("dic", comp_dic),
        ("fic", comp_fic),
        ("dmic", comp_dmic),
    )
    for ind, val in candidatos:
        if val > maior:
            maior = val
            vencedor = ind

    teto_18x = quantize_brl(eusdb * Decimal(prodist.teto_multiplicador_eusdb))
    teto_atingido = maior > teto_18x
    maior_limitado = teto_18x if teto_atingido else maior

    janela_liquida = max(_ZERO, quantize_brl(maior_limitado - inp.ja_compensado_na_janela_brl))
    descontado = quantize_brl(maior_limitado - janela_liquida)

    comp_dicri = _ZERO
    comp_dise: Decimal | None = _ZERO
    saw_dicri_event = False
    saw_dise_event = False
    dise_pre_vigencia = False
    dise_at_blocked = False
    dise_missing_date = False
    dise_boundary_dec31 = False
    limite_emerg = Decimal(
        aneel.emergencia_compensacao_urbana_horas
        if zona == "urbana"
        else aneel.emergencia_compensacao_rural_horas
    )

    event_sub_cent = False
    for ev in inp.eventos:
        if (
            ev.dia_critico
            and not expurgo_janela
            and not ev.expurgo_item_178_180a
            and ev.dicri_limite_horas is not None
            and ev.dicri_limite_horas > _ZERO
            and ev.duracao_horas > ev.dicri_limite_horas
        ):
            saw_dicri_event = True
            raw_dicri = (ev.duracao_horas * eusdb * Decimal(kei_normal)) / divisor_mes
            ev_dicri = quantize_brl(raw_dicri)
            if raw_dicri > _ZERO and ev_dicri == _ZERO:
                event_sub_cent = True
            comp_dicri = quantize_brl(comp_dicri + ev_dicri)
        if (
            ev.situacao_emergencia
            and not origem_externa_distribuicao
            and not ev.expurgo_item_178_180a
            and ev.duracao_horas > limite_emerg
        ):
            if ev.data_evento is None:
                dise_missing_date = True
            ev_date = ev.data_evento if ev.data_evento is not None else reference_date
            if ev_date is not None and ev_date < prodist.dise_efeitos_retroativos_inicio:
                dise_pre_vigencia = True
                continue
            if ev_date == prodist.dise_efeitos_retroativos_inicio:
                dise_boundary_dec31 = True
            if kei_dise is None:
                dise_at_blocked = True
                comp_dise = None
                continue
            saw_dise_event = True
            if comp_dise is not None:
                raw_dise = (ev.duracao_horas * eusdb * Decimal(kei_dise)) / divisor_mes
                ev_dise = quantize_brl(raw_dise)
                if raw_dise > _ZERO and ev_dise == _ZERO:
                    event_sub_cent = True
                comp_dise = quantize_brl(comp_dise + ev_dise)

    if saw_dicri_event:
        ressalvas.append(
            "DICRI apurado independentemente de max(DIC, FIC, DMIC) com kei_normal e valor cheio "
            "provisório; conferência literal de kei_dicri e Iv vs. Iv - Ip pendente no PDF v14."
        )
    if dise_missing_date:
        ressalvas.append(
            "Evento DISE sem data_evento informada: informe data_evento (YYYY-MM-DD) para "
            "confirmar enquadramento na vigência da REN ANEEL nº 1.137/2025."
        )
    if dise_boundary_dec31:
        ressalvas.append(
            "Evento DISE na fronteira 31/12/2025: o FAQ da REN ANEEL nº 1.137/2025 registra "
            "efeitos retroativos em 31/12/2025 (item 3.1) e eventos abrangidos em 01/01/2026 "
            "(item 3.3); validar enquadramento exato na fatura/ANEEL."
        )
    if dise_pre_vigencia:
        ressalvas.append(
            "Evento DISE anterior a 31/12/2025 não monetizado: FAQ REN ANEEL nº 1.137/2025 "
            "distingue marco de 2 meses (30/12/2025), efeitos retroativos (31/12/2025, item 3.1) "
            "e eventos abrangidos (01/01/2026, item 3.3)."
        )
    if dise_at_blocked:
        ressalvas.append(
            "DISE em Alta Tensão (AT): coeficiente kei_dise_at (Eq. 52) pendente de conferência "
            "literal no PDF PRODIST Módulo 8 v14 — valor monetário omitido (None)."
        )
    if saw_dise_event:
        ressalvas.append(
            "DISE (REN ANEEL nº 1.137/2025) apurado independentemente de max(DIC, FIC, DMIC); "
            "nuance de vigência (30/12 vs. 31/12/2025 vs. 01/01/2026) e Eq. 52 (T e Iv vs. "
            "Iv - Ip) pendentes de conferência literal no PDF v14."
        )

    total = quantize_brl(janela_liquida + comp_dicri + (comp_dise or _ZERO))
    if not teto_atingido and total > teto_18x:
        ressalvas.append(
            "Total combinado com DICRI/DISE supera 18x EUSDBmédio; escopo exato do teto "
            "(item 227) sobre eventos independentes pendente de conferência literal no PDF v14."
        )

    abaixo_piso = False
    if comp_dise is not None:
        sub_cent_only = total == _ZERO and (
            (window_sub_cent and inp.ja_compensado_na_janela_brl == _ZERO) or event_sub_cent
        )
        if (_ZERO < total < prodist.valor_minimo_compensacao) or sub_cent_only:
            abaixo_piso = True
            total = _ZERO
            ressalvas.append(
                f"Valor apurado abaixo do piso mínimo de referência "
                f"(R$ {prodist.valor_minimo_compensacao}, pendente de conferência literal no PDF "
                "PRODIST Módulo 8 v14)."
            )

    return ProdistCompensacaoResult(
        modo_eusdb=modo,
        eusdb_aproximado=eusdb_aproximado,
        eusdb_medio_utilizado_brl=eusdb,
        janela=inp.janela,
        grupo_tensao=inp.grupo_tensao,
        compensacao_dic_brl=comp_dic,
        compensacao_fic_brl=comp_fic,
        compensacao_dmic_brl=comp_dmic,
        indicador_vencedor_janela=vencedor,
        maior_indicador_janela_brl=maior,
        ja_compensado_descontado_brl=descontado,
        compensacao_janela_liquida_brl=janela_liquida,
        compensacao_dicri_brl=comp_dicri,
        compensacao_dise_brl=comp_dise,
        teto_18x_eusdb_brl=teto_18x,
        total_compensacao_estimada_brl=total,
        abaixo_piso_minimo=abaixo_piso,
        teto_18x_atingido=teto_atingido,
        expurgado=expurgo_janela and not saw_dise_event and not dise_at_blocked,
        ressalvas=ressalvas,
    )


def evaluate_aneel_energia(
    inp: AneelEnergiaInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
    reference_date: date | None = None,
) -> AneelEnergiaResult:
    """Avalia PID, compensação por falta de energia e corte/religação na ANEEL REN 1.000/2021."""
    aneel = params.aneel
    prazo_vistoria_qtd = 0
    prazo_vistoria_unid: Literal["horas", "dias_corridos", "dias_uteis"] = "dias_corridos"
    prazo_resp = 0
    prazo_pag = aneel.pid_pagamento_apos_deferimento_dias_corridos
    comp_fatura = False
    calculo_comp: ProdistCompensacaoResult | None = None
    prazo_relig = (
        aneel.religacao_normal_urbana_horas
        if inp.zona == "urbana"
        else aneel.religacao_normal_rural_horas
    )
    relig_gratuita = False
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    ressalvas: list[str] = []
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Resolução Normativa ANEEL nº 1.000/2021",
            dispositivo="Arts. 362, 435 e 599 a 622 (esp. arts. 602, 618 e 620)",
            url_oficial=_URL_ANEEL_REN1000,
            resumo=(
                "Responsabilidade objetiva da distribuidora por danos elétricos (PID), "
                "prazos de vistoria/resposta/pagamento, compensação DIC/FIC/DMIC/DICRI/DISE "
                "e religação."
            ),
        )
    ]
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    if inp.tipo_ocorrencia == "dano_eletrico_pid":
        if inp.equipamento_refrigeracao_ou_medicamento:
            prazo_vistoria_qtd = aneel.pid_vistoria_refrigeracao_dias_uteis
            prazo_vistoria_unid = "dias_uteis"
        else:
            prazo_vistoria_qtd = aneel.pid_vistoria_geral_dias_corridos
            prazo_vistoria_unid = "dias_corridos"

        prazo_resp = (
            aneel.pid_resposta_ate_90d_dias_corridos
            if inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
            else aneel.pid_resposta_apos_90d_dias_corridos
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo máximo para protocolar pedido de ressarcimento (PID)",
                    prazo_quantidade=aneel.pid_prazo_solicitacao_anos,
                    unidade="anos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 602",
                ),
                StatutoryDeadline(
                    descricao="Prazo de vistoria ou retirada do equipamento pela distribuidora",
                    prazo_quantidade=prazo_vistoria_qtd,
                    unidade=prazo_vistoria_unid,
                    base_legal="REN ANEEL nº 1.000/2021, art. 613",
                ),
                StatutoryDeadline(
                    descricao="Prazo para resultado da análise após vistoria ou pedido",
                    prazo_quantidade=prazo_resp,
                    unidade="dias_corridos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 616",
                ),
                StatutoryDeadline(
                    descricao="Prazo de pagamento, conserto ou substituição após deferimento",
                    prazo_quantidade=prazo_pag,
                    unidade="dias_corridos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 618 (sem depreciação + IPCA)",
                ),
            ]
        )

        if inp.dias_desde_dano <= aneel.pid_prazo_solicitacao_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            trilha = (
                "trilha rápida <= 90d (dispensa documental inicial)"
                if inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
                else "trilha > 90d até 5 anos"
            )
            direitos.extend(
                [
                    f"Pedido administrativo (PID) tempestivo ({trilha}): resposta em até "
                    f"{prazo_resp} dias corridos.",
                    f"Vistoria gratuita em até {prazo_vistoria_qtd} "
                    f"{'dia útil' if prazo_vistoria_unid == 'dias_uteis' else 'dias corridos'} "
                    "(não pode cobrar nem reagendar unilateralmente se faltar).",
                    (
                        "A distribuidora pode exigir no máximo "
                        f"{aneel.pid_max_orcamentos_nao_credenciada} laudos/orçamentos de "
                        "oficina não credenciada (ou 1 de credenciada)."
                    ),
                    (
                        f"Deferido o pedido, ressarcimento por conserto, troca ou depósito em até "
                        f"{prazo_pag} dias, sem depreciação por idade e com atualização pelo IPCA "
                        "em caso de atraso (art. 618)."
                    ),
                ]
            )
            if inp.ocorreu_em_emergencia_ou_calamidade:
                if inp.data_ocorrencia is not None:
                    ref_pid: date | None = inp.data_ocorrencia
                elif reference_date is not None:
                    ref_pid = reference_date - timedelta(days=inp.dias_desde_dano)
                else:
                    ref_pid = None
                if ref_pid is None or ref_pid >= aneel.prodist.pid_revogacao_emergencia_vigencia:
                    direitos.append(
                        "Emergência ou calamidade pública não isenta a distribuidora do PID "
                        "desde 30/10/2025 (revogação do art. 621, VIII pela REN ANEEL nº "
                        "1.137/2025)."
                    )
                else:
                    ressalvas.append(
                        "Ocorrência anterior a 30/10/2025: antes da REN ANEEL nº 1.137/2025 "
                        "havia hipótese de exceção do art. 621, VIII para emergência/calamidade."
                    )
            ressalvas.append(
                "O PID administrativo cobre o aparelho elétrico; prejuízos extras (alimentos "
                "estragados, medicamentos ou danos morais) exigem prova e via CDC/JEC."
            )
            resumo = (
                f"PID elegível ({trilha}): vistoria em {prazo_vistoria_qtd} "
                f"{'dia útil' if prazo_vistoria_unid == 'dias_uteis' else 'dias'}, resposta em "
                f"{prazo_resp}d e pagamento em {prazo_pag}d."
            )
        else:
            ressalvas.append(
                "Ultrapassado o prazo de 5 anos (1.825 dias) para pedido administrativo PID."
            )
            resumo = f"Prazo de 5 anos para PID expirado ({inp.dias_desde_dano} dias)."

    elif inp.tipo_ocorrencia == "interrupcao_continuidade":
        gatilho_emerg = (
            aneel.emergencia_compensacao_urbana_horas
            if inp.zona == "urbana"
            else aneel.emergencia_compensacao_rural_horas
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo para crédito automático na fatura após apuração mensal",
                    prazo_quantidade=aneel.compensacao_fatura_meses,
                    unidade="meses",
                    base_legal="REN ANEEL nº 1.000/2021 e PRODIST Módulo 8",
                ),
                StatutoryDeadline(
                    descricao=(
                        "Prazo para envio de histórico e memória de cálculo de interrupções "
                        "(conferência literal CEDOC: art. 433, § 1º vs. 435 e 10 vs. 5 anos)"
                    ),
                    prazo_quantidade=30,
                    unidade="dias_corridos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 435",
                ),
            ]
        )
        if inp.compensacao_prodist is not None:
            calculo_comp = calculate_prodist_compensation(
                inp.compensacao_prodist,
                params,
                zona=inp.zona,
                origem_externa_distribuicao=inp.origem_externa_distribuicao,
                reference_date=reference_date,
            )
            ressalvas.extend(calculo_comp.ressalvas)

        superou_emergencia = inp.horas_sem_energia > Decimal(gatilho_emerg)
        tem_valor_prodist = calculo_comp is not None and (
            calculo_comp.total_compensacao_estimada_brl > _ZERO
            or calculo_comp.compensacao_dise_brl is None
        )
        if inp.origem_externa_distribuicao and not tem_valor_prodist:
            comp_fatura = False
            status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL
            ressalvas.append(
                "Interrupções com origem externa comprovada ao sistema de distribuição são "
                "expurgadas do cálculo automático de compensação DIC/FIC/DMIC."
            )
            resumo = (
                "Interrupção de origem externa ao sistema de distribuição não gera compensação "
                "automática regulatória na fatura."
            )
        elif inp.violou_limite_dic_fic_dmic or superou_emergencia or tem_valor_prodist:
            comp_fatura = True
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.append(
                "Compensação financeira automática em crédito na fatura de energia em até "
                f"{aneel.compensacao_fatura_meses} meses após o período de apuração."
            )
            tem_dise_vigente = calculo_comp is not None and (
                (
                    calculo_comp.compensacao_dise_brl is not None
                    and calculo_comp.compensacao_dise_brl > _ZERO
                )
                or calculo_comp.compensacao_dise_brl is None
            )
            dise_events_explicit = (
                [
                    ev
                    for ev in inp.compensacao_prodist.eventos
                    if ev.situacao_emergencia and ev.data_evento is not None
                ]
                if inp.compensacao_prodist is not None
                else []
            )
            somente_dise_pre_vigencia = bool(dise_events_explicit) and all(
                ev.data_evento is not None
                and ev.data_evento < aneel.prodist.dise_efeitos_retroativos_inicio
                for ev in dise_events_explicit
            )
            if (superou_emergencia and not somente_dise_pre_vigencia) or tem_dise_vigente:
                direitos.append(
                    f"Gatilho emergencial vigente desde 01/01/2026: interrupção acima de "
                    f"{gatilho_emerg}h na área {inp.zona}."
                )
            ressalvas.append(
                "O valor exato do crédito depende do EUSDBmédio (parcela TUSD Fio B) da unidade "
                "e da apuração de indicadores DIC/FIC/DMIC/DICRI/DISE pela distribuidora."
            )
            if calculo_comp is not None and calculo_comp.total_compensacao_estimada_brl > _ZERO:
                resumo = (
                    f"Compensação estimada PRODIST Mód. 8 v14: R$ "
                    f"{calculo_comp.total_compensacao_estimada_brl} (crédito em até "
                    f"{aneel.compensacao_fatura_meses} meses)."
                )
            else:
                resumo = (
                    "Compensação automática em fatura cabível (crédito em até "
                    f"{aneel.compensacao_fatura_meses} meses)."
                )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                f"Compensação automática por emergência aplica-se acima de {gatilho_emerg}h "
                f"em área {inp.zona}, ou quando violados os limites mensais de DIC/FIC/DMIC."
            )
            if calculo_comp is not None and (
                calculo_comp.abaixo_piso_minimo or calculo_comp.ja_compensado_descontado_brl > _ZERO
            ):
                resumo = (
                    f"Violação apurada sem saldo líquido a compensar (abaixo do piso mínimo ou "
                    f"já abatida na janela; R$ {calculo_comp.total_compensacao_estimada_brl})."
                )
            else:
                resumo = (
                    f"Interrupção de {inp.horas_sem_energia}h abaixo do gatilho emergencial "
                    f"({gatilho_emerg}h {inp.zona}) sem violação informada de DIC/FIC/DMIC."
                )

    elif inp.tipo_ocorrencia == "corte_indevido":
        prazo_relig = aneel.religacao_corte_indevido_horas
        relig_gratuita = True
        comp_fatura = True
        status = ConsumidorStatus.DIREITO_CONFIGURADO
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo para religação em suspensão indevida do fornecimento",
                prazo_quantidade=prazo_relig,
                unidade="horas",
                base_legal="REN ANEEL nº 1.000/2021, art. 362, I",
            )
        )
        direitos.extend(
            [
                f"Religação obrigatória em até {prazo_relig} horas a partir da constatação.",
                "Proibição absoluta de cobrar taxa de religação (religação gratuita).",
                "Compensação financeira automática na fatura pela suspensão indevida.",
            ]
        )
        resumo = (
            f"Corte indevido: religação gratuita em até {prazo_relig} horas e crédito de "
            "compensação na fatura (art. 362 REN 1.000)."
        )

    else:
        prazo_relig = (
            aneel.religacao_normal_urbana_horas
            if inp.zona == "urbana"
            else aneel.religacao_normal_rural_horas
        )
        prazos.append(
            StatutoryDeadline(
                descricao=f"Prazo máximo para religação normal ({inp.zona})",
                prazo_quantidade=prazo_relig,
                unidade="horas",
                base_legal="REN ANEEL nº 1.000/2021, art. 362, IV e V",
            )
        )
        if inp.horas_desde_pedido_religacao > Decimal(prazo_relig):
            comp_fatura = True
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    f"Prazo regulamentar de religação ({prazo_relig}h em área {inp.zona}) "
                    "ultrapassado.",
                    "Direito à religação imediata e compensação automática em fatura pelo atraso.",
                ]
            )
            resumo = (
                f"Religação atrasada ({inp.horas_desde_pedido_religacao}h > {prazo_relig}h "
                f"{inp.zona}): cabe compensação automática na fatura."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                f"Distribuidora ainda dentro do prazo regulamentar de {prazo_relig}h "
                f"para religação em área {inp.zona}."
            )
            resumo = (
                f"Pedido de religação dentro do prazo de {prazo_relig}h "
                f"({inp.horas_desde_pedido_religacao}h decorridas)."
            )

    jec_ref = quantize_brl(inp.valor_estimado_dano) if inp.valor_estimado_dano > _ZERO else None

    return AneelEnergiaResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        prazo_vistoria_quantidade=prazo_vistoria_qtd,
        prazo_vistoria_unidade=prazo_vistoria_unid,
        prazo_resposta_dias=prazo_resp,
        prazo_ressarcimento_dias=prazo_pag,
        compensacao_fatura_cabivel=comp_fatura,
        prazo_religacao_horas=prazo_relig,
        religacao_gratuita=relig_gratuita,
        calculo_compensacao=calculo_comp,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_aneel_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


def _apply_tax_and_cosip(
    base_value: Decimal,
    *,
    divisor: Decimal | None,
    cosip: Decimal,
) -> Decimal:
    with_tax = base_value / divisor if divisor is not None else base_value
    return quantize_brl(with_tax + cosip)


def evaluate_aneel_tarifa_branca(
    inp: AneelTarifaBrancaInput,
    params: ConsumidorParams,
) -> AneelTarifaBrancaResult:
    """Simulador conservador de Tarifa Branca (art. 291) e aviso Tarifa Hora Certa."""
    tb = params.aneel.tarifa_branca
    if inp.tipo_ligacao == "monofasico":
        custo_disp = tb.custo_disponibilidade_mono_kwh
    elif inp.tipo_ligacao == "bifasico":
        custo_disp = tb.custo_disponibilidade_bifasico_kwh
    else:
        custo_disp = tb.custo_disponibilidade_trifasico_kwh

    consumo_faturado = max(inp.consumo_mensal_kwh, Decimal(custo_disp))
    piso_aplicado = inp.consumo_mensal_kwh < Decimal(custo_disp)

    aliquota_icms = inp.icms_aliquota if inp.icms_aliquota is not None else _ZERO
    aliquota_pis = inp.piscofins_aliquota if inp.piscofins_aliquota is not None else _ZERO
    aliquota_total = aliquota_icms + aliquota_pis
    tributos_aplicados = (
        inp.icms_aliquota is not None
        or inp.piscofins_aliquota is not None
        or inp.cosip_fixa_brl > _ZERO
    )
    divisor: Decimal | None = (Decimal("1") - aliquota_total) if aliquota_total > _ZERO else None
    if divisor is not None and divisor <= _ZERO:
        raise ValueError("Divisor tributário (1 - ICMS - PIS/COFINS) deve ser positivo.")

    ressalvas: list[str] = [
        "Sem medição horária real (curva de carga), a Tarifa Branca pode encarecer a conta "
        "caso o consumo no horário de ponta supere o ponto de equilíbrio.",
    ]
    if inp.icms_aliquota is None and inp.piscofins_aliquota is None:
        ressalvas.append(
            "Tarifas homologadas pela ANEEL são valores sem tributos (ICMS, PIS/COFINS e COSIP); "
            "informe alíquotas para estimar a fatura final."
        )
    elif inp.icms_aliquota is None or inp.piscofins_aliquota is None:
        faltantes = "ICMS" if inp.icms_aliquota is None else "PIS/COFINS"
        ressalvas.append(
            f"Alíquota de {faltantes} não informada: o valor estimado usa tarifas ANEEL "
            f"sem {faltantes}."
        )
    if piso_aplicado:
        ressalvas.append(
            f"Consumo abaixo do custo de disponibilidade ({custo_disp} kWh para ligação "
            f"{inp.tipo_ligacao} — art. 291 da REN ANEEL nº 1.000/2021); aplicado piso mínimo "
            "de faturamento."
        )

    # Aviso Tarifa Hora Certa (CP nº 46/2025, aprovada pela Diretoria ANEEL em 11/12/2026)
    aviso_hc: str | None = None
    if inp.elegivel_tsee_ou_desconto_social:
        aviso_hc = (
            "Tarifa Hora Certa: unidades TSEE e Desconto Social estão excluídas da transição "
            "automática (aprovada em 11/12/2026, CP nº 46/2025; número final da REN no DOU "
            "ainda pendente)."
        )
    elif inp.consumo_mensal_kwh >= Decimal(tb.hora_certa_faixa1_kwh):
        aviso_hc = (
            f"Tarifa Hora Certa: consumo >= {tb.hora_certa_faixa1_kwh} kWh/mês enquadra-se na "
            f"transição prevista para {tb.hora_certa_faixa1_mes} (aprovada em 11/12/2026, CP nº "
            "46/2025; número final da REN no DOU ainda pendente)."
        )
    elif inp.consumo_mensal_kwh >= Decimal(tb.hora_certa_faixa2_kwh):
        aviso_hc = (
            f"Tarifa Hora Certa: consumo >= {tb.hora_certa_faixa2_kwh} kWh/mês enquadra-se na "
            f"transição prevista para {tb.hora_certa_faixa2_mes} (aprovada em 11/12/2026, CP nº "
            "46/2025; número final da REN no DOU ainda pendente)."
        )
    elif inp.consumo_mensal_kwh >= Decimal(tb.hora_certa_faixa3_kwh):
        aviso_hc = (
            f"Tarifa Hora Certa: consumo >= {tb.hora_certa_faixa3_kwh} kWh/mês enquadra-se na "
            f"transição prevista para {tb.hora_certa_faixa3_mes} (aprovada em 11/12/2026, CP nº "
            "46/2025; número final da REN no DOU ainda pendente)."
        )

    aviso_gd: str | None = None
    if inp.possui_geracao_distribuida:
        aviso_gd = (
            "Unidade com geração distribuída (SCEE): fontes secundárias apontam preservação "
            f"da GD I até {tb.hora_certa_gd1_preservacao_fim.strftime('%d/%m/%Y')}. "
            f"{tb.hora_certa_gd_novos_nota}. "
            "Atenção ao fator de conversão/compensação entre postos tarifários no SCEE "
            "(ex.: energia injetada fora ponta compensada no horário de ponta)."
        )

    if inp.elegivel_tsee_ou_desconto_social:
        bloqueio = (
            "Unidade elegível à Baixa Renda (TSEE ou Desconto Social) não pode optar pela "
            "Tarifa Branca (vedação da REN ANEEL nº 1.000/2021)."
        )
        return AneelTarifaBrancaResult(
            versao_parametros=params.meta.version,
            elegivel_tarifa_branca=False,
            bloqueio_motivo=bloqueio,
            custo_disponibilidade_kwh=custo_disp,
            piso_disponibilidade_aplicado=piso_aplicado,
            tributos_aplicados=tributos_aplicados,
            tributos_divisor=divisor,
            cosip_aplicada_brl=quantize_brl(inp.cosip_fixa_brl),
            pct_ponta_equilibrio_max=None,
            cenarios=[],
            recomendacao="bloqueada_baixa_renda",
            aviso_hora_certa=aviso_hc,
            aviso_geracao_distribuida=aviso_gd,
            ressalvas=ressalvas,
            resumo=bloqueio,
            aviso_legal=AVISO_LEGAL_CONSUMIDOR,
        )

    # Break-even exato usando posto intermediário informado (ou perfil conservador)
    inter_ref = (
        inp.pct_inter_informado
        if inp.pct_inter_informado is not None
        else tb.perfil_conservador_inter_pct
    )
    spread_ponta_fp = inp.tarifa_ponta_kwh - inp.tarifa_fora_ponta_kwh
    pct_equilibrio: Decimal | None = None
    if spread_ponta_fp <= _ZERO:
        ressalvas.append(
            "Tarifa de ponta <= tarifa fora ponta: ponto de equilíbrio (break-even) não aplicável."
        )
    else:
        num = Decimal(100) * (inp.tarifa_convencional_kwh - inp.tarifa_fora_ponta_kwh) - (
            inter_ref * (inp.tarifa_intermediario_kwh - inp.tarifa_fora_ponta_kwh)
        )
        if num <= _ZERO:
            pct_equilibrio = _ZERO
            origem_inter = (
                f"informado ({inter_ref}%)"
                if inp.pct_inter_informado is not None
                else f"conservador ({inter_ref}%)"
            )
            ressalvas.append(
                f"Mesmo com 0% de consumo na ponta, o posto intermediário {origem_inter} já "
                "iguala ou supera o custo da tarifa convencional."
            )
        else:
            max_possible = Decimal(100) - inter_ref
            if num >= max_possible * spread_ponta_fp:
                pct_equilibrio = quantize_brl(max_possible)
            else:
                pct_equilibrio = quantize_brl(num / spread_ponta_fp)

    perfis: list[
        tuple[
            Literal["conservador_estresse", "perfil_informado", "otimista"],
            Decimal,
            Decimal,
            Decimal,
        ]
    ] = [
        (
            "conservador_estresse",
            tb.perfil_conservador_ponta_pct,
            tb.perfil_conservador_inter_pct,
            tb.perfil_conservador_fora_ponta_pct,
        ),
    ]
    if inp.pct_ponta_informado is not None and inp.pct_inter_informado is not None:
        pct_fp_inf = Decimal(100) - inp.pct_ponta_informado - inp.pct_inter_informado
        perfis.append(
            (
                "perfil_informado",
                inp.pct_ponta_informado,
                inp.pct_inter_informado,
                pct_fp_inf,
            )
        )
    perfis.append(
        (
            "otimista",
            tb.perfil_otimista_ponta_pct,
            tb.perfil_otimista_inter_pct,
            tb.perfil_otimista_fora_ponta_pct,
        )
    )

    valor_conv_final = _apply_tax_and_cosip(
        consumo_faturado * inp.tarifa_convencional_kwh,
        divisor=divisor,
        cosip=inp.cosip_fixa_brl,
    )
    cenarios: list[AneelTarifaBrancaCenario] = []
    for nome, p_pct, i_pct, fp_pct in perfis:
        tarifa_media_branca = (
            p_pct * inp.tarifa_ponta_kwh
            + i_pct * inp.tarifa_intermediario_kwh
            + fp_pct * inp.tarifa_fora_ponta_kwh
        ) / Decimal(100)
        valor_branca_final = _apply_tax_and_cosip(
            consumo_faturado * tarifa_media_branca,
            divisor=divisor,
            cosip=inp.cosip_fixa_brl,
        )
        diferenca = quantize_brl(valor_branca_final - valor_conv_final)
        economia_pct = (
            quantize_brl(
                ((valor_conv_final - valor_branca_final) * Decimal(100)) / valor_conv_final
            )
            if valor_conv_final > _ZERO
            else None
        )
        cenarios.append(
            AneelTarifaBrancaCenario(
                nome=nome,
                pct_ponta=quantize_brl(p_pct),
                pct_intermediario=quantize_brl(i_pct),
                pct_fora_ponta=quantize_brl(fp_pct),
                consumo_faturado_kwh=consumo_faturado,
                valor_convencional_brl=valor_conv_final,
                valor_branca_brl=valor_branca_final,
                diferenca_brl=diferenca,
                economia_percentual=economia_pct,
                vantajosa=valor_branca_final < valor_conv_final,
                piso_disponibilidade_aplicado=piso_aplicado,
            )
        )

    c_cons = cenarios[0]
    c_inf = next((c for c in cenarios if c.nome == "perfil_informado"), None)
    c_otim = cenarios[-1]

    recomendacao: Literal[
        "bloqueada_baixa_renda",
        "manter_convencional",
        "avaliar_com_medicao_horaria",
        "favoravel_com_cautela",
    ]
    if c_cons.vantajosa:
        recomendacao = "favoravel_com_cautela"
        resumo = (
            f"Tarifa Branca vantajosa mesmo no cenário conservador "
            f"({tb.perfil_conservador_ponta_pct}% ponta: economia de "
            f"R$ {abs(c_cons.diferenca_brl)}/mês)."
        )
    elif (c_inf is not None and c_inf.vantajosa) or c_otim.vantajosa:
        recomendacao = "avaliar_com_medicao_horaria"
        eq_txt = f"{pct_equilibrio}%" if pct_equilibrio is not None else "N/A"
        resumo = (
            f"Resultado depende do perfil horário: mantenha consumo na ponta <= {eq_txt} "
            "(avalie com medição horária antes de migrar)."
        )
    else:
        recomendacao = "manter_convencional"
        resumo = "Tarifa Convencional recomendada em todos os cenários simulados."

    return AneelTarifaBrancaResult(
        versao_parametros=params.meta.version,
        elegivel_tarifa_branca=True,
        bloqueio_motivo=None,
        custo_disponibilidade_kwh=custo_disp,
        piso_disponibilidade_aplicado=piso_aplicado,
        tributos_aplicados=tributos_aplicados,
        tributos_divisor=divisor,
        cosip_aplicada_brl=quantize_brl(inp.cosip_fixa_brl),
        pct_ponta_equilibrio_max=pct_equilibrio,
        cenarios=cenarios,
        recomendacao=recomendacao,
        aviso_hora_certa=aviso_hc,
        aviso_geracao_distribuida=aviso_gd,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = [
    "calculate_prodist_compensation",
    "evaluate_aneel_energia",
    "evaluate_aneel_tarifa_branca",
]
