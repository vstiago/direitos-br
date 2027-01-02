"""Modelos Pydantic v2 Zero-PII do domínio `financeiro`."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import StrictZeroPIIModel
from direitos_br.domains.consumidor.models import JecRoutingInfo


class FinanceiroStatus(StrEnum):
    """Classificação determinística do direito financeiro ou bancário avaliado."""

    DIREITO_CONFIGURADO = "direito_configurado"
    PENDENTE_ANALISE_OU_PRAZO = "pendente_analise_ou_prazo"
    ELEGIVEL_COM_RESSALVAS = "elegivel_com_ressalvas"
    FORA_DO_PRAZO_OU_LIMITE = "fora_do_prazo_ou_limite"


class PixMedBancoInput(StrictZeroPIIModel):
    """Entrada anônima para Pix MED, fraude bancária e pacote essencial gratuito."""

    tipo_ocorrencia: Literal[
        "golpe_pix_vitima",
        "pix_bloqueado_recebedor",
        "fraude_conta_cartao",
        "tarifa_pacote_essencial",
    ] = Field(
        default="golpe_pix_vitima",
        description="Tipo de ocorrência financeira/bancária avaliada.",
    )
    dias_desde_evento: int = Field(
        default=1,
        ge=0,
        le=3650,
        description="Dias corridos desde a transação Pix, fraude, bloqueio ou cobrança.",
    )
    valor_afetado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor financeiro contestado ou perdido na ocorrência (R$).",
    )
    contestou_no_banco: bool = Field(
        default=False,
        description="Indica se já houve solicitação formal de MED ou contestação no banco.",
    )
    registrou_bo: bool = Field(
        default=False,
        description="Indica se já há Boletim de Ocorrência registrado (sem informar número).",
    )
    coacao_ou_falha_seguranca_banco: bool = Field(
        default=False,
        description=(
            "Invasão de app, bypass biométrico, transação atípica fora do perfil ou falha de "
            "segurança interna da instituição financeira (Súmula 479 STJ)."
        ),
    )
    tarifa_cobrada_em_pacote_essencial: bool = Field(
        default=False,
        description=(
            "Cobrança de tarifa bancária sobre conta de Serviços Essenciais gratuitos "
            "(Res. CMN nº 3.919/2010: até 4 saques, 2 extratos e 2 transferências/mês)."
        ),
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica se o banco demonstrou engano justificável compatível com boa-fé.",
    )
    data_evento: date | None = Field(
        default=None,
        description="Data opcional do evento (YYYY-MM-DD) para cálculo de prazos-limite.",
    )


class PixMedBancoResult(BaseModel):
    """Resultado determinístico para Pix MED, fraude bancária e pacote essencial."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    tipo_ocorrencia: Literal[
        "golpe_pix_vitima",
        "pix_bloqueado_recebedor",
        "fraude_conta_cartao",
        "tarifa_pacote_essencial",
    ]
    med_elegivel: bool
    rastreamento_multicamadas_ativo: bool
    prazo_med_dias: int
    devolucao_em_dobro: bool
    valor_restituicao_estimado: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class RotativoConsignadoInput(StrictZeroPIIModel):
    """Entrada anônima para teto do rotativo (100%) e margem consignável INSS/BPC/CLT."""

    modalidade: Literal["rotativo_cartao", "margem_consignavel"] = Field(
        default="rotativo_cartao",
        description="Modalidade avaliada: teto do rotativo/parcelado ou margem consignável.",
    )
    valor_divida_original: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor original da fatura/saldo levado ao rotativo ou parcelamento (R$).",
    )
    total_cobrado_com_juros: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor total já cobrado ou somado com juros e encargos (R$).",
    )
    ja_pagou_excesso: bool = Field(
        default=False,
        description="Indica se o valor acima do teto legal já foi efetivamente pago.",
    )
    perfil_consignado: Literal[
        "inss_aposentado_pensionista",
        "bpc_loas",
        "clt_privado",
    ] = Field(
        default="inss_aposentado_pensionista",
        description="Vínculo/benefício para apuração da margem consignável legal.",
    )
    renda_liquida_base: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Benefício líquido ou salário líquido base para cálculo da margem (R$).",
    )
    desconto_emprestimo_atual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Total mensal descontado atualmente em empréstimos consignados (R$).",
    )
    desconto_cartao_atual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Total mensal descontado em cartão consignado / cartão benefício (R$).",
    )
    taxa_juros_mensal_cobrada_pct: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("100.00"),
        description="Taxa de juros mensal (% a.m.) informada no contrato consignado.",
    )
    desconto_nao_autorizado: bool = Field(
        default=False,
        description="Indica desconto em folha ou benefício realizado sem autorização válida.",
    )
    dias_desde_concessao_inss: int = Field(
        default=90,
        ge=0,
        le=3650,
        description="Dias corridos desde a concessão do benefício INSS/BPC (regra 90d IN 138).",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica engano justificável compatível com boa-fé.",
    )


