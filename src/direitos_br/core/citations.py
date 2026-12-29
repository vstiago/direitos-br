"""Modelos estruturados de citações legais, prazos estatutários, checklists e avisos."""

from __future__ import annotations

from typing import Any

from ecobr_core.citations import ActionStep
from ecobr_core.citations import LegalCitation as _CoreLegalCitation
from ecobr_core.citations import StatutoryDeadline as _CoreStatutoryDeadline
from pydantic import SerializerFunctionWrapHandler, model_serializer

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

AVISO_LEGAL_IMOBILIARIO = (
    "Resultado informativo baseado exclusivamente na Lei do Inquilinato (Lei nº 8.245/1991), na "
    "Lei do Distrato (Lei nº 13.786/2018; Lei nº 4.591/1964 e Lei nº 6.766/1979), no CDC e na "
    "jurisprudência consolidada do STJ (Súmula 543 / Tema 938) aplicáveis aos dados anônimos "
    "declarados. Não substitui leitura integral de cláusulas contratuais, cálculo de atualização "
    "monetária específica nem parecer jurídico."
)

AVISO_LEGAL_TRABALHO_COMPLEMENTAR = (
    "Resultado informativo baseado exclusivamente na LC nº 150/2015 (Simples Doméstico / eSocial), "
    "na Lei nº 14.438/2022, na CLT, na Lei nº 5.889/1973, na Lei nº 8.213/1991 e na "
    "jurisprudência consolidada do TST aplicáveis aos dados anônimos declarados. Convenções ou "
    "acordos coletivos (CCT/ACT) podem prever adicionais mais benéficos ou estabilidades próprias; "
    "não substitui fechamento oficial no eSocial, análise contábil ou parecer jurídico."
)

AVISO_LEGAL_MOBILIDADE_CIDADANIA = (
    "Resultado informativo baseado exclusivamente nas normas federais vigentes da ANTT "
    "(Resolução nº 6.033/2023 e Lei nº 11.975/2009), do CTB (Lei nº 9.503/1997, Leis nº "
    "14.071/2020 e nº 14.229/2021), da Lei nº 10.048/2000 (redação Lei nº 14.626/2023), da "
    "Lei nº 12.933/2013, do Estatuto da Pessoa Idosa (Lei nº 10.741/2003 e Lei nº 13.466/2017), "
    "do CPC art. 1.048 e da Lei nº 9.784/1999 art. 69-A aplicáveis aos dados anônimos declarados. "
    "Regras estaduais/municipais (transporte intermunicipal/urbano, meia-entrada local de "
    "doadores ou professores) e notificações concretas devem ser confirmadas no Detran/JARI, "
    "ANTT, Procon ou Defensoria Pública; não substitui análise oficial nem parecer jurídico."
)


class LegalCitation(_CoreLegalCitation):
    """``ecobr_core.citations.LegalCitation`` omitindo ``provisional: False`` no JSON legado."""

    @model_serializer(mode="wrap")
    def _serialize_legacy(self, handler: SerializerFunctionWrapHandler) -> Any:
        data: Any = handler(self)
        if isinstance(data, dict) and not self.provisional:
            data.pop("provisional", None)
        return data


class StatutoryDeadline(_CoreStatutoryDeadline):
    """``ecobr_core.citations.StatutoryDeadline`` omitindo ``provisional: False`` no JSON."""

    @model_serializer(mode="wrap")
    def _serialize_legacy(self, handler: SerializerFunctionWrapHandler) -> Any:
        data: Any = handler(self)
        if isinstance(data, dict) and not self.provisional:
            data.pop("provisional", None)
        return data


__all__ = [
    "AVISO_LEGAL",
    "AVISO_LEGAL_CONSUMIDOR",
    "AVISO_LEGAL_FINANCEIRO",
    "AVISO_LEGAL_IMOBILIARIO",
    "AVISO_LEGAL_JUSTICA",
    "AVISO_LEGAL_MOBILIDADE_CIDADANIA",
    "AVISO_LEGAL_SAUDE",
    "AVISO_LEGAL_TRABALHO_COMPLEMENTAR",
    "AVISO_LEGAL_TRIBUTARIO",
    "ActionStep",
    "LegalCitation",
    "StatutoryDeadline",
]
