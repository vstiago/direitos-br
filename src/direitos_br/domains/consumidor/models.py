"""Modelos Pydantic v2 Zero-PII do domínio `consumidor`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import StrictZeroPIIModel


class ConsumidorStatus(StrEnum):
    """Classificação determinística do direito do consumidor avaliado."""

    DIREITO_CONFIGURADO = "direito_configurado"
    PENDENTE_PRAZO_FORNECEDOR = "pendente_prazo_fornecedor"
    ELEGIVEL_COM_RESSALVAS = "elegivel_com_ressalvas"
    PRAZO_EXPIRADO_OU_NAO_APLICAVEL = "prazo_expirado_ou_nao_aplicavel"


class JecRoutingInfo(BaseModel):
    """Enquadramento de competência nos Juizados Especiais Cíveis (Lei nº 9.099/1995)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor_causa_referencia: Decimal | None = None
    salario_minimo_referencia: Decimal
    limite_jec_sem_advogado: Decimal
    limite_jec_com_advogado: Decimal
    via_recomendada: Literal[
        "jec_sem_advogado",
        "jec_com_advogado",
        "justica_comum",
        "valor_nao_informado",
    ]
    resumo: str


class CdcInput(StrictZeroPIIModel):
    """Entrada anônima para direitos do Código de Defesa do Consumidor."""

    tipo_caso: Literal[
        "arrependimento",
        "vicio_produto",
        "vicio_servico",
        "cobranca_indevida",
    ]
    compra_fora_estabelecimento: bool = Field(
        default=False,
        description="Compra pela internet, telefone, catálogo ou fora da loja física.",
    )
    dias_desde_recebimento_ou_assinatura: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos desde a assinatura ou recebimento do produto/serviço.",
    )
    bem_duravel: bool = Field(
        default=True,
        description="True para produto/serviço durável (90d); False para não durável (30d).",
    )
    vicio_oculto: bool = Field(
        default=False,
        description="Defeito de fabricação que só se manifestou posteriormente.",
    )
    dias_desde_constatacao_vicio: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos desde a ciência/constatação do vício ou reclamação.",
    )
    garantia_contratual_dias: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Prazo de garantia contratual (certificado do fabricante) em dias.",
    )
    produto_essencial: bool = Field(
        default=False,
        description=(
            "Produto essencial (geladeira, fogão, computador de trabalho, aparelho médico)."
        ),
    )
    dias_em_reparo: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos em assistência técnica aguardando reparo do produto.",
    )
    valor_pago: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor pago pelo produto ou serviço (R$).",
    )
    valor_frete: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor pago pelo frete de envio (R$).",
    )
    valor_cobrado_indevidamente: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor cobrado em excesso ou indevidamente (R$).",
    )
    ja_pagou_cobranca_indevida: bool = Field(
        default=False,
        description="Indica se a quantia cobrada indevidamente já foi paga pelo consumidor.",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica se o fornecedor demonstrou engano justificável compatível com boa-fé.",
    )
    servico_nao_solicitado: bool = Field(
        default=False,
        description="Produto enviado ou serviço ativado sem solicitação prévia (art. 39 III CDC).",
    )