class RotativoConsignadoResult(BaseModel):
    """Resultado determinístico para teto do rotativo e margem consignável."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    modalidade: Literal["rotativo_cartao", "margem_consignavel"]
    violacao_teto_detectada: bool
    teto_legal_total: Decimal
    excesso_acima_teto: Decimal
    valor_restituicao_estimado: Decimal
    devolucao_em_dobro: bool
    limite_emprestimo_mensal: Decimal
    limite_cartao_mensal: Decimal
    limite_total_mensal: Decimal
    margem_disponivel_emprestimo: Decimal
    margem_disponivel_total: Decimal
    excesso_mensal_desconto: Decimal
    excede_teto_juros_inss: bool
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class SuperendividamentoInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação da Lei do Superendividamento (Lei nº 14.181/2021)."""

    renda_mensal_liquida: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda líquida mensal disponível da pessoa natural (R$).",
    )
    parcelas_dividas_consumo_mensais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Soma mensal das parcelas de dívidas de consumo (cartões, empréstimos, carnês, "
            "cheque especial e contas básicas em atraso, R$)."
        ),
    )
    dividas_excluidas_garantia_ou_fiscais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Soma mensal de dívidas excluídas pela lei (financiamento com garantia real, "
            "tributos, pensão alimentícia ou crédito rural, R$)."
        ),
    )
    total_dividas_consumo_acumulado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Montante total estimado das dívidas de consumo para referência do plano (R$).",
    )
    inclui_emprestimo_consignado: bool = Field(
        default=False,
        description="Há descontos de empréstimo consignado entre as dívidas de consumo.",
    )
    ja_repactuou_nos_ultimos_2_anos: bool = Field(
        default=False,
        description="Já utilizou repactuação judicial de superendividamento nos últimos 2 anos.",
    )


class SuperendividamentoResult(BaseModel):
    """Resultado determinístico da avaliação de superendividamento (Lei nº 14.181/2021)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    enquadra_superendividamento: bool
    compromete_minimo_existencial: bool
    minimo_existencial_decreto: Decimal
    renda_disponivel_para_dividas: Decimal
    sobra_apos_parcelas: Decimal
    deficit_mensal_minimo_existencial: Decimal
    comprometimento_dividas_pct: Decimal
    parcela_mensal_maxima_plano_5_anos: Decimal
    parcela_referencia_60x: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class NegativacaoInput(StrictZeroPIIModel):
    """Entrada anônima para inscrição e baixa em cadastros restritivos (SPC/Serasa)."""

    tipo_ocorrencia: Literal[
        "divida_paga_nao_baixada",
        "sem_notificacao_previa",
        "divida_mais_5_anos",
        "divida_inexistente_fraude",
    ] = Field(
        default="divida_paga_nao_baixada",
        description="Cenário de restrição em cadastro de inadimplentes.",
    )
    dias_uteis_apos_quitacao: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias úteis decorridos após o pagamento integral do débito ou acordo.",
    )
    recebeu_notificacao_previa: bool = Field(
        default=False,
        description="Recebeu comunicação prévia por escrito antes da negativação (CDC art. 43).",
    )
    anos_desde_vencimento_divida: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("100.0"),
        description="Anos decorridos desde o vencimento originário da dívida.",
    )
    outra_negativacao_legitima_preexistente: bool = Field(
        default=False,
        description="Possui outra inscrição legítima preexistente ativa (Súmula 385 STJ).",
    )
    valor_cobrado_ou_pago_indevido: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor indevidamente cobrado ou pago na dívida contestada (R$).",
    )
    ja_pagou_valor_indevido: bool = Field(
        default=False,
        description="Indica se pagou quantia indevida sob coação ou fraude.",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica engano justificável compatível com boa-fé.",
    )


class NegativacaoResult(BaseModel):
    """Resultado determinístico para negativação em cadastros de inadimplentes."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    tipo_ocorrencia: Literal[
        "divida_paga_nao_baixada",
        "sem_notificacao_previa",
        "divida_mais_5_anos",
        "divida_inexistente_fraude",
    ]
    direito_exclusao_imediata: bool
    cabimento_dano_moral: bool
    prazo_baixa_dias_uteis: int
    prazo_max_cadastro_anos: int
    devolucao_em_dobro: bool
    valor_restituicao_estimado: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


