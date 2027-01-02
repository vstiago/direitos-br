"""Consulta offline determinística ao BCB RDR + Consumidor.gov.br (opcional, Fase 2)."""

from __future__ import annotations

from pathlib import Path

from direitos_br.core.citations import AVISO_LEGAL_FINANCEIRO, LegalCitation
from direitos_br.domains.financeiro.catalog.store import (
    BcbCatalogUnavailableError,
    normalize_institution_key,
    search_consumidor_gov_empresas,
    search_rdr_instituicoes,
)
from direitos_br.domains.financeiro.models import (
    ConsultarInstituicaoBcbRdrInput,
    ConsultarInstituicaoBcbRdrResult,
    InstituicaoBcbRdrItem,
    InstituicaoConsumidorGovItem,
)

AVISO_NAO_COMERCIAL_BCB_RDR = (
    "Aviso não comercial e metodológico: este resultado NÃO faz recomendação comercial, "
    "análise de crédito nem juízo difamatório sobre instituições financeiras. Exibe "
    "exclusivamente indicadores públicos oficiais do Banco Central (BCB RDR — reclamações "
    "reguladas procedentes por milhão de clientes CCS/SCR, NÃO sendo taxa de solução ou "
    "resolutividade), com suas respectivas competências trimestrais. Instituições de menor "
    "porte apresentam maior variância estatística; no Consumidor.gov.br (plataforma opcional "
    "de mediação), a adesão é voluntária e a ausência não indica irregularidade."
)

AVISO_METODOLOGICO_CONSUMIDOR_GOV = (
    "Nota metodológica Consumidor.gov.br (Senacon/MJSP): (1) a adesão das empresas é "
    "voluntária — a ausência na lista não indica irregularidade; (2) diferentemente do BCB RDR, "
    "os indicadores não são ponderados pelo número de clientes ativos e reclamações não "
    "avaliadas pelo consumidor após 20 dias são contabilizadas como 'Resolvidas' pela "
    "metodologia oficial da Senacon; (3) trata-se de canal de mediação para conflitos "
    "comerciais e taxa livre (violações de norma BCB devem ser reportadas no BCB RDR)."
)

ORIENTACAO_CANAIS_BCB_RDR = (
    "Violação de norma do BCB (teto 8% cheque especial, teto 100% rotativo, consignado não "
    "autorizado, Pix MED, tarifas indevidas ou transparência de CET) -> Ouvidoria + BCB RDR "
    "(prioritário). Divergência de preço/taxa livre (Tema 27 STJ, onde o BCB não arbitra juros) "
    "-> Portabilidade de crédito + Ouvidoria + Consumidor.gov.br antes de Procon/JEC."
)

_URL_BCB_RANKING = "https://www.bcb.gov.br/ranking/index.asp"
_URL_BCB_RDR = "https://www.bcb.gov.br/meubc/registrar_reclamacao"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"

BCB_RDR_CITATIONS: tuple[LegalCitation, ...] = (
    LegalCitation(
        norma="Banco Central do Brasil — Ranking de Instituições por Índice de Reclamações",
        dispositivo="Base pública trimestral (licença ODbL)",
        url_oficial=_URL_BCB_RANKING,
        resumo=(
            "Consolida reclamações reguladas procedentes por milhão de clientes ativos (CCS/SCR) "
            "encerradas pelo BCB em cada trimestre."
        ),
    ),
    LegalCitation(
        norma="BCB RDR — Registro de Demandas do Cidadão",
        dispositivo="Canal regulatório oficial",
        url_oficial=_URL_BCB_RDR,
        resumo="Canal para reportar indício de descumprimento de normas supervisionadas pelo BCB.",
    ),
    LegalCitation(
        norma="Consumidor.gov.br (Senacon/MJSP)",
        dispositivo="Plataforma pública de mediação (adesão voluntária)",
        url_oficial=_URL_CONSUMIDOR_GOV,
        resumo=(
            "Publica indicadores agregados de solução, satisfação, prazo e resposta "
            "(últimos 365 dias) para empresas participantes."
        ),
    ),
)


