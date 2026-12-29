"""Parâmetros normativos versionados do domínio `consumidor`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from direitos_br.core.params_loader import (
    DomainParamsMeta,
    ParameterVersionSummary,
    load_toml_versions,
    select_params_for_date,
    summarize_versions,
)


class JecParams(BaseModel):
    """Alçadas dos Juizados Especiais Cíveis em salários mínimos."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_sem_advogado_sm: int
    limite_com_advogado_sm: int
    legal_basis: str


class CdcParams(BaseModel):
    """Prazos e multiplicadores base do Código de Defesa do Consumidor."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    arrependimento_dias: int
    prazo_sanar_vicio_produto_dias: int
    garantia_legal_nao_duravel_dias: int
    garantia_legal_duravel_dias: int
    multiplicador_cobranca_indevida: int
    legal_basis: str


class AnacParams(BaseModel):
    """Parâmetros da Resolução ANAC nº 400/2016 e alterações de 2026."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    versao_regras: str
    desistencia_sem_onus_horas: int
    desistencia_antecedencia_minima_dias: int
    alteracao_aviso_previo_horas: int
    alteracao_tolerancia_domestico_min: int
    alteracao_tolerancia_internacional_min: int
    assistencia_comunicacao_ativa: bool
    assistencia_comunicacao_horas: int
    assistencia_alimentacao_horas: int
    assistencia_hospedagem_horas: int
    atraso_alternativas_horas: int
    reembolso_prazo_dias: int
    pretericao_domestico_des: int
    pretericao_internacional_des: int
    bagagem_busca_domestico_dias: int
    bagagem_busca_internacional_dias: int
    bagagem_ressarcimento_emergencial_dias: int
    bagagem_indenizacao_dias: int
    bagagem_protesto_avaria_dias: int
    bagagem_limite_domestico_des: int
    bagagem_limite_internacional_des: int
    reembolso_despesas_excepcional: bool
    aviso_digital_obrigatorio: bool
    legal_basis: str


class AneelProdistParams(BaseModel):
    """Constantes determinísticas do PRODIST Módulo 8 Versão 14 e REN ANEEL nº 1.137/2025."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    horas_mes_referencia: int
    horas_trimestre: int
    horas_ano: int
    kei_normal_bt: int
    kei_normal_mt: int
    kei_normal_at: int
    kei_dise_bt: int
    kei_dise_mt: int
    kei_dise_at: int | None = None
    teto_multiplicador_eusdb: int
    valor_minimo_compensacao: Decimal
    pid_revogacao_emergencia_vigencia: date
    dise_efeitos_retroativos_inicio: date
    dise_eventos_inicio: date


class AneelTarifaBrancaParams(BaseModel):
    """Parâmetros de Tarifa Branca, disponibilidade (art. 291) e Tarifa Hora Certa."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    custo_disponibilidade_mono_kwh: int
    custo_disponibilidade_bifasico_kwh: int
    custo_disponibilidade_trifasico_kwh: int
    perfil_conservador_ponta_pct: Decimal
    perfil_conservador_inter_pct: Decimal
    perfil_conservador_fora_ponta_pct: Decimal
    perfil_otimista_ponta_pct: Decimal
    perfil_otimista_inter_pct: Decimal
    perfil_otimista_fora_ponta_pct: Decimal
    hora_certa_aprovacao_data: date
    hora_certa_faixa1_kwh: int
    hora_certa_faixa1_mes: str
    hora_certa_faixa2_kwh: int
    hora_certa_faixa2_mes: str
    hora_certa_faixa3_kwh: int
    hora_certa_faixa3_mes: str
    hora_certa_gd1_preservacao_fim: date
    hora_certa_gd_novos_nota: str


class AneelParams(BaseModel):
    """Parâmetros da Resolução Normativa ANEEL nº 1.000/2021 e PRODIST."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pid_prazo_solicitacao_anos: int
    pid_prazo_solicitacao_dias: int
    pid_trilha_rapida_dias: int
    pid_vistoria_refrigeracao_dias_uteis: int
    pid_vistoria_geral_dias_corridos: int
    pid_resposta_ate_90d_dias_corridos: int
    pid_resposta_apos_90d_dias_corridos: int
    pid_pagamento_apos_deferimento_dias_corridos: int
    pid_max_orcamentos_nao_credenciada: int
    emergencia_compensacao_urbana_horas: int
    emergencia_compensacao_rural_horas: int
    compensacao_fatura_meses: int
    religacao_corte_indevido_horas: int
    religacao_normal_urbana_horas: int
    religacao_normal_rural_horas: int
    legal_basis: str
    prodist: AneelProdistParams
    tarifa_branca: AneelTarifaBrancaParams


class AnatelParams(BaseModel):
    """Parâmetros do Novo RGC Anatel (Resolução nº 765/2023)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    contestacao_prazo_anos: int
    contestacao_prazo_dias: int
    contestacao_resposta_dias_corridos: int
    devolucao_prazo_dias_corridos: int
    cancelamento_sem_atendente_dias_uteis: int
    fidelidade_max_pf_meses: int
    suspensao_aviso_previo_dias: int
    historico_guarda_anos: int
    historico_envio_dias_corridos: int
    acesso_digital_pos_rescisao_meses: int
    protocolo_envio_dias: int
    horas_mes_referencia: int
    resposta_anatel_dias_corridos: int
    legal_basis: str


class AnsParams(BaseModel):
    """Parâmetros das RNs ANS nº 566/2022 e nº 623/2024."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    urgencia_emergencia_dias_uteis: int
    urgencia_carencia_max_horas: int
    laboratorio_analises_clinicas_dias_uteis: int
    consulta_basica_dias_uteis: int
    consulta_odontologica_dias_uteis: int
    terapias_multidisciplinares_dias_uteis: int
    exames_diagnostico_terapia_ambulatorial_dias_uteis: int
    hospital_dia_dias_uteis: int
    consulta_especialidade_dias_uteis: int
    procedimento_alta_complexidade_dias_uteis: int
    internacao_eletiva_dias_uteis: int
    reembolso_indisponibilidade_dias_corridos: int
    rn623_resposta_urgencia_dias_uteis: int
    rn623_resposta_assistencial_geral_dias_uteis: int
    rn623_resposta_alta_complexidade_internacao_dias_uteis: int
    rn623_resposta_nao_assistencial_dias_uteis: int
    legal_basis: str


class ConsumidorParams(BaseModel):
    """Tabela normativa completa e versionada do domínio `consumidor`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: DomainParamsMeta
    jec: JecParams
    cdc: CdcParams
    anac: AnacParams
    aneel: AneelParams
    anatel: AnatelParams
    ans: AnsParams


@lru_cache(maxsize=1)
def _load_all_consumidor_versions() -> tuple[ConsumidorParams, ...]:
    return load_toml_versions(
        "direitos_br.domains.consumidor.data",
        ConsumidorParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_consumidor_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões normativas do domínio `consumidor` em ordem cronológica."""
    return summarize_versions(_load_all_consumidor_versions(), get_meta=lambda item: item.meta)


def load_consumidor_params(reference_date: date | None = None) -> ConsumidorParams:
    """Carrega os parâmetros do domínio `consumidor` vigentes na data informada."""
    return select_params_for_date(
        _load_all_consumidor_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )


__all__ = [
    "AnacParams",
    "AnatelParams",
    "AneelParams",
    "AneelProdistParams",
    "AneelTarifaBrancaParams",
    "AnsParams",
    "CdcParams",
    "ConsumidorParams",
    "JecParams",
    "_load_all_consumidor_versions",
    "list_consumidor_parameter_versions",
    "load_consumidor_params",
]
