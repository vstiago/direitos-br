"""Modelos Pydantic v2 Zero-PII do domínio `saude`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from direitos_br.core.citations import (
    AVISO_LEGAL_SAUDE,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.zero_pii import StrictZeroPIIModel


class SaudeStatus(StrEnum):
    """Classificação determinística da orientação ou direito de acesso no SUS."""

    DIREITO_CONFIGURADO = "direito_configurado"
    REQUER_DOCUMENTACAO = "requer_documentacao"
    FORA_DO_ELENCO_OU_CRITERIO = "fora_do_elenco_ou_criterio"
    ORIENTACAO_PREVENTIVA = "orientacao_preventiva"
    VIA_JUDICIAL_EXCEPCIONAL = "via_judicial_excepcional"


IndicacaoFarmaciaPopular = Literal[
    "hipertensao",
    "diabetes",
    "asma",
    "osteoporose",
    "dislipidemia",
    "rinite",
    "parkinson",
    "glaucoma",
    "diabetes_dcv",
    "anticoncepcao",
    "incontinencia_fraldas",
    "dignidade_menstrual",
    "outra_fora_elenco",
]


class FarmaciaPopularInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação no Programa Farmácia Popular e Dignidade Menstrual."""

    tipo_solicitacao: Literal[
        "medicamento_continuo",
        "anticoncepcional",
        "diabetes_dcv_dapagliflozina",
        "fralda_geriatrica",
        "dignidade_menstrual",
    ] = Field(
        default="medicamento_continuo",
        description="Tipo de item solicitado no PFPB (medicamento, fralda ou absorventes).",
    )
    indicacao_clinica: IndicacaoFarmaciaPopular = Field(
        default="hipertensao",
        description="Indicação clínica entre as 12 contempladas pelo PFPB ou fora do elenco.",
    )
    idade: int = Field(default=40, ge=0, le=130, description="Idade do paciente em anos.")
    cpf_regular: bool = Field(
        default=True,
        description="CPF do titular em situação regular na Receita Federal.",
    )
    possui_receita_valida: bool = Field(
        default=True,
        description="Possui receita médica ou odontológica válida (ou laudo para fraldas).",
    )
    origem_receita: Literal["sus", "particular", "sem_receita"] = Field(
        default="sus",
        description="Origem da prescrição (SUS, rede privada ou sem receita).",
    )
    dias_desde_emissao_receita: int = Field(
        default=15,
        ge=0,
        le=1000,
        description="Dias corridos desde a data de emissão da receita ou laudo.",
    )
    pcd_com_laudo: bool = Field(
        default=False,
        description="Pessoa com deficiência com prescrição/laudo atestando incontinência.",
    )
    retirada_por_terceiro: bool = Field(
        default=False,
        description="Indica se a retirada na farmácia será feita por representante/terceiro.",
    )
    possui_procuracao_ou_responsavel_legal: bool = Field(
        default=False,
        description=(
            "Terceiro possui procuração pública/particular ou prova de responsabilidade legal."
        ),
    )
    pessoa_que_menstrua: bool = Field(
        default=False,
        description="Pessoa que menstrua para fins do Programa Dignidade Menstrual.",
    )
    cadunico_ativo: bool = Field(
        default=False,
        description="Inscrição ativa e atualizada no Cadastro Único (CadÚnico).",
    )
    renda_familiar_total: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda mensal familiar total bruta declarada (R$).",
    )
    numero_membros_familia: int = Field(
        default=1,
        ge=1,
        le=30,
        description="Número de moradores no domicílio para cálculo per capita.",
    )
    estudante_rede_publica: bool = Field(
        default=False,
        description="Estudante regularmente matriculada(o) na rede pública de ensino.",
    )
    situacao_rua: bool = Field(
        default=False,
        description="Pessoa em situação de rua (dispensada de teto no Dignidade Menstrual).",
    )
    possui_autorizacao_meu_sus: bool = Field(
        default=False,
        description="Autorização do Dignidade Menstrual emitida pelo Meu SUS Digital ou UBS.",
    )
    dias_desde_emissao_autorizacao: int = Field(
        default=0,
        ge=0,
        le=1000,
        description="Dias corridos desde a emissão da autorização do Dignidade Menstrual.",
    )


class FarmaciaPopularResult(BaseModel):
    """Resultado determinístico para o Programa Farmácia Popular e Dignidade Menstrual."""

    model_config = ConfigDict(extra="forbid")

    status: SaudeStatus
    elegivel: bool
    gratuidade_percentual: int
    total_itens_gratuitos_programa: int
    versao_regulamento: str
    validade_documento_dias: int
    documento_dentro_validade: bool
    quantidade_orientativa: str
    exemplos_elenco_indicacao: str
    resumo: str
    criterios_atendidos: list[str]
    pendencias: list[str]
    prazos_legais: list[StatutoryDeadline]
    passos_praticos: list[ActionStep]
    citacoes: list[LegalCitation]
    versao_parametros: str
    data_referencia: date
    provisional: bool
    aviso_legal: str = AVISO_LEGAL_SAUDE