class CdcResult(BaseModel):
    """Resultado determinístico para casos do Código de Defesa do Consumidor."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: ConsumidorStatus
    tipo_caso: Literal[
        "arrependimento",
        "vicio_produto",
        "vicio_servico",
        "cobranca_indevida",
    ]
    valor_restituicao_estimado: Decimal
    devolucao_em_dobro: bool
    prazo_garantia_total_dias: int
    prazo_sanar_vicio_dias: int
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class AnacVooInput(StrictZeroPIIModel):
    """Entrada anônima para direitos do passageiro aéreo (Resolução ANAC nº 400/2016)."""

    tipo_ocorrencia: Literal[
        "atraso",
        "cancelamento",
        "pretericao",
        "alteracao_programada",
        "desistencia_24h",
        "bagagem_extraviada",
        "bagagem_avariada",
    ]
    tipo_voo: Literal["domestico", "internacional"] = Field(
        default="domestico",
        description="Trecho doméstico ou internacional.",
    )
    horas_espera: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("240.0"),
        description="Tempo total de espera no aeroporto em horas.",
    )
    necessita_pernoite: bool = Field(
        default=False,
        description="Exige pernoite antes do próximo voo disponível.",
    )
    no_domicilio: bool = Field(
        default=False,
        description="Passageiro encontra-se no aeroporto de seu domicílio.",
    )
    forca_maior_ou_clima: bool = Field(
        default=False,
        description="Ocorrência atribuída a meteorologia adversa ou caso fortuito/força maior.",
    )
    fechamento_fronteira_aeroporto: bool = Field(
        default=False,
        description="Fechamento de fronteiras ou aeroporto por determinação de autoridade.",
    )
    valor_passagem: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor total pago pela passagem ou trecho afetado (R$).",
    )
    cotacao_des_brl: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        description="Cotação do Direito Especial de Saque (DES) em R$ para conversão opcional.",
    )
    dias_antecedencia_compra: int = Field(
        default=0,
        ge=0,
        le=730,
        description="Dias de antecedência entre a compra e a data do voo (regra 24h/7d).",
    )
    horas_desde_compra: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Horas decorridas desde o recebimento do comprovante da passagem.",
    )
    horas_aviso_previo_alteracao: Decimal = Field(
        default=Decimal("72.0"),
        ge=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Antecedência (horas) com que a companhia comunicou alteração programada.",
    )
    minutos_alteracao_horario: int = Field(
        default=0,
        ge=0,
        le=10080,
        description="Diferença de horário (minutos) em alteração programada.",
    )
    dias_bagagem_extraviada: int = Field(
        default=0,
        ge=0,
        le=365,
        description="Dias corridos em que a bagagem despachada permanece extraviada.",
    )
    dias_desde_recebimento_bagagem: int = Field(
        default=0,
        ge=0,
        le=365,
        description="Dias corridos desde a retirada/recebimento da bagagem avariada/violada.",
    )
    despesas_emergenciais_bagagem: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Gastos emergenciais fora do domicílio sem a bagagem (R$).",
    )
    fez_declaracao_especial_valor: bool = Field(
        default=False,
        description="Passageiro realizou declaração especial de valor no despacho.",
    )


class AnacVooResult(BaseModel):
    """Resultado determinístico para ocorrências de transporte aéreo (ANAC Res. 400)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    versao_regras_anac: str
    status: ConsumidorStatus
    tipo_ocorrencia: Literal[
        "atraso",
        "cancelamento",
        "pretericao",
        "alteracao_programada",
        "desistencia_24h",
        "bagagem_extraviada",
        "bagagem_avariada",
    ]
    assistencia_material: list[str]
    alternativas_disponiveis: list[str]
    compensacao_pretericao_des: int
    compensacao_pretericao_brl: Decimal | None = None
    limite_bagagem_des: int
    limite_bagagem_brl: Decimal | None = None
    reembolso_estimado_brl: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class ProdistEventoInput(StrictZeroPIIModel):
    """Evento individual de interrupção para apuração independente de DICRI ou DISE."""

    duracao_horas: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("2000.0"),
        description="Duração contínua da interrupção do evento em horas.",
    )
    dicri_limite_horas: Decimal | None = Field(
        default=None,
        gt=Decimal("0.0"),
        le=Decimal("2000.0"),
        description="Limite individual DICRI aplicável ao conjunto/tensão (horas).",
    )
    dia_critico: bool = Field(
        default=False,
        description="True se o evento ocorreu em dia crítico (apuração DICRI).",
    )
    situacao_emergencia: bool = Field(
        default=False,
        description=(
            "True se o evento ocorreu em situação de emergência (REN 1.137/2025 — DISE; "
            "não expurgável acima de 24h urbana / 48h rural)."
        ),
    )
    data_evento: date | None = Field(
        default=None,
        description="Data de início do evento (YYYY-MM-DD) para checagem de vigência DISE.",
    )
    expurgo_item_178_180a: bool = Field(
        default=False,
        description=(
            "True para eventos expurgáveis (falha interna, inadimplência, racionamento, "
            "alívio de carga ONS ou origem externa — itens 178/180-A PRODIST Mód. 8)."
        ),
    )


