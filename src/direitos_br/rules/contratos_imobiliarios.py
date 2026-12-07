"""Regras deterministicas de Contratos Imobiliarios (Lei do Inquilinato e Lei do Distrato)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_IMOBILIARIO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.models import (
    DistratoImovelInput,
    DistratoImovelResult,
    InquilinatoInput,
    InquilinatoResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")
CEM = Decimal("100")

URL_LEI_8245 = "https://www.planalto.gov.br/ccivil_03/leis/l8245.htm"
URL_LEI_4591 = "https://www.planalto.gov.br/ccivil_03/leis/l4591.htm"
URL_LEI_6766 = "https://www.planalto.gov.br/ccivil_03/leis/l6766.htm"
URL_LEI_13786 = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13786.htm"
URL_JEC_CNJ = "https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/"
URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def evaluate_inquilinato(
    data: InquilinatoInput,
    params: StatutoryParams,
    reference_date: date,
) -> InquilinatoResult:
    """Avalia multa proporcional, garantias, despesas e retomada na Lei do Inquilinato."""
    cfg = params.inquilinato
    sm = params.salario_minimo.valor

    aluguel = quantize_brl(data.valor_aluguel)
    multa_integral = quantize_brl(aluguel * data.multa_contratual_alugueis)
    meses_cumpridos_efetivos = min(data.meses_cumpridos, data.prazo_contrato_meses)
    meses_restantes = (
        0
        if data.contrato_prazo_indeterminado
        else max(0, data.prazo_contrato_meses - meses_cumpridos_efetivos)
    )

    isento_multa = (
        data.contrato_prazo_indeterminado
        or data.transferencia_empregador_com_aviso_30d
        or meses_restantes == 0
    )

    if isento_multa:
        multa_proporcional = ZERO
    else:
        multa_proporcional = quantize_brl(
            (multa_integral * Decimal(meses_restantes)) / Decimal(data.prazo_contrato_meses)
        )

    teto_caucao = quantize_brl(aluguel * Decimal(cfg.caucao_dinheiro_max_meses))
    caucao_cobrada = quantize_brl(aluguel * data.caucao_dinheiro_meses)
    excesso_caucao = max(ZERO, quantize_brl(caucao_cobrada - teto_caucao))
    garantia_irregular = (
        data.numero_garantias_exigidas > cfg.max_modalidades_garantia or excesso_caucao > ZERO
    )

    if data.tipo_despesa in (
        "extraordinaria_obra_estrutura_fundo_reserva",
        "iptu_sem_previsao_contratual",
    ):
        responsavel_despesa: Literal["locador", "locatario"] = "locador"
    else:
        responsavel_despesa = "locatario"

    denuncia_vazia_permitida = (
        data.prazo_contrato_meses >= cfg.prazo_minimo_denuncia_vazia_meses
        and (data.contrato_prazo_indeterminado or data.meses_cumpridos >= data.prazo_contrato_meses)
    ) or (data.meses_cumpridos >= cfg.prazo_retomada_contrato_curto_anos * 12)

    teto_jec_sem_adv = quantize_brl(sm * Decimal(cfg.jec_sem_advogado_sm))
    teto_jec_com_adv = quantize_brl(sm * Decimal(cfg.jec_com_advogado_sm))

    if data.cenario == "garantia_caucao":
        valor_disputa = excesso_caucao if excesso_caucao > ZERO else caucao_cobrada
    elif data.cenario == "despesas_condominio":
        valor_disputa = quantize_brl(data.valor_despesa_questionada)
    elif data.cenario == "prazo_retomada_despejo":
        valor_disputa = quantize_brl(aluguel * Decimal("12"))
    else:
        valor_disputa = multa_proporcional if multa_proporcional > ZERO else multa_integral

    cabe_jec_sem_adv = valor_disputa <= teto_jec_sem_adv
    cabe_jec_com_adv = valor_disputa <= teto_jec_com_adv

    if garantia_irregular or (
        data.cenario == "despesas_condominio"
        and responsavel_despesa == "locador"
        and data.valor_despesa_questionada > ZERO
    ):
        status: Literal["direito_configurado", "alerta_irregularidade", "informativo"] = (
            "alerta_irregularidade"
        )
    elif (
        isento_multa
        or (data.cenario == "rescisao_multa_proporcional" and multa_proporcional < multa_integral)
        or (data.cenario == "prazo_retomada_despejo" and not denuncia_vazia_permitida)
        or (data.cenario == "despesas_condominio" and responsavel_despesa == "locador")
    ):
        status = "direito_configurado"
    else:
        status = "informativo"

    alertas: list[str] = []
    if data.transferencia_empregador_com_aviso_30d:
        alertas.append(
            "Art. 4o, paragrafo unico, Lei 8.245/1991: isencao integral da multa por transferencia "
            "de local de trabalho mediante notificacao escrita ao locador com >= 30 dias."
        )
    elif data.contrato_prazo_indeterminado:
        alertas.append(
            "Art. 6o da Lei 8.245/1991: contrato por prazo indeterminado permite entrega sem "
            "multa mediante aviso previo por escrito de 30 dias (ou pagamento de 1 mes de "
            "aluguel se nao avisar)."
        )
    elif multa_proporcional < multa_integral:
        alertas.append(
            f"Art. 4o da Lei 8.245/1991: multa reduzida proporcionalmente de "
            f"{format_brl(multa_integral)} para {format_brl(multa_proporcional)} "
            f"({meses_restantes}/{data.prazo_contrato_meses} meses restantes)."
        )

    if data.numero_garantias_exigidas > cfg.max_modalidades_garantia:
        alertas.append(
            "Art. 37, paragrafo unico, e art. 43, II, da Lei 8.245/1991: exigir mais de uma "
            "garantia (ex.: fiador + caucao) e nulo e configura contravencao penal."
        )
    if excesso_caucao > ZERO:
        alertas.append(
            f"Art. 38, par. 2o, da Lei 8.245/1991: caucao em dinheiro excede o teto de 3 meses "
            f"({format_brl(teto_caucao)}) em {format_brl(excesso_caucao)}, sendo depositavel em "
            f"poupanca com devolucao corrigida."
        )
    if responsavel_despesa == "locador":
        alertas.append(
            "Art. 22, X e par. unico / VIII, da Lei 8.245/1991: despesas extraordinarias, obras "
            "estruturais, fundo de reserva e IPTU sem clausula expressa incumbem ao locador."
        )
    if data.cenario == "prazo_retomada_despejo" and not denuncia_vazia_permitida:
        alertas.append(
            "Art. 47 da Lei 8.245/1991: contratos escritos com prazo inferior a 30 meses nao "
            "admitem denuncia vazia automatica antes de 5 anos continuos, salvo hipoteses legais."
        )

    citacoes = [
        LegalCitation(
            norma="Lei no 8.245/1991 (Lei do Inquilinato)",
            dispositivo="Arts. 4o, 6o, 22, 23, 37, 38, 43, 46 e 47",
            url_oficial=URL_LEI_8245,
            resumo=(
                "Multa proporcional na devolucao antecipada, vedacao de dupla garantia e limite "
                "de 3 alugueis na caucao, rateio ordinarias x extraordinarias e regra dos 30 meses."
            ),
        ),
    ]
    prazos = [
        StatutoryDeadline(
            descricao="Aviso previo escrito para entrega em prazo indeterminado ou transferencia",
            prazo_quantidade=cfg.aviso_previo_transferencia_dias,
            unidade="dias_corridos",
            data_limite=reference_date + timedelta(days=cfg.aviso_previo_transferencia_dias),
            base_legal="Lei no 8.245/1991, art. 4o, paragrafo unico, e art. 6o",
        ),
    ]
    proximos_passos = [
        ActionStep(
            ordem=1,
            canal="Notificacao Escrita / Termo de Vistoria e Entrega de Chaves",
            acao=(
                "Formalize pedido de rescisao, demonstrativo da multa proporcional ou glosa de "
                "despesa extraordinaria/dupla garantia com comprovantes por e-mail ou carta AR."
            ),
            documentos_sugeridos=[
                "Contrato de locacao",
                "Boletos de condominio com discriminacao de fundo de reserva / obras",
                "Comprovante de deposito da caucao ou transferencia de trabalho",
            ],
            url_oficial=URL_LEI_8245,
        ),
        ActionStep(
            ordem=2,
            canal="Juizado Especial Civel (JEC) ou Defensoria Publica",
            acao=(
                "Caso haja cobranca abusiva ou retencao indevida da caucao, ingressar no JEC "
                f"(sem advogado ate {format_brl(teto_jec_sem_adv)}; com advogado ate "
                f"{format_brl(teto_jec_com_adv)})."
            ),
            documentos_sugeridos=[
                "Termo de vistoria inicial e final",
                "Planilha de diferencas pagas e notificacoes",
            ],
            url_oficial=URL_JEC_CNJ,
        ),
    ]

    if data.cenario == "garantia_caucao":
        resumo = (
            f"Teto legal da caucao em dinheiro: {format_brl(teto_caucao)} (3 alugueis); "
            f"exigencia informada de {data.numero_garantias_exigidas} garantia(s) e "
            f"{format_brl(caucao_cobrada)} "
            f"({'IRREGULAR' if garantia_irregular else 'dentro do limite legal'})."
        )
    elif data.cenario == "despesas_condominio":
        resumo = (
            f"Responsabilidade legal pela despesa ({data.tipo_despesa}): "
            f"{responsavel_despesa.upper()}."
            + (
                f" Valor questionado: {format_brl(data.valor_despesa_questionada)}."
                if data.valor_despesa_questionada > ZERO
                else ""
            )
        )
    elif data.cenario == "prazo_retomada_despejo":
        retomada_status = (
            "PERMITIDA" if denuncia_vazia_permitida else "RESTRITA pelo art. 47 da Lei 8.245/91"
        )
        resumo = (
            f"Denuncia vazia (retomada imotivada) {retomada_status} "
            f"para contrato de {data.prazo_contrato_meses} meses "
            f"({data.meses_cumpridos} cumpridos)."
        )
    else:
        resumo = (
            f"Multa proporcional estimada: {format_brl(multa_proporcional)} "
            f"(integral {format_brl(multa_integral)}, {meses_restantes} de "
            f"{data.prazo_contrato_meses} meses restantes)."
        )

    return InquilinatoResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        cenario=data.cenario,
        status=status,
        meses_restantes=meses_restantes,
        multa_integral_contrato=multa_integral,
        multa_proporcional_devida=multa_proporcional,
        isento_multa_lei_8245=isento_multa,
        teto_caucao_dinheiro=teto_caucao,
        caucao_cobrada=caucao_cobrada,
        excesso_caucao_dinheiro=excesso_caucao,
        garantia_irregular=garantia_irregular,
        responsavel_despesa=responsavel_despesa,
        denuncia_vazia_permitida=denuncia_vazia_permitida,
        cabe_jec_sem_advogado=cabe_jec_sem_adv,
        cabe_jec_com_advogado=cabe_jec_com_adv,
        teto_jec_sem_advogado=teto_jec_sem_adv,
        teto_jec_com_advogado=teto_jec_com_adv,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        proximos_passos=proximos_passos,
        aviso_legal=AVISO_LEGAL_IMOBILIARIO,
    )


def evaluate_distrato_imovel(
    data: DistratoImovelInput,
    params: StatutoryParams,
    reference_date: date,
) -> DistratoImovelResult:
    """Avalia retencao, tolerancia de 180 dias e restituicao pela Lei do Distrato (13.786/18)."""
    cfg = params.distrato_imovel
    total_contrato = quantize_brl(data.valor_total_contrato)
    pago = quantize_brl(data.valor_efetivamente_pago)
    corretagem = quantize_brl(data.comissao_corretagem_destacada)

    alertas: list[str] = []
    prazo_dias: int | None = None
    dias_alem_tol = 0
    indenizacao_atraso = ZERO
    multa_excede_teto = False
    multa_retida = ZERO
    corretagem_desc = ZERO
    fruicao = ZERO
    teto_pct = ZERO

    if data.motivo_rescisao == "arrependimento_estande_7d":
        status: Literal["direito_configurado", "alerta_abusividade", "tolerancia_em_curso"] = (
            "direito_configurado"
        )
        valor_restituir = pago
        prazo_dias = cfg.arrependimento_estande_dias
        prazo_desc = (
            "Devolucao integral imediata de todos os valores antecipados e corretagem "
            "(art. 67-A, par. 10, Lei no 4.591/1964)"
        )
        alertas.append(
            "Direito de arrependimento em estande de vendas em ate 7 dias: devolucao de 100% "
            "das quantias pagas, inclusive sinal e comissao de corretagem."
        )
    elif data.motivo_rescisao == "atraso_obra_construtora":
        dias_alem_tol = max(0, data.dias_atraso_obra - cfg.tolerancia_atraso_obra_dias)
        if dias_alem_tol == 0:
            status = "tolerancia_em_curso"
            valor_restituir = ZERO
            prazo_desc = (
                f"Dentro do prazo legal de tolerancia de {cfg.tolerancia_atraso_obra_dias} dias "
                "corridos (art. 43-A da Lei no 4.591/1964), se previsto com destaque no contrato."
            )
            alertas.append(
                "Atraso informado ainda esta dentro dos 180 dias de tolerancia; verifique se a "
                "clausula esta destacada no contrato e acompanhe a data-limite de entrega."
            )
        else:
            status = "direito_configurado"
            indenizacao_atraso = quantize_brl(
                (pago * cfg.indenizacao_atraso_mensal_pct * Decimal(dias_alem_tol))
                / Decimal("3000")
            )
            if data.opcao_comprador_atraso == "desfazer_contrato":
                valor_restituir = pago
                prazo_dias = cfg.prazo_devolucao_culpa_incorporadora_dias
                prazo_desc = (
                    f"Restituicao de 100% do pago + multa contratual em ate {prazo_dias} dias "
                    "corridos da resolucao (art. 43-A, par. 1o / Sumula 543 STJ)"
                )
                alertas.append(
                    f"Atraso de {dias_alem_tol} dia(s) alem dos 180 dias de tolerancia "
                    "autoriza resolucao por culpa da incorporadora com devolucao de 100% "
                    "do pago + corretagem."
                )
            else:
                valor_restituir = ZERO
                prazo_desc = (
                    "Manutencao do contrato com indenizacao de 1% ao mes sobre o valor pago "
                    "devida na entrega das chaves (art. 43-A, par. 2o, Lei no 4.591/1964)"
                )
                alertas.append(
                    f"Indenizacao estimada pelo atraso ({dias_alem_tol} dia(s) apos tolerancia): "
                    f"{format_brl(indenizacao_atraso)} (1% a.m. pro rata die sobre o valor pago)."
                )
    else:
        if data.tipo_empreendimento == "loteamento":
            teto_pct = cfg.loteamento_retencao_max_contrato_pct
            pct_efetivo = min(data.percentual_multa_contratual, teto_pct)
            multa_excede_teto = data.percentual_multa_contratual > teto_pct
            corretagem_desc = quantize_brl(min(corretagem, pago))
            multa_bruta = quantize_brl((total_contrato * pct_efetivo) / CEM)
            multa_retida = quantize_brl(min(multa_bruta, max(ZERO, pago - corretagem_desc)))
            if data.houve_entrega_chaves_fruicao and data.meses_fruicao > 0:
                fruicao = quantize_brl(
                    (
                        total_contrato
                        * cfg.loteamento_fruicao_mensal_pct
                        * Decimal(data.meses_fruicao)
                    )
                    / CEM
                )
            prazo_dias = cfg.loteamento_inicio_devolucao_dias
            prazo_desc = (
                f"Devolucao em ate {cfg.loteamento_max_parcelas_devolucao} parcelas mensais, "
                f"iniciando apos {prazo_dias} dias (art. 32-A, par. 1o, Lei no 6.766/1979)"
            )
            alertas.append(
                "Loteamento (art. 32-A, Lei 6.766/1979): multa e despesas de administracao "
                "limitadas a 10% do valor atualizado do contrato; fruicao de ate 0,75%/mes "
                "se houve posse."
            )
        else:
            teto_pct = (
                cfg.retencao_max_com_afetacao_pct
                if data.tipo_empreendimento == "incorporacao_com_afetacao"
                else cfg.retencao_max_sem_afetacao_pct
            )
            pct_efetivo = min(data.percentual_multa_contratual, teto_pct)
            multa_excede_teto = data.percentual_multa_contratual > teto_pct
            corretagem_desc = quantize_brl(min(corretagem, pago))
            multa_bruta = quantize_brl((pago * pct_efetivo) / CEM)
            multa_retida = quantize_brl(min(multa_bruta, max(ZERO, pago - corretagem_desc)))
            if data.houve_entrega_chaves_fruicao and data.meses_fruicao > 0:
                fruicao = quantize_brl(
                    (
                        total_contrato
                        * cfg.fruicao_incorporacao_mensal_pct
                        * Decimal(data.meses_fruicao)
                    )
                    / CEM
                )
            if data.unidade_revendida:
                prazo_dias = cfg.prazo_devolucao_revenda_dias
                prazo_desc = f"Em ate {prazo_dias} dias da revenda da unidade (art. 67-A, par. 7o)"
            elif data.tipo_empreendimento == "incorporacao_com_afetacao":
                prazo_dias = cfg.prazo_devolucao_com_afetacao_pos_habitese_dias
                prazo_desc = (
                    f"Em ate {prazo_dias} dias apos emissao do habite-se (art. 67-A, par. 5o)"
                )
            else:
                prazo_dias = cfg.prazo_devolucao_sem_afetacao_dias
                prazo_desc = (
                    f"Parcela unica apos {prazo_dias} dias do distrato (art. 67-A, par. 6o)"
                )

        if multa_excede_teto:
            alertas.append(
                f"Clausula contratual ({data.percentual_multa_contratual}%) supera o teto legal "
                f"de {teto_pct}% (nula quanto ao excesso conforme Lei 13.786/2018 e CDC art. 53)."
            )
        if corretagem_desc > ZERO:
            alertas.append(
                "Tema 938 STJ / art. 67-A: a comissao de corretagem somente pode ser descontada "
                "se destacada expressamente em contrato antes da assinatura."
            )
        status = "alerta_abusividade" if multa_excede_teto else "direito_configurado"
        total_retido = quantize_brl(corretagem_desc + multa_retida + fruicao)
        valor_restituir = max(ZERO, quantize_brl(pago - total_retido))
        total_retido_out = total_retido
        cit_list = [
            LegalCitation(
                norma="Lei no 13.786/2018 (Lei no 4.591/1964 e Lei no 6.766/1979)",
                dispositivo="Arts. 43-A e 67-A (Lei 4.591/64) e art. 32-A (Lei 6.766/79)",
                url_oficial=URL_LEI_13786,
                resumo=(
                    "Teto de retencao (25% / 50% na incorporacao; 10% do contrato no loteamento), "
                    "tolerancia de 180 dias e prazos de devolucao."
                ),
            ),
        ]
        return _finish_distrato_result(
            data=data,
            params=params,
            reference_date=reference_date,
            status=status,
            teto_pct=teto_pct,
            multa_excede_teto=multa_excede_teto,
            multa_retida=multa_retida,
            corretagem_desc=corretagem_desc,
            fruicao=fruicao,
            total_retido=total_retido_out,
            valor_restituir=valor_restituir,
            dias_alem_tol=dias_alem_tol,
            indenizacao_atraso=indenizacao_atraso,
            prazo_dias=prazo_dias,
            prazo_desc=prazo_desc,
            alertas=alertas,
            citacoes=cit_list,
        )

    total_retido_zero = ZERO
    cit_default = [
        LegalCitation(
            norma="Lei no 13.786/2018 (Lei no 4.591/1964 e Lei no 6.766/1979)",
            dispositivo="Arts. 43-A e 67-A (Lei 4.591/64) e art. 32-A (Lei 6.766/79)",
            url_oficial=URL_LEI_13786,
            resumo=(
                "Arrependimento em 7 dias no estande (par. 10) e atraso acima de 180 dias "
                "(art. 43-A) garantem devolucao integral ou indenizacao de 1% a.m."
            ),
        ),
    ]
    return _finish_distrato_result(
        data=data,
        params=params,
        reference_date=reference_date,
        status=status,
        teto_pct=teto_pct,
        multa_excede_teto=multa_excede_teto,
        multa_retida=multa_retida,
        corretagem_desc=corretagem_desc,
        fruicao=fruicao,
        total_retido=total_retido_zero,
        valor_restituir=valor_restituir,
        dias_alem_tol=dias_alem_tol,
        indenizacao_atraso=indenizacao_atraso,
        prazo_dias=prazo_dias,
        prazo_desc=prazo_desc,
        alertas=alertas,
        citacoes=cit_default,
    )


def _finish_distrato_result(
    *,
    data: DistratoImovelInput,
    params: StatutoryParams,
    reference_date: date,
    status: Literal["direito_configurado", "alerta_abusividade", "tolerancia_em_curso"],
    teto_pct: Decimal,
    multa_excede_teto: bool,
    multa_retida: Decimal,
    corretagem_desc: Decimal,
    fruicao: Decimal,
    total_retido: Decimal,
    valor_restituir: Decimal,
    dias_alem_tol: int,
    indenizacao_atraso: Decimal,
    prazo_dias: int | None,
    prazo_desc: str,
    alertas: list[str],
    citacoes: list[LegalCitation],
) -> DistratoImovelResult:
    prazos: list[StatutoryDeadline] = []
    if prazo_dias is not None:
        prazos.append(
            StatutoryDeadline(
                descricao=prazo_desc,
                prazo_quantidade=prazo_dias,
                unidade="dias_corridos",
                data_limite=reference_date + timedelta(days=prazo_dias),
                base_legal="Lei no 4.591/1964, arts. 43-A e 67-A / Lei no 6.766/1979, art. 32-A",
            )
        )

    proximos_passos = [
        ActionStep(
            ordem=1,
            canal="SAC da Incorporadora / Loteadora (Protocolo Escrito)",
            acao=(
                "Formalize notificacao escrita de distrato ou cumprimento pelo art. 43-A / 67-A "
                "com demonstrativo do valor corrigido pago e prazo legal de restituicao."
            ),
            documentos_sugeridos=[
                "Contrato de compra e venda e quadro-resumo",
                "Comprovantes de pagamento e boleto de corretagem destacado",
                "Registro da incorporacao (verificar patrimonio de afetacao na matricula)",
            ],
            url_oficial=URL_LEI_13786,
        ),
        ActionStep(
            ordem=2,
            canal="Consumidor.gov.br / Procon / Judiciario",
            acao=(
                "Se houver retencao acima do teto legal ou recusa de devolucao apos o prazo, "
                "registrar reclamacao formal e avaliar acao de restituicao/revisao contratual."
            ),
            documentos_sugeridos=[
                "Notificacao protocolada",
                "Negativa escrita ou minuta de distrato",
            ],
            url_oficial=URL_CONSUMIDOR_GOV,
        ),
    ]

    if data.motivo_rescisao == "atraso_obra_construtora":
        if dias_alem_tol == 0:
            resumo = (
                f"Atraso de {data.dias_atraso_obra} dia(s) esta dentro da tolerancia legal de "
                "180 dias; sem rescisao por culpa nem indenizacao ate superar esse marco."
            )
        elif data.opcao_comprador_atraso == "desfazer_contrato":
            resumo = (
                f"Atraso de {dias_alem_tol} dia(s) alem dos 180 dias: restituicao integral "
                f"estimada em {format_brl(valor_restituir)} (+ multa contratual) em ate 60 dias."
            )
        else:
            resumo = (
                f"Contrato mantido: indenizacao estimada de {format_brl(indenizacao_atraso)} "
                f"(1% a.m. sobre o valor pago pelos {dias_alem_tol} dia(s) excedentes)."
            )
    else:
        resumo = (
            f"Valor estimado a restituir: {format_brl(valor_restituir)} "
            f"(retencao total {format_brl(total_retido)}; "
            f"teto legal multa {teto_pct}%). {prazo_desc}."
        )

    return DistratoImovelResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        tipo_empreendimento=data.tipo_empreendimento,
        motivo_rescisao=data.motivo_rescisao,
        status=status,
        teto_retencao_legal_pct=teto_pct,
        multa_contratual_excede_teto=multa_excede_teto,
        multa_retida_teto_legal=multa_retida,
        corretagem_descontada=corretagem_desc,
        taxa_fruicao_estimada=fruicao,
        total_retido_estimado=total_retido,
        valor_a_restituir_estimado=valor_restituir,
        dias_atraso_alem_tolerancia=dias_alem_tol,
        indenizacao_atraso_estimada=indenizacao_atraso,
        prazo_devolucao_dias=prazo_dias,
        prazo_devolucao_descricao=prazo_desc,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        proximos_passos=proximos_passos,
        aviso_legal=AVISO_LEGAL_IMOBILIARIO,
    )