class RenameInput(StrictZeroPIIModel):
    """Entrada anônima para roteamento nos Componentes da RENAME (SUS)."""

    componente_suspeito: Literal[
        "nao_sei",
        "cbaf_basico",
        "cesaf_estrategico",
        "ceaf_especializado",
        "oncologia_cacon_unacon",
        "hospitalar",
        "nao_incorporado",
    ] = Field(
        default="nao_sei",
        description="Componente suspeito da assistência farmacêutica, se conhecido.",
    )
    perfil_doenca: Literal[
        "atencao_primaria_comum",
        "doenca_endemica_programa",
        "doenca_rara_cronica_alto_custo",
        "cancer_oncologia",
        "internacao_hospitalar",
        "fora_pcdt_ou_sem_incorporacao",
    ] = Field(
        default="atencao_primaria_comum",
        description="Perfil clínico ou linha de cuidado da prescrição.",
    )
    grupo_ceaf: Literal[
        "nao_informado",
        "grupo_1a",
        "grupo_1b",
        "grupo_2",
        "grupo_3",
    ] = Field(
        default="nao_informado",
        description="Grupo de financiamento do CEAF (1A, 1B, 2 ou 3), quando aplicável.",
    )
    consta_na_rename: bool = Field(
        default=True,
        description="Indica se o medicamento/insumo consta na lista nacional RENAME.",
    )
    possui_registro_anvisa: bool = Field(
        default=True,
        description="Indica se o medicamento possui registro sanitário ativo na Anvisa.",
    )
    consta_farmacia_popular: bool = Field(
        default=False,
        description="Indica se o item também integra o elenco gratuito da Farmácia Popular.",
    )
    possui_prescricao_dcb: bool = Field(
        default=True,
        description="Prescrição identifica o princípio ativo pela DCB/DCI.",
    )
    possui_lme_preenchido: bool = Field(
        default=False,
        description="Possui Laudo de Solicitação, Avaliação e Autorização (LME) preenchido.",
    )
    dias_desde_emissao_lme: int = Field(
        default=0,
        ge=0,
        le=730,
        description="Dias corridos desde o preenchimento do LME pelo médico.",
    )
    possui_exames_pcdt: bool = Field(
        default=False,
        description="Possui os exames obrigatórios exigidos pelo PCDT do Ministério da Saúde.",
    )
    possui_termo_esclarecimento_tcle: bool = Field(
        default=False,
        description="Possui Termo de Esclarecimento e Responsabilidade assinado quando exigido.",
    )
    receita_origem_particular: bool = Field(
        default=False,
        description="Indica se a receita inicial partiu de médico particular ou plano de saúde.",
    )


ComponenteRoteado = Literal[
    "cbaf",
    "cesaf",
    "ceaf_1a",
    "ceaf_1b",
    "ceaf_2",
    "ceaf_3",
    "ceaf",
    "oncologia_cacon_unacon",
    "hospitalar_aih",
    "nao_incorporado_conitec",
]


class RenameResult(BaseModel):
    """Resultado determinístico de roteamento na RENAME / Assistência Farmacêutica do SUS."""

    model_config = ConfigDict(extra="forbid")

    status: SaudeStatus
    componente_roteado: ComponenteRoteado
    nome_componente: str
    ente_financiador: str
    ente_dispensador: str
    local_retirada: str
    alternativa_farmacia_popular: bool
    exige_lme_pcdt: bool
    lme_valido_para_entrada: bool | None = None
    vigencia_autorizacao_meses: int | None = None
    resumo: str
    documentos_necessarios: list[str]
    pendencias: list[str]
    prazos_legais: list[StatutoryDeadline]
    passos_praticos: list[ActionStep]
    citacoes: list[LegalCitation]
    versao_parametros: str
    data_referencia: date
    provisional: bool
    aviso_legal: str = AVISO_LEGAL_SAUDE