class ProdistCompensacaoInput(StrictZeroPIIModel):
    """Entrada anônima para cálculo financeiro determinístico PRODIST Módulo 8 v14."""

    grupo_tensao: Literal["bt", "mt", "at"] = Field(
        default="bt",
        description="Grupo de tensão da unidade consumidora ('bt', 'mt' ou 'at').",
    )
    janela: Literal["mensal", "trimestral", "anual"] = Field(
        default="mensal",
        description="Janela de apuração de DIC/FIC/DMIC ('mensal', 'trimestral' ou 'anual').",
    )
    dic_apurado_horas: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Indicador DIC apurado na janela (horas).",
    )
    dic_limite_horas: Decimal | None = Field(
        default=None,
        gt=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Limite DICp da unidade na janela (horas); obrigatório para cálculo de FIC.",
    )
    fic_apurado: int | None = Field(
        default=None,
        ge=0,
        le=10000,
        description="Indicador FIC apurado na janela (contagem adimensional de interrupções).",
    )
    fic_limite: int | None = Field(
        default=None,
        gt=0,
        le=10000,
        description="Limite FICp da unidade na janela (contagem adimensional de interrupções).",
    )
    dmic_apurado_horas: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Indicador DMIC apurado na janela (horas).",
    )
    dmic_limite_horas: Decimal | None = Field(
        default=None,
        gt=Decimal("0.0"),
        le=Decimal("8760.0"),
        description="Limite DMICp da unidade na janela (horas).",
    )
    ja_compensado_na_janela_brl: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("100000000.00"),
        description="Valor já compensado anteriormente na mesma janela para abatimento (R$).",
    )
    eusdb_medio_brl: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("100000000.00"),
        description="Modo direto: EUSDBmédio (parcela TUSD Fio B) informado na fatura (R$).",
    )
    consumo_medio_kwh: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("100000000.0"),
        description="Consumo médio mensal (kWh) para cálculo de EUSDBmédio (BT/A4).",
    )
    tusd_fio_b_kwh: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Tarifa TUSD Fio B em R$/kWh para cálculo de EUSDBmédio.",
    )
    demanda_contratada_kw: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("1000000.0"),
        description="Demanda contratada (kW) para cálculo de EUSDBmédio em A4.",
    )
    tusd_fio_b_kw: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("10000.0"),
        description="Parcela TUSD Fio B de demanda (R$/kW) para cálculo em A4.",
    )
    fatura_media_brl: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("100000000.00"),
        description="Modo aproximado: fatura média mensal (R$) usada como proxy com alerta.",
    )
    tsee_consumo_ate_80kwh: bool = Field(
        default=False,
        description="Indica unidade TSEE isenta <= 80 kWh (gera alerta de base pré-subsídio CDE).",
    )
    expurgo_item_178_180a: bool = Field(
        default=False,
        description=(
            "True quando a janela inteira é expurgável (itens 178/180-A); não expurga eventos "
            "DISE em situação de emergência sem marcação própria de expurgo."
        ),
    )
    eventos: list[ProdistEventoInput] = Field(
        default_factory=list,
        description="Eventos individuais para apuração independente de DICRI e DISE.",
    )


class ProdistCompensacaoResult(BaseModel):
    """Memória de cálculo determinística PRODIST Módulo 8 Versão 14."""

    model_config = ConfigDict(extra="forbid")

    modo_eusdb: Literal[
        "direto",
        "calculado_kwh",
        "calculado_a4",
        "estimativa_fatura",
        "indisponivel",
    ]
    eusdb_aproximado: bool
    eusdb_medio_utilizado_brl: Decimal | None = None
    janela: Literal["mensal", "trimestral", "anual"]
    grupo_tensao: Literal["bt", "mt", "at"]
    compensacao_dic_brl: Decimal
    compensacao_fic_brl: Decimal
    compensacao_dmic_brl: Decimal
    indicador_vencedor_janela: Literal["dic", "fic", "dmic", "nenhum"]
    maior_indicador_janela_brl: Decimal
    ja_compensado_descontado_brl: Decimal
    compensacao_janela_liquida_brl: Decimal
    compensacao_dicri_brl: Decimal
    compensacao_dise_brl: Decimal | None = None
    teto_18x_eusdb_brl: Decimal | None = None
    total_compensacao_estimada_brl: Decimal
    abaixo_piso_minimo: bool
    teto_18x_atingido: bool
    expurgado: bool
    ressalvas: list[str]


