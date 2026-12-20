"""Regras determinísticas do Abono Salarial PIS/PASEP (Lei 7.998/1990 e EC 135/2024)."""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal

from direitos_br.models import (
    AbonoSalarialInput,
    AbonoSalarialResult,
    EligibilityStatus,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl


def evaluate_abono_salarial(
    profile: AbonoSalarialInput,
    params: StatutoryParams,
) -> AbonoSalarialResult:
    """Avalia elegibilidade e valor proporcional (1/12 arredondado para cima) do PIS/PASEP."""
    ab = params.abono_salarial
    motivos: list[str] = []
    pendencias: list[str] = []

    if profile.anos_cadastro_pis_pasep < ab.min_anos_cadastro:
        motivos.append(
            f"Cadastro no PIS/PASEP inferior a {ab.min_anos_cadastro} anos "
            f"(informado: {profile.anos_cadastro_pis_pasep} anos)."
        )
    if profile.dias_trabalhados_ano_base < ab.min_dias_trabalhados or (
        profile.meses_trabalhados_ano_base == 0
    ):
        motivos.append(
            f"Exige mínimo de {ab.min_dias_trabalhados} dias e 1 mês trabalhado no ano-base "
            f"{ab.ano_base_referencia}."
        )
    if profile.remuneracao_media_mensal_ano_base > ab.limite_remuneracao_mensal:
        motivos.append(
            f"Remuneração média mensal ({format_brl(profile.remuneracao_media_mensal_ano_base)}) "
            f"supera o limite de {format_brl(ab.limite_remuneracao_mensal)}."
        )
    if not profile.empregador_pessoa_juridica_contribuinte:
        motivos.append("Empregador pessoa física (ex.: doméstico) não contribui para PIS/PASEP.")

    if motivos:
        return AbonoSalarialResult(
            versao_parametros=params.meta.version,
            provisional=params.meta.provisional,
            ano_base_referencia=ab.ano_base_referencia,
            status=EligibilityStatus.INELIGIBLE,
            elegivel=False,
            valor_abono=Decimal("0.00"),
            limite_remuneracao_mensal=ab.limite_remuneracao_mensal,
            motivos_inelegibilidade=motivos,
            pendencias=[],
            base_legal=ab.legal_basis,
            resumo="Inelegível ao Abono Salarial PIS/PASEP: " + " ".join(motivos),
            proximos_passos=[],
        )

    proporcional = (Decimal(profile.meses_trabalhados_ano_base) * ab.valor_maximo) / Decimal(12)
    valor_abono = quantize_brl(proporcional.quantize(Decimal("1"), rounding=ROUND_CEILING))

    if not profile.informado_rais_esocial:
        status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        pendencias.append(
            "Dados não constam na RAIS/eSocial: solicitar retificação ao empregador e abrir "
            "recurso no MTE (Alô Trabalho 158 / Carteira de Trabalho Digital)."
        )
        resumo = (
            f"Cumpre critérios materiais para Abono Salarial de {format_brl(valor_abono)} "
            f"({profile.meses_trabalhados_ano_base}/12 avos, ano-base {ab.ano_base_referencia}), "
            "pendente de envio/correção na RAIS/eSocial."
        )
    else:
        status = EligibilityStatus.ELIGIBLE
        resumo = (
            f"Elegível ao Abono Salarial PIS/PASEP de {format_brl(valor_abono)} "
            f"({profile.meses_trabalhados_ano_base}/12 meses no ano-base "
            f"{ab.ano_base_referencia})."
        )

    proximos_passos = [
        "Consultar lote de pagamento e conta destino na Carteira de Trabalho Digital "
        "(PIS via Caixa / Caixa Tem; PASEP via Banco do Brasil)."
    ]
    if params.meta.version.startswith("2027"):
        proximos_passos.append(
            "Calendário oficial MTE 2027 (09/12/2026): consulta em 05/02/2027; pagamentos "
            "por mês de nascimento em 15/02 (jan), 15/03 (fev), 15/04 (mar/abr), 17/05 "
            "(mai/jun), 15/06 (jul/ago), 15/07 (set/out) e 16/08 (nov/dez); saque até "
            "30/12/2027."
        )

    return AbonoSalarialResult(
        versao_parametros=params.meta.version,
        provisional=params.meta.provisional,
        ano_base_referencia=ab.ano_base_referencia,
        status=status,
        elegivel=True,
        valor_abono=valor_abono,
        limite_remuneracao_mensal=ab.limite_remuneracao_mensal,
        motivos_inelegibilidade=[],
        pendencias=pendencias,
        base_legal=ab.legal_basis,
        resumo=resumo,
        proximos_passos=proximos_passos,
    )