class CompetenciaJudicialInfo(BaseModel):
    """Enquadramento de competência e ressarcimento (STF Tema 1.234 / SVs 60 e 61 / Tema 500)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    justica_competente: Literal["justica_estadual", "justica_federal"]
    juizado_especial_cabivel: bool
    rito_juizado: Literal[
        "juizado_especial_fazenda_publica",
        "juizado_especial_federal",
        "vara_fazenda_ou_federal_comum",
    ]
    ente_polo_passivo_principal: str
    defensoria_indicada: Literal["dpe", "dpu"]
    perfil_renda_defensoria_orientativo: bool
    limite_210_sm_brl: Decimal
    limite_7_sm_brl: Decimal
    limite_60_sm_brl: Decimal
    percentual_ressarcimento_uniao: int
    orientacao_competencia: str


class FaltaSusInput(StrictZeroPIIModel):
    """Entrada anônima para protocolo por falta de medicamento no SUS ou fora da RENAME."""

    situacao_medicamento: Literal[
        "incorporado_em_falta",
        "incorporado_atraso_ceaf",
        "nao_incorporado_com_anvisa",
        "sem_registro_anvisa",
        "oncologico_incorporado_ou_fora",
    ] = Field(
        default="incorporado_em_falta",
        description="Situação regulatória e de abastecimento do medicamento no SUS.",
    )
    componente_incorporado: Literal[
        "nao_aplica",
        "cbaf_municipal",
        "cesaf_estrategico",
        "ceaf_1a_uniao",
        "ceaf_1b_estado",
        "ceaf_2_estado",
        "oncologia_sus",
    ] = Field(
        default="cbaf_municipal",
        description="Componente pactuado no SUS quando incorporado (ou 'nao_aplica').",
    )
    custo_anual_estimado_pmvg: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Custo anual estimado do tratamento pelo PMVG/CMED (12 meses, em R$).",
    )
    medicamento_oncologico: bool = Field(
        default=False,
        description="Trata-se de medicamento oncológico.",
    )
    urgencia_risco_vida_ou_agravamento: bool = Field(
        default=False,
        description="Há risco clínico imediato, risco de vida ou agravamento irreversível.",
    )
    possui_negativa_ou_protocolo_administrativo: bool = Field(
        default=False,
        description="Paciente já obteve negativa por escrito ou protocolo formal da falta/atraso.",
    )
    ja_registrou_ouvidoria_136: bool = Field(
        default=False,
        description="Já registrou manifestação na Ouvidoria SUS (Disque 136 / Fala.BR).",
    )
    dias_sem_fornecimento: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos aguardando dispensação ou desde o desabastecimento.",
    )
    renda_familiar_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda mensal familiar declarada para orientação de Defensoria Pública (R$).",
    )
    ilegalidade_ou_mora_conitec: bool = Field(
        default=False,
        description=(
            "Requisito Tema 6: negativa ilegal da CONITEC, ausência de pedido ou mora > 270d."
        ),
    )
    sem_substituto_no_sus: bool = Field(
        default=False,
        description="Requisito Tema 6: impossibilidade de substituição por alternativa na RENAME.",
    )
    evidencia_cientifica_alto_nivel: bool = Field(
        default=False,
        description=(
            "Requisito Tema 6: eficácia comprovada por ECR, revisão sistemática ou meta-análise."
        ),
    )
    laudo_imprescindibilidade_clinica: bool = Field(
        default=False,
        description="Requisito Tema 6: laudo médico circunstanciado atestando imprescindibilidade.",
    )
    incapacidade_financeira_paciente: bool = Field(
        default=False,
        description="Requisito Tema 6: hipossuficiência financeira para custear o medicamento.",
    )
    mora_anvisa_ou_doenca_rara_sem_substituto: bool = Field(
        default=False,
        description="Requisito Tema 500: mora da Anvisa ou doença rara sem substituto nacional.",
    )
    registro_agencia_estrangeira_renomada: bool = Field(
        default=False,
        description=(
            "Requisito Tema 500: registro em agência internacional de referência (FDA/EMA)."
        ),
    )


class FaltaSusResult(BaseModel):
    """Resultado determinístico para falta/negativa no SUS (OuvSUS 136 / DPE / STF)."""

    model_config = ConfigDict(extra="forbid")

    status: SaudeStatus
    custo_anual_estimado: Decimal
    custo_anual_em_salarios_minimos: Decimal
    requisitos_tema6_cumpridos: int
    requisitos_tema6_total: int
    competencia_judicial: CompetenciaJudicialInfo
    resumo: str
    fundamentos_principais: list[str]
    pendencias: list[str]
    documentos_dossie_defensoria: list[str]
    prazos_legais: list[StatutoryDeadline]
    passos_praticos: list[ActionStep]
    citacoes: list[LegalCitation]
    versao_parametros: str
    data_referencia: date
    provisional: bool
    aviso_legal: str = AVISO_LEGAL_SAUDE


__all__ = [
    "CompetenciaJudicialInfo",
    "ComponenteRoteado",
    "FaltaSusInput",
    "FaltaSusResult",
    "FarmaciaPopularInput",
    "FarmaciaPopularResult",
    "IndicacaoFarmaciaPopular",
    "RenameInput",
    "RenameResult",
    "SaudeStatus",
]