class AneelEnergiaInput(StrictZeroPIIModel):
    """Entrada anônima para direitos do consumidor de energia elétrica (ANEEL REN 1.000/2021)."""

    tipo_ocorrencia: Literal[
        "dano_eletrico_pid",
        "interrupcao_continuidade",
        "corte_indevido",
        "religacao_atrasada",
    ]
    zona: Literal["urbana", "rural"] = Field(
        default="urbana",
        description="Localização da unidade consumidora ('urbana' ou 'rural').",
    )
    dias_desde_dano: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos desde a provável ocorrência do dano elétrico (PID).",
    )
    equipamento_refrigeracao_ou_medicamento: bool = Field(
        default=False,
        description="Equipamento usado para alimentos perecíveis ou medicamentos.",
    )
    valor_estimado_dano: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor estimado do conserto ou substituição do aparelho (R$).",
    )
    horas_sem_energia: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("2000.0"),
        description="Duração da interrupção contínua de energia (horas).",
    )
    origem_externa_distribuicao: bool = Field(
        default=False,
        description=(
            "Interrupção atribuída exclusivamente a falha externa ao sistema da distribuidora."
        ),
    )
    violou_limite_dic_fic_dmic: bool = Field(
        default=False,
        description="Houve violação dos indicadores individuais DIC, FIC ou DMIC na fatura.",
    )
    horas_desde_pedido_religacao: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Horas decorridas desde solicitação ou quitação para religação.",
    )
    data_ocorrencia: date | None = Field(
        default=None,
        description="Data do evento/dano (YYYY-MM-DD) para corte temporal da REN 1.137/2025.",
    )
    ocorreu_em_emergencia_ou_calamidade: bool = Field(
        default=False,
        description=(
            "Indica se o dano elétrico (PID) ocorreu durante emergência/calamidade "
            "(art. 621, VIII revogado pela REN 1.137/2025 desde 30/10/2025)."
        ),
    )
    compensacao_prodist: ProdistCompensacaoInput | None = Field(
        default=None,
        description="Dados opcionais para cálculo determinístico PRODIST Módulo 8 v14.",
    )


