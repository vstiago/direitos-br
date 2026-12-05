"""Regras determinísticas do Seguro-Desemprego (Lei nº 7.998/1990 e Tabela MTE 2026)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.models import (
    EligibilityStatus,
    SeguroDesempregoInput,
    SeguroDesempregoResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl


def _clt_installments(meses: int, numero_solicitacao: int) -> tuple[int, str | None]:
    if numero_solicitacao == 1:
        if meses < 12:
            return 0, "1ª solicitação exige pelo menos 12 meses trabalhados nos últimos 18 meses."
        return (4 if meses < 24 else 5), None
    if numero_solicitacao == 2:
        if meses < 9:
            return 0, "2ª solicitação exige pelo menos 9 meses trabalhados nos últimos 12 meses."
        if meses < 12:
            return 3, None
        return (4 if meses < 24 else 5), None
    if meses < 6:
        return 0, "3ª solicitação ou mais exige pelo menos 6 meses trabalhados."
    if meses < 12:
        return 3, None
    return (4 if meses < 24 else 5), None


def evaluate_seguro_desemprego(
    profile: SeguroDesempregoInput,
    params: StatutoryParams,
) -> SeguroDesempregoResult:
    """Calcula elegibilidade, quantidade de parcelas e valor do Seguro-Desemprego."""
    sd = params.seguro_desemprego
    motivos: list[str] = []

    if not profile.dispensa_sem_justa_causa:
        motivos.append("Dispensa deve ser sem justa causa, rescisão indireta ou resgate.")
    if profile.possui_outra_renda_propria_suficiente:
        motivos.append(
            "Possui outra renda própria suficiente à manutenção (Lei 7.998/1990, art. 3º, V)."
        )
    if profile.recebe_beneficio_continuado_inss:
        motivos.append(
            "Recebe benefício continuado da Previdência Social (exceto pensão/auxílio-acidente)."
        )

    parcelas = 0
    if profile.modalidade == "clt_formal":
        parcelas, req_err = _clt_installments(
            profile.meses_trabalhados_janela, profile.numero_solicitacao
        )
        if req_err is not None:
            motivos.append(req_err)
    elif profile.modalidade == "domestico":
        if profile.meses_trabalhados_janela < sd.meses_min_domestico:
            motivos.append(
                f"Empregado(a) doméstico(a) exige no mínimo {sd.meses_min_domestico} meses "
                "nos últimos 24 meses (LC nº 150/2015)."
            )
        else:
            parcelas = sd.parcelas_domestico
    else:
        parcelas = sd.parcelas_resgatado

    if motivos or parcelas == 0:
        return SeguroDesempregoResult(
            versao_parametros=params.meta.version,
            provisional=params.meta.provisional,
            status=EligibilityStatus.INELIGIBLE,
            elegivel=False,
            modalidade=profile.modalidade,
            valor_parcela=Decimal("0.00"),
            quantidade_parcelas=0,
            valor_total_estimado=Decimal("0.00"),
            faixa_aplicada="inelegivel",
            motivos_inelegibilidade=motivos,
            base_legal=sd.legal_basis,
            resumo="Inelegível ao Seguro-Desemprego: " + " ".join(motivos),
            proximos_passos=[],
        )

    media = profile.media_ultimos_3_salarios
    if profile.modalidade in ("domestico", "resgatado"):
        valor_parcela = sd.piso
        faixa = f"{profile.modalidade}_1_salario_minimo"
    elif media <= sd.faixa_1_limite:
        calculado = quantize_brl(media * sd.faixa_1_fator)
        valor_parcela = max(sd.piso, calculado)
        faixa = "faixa_1_80_porcento_ou_piso"
    elif media <= sd.faixa_2_limite:
        calculado = quantize_brl((media - sd.faixa_1_limite) * sd.faixa_2_fator + sd.faixa_2_base)
        valor_parcela = max(sd.piso, min(sd.teto, calculado))
        faixa = "faixa_2_intermediaria"
    else:
        valor_parcela = sd.teto
        faixa = "faixa_3_teto"

    valor_total = quantize_brl(valor_parcela * Decimal(parcelas))
    resumo = (
        f"Elegível ao Seguro-Desemprego ({profile.modalidade}): {parcelas} parcelas de "
        f"{format_brl(valor_parcela)} (total estimado de {format_brl(valor_total)})."
    )
    return SeguroDesempregoResult(
        versao_parametros=params.meta.version,
        provisional=params.meta.provisional,
        status=EligibilityStatus.ELIGIBLE,
        elegivel=True,
        modalidade=profile.modalidade,
        valor_parcela=valor_parcela,
        quantidade_parcelas=parcelas,
        valor_total_estimado=valor_total,
        faixa_aplicada=faixa,
        motivos_inelegibilidade=[],
        base_legal=sd.legal_basis,
        resumo=resumo,
        proximos_passos=[
            "Requerer pelo aplicativo Carteira de Trabalho Digital ou portal Gov.br entre o "
            "7º e o 120º dia após a dispensa (90 dias para trabalhador doméstico)."
        ],
    )