_CTRL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")

ModalidadeCreditoPf = Literal[
    "veiculos_pf",
    "outros_bens_pf",
    "pessoal_nao_consignado",
    "composicao_dividas",
    "consignado_inss",
    "consignado_publico",
    "consignado_privado",
    "cheque_especial",
    "cartao_rotativo",
    "cartao_parcelado",
]

EnquadramentoTema27 = Literal[
    "teto_regulatorio_excedido",
    "dentro_ou_abaixo_media",
    "acima_media_faixa_comum",
    "discrepancia_relevante",
    "discrepancia_substancial",
    "indeterminado_sem_referencia",
]


class JurosBancariosInput(StrictZeroPIIModel):
    """Entrada anônima para auditoria de juros PF vs. média BCB SGS (Tema 27 STJ)."""

    modalidade: ModalidadeCreditoPf = Field(
        default="veiculos_pf",
        description="Modalidade PF do Banco Central (10 séries oficiais SGS desde 2011-03).",
    )
    data_contratacao: date = Field(
        default=date(2026, 6, 15),
        description="Data aproximada de contratação do contrato (YYYY-MM-DD).",
    )
    tipo_taxa_informada: Literal["juros_remuneratorios", "cet", "estimada_pela_parcela"] = Field(
        default="juros_remuneratorios",
        description=(
            "Natureza da taxa informada: juros remuneratórios puros (comparável ao BCB SGS), "
            "CET (inclui IOF/tarifas/seguros — comparação preliminar) ou estimada pela parcela."
        ),
    )
    taxa_informada_pct: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("2000.00"),
        description=(
            "Taxa percentual informada no contrato (% a.m. ou % a.a., conforme periodicidade)."
        ),
    )
    periodicidade_taxa: Literal["mensal", "anual"] = Field(
        default="mensal",
        description="Periodicidade da taxa informada ('mensal' ou 'anual').",
    )
    taxa_anual_contrato_pct: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("10000.00"),
        description="Taxa anual expressa no contrato (opcional, checagem Súmula 541 STJ).",
    )
    valor_financiado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor financiado ou saldo médio de referência (R$).",
    )
    numero_parcelas: int = Field(
        default=0,
        ge=0,
        le=420,
        description="Número total de parcelas (apenas para modalidades com amortização Price).",
    )
    parcelas_pagas: int = Field(
        default=0,
        ge=0,
        le=420,
        description="Quantidade de parcelas já pagas.",
    )
    parcela_real_contrato: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Valor real da parcela cobrada no boleto/app (opcional, cheque > 3% / TIR).",
    )
    dias_ate_primeira_parcela: int = Field(
        default=30,
        ge=1,
        le=180,
        description="Dias entre liberação e 1º vencimento (ajuste de carência na Tabela Price).",
    )
    contrato_sem_taxa_expressa: bool = Field(
        default=False,
        description="Contrato não informa a taxa de juros pactuada (Súmula 530 STJ).",
    )
    taxa_media_bcb_manual_am_pct: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        le=Decimal("100.00"),
        description="Taxa média mensal BCB manual opcional (% a.m.), se fora da base offline.",
    )

    @model_validator(mode="after")
    def _validate_consistency(self) -> JurosBancariosInput:
        if self.parcelas_pagas > self.numero_parcelas:
            raise ValueError("`parcelas_pagas` não pode ser maior que `numero_parcelas`.")
        if self.tipo_taxa_informada == "estimada_pela_parcela":
            if self.modalidade in ("cheque_especial", "cartao_rotativo"):
                raise ValueError(
                    "Não é possível estimar taxa pela parcela em modalidades rotativas "
                    "(cheque_especial / cartao_rotativo)."
                )
            if self.valor_financiado <= Decimal("0.00"):
                raise ValueError(
                    "Para `estimada_pela_parcela`, informe `valor_financiado` maior que zero."
                )
            if self.numero_parcelas < 1:
                raise ValueError("Para `estimada_pela_parcela`, informe `numero_parcelas` >= 1.")
            if self.parcela_real_contrato is None or self.parcela_real_contrato <= Decimal("0.00"):
                raise ValueError(
                    "Para `estimada_pela_parcela`, informe `parcela_real_contrato` maior que zero."
                )
        elif not self.contrato_sem_taxa_expressa and self.taxa_informada_pct is None:
            raise ValueError(
                "Informe `taxa_informada_pct` ou marque `contrato_sem_taxa_expressa=true` "
                "(Súmula 530 STJ)."
            )
        return self