class AneelEnergiaResult(BaseModel):
    """Resultado determinístico para ocorrências de energia elétrica (ANEEL REN 1.000)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: ConsumidorStatus
    tipo_ocorrencia: Literal[
        "dano_eletrico_pid",
        "interrupcao_continuidade",
        "corte_indevido",
        "religacao_atrasada",
    ]
    prazo_vistoria_quantidade: int
    prazo_vistoria_unidade: Literal["horas", "dias_corridos", "dias_uteis"]
    prazo_resposta_dias: int
    prazo_ressarcimento_dias: int
    compensacao_fatura_cabivel: bool
    prazo_religacao_horas: int
    religacao_gratuita: bool
    calculo_compensacao: ProdistCompensacaoResult | None = None
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class AneelTarifaBrancaInput(StrictZeroPIIModel):
    """Entrada anônima para simulação conservadora da Tarifa Branca (REN ANEEL nº 1.000/2021)."""

    consumo_mensal_kwh: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("1000000.0"),
        description="Consumo médio mensal estimado (kWh).",
    )
    tipo_ligacao: Literal["monofasico", "bifasico", "trifasico"] = Field(
        default="monofasico",
        description=(
            "Tipo de ligação para piso de custo de disponibilidade (art. 291: 30/50/100 kWh; "
            "bifásico 2 condutores usa 30 kWh — informe 'monofasico' nesse caso)."
        ),
    )
    tarifa_convencional_kwh: Decimal = Field(
        gt=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Tarifa homologada Convencional (TUSD+TE, R$/kWh, sem tributos).",
    )
    tarifa_ponta_kwh: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Tarifa homologada Branca — posto Ponta (R$/kWh, sem tributos).",
    )
    tarifa_intermediario_kwh: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Tarifa homologada Branca — posto Intermediário (R$/kWh, sem tributos).",
    )
    tarifa_fora_ponta_kwh: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Tarifa homologada Branca — posto Fora Ponta (R$/kWh, sem tributos).",
    )
    pct_ponta_informado: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("100.0"),
        description="Percentual opcional de consumo na Ponta (0 a 100%).",
    )
    pct_inter_informado: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("100.0"),
        description="Percentual opcional de consumo no Intermediário (0 a 100%).",
    )
    elegivel_tsee_ou_desconto_social: bool = Field(
        default=False,
        description="Se True, bloqueia Tarifa Branca (vedada na Baixa Renda / TSEE / Desconto).",
    )
    possui_geracao_distribuida: bool = Field(
        default=False,
        description="Indica micro/minigeração distribuída (SCEE) para alerta Tarifa Hora Certa.",
    )
    icms_aliquota: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        lt=Decimal("1.0"),
        description="Alíquota opcional de ICMS em fração decimal (ex.: 0.18 para 18%).",
    )
    pis_cofins_aliquota: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        lt=Decimal("1.0"),
        description="Alíquota opcional de PIS/COFINS em fração decimal (ex.: 0.05 para 5%).",
    )
    cosip_fixa_brl: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("10000.00"),
        description="Valor fixo mensal opcional de COSIP/CIP (R$).",
    )

    @field_validator(
        "consumo_mensal_kwh",
        "tarifa_convencional_kwh",
        "tarifa_ponta_kwh",
        "tarifa_intermediario_kwh",
        "tarifa_fora_ponta_kwh",
        "pct_ponta_informado",
        "pct_inter_informado",
        "icms_aliquota",
        "pis_cofins_aliquota",
        "cosip_fixa_brl",
        mode="before",
    )
    @classmethod
    def _reject_non_finite(cls, value: object) -> object:
        if isinstance(value, Decimal) and not value.is_finite():
            raise ValueError("Valores decimais devem ser finitos (não NaN/Infinity).")
        if isinstance(value, str) and value.strip().lower() in {
            "nan",
            "inf",
            "+inf",
            "-inf",
            "infinity",
            "+infinity",
            "-infinity",
        }:
            raise ValueError("Valores decimais devem ser finitos (não NaN/Infinity).")
        return value

    @model_validator(mode="after")
    def _validate_rates_and_profile(self) -> AneelTarifaBrancaInput:
        icms = self.icms_aliquota if self.icms_aliquota is not None else Decimal("0")
        pis = self.pis_cofins_aliquota if self.pis_cofins_aliquota is not None else Decimal("0")
        if icms + pis >= Decimal("1"):
            raise ValueError(
                "icms_aliquota + pis_cofins_aliquota deve ser estritamente menor que 1."
            )
        has_p = self.pct_ponta_informado is not None
        has_i = self.pct_inter_informado is not None
        if has_p != has_i:
            raise ValueError(
                "Informe `pct_ponta_informado` e `pct_inter_informado` juntos, ou omita ambos."
            )
        if (
            self.pct_ponta_informado is not None
            and self.pct_inter_informado is not None
            and self.pct_ponta_informado + self.pct_inter_informado > Decimal("100")
        ):
            raise ValueError("pct_ponta_informado + pct_inter_informado não pode exceder 100%.")
        return self


class AneelTarifaBrancaCenario(BaseModel):
    """Cenário comparativo determinístico entre Convencional e Tarifa Branca."""

    model_config = ConfigDict(extra="forbid")

    nome: Literal["conservador_estresse", "perfil_informado", "otimista"]
    pct_ponta: Decimal
    pct_intermediario: Decimal
    pct_fora_ponta: Decimal
    consumo_faturado_kwh: Decimal
    valor_convencional_brl: Decimal
    valor_branca_brl: Decimal
    diferenca_brl: Decimal
    economia_percentual: Decimal | None = None
    vantajosa: bool
    piso_disponibilidade_aplicado: bool


class AneelTarifaBrancaResult(BaseModel):
    """Resultado conservador da simulação de Tarifa Branca e aviso Tarifa Hora Certa."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    elegivel_tarifa_branca: bool
    bloqueio_motivo: str | None = None
    custo_disponibilidade_kwh: int
    piso_disponibilidade_aplicado: bool
    tributos_aplicados: bool
    tributos_divisor: Decimal | None = None
    cosip_aplicada_brl: Decimal
    pct_ponta_equilibrio_max: Decimal | None = None
    cenarios: list[AneelTarifaBrancaCenario]
    recomendacao: Literal[
        "bloqueada_baixa_renda",
        "manter_convencional",
        "avaliar_com_medicao_horaria",
        "favoravel_com_cautela",
    ]
    aviso_hora_certa: str | None = None
    aviso_geracao_distribuida: str | None = None
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class AnatelTelecomInput(StrictZeroPIIModel):
    """Entrada anônima para direitos em telecomunicações (Novo RGC Anatel Res. 765/2023)."""

    tipo_ocorrencia: Literal[
        "contestacao_fatura",
        "cancelamento",
        "interrupcao_servico",
        "suspensao_indevida",
    ]
    servico: Literal[
        "banda_larga",
        "telefonia_movel",
        "telefonia_fixa",
        "tv_assinatura",
        "combo",
    ] = Field(
        default="banda_larga",
        description="Serviço de telecomunicações contratado.",
    )
    dias_desde_cobranca: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos desde a data da cobrança contestada.",
    )
    valor_contestado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor contestado na fatura ou cobrança (R$).",
    )
    ja_pagou_valor_contestado: bool = Field(
        default=False,
        description="Indica se o valor contestado já foi pago.",
    )
    dias_sem_resposta_contestacao: int = Field(
        default=0,
        ge=0,
        le=365,
        description="Dias corridos aguardando resposta após protocolo de contestação.",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Operadora demonstrou engano justificável compatível com boa-fé.",
    )
    canal_cancelamento: Literal["com_atendente", "sem_atendente_digital"] = Field(
        default="sem_atendente_digital",
        description="Canal utilizado no pedido de rescisão contratual.",
    )
    em_fidelidade: bool = Field(
        default=False,
        description="Contrato possui prazo de permanência (fidelidade) vigente.",
    )
    meses_fidelidade_total: int = Field(
        default=12,
        ge=1,
        le=36,
        description="Prazo total de fidelidade pactuado em meses.",
    )
    meses_restantes_fidelidade: int = Field(
        default=0,
        ge=0,
        le=36,
        description="Meses faltantes para o término da fidelidade.",
    )
    valor_multa_fidelidade_integral: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor total do benefício/multa base proporcionalizável na rescisão (R$).",
    )
    descumprimento_operadora_ou_aumento_indevido: bool = Field(
        default=False,
        description="Cancelamento motivado por falha da operadora ou reajuste fora das regras.",
    )
    horas_sem_servico: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("744.0"),
        description="Total de horas de interrupção do serviço no ciclo de faturamento.",
    )
    valor_mensal_plano: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor mensal da assinatura do serviço afetado (R$).",
    )
    recebeu_aviso_previo_15d: bool = Field(
        default=False,
        description="Operadora enviou notificação prévia de inadimplência com >= 15 dias.",
    )
    havia_contestacao_aberta: bool = Field(
        default=False,
        description="Existia contestação de débito em análise quando houve suspensão.",
    )