def evaluate_consultar_instituicao_bcb_rdr(
    inp: ConsultarInstituicaoBcbRdrInput,
    *,
    data_dir: Path | None = None,
) -> ConsultarInstituicaoBcbRdrResult:
    """Consulta indicadores públicos offline do BCB RDR e Consumidor.gov.br (opcional)."""
    try:
        trimestres, raw_items, total = search_rdr_instituicoes(
            inp.consulta,
            porte=inp.porte,
            limite=inp.limite,
            data_dir=data_dir,
        )
    except BcbCatalogUnavailableError:
        return ConsultarInstituicaoBcbRdrResult(
            consulta=inp.consulta,
            porte_filtrado=inp.porte,
            limite=inp.limite,
            fonte_dados="catalogo_nao_baixado",
            trimestre_referencia=None,
            trimestres_historico=[],
            total_encontrado=0,
            resultados=[],
            consumidor_gov_disponivel=False,
            consumidor_gov_periodo_dias=None,
            consumidor_gov_coleta_em=None,
            total_consumidor_gov_encontrado=0,
            resultados_consumidor_gov=[],
            aviso_metodologico_consumidor_gov=AVISO_METODOLOGICO_CONSUMIDOR_GOV,
            resumo=(
                "Catálogo offline BCB RDR não está disponível localmente. "
                "Execute `direitos-br data sync bcb`."
            ),
            orientacao_canais=ORIENTACAO_CANAIS_BCB_RDR,
            aviso_nao_comercial=AVISO_NAO_COMERCIAL_BCB_RDR,
            citacoes=list(BCB_RDR_CITATIONS),
            aviso_legal=AVISO_LEGAL_FINANCEIRO,
        )

    items = [
        InstituicaoBcbRdrItem(
            cnpj8=r.cnpj8,
            nome=r.nome,
            tipo=r.tipo,
            porte=r.porte,
            ultimo_trimestre=r.ultimo_trimestre,
            clientes_ccs_scr=r.clientes_ccs_scr,
            indice_reclamacoes=r.indice_decimal,
            reg_procedentes=r.reg_procedentes,
            reg_outras=r.reg_outras,
            nao_reguladas=r.nao_reguladas,
            total_reclamacoes=r.total_reclamacoes,
            hist_indice_reclamacoes=r.historico_decimal,
        )
        for r in raw_items
    ]

    digits = "".join(ch for ch in inp.consulta if ch.isdigit())
    cg_fallback = (
        normalize_institution_key(raw_items[0].nome) if len(digits) == 8 and raw_items else None
    )
    cg_disp, cg_periodo, cg_coleta, cg_raw_items, cg_total = search_consumidor_gov_empresas(
        inp.consulta,
        limite=inp.limite,
        fallback_query=cg_fallback,
        data_dir=data_dir,
    )
    cg_items = [
        InstituicaoConsumidorGovItem(
            id_consumidor_gov=emp.id,
            nome_fantasia=emp.nome_fantasia,
            razao_social=emp.razao_social,
            segmento=emp.segmento,
            indice_solucao_pct=emp.solucao_decimal,
            indice_satisfacao=emp.satisfacao_decimal,
            prazo_medio_resposta_dias=emp.prazo_dias_decimal,
            reclamacoes_respondidas_pct=emp.respondidas_decimal,
        )
        for emp in cg_raw_items
    ]

    trimestre_ref = trimestres[-1] if trimestres else None
    if total == 0:
        resumo = (
            f"Nenhuma instituição encontrada no BCB RDR para '{inp.consulta}' "
            f"(porte={inp.porte}, referência={trimestre_ref or 'N/D'})."
        )
    else:
        resumo = (
            f"{total} instituição(ões) encontrada(s) no BCB RDR para '{inp.consulta}' "
            f"(exibindo {len(items)}, referência {trimestre_ref or 'N/D'})."
        )
    if cg_disp:
        resumo += f" Consumidor.gov.br: {cg_total} perfil(is) encontrado(s)."

    # `inp.consulta` é sanitizada/validada previamente por `StrictZeroPIIModel` (Zero-PII).
    return ConsultarInstituicaoBcbRdrResult(
        consulta=inp.consulta,
        porte_filtrado=inp.porte,
        limite=inp.limite,
        fonte_dados="catalogo_local",
        trimestre_referencia=trimestre_ref,
        trimestres_historico=trimestres,
        total_encontrado=total,
        resultados=items,
        consumidor_gov_disponivel=cg_disp,
        consumidor_gov_periodo_dias=cg_periodo,
        consumidor_gov_coleta_em=cg_coleta,
        total_consumidor_gov_encontrado=cg_total,
        resultados_consumidor_gov=cg_items,
        aviso_metodologico_consumidor_gov=AVISO_METODOLOGICO_CONSUMIDOR_GOV,
        resumo=resumo,
        orientacao_canais=ORIENTACAO_CANAIS_BCB_RDR,
        aviso_nao_comercial=AVISO_NAO_COMERCIAL_BCB_RDR,
        citacoes=list(BCB_RDR_CITATIONS),
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = [
    "AVISO_METODOLOGICO_CONSUMIDOR_GOV",
    "AVISO_NAO_COMERCIAL_BCB_RDR",
    "BCB_RDR_CITATIONS",
    "ORIENTACAO_CANAIS_BCB_RDR",
    "evaluate_consultar_instituicao_bcb_rdr",
]