class JurosBancariosResult(BaseModel):
    """Resultado determinístico da auditoria de juros PF contra o BCB SGS (Tema 27 STJ)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    modalidade: ModalidadeCreditoPf
    modalidade_label: str
    tipo_amortizacao: Literal["price_prefixado", "rotativo"]
    data_contratacao: date
    mes_referencia_bcb: str | None = None
    usou_fallback_ultimo_mes_bcb: bool = False
    fonte_dados_bcb: Literal[
        "catalogo_local",
        "manual",
        "catalogo_nao_baixado",
        "fora_da_janela_bcb",
    ]
    sgs_codigo_am: int
    sgs_codigo_aa: int
    tipo_taxa_informada: Literal["juros_remuneratorios", "cet", "estimada_pela_parcela"]
    confianca_comparacao: Literal[
        "alta_juros_remuneratorios",
        "preliminar_cet_ou_estimada",
        "sem_taxa_expressa_sumula_530",
        "sem_referencia_bcb",
    ]
    taxa_contrato_am_pct: Decimal | None = None
    taxa_contrato_aa_pct: Decimal | None = None
    taxa_media_bcb_am_pct: Decimal | None = None
    taxa_media_bcb_aa_pct: Decimal | None = None
    razao_sobre_media_bcb: Decimal | None = None
    excesso_pontos_percentuais_am: Decimal | None = None
    enquadramento_tema_27: EnquadramentoTema27
    violacao_teto_regulatorio: bool = False
    teto_regulatorio_am_pct: Decimal | None = None
    capitalizacao_mensal_sumula_541: bool | None = None
    parcela_teorica_contrato: Decimal | None = None
    parcela_referencia_bcb: Decimal | None = None
    economia_mensal_estimada: Decimal = Decimal("0.00")
    diferenca_nominal_pagas: Decimal = Decimal("0.00")
    economia_estimada_vincendas: Decimal = Decimal("0.00")
    economia_total_nominal_estimada: Decimal = Decimal("0.00")
    divergencia_parcela_detectada: bool = False
    diferenca_parcela_real_vs_teorica: Decimal | None = None
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class ConsultarInstituicaoBcbRdrInput(StrictZeroPIIModel):
    """Entrada estrita para consulta offline ao BCB RDR (Ranking de Reclamações)."""

    consulta: StrictStr = Field(
        description="Nome comercial, razão social, apelido ou 8 primeiros dígitos do CNPJ."
    )
    porte: Literal["todos", "top15", "demais"] = Field(
        default="todos",
        description="Filtro de porte: todos, top15 (>4M clientes / Top 15) ou demais.",
    )
    limite: StrictInt = Field(default=10, ge=1, le=50)

    @field_validator("consulta", mode="before")
    @classmethod
    def _validate_consulta_strict(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("'consulta' deve ser string.")
        if _CTRL_CHAR_RE.search(value):
            raise ValueError("'consulta' não pode conter caracteres de controle ASCII.")
        stripped = value.strip()
        if not (2 <= len(stripped) <= 120):
            raise ValueError("'consulta' deve ter entre 2 e 120 caracteres.")
        return stripped


class InstituicaoBcbRdrItem(BaseModel):
    """Indicadores regulatórios públicos de uma instituição/conglomerado no BCB RDR."""

    model_config = ConfigDict(extra="forbid")

    cnpj8: str | None = None
    nome: str
    tipo: Literal["conglomerado", "banco_financeira"]
    porte: Literal["top15", "demais"]
    ultimo_trimestre: str
    clientes_ccs_scr: int
    indice_reclamacoes: Decimal | None = None
    reg_procedentes: int
    reg_outras: int
    nao_reguladas: int
    total_reclamacoes: int
    hist_indice_reclamacoes: list[Decimal | None] = Field(default_factory=list)


class InstituicaoConsumidorGovItem(BaseModel):
    """Indicadores públicos agregados de uma instituição no Consumidor.gov.br (Senacon/MJSP)."""

    model_config = ConfigDict(extra="forbid")

    id_consumidor_gov: str
    nome_fantasia: str
    razao_social: str
    segmento: Literal["bancos_financeiras_cartoes", "pagamentos_eletronicos"]
    indice_solucao_pct: Decimal | None = None
    indice_satisfacao: Decimal | None = None
    prazo_medio_resposta_dias: Decimal | None = None
    reclamacoes_respondidas_pct: Decimal | None = None


class ConsultarInstituicaoBcbRdrResult(BaseModel):
    """Resultado da consulta offline ao BCB RDR (+ Consumidor.gov.br opcional)."""

    model_config = ConfigDict(extra="forbid")

    consulta: str
    porte_filtrado: Literal["todos", "top15", "demais"]
    limite: int
    fonte_dados: Literal["catalogo_local", "catalogo_nao_baixado"]
    trimestre_referencia: str | None = None
    trimestres_historico: list[str] = Field(default_factory=list)
    total_encontrado: int
    resultados: list[InstituicaoBcbRdrItem] = Field(default_factory=list)
    consumidor_gov_disponivel: bool = False
    consumidor_gov_periodo_dias: int | None = None
    consumidor_gov_coleta_em: str | None = None
    total_consumidor_gov_encontrado: int = 0
    resultados_consumidor_gov: list[InstituicaoConsumidorGovItem] = Field(default_factory=list)
    aviso_metodologico_consumidor_gov: str = ""
    resumo: str
    orientacao_canais: str
    aviso_nao_comercial: str
    citacoes: list[LegalCitation] = Field(default_factory=list)
    aviso_legal: str


__all__ = [
    "ConsultarInstituicaoBcbRdrInput",
    "ConsultarInstituicaoBcbRdrResult",
    "EnquadramentoTema27",
    "FinanceiroStatus",
    "InstituicaoBcbRdrItem",
    "InstituicaoConsumidorGovItem",
    "JecRoutingInfo",
    "JurosBancariosInput",
    "JurosBancariosResult",
    "ModalidadeCreditoPf",
    "NegativacaoInput",
    "NegativacaoResult",
    "PixMedBancoInput",
    "PixMedBancoResult",
    "RotativoConsignadoInput",
    "RotativoConsignadoResult",
    "SuperendividamentoInput",
    "SuperendividamentoResult",
]