class AnatelTelecomResult(BaseModel):
    """Resultado determinístico para demandas de telecomunicações (Novo RGC Anatel)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: ConsumidorStatus
    tipo_ocorrencia: Literal[
        "contestacao_fatura",
        "cancelamento",
        "interrupcao_servico",
        "suspensao_indevida",
    ]
    suspensao_cobranca_valor_contestado: bool
    devolucao_em_dobro: bool
    valor_restituicao_estimado: Decimal
    multa_fidelidade_proporcional: Decimal
    desconto_interrupcao_estimado: Decimal
    efeito_cancelamento_imediato: bool
    prazo_cancelamento_dias_uteis: int
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class AnsPlanoSaudeInput(StrictZeroPIIModel):
    """Entrada anônima para prazos e negativa de cobertura em planos de saúde (ANS)."""

    tipo_demanda: Literal[
        "prazo_atendimento",
        "negativa_cobertura_rol",
        "negativa_fora_do_rol",
        "atraso_autorizacao_ou_reembolso",
    ]
    categoria_atendimento: Literal[
        "urgencia_emergencia",
        "laboratorio_analises_clinicas",
        "consulta_basica",
        "consulta_odontologica",
        "terapias_multidisciplinares",
        "exames_diagnostico_terapia_ambulatorial",
        "hospital_dia",
        "consulta_especialidade",
        "procedimento_alta_complexidade",
        "internacao_eletiva",
    ] = Field(
        default="consulta_especialidade",
        description="Categoria assistencial conforme tabela da RN ANS nº 566/2022.",
    )
    dias_uteis_espera: int = Field(
        default=0,
        ge=0,
        le=365,
        description="Dias úteis aguardando agendamento/realização na rede credenciada.",
    )
    dias_uteis_sem_resposta_operadora: int = Field(
        default=0,
        ge=0,
        le=365,
        description="Dias úteis sem resposta conclusiva da operadora (RN 623/2024).",
    )
    carencia_cumprida: bool = Field(
        default=True,
        description="Carência contratual aplicável já cumprida (24h urgência / demais regras).",
    )
    plano_segmentacao_compativel: bool = Field(
        default=True,
        description=(
            "Segmentação contratada (ambulatorial/hospitalar/obstétrica/odonto) compatível."
        ),
    )
    valor_procedimento_ou_reembolso: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor estimado do procedimento, exame ou reembolso pleiteado (R$).",
    )
    prescricao_profissional_habilitado: bool = Field(
        default=True,
        description="Pedido assinado por médico ou cirurgião-dentista habilitado.",
    )
    sem_negativa_expressa_ou_par_ans: bool = Field(
        default=True,
        description="Inexiste decisão expressa de não incorporação ou PAR pendente na ANS.",
    )
    sem_alternativa_adequada_no_rol: bool = Field(
        default=True,
        description="Ausência de alternativa terapêutica equivalente no Rol da ANS.",
    )
    evidencia_cientifica_alto_nivel: bool = Field(
        default=True,
        description="Comprovação científica de eficácia e segurança (CONITEC/NATJUS).",
    )
    registro_anvisa: bool = Field(
        default=True,
        description="Medicamento ou tecnologia possui registro válido na ANVISA.",
    )
    houve_pedido_previo_operadora: bool = Field(
        default=True,
        description="Beneficiário já solicitou previamente à operadora com negativa ou omissão.",
    )


class AnsPlanoSaudeResult(BaseModel):
    """Resultado determinístico para prazos e negativa de cobertura ANS."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: ConsumidorStatus
    tipo_demanda: Literal[
        "prazo_atendimento",
        "negativa_cobertura_rol",
        "negativa_fora_do_rol",
        "atraso_autorizacao_ou_reembolso",
    ]
    prazo_maximo_atendimento_dias_uteis: int
    prazo_resposta_rn623_dias_uteis: int
    prazo_atendimento_excedido: bool
    prazo_resposta_excedido: bool
    criterios_adi7265_atendidos: int
    criterios_adi7265_pendentes: list[str]
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


__all__ = [
    "AnacVooInput",
    "AnacVooResult",
    "AnatelTelecomInput",
    "AnatelTelecomResult",
    "AneelEnergiaInput",
    "AneelEnergiaResult",
    "AneelTarifaBrancaCenario",
    "AneelTarifaBrancaInput",
    "AneelTarifaBrancaResult",
    "AnsPlanoSaudeInput",
    "AnsPlanoSaudeResult",
    "CdcInput",
    "CdcResult",
    "ConsumidorStatus",
    "JecRoutingInfo",
    "ProdistCompensacaoInput",
    "ProdistCompensacaoResult",
    "ProdistEventoInput",
]
