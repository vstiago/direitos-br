"""Modelos estruturados de citações legais, prazos estatutários, checklists e avisos."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AVISO_LEGAL = (
    "Resultado informativo baseado exclusivamente nos parâmetros legais federais vigentes e "
    "nos dados anônimos declarados. Não substitui a análise oficial do CRAS, INSS, MTE, MEC, "
    "instituições financeiras, distribuidoras ou Defensoria Pública, nem constitui parecer "
    "jurídico."
)

AVISO_LEGAL_CONSUMIDOR = (
    "Resultado informativo baseado exclusivamente no CDC, nas resoluções vigentes de ANAC, "
    "ANEEL, ANATEL e ANS e nos dados anônimos informados. Não substitui análise do Procon, "
    "das agências reguladoras, da Defensoria Pública ou do Juizado Especial, nem constitui "
    "parecer jurídico."
)

AVISO_LEGAL_SAUDE = (
    "Resultado informativo baseado nas normas federais do SUS, Farmácia Popular, RENAME e "
    "entendimentos vinculantes aplicáveis aos dados anônimos declarados. Não substitui "
    "prescrição médica, dispensação farmacêutica, avaliação da Secretaria de Saúde ou "
    "orientação da Defensoria Pública, nem constitui parecer médico ou jurídico."
)

AVISO_LEGAL_FINANCEIRO = (
    "Resultado informativo baseado exclusivamente no Código de Defesa do Consumidor, nas "
    "resoluções vigentes do Banco Central (BCB) e do Conselho Monetário Nacional (CMN), na Lei "
    "do Superendividamento e na jurisprudência vinculante do STJ/STF aplicáveis aos dados "
    "anônimos declarados. Não substitui análise do banco, do Banco Central (RDR), do Procon, "
    "da Defensoria Pública ou do Juizado Especial, nem constitui parecer jurídico ou "
    "financeiro."
)

AVISO_LEGAL_TRIBUTARIO = (
    "Resultado informativo baseado exclusivamente na legislação tributária federal vigente "
    "(Leis nº 7.713/1988, 9.250/1995, 15.191/2025 e 15.270/2025; LC nº 214/2025 e LC nº "
    "227/2026) e na jurisprudência sumulada do STJ/STF aplicáveis aos dados anônimos "
    "declarados. Não substitui declaração oficial no programa da Receita Federal (DIRPF/e-CAC), "
    "análise contábil ou parecer jurídico."
)

AVISO_LEGAL_JUSTICA = (
    "Resultado informativo baseado exclusivamente no Código de Processo Civil, no Código Civil, "
    "na Lei nº 9.099/1995, na Resolução CSDPU nº 240/2025 e na jurisprudência vinculante do STJ "
    "aplicáveis aos dados anônimos declarados. Critérios locais de cada Defensoria Pública "
    "Estadual (DPE) devem ser confirmados na unidade do domicílio; não substitui atendimento "
    "jurídico oficial nem constitui parecer advocatício."
)


class LegalCitation(BaseModel):
    """Citação normativa estruturada a fonte oficial primária."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    norma: str = Field(min_length=1, description="Identificação oficial da norma ou lei.")
    dispositivo: str = Field(
        min_length=1,
        description="Artigo, parágrafo, inciso ou anexo específico.",
    )
    url_oficial: str | None = Field(
        default=None,
        description="URL oficial (Planalto, agências reguladoras ou Ministério).",
    )
    resumo: str | None = Field(
        default=None,
        description="Síntese objetiva do comando normativo aplicável.",
    )


class StatutoryDeadline(BaseModel):
    """Prazo legal ou regulatório determinístico para exercício de direito ou resposta."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    descricao: str = Field(min_length=1, description="Descrição do prazo aplicável.")
    prazo_quantidade: int = Field(ge=0, description="Quantidade numérica na unidade legal.")
    unidade: Literal["horas", "dias_corridos", "dias_uteis", "meses", "anos"]
    data_limite: date | None = Field(
        default=None,
        description="Data-limite calculada quando houver data do evento informada.",
    )
    base_legal: str = Field(min_length=1, description="Base legal ou regulatória do prazo.")


class ActionStep(BaseModel):
    """Passo prático e acionável em canal oficial ou administrativo/judicial."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ordem: int = Field(ge=1, description="Ordem sequencial recomendada da etapa.")
    canal: str = Field(min_length=1, description="Canal oficial recomendado.")
    acao: str = Field(min_length=1, description="Ação objetiva a realizar nessa etapa.")
    documentos_sugeridos: list[str] = Field(
        default_factory=list,
        description="Documentos ou comprovantes habitualmente solicitados.",
    )
    url_oficial: str | None = Field(
        default=None,
        description="Link oficial do canal de atendimento.",
    )


__all__ = [
    "AVISO_LEGAL",
    "AVISO_LEGAL_CONSUMIDOR",
    "AVISO_LEGAL_FINANCEIRO",
    "AVISO_LEGAL_JUSTICA",
    "AVISO_LEGAL_SAUDE",
    "AVISO_LEGAL_TRIBUTARIO",
    "ActionStep",
    "LegalCitation",
    "StatutoryDeadline",
]
