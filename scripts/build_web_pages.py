"""Gera páginas full-shell por calculadora e sincroniza web/sitemap.xml."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from ecobr_kit.web_builder import (
    SitemapEntry,
    check_balanced_tags,
    minify_css,
    minify_html,
    remove_elements_by_id,
    set_element_hidden,
)
from ecobr_kit.web_builder import render_sitemap_xml as ecobr_render_sitemap_xml

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
WEB_DIR = ROOT_DIR / "web"
SITE_BASE_URL = "https://vstiago.github.io/direitos-br"
SITEMAP_LASTMOD = "2026-12-15"
FOOTER_DIRECTORY_MARKER = "<!-- BUILD:FOOTER_DIRECTORY -->"
CALC_REFERENCE_MARKER = "<!-- BUILD:CALC_REFERENCE -->"
CALC_RELATED_MARKER = "<!-- BUILD:CALC_RELATED -->"

CATEGORY_FOR_SLUG: dict[str, str] = {
    "bolsa-familia": "Família & Moradia",
    "emprego": "Família & Moradia",
    "mcmv": "Família & Moradia",
    "reforma-casa-brasil": "Família & Moradia",
    "inquilinato": "Família & Moradia",
    "distrato-imovel": "Família & Moradia",
    "salario-liquido": "Trabalho & INSS",
    "rescisao": "Trabalho & INSS",
    "seguro-desemprego": "Trabalho & INSS",
    "abono": "Trabalho & INSS",
    "fgts-saque-aniversario": "Trabalho & INSS",
    "empregado-domestico": "Trabalho & INSS",
    "adicionais-clt": "Trabalho & INSS",
    "inss": "Trabalho & INSS",
    "incapacidade": "Trabalho & INSS",
    "mei": "MEI, Educação & PcD",
    "acredita": "MEI, Educação & PcD",
    "move-brasil": "MEI, Educação & PcD",
    "pronaf": "MEI, Educação & PcD",
    "paa": "MEI, Educação & PcD",
    "prouni-fies": "MEI, Educação & PcD",
    "pe-de-meia-licenciaturas": "MEI, Educação & PcD",
    "passe-livre-pcd": "MEI, Educação & PcD",
    "isencao-veiculo-pcd": "MEI, Educação & PcD",
    "prioridades-meia-entrada": "MEI, Educação & PcD",
    "cnh-social": "MEI, Educação & PcD",
    "seguro-defeso": "MEI, Educação & PcD",
    "transito-ctb": "MEI, Educação & PcD",
    "cdc": "Consumidor",
    "anac": "Consumidor",
    "aneel": "Consumidor",
    "anatel": "Consumidor",
    "ans": "Consumidor",
    "onibus-antt": "Consumidor",
    "farmacia-popular": "Saúde & SUS",
    "rename": "Saúde & SUS",
    "falta-sus": "Saúde & SUS",
    "pix-med": "Bancos & Dívidas",
    "rotativo-consignado": "Bancos & Dívidas",
    "superendividamento": "Bancos & Dívidas",
    "negativacao": "Bancos & Dívidas",
    "juros-bancarios": "Bancos & Dívidas",
    "ranking-bancos-bcb": "Bancos & Dívidas",
    "ir-doenca-grave": "Tributário & Justiça",
    "irpf-anual": "Tributário & Justiça",
    "cashback-reforma": "Tributário & Justiça",
    "gratuidade-justica": "Tributário & Justiça",
    "pensao-alimenticia": "Tributário & Justiça",
}

RELATED_SLUGS: dict[str, tuple[str, ...]] = {
    "bolsa-familia": ("emprego", "mcmv", "farmacia-popular", "cashback-reforma"),
    "emprego": ("bolsa-familia", "salario-liquido", "seguro-desemprego", "abono"),
    "mcmv": ("reforma-casa-brasil", "inquilinato", "distrato-imovel", "bolsa-familia"),
    "reforma-casa-brasil": ("mcmv", "inquilinato", "bolsa-familia", "acredita"),
    "inquilinato": ("mcmv", "distrato-imovel", "gratuidade-justica", "reforma-casa-brasil"),
    "distrato-imovel": ("mcmv", "inquilinato", "cdc", "gratuidade-justica"),
    "salario-liquido": ("irpf-anual", "rescisao", "adicionais-clt", "abono"),
    "rescisao": (
        "seguro-desemprego",
        "fgts-saque-aniversario",
        "salario-liquido",
        "adicionais-clt",
    ),
    "seguro-desemprego": ("rescisao", "fgts-saque-aniversario", "bolsa-familia", "emprego"),
    "abono": ("salario-liquido", "seguro-desemprego", "bolsa-familia", "emprego"),
    "fgts-saque-aniversario": ("rescisao", "seguro-desemprego", "mcmv", "salario-liquido"),
    "empregado-domestico": ("rescisao", "adicionais-clt", "salario-liquido", "seguro-desemprego"),
    "adicionais-clt": ("salario-liquido", "rescisao", "empregado-domestico", "inss"),
    "inss": ("incapacidade", "salario-liquido", "bolsa-familia", "ir-doenca-grave"),
    "incapacidade": ("inss", "bolsa-familia", "ir-doenca-grave", "passe-livre-pcd"),
    "mei": ("acredita", "inss", "move-brasil", "irpf-anual"),
    "acredita": ("mei", "move-brasil", "pronaf", "bolsa-familia"),
    "move-brasil": ("acredita", "mei", "transito-ctb", "cnh-social"),
    "pronaf": ("paa", "acredita", "inss", "seguro-defeso"),
    "paa": ("pronaf", "bolsa-familia", "acredita", "cashback-reforma"),
    "prouni-fies": ("pe-de-meia-licenciaturas", "bolsa-familia", "prioridades-meia-entrada"),
    "pe-de-meia-licenciaturas": ("prouni-fies", "bolsa-familia", "prioridades-meia-entrada"),
    "passe-livre-pcd": (
        "isencao-veiculo-pcd",
        "prioridades-meia-entrada",
        "bolsa-familia",
        "onibus-antt",
    ),
    "isencao-veiculo-pcd": ("passe-livre-pcd", "prioridades-meia-entrada", "ir-doenca-grave"),
    "prioridades-meia-entrada": (
        "passe-livre-pcd",
        "isencao-veiculo-pcd",
        "onibus-antt",
        "prouni-fies",
    ),
    "cnh-social": ("transito-ctb", "bolsa-familia", "move-brasil", "emprego"),
    "seguro-defeso": ("seguro-desemprego", "bolsa-familia", "pronaf", "paa"),
    "transito-ctb": ("cnh-social", "move-brasil", "gratuidade-justica"),
    "cdc": ("anac", "aneel", "anatel", "negativacao"),
    "anac": ("onibus-antt", "cdc", "gratuidade-justica"),
    "aneel": ("bolsa-familia", "cdc", "cashback-reforma", "anatel"),
    "anatel": ("cdc", "aneel", "negativacao", "gratuidade-justica"),
    "ans": ("cdc", "falta-sus", "gratuidade-justica", "ir-doenca-grave"),
    "onibus-antt": ("passe-livre-pcd", "prioridades-meia-entrada", "anac", "cdc"),
    "farmacia-popular": ("rename", "falta-sus", "bolsa-familia", "ir-doenca-grave"),
    "rename": ("farmacia-popular", "falta-sus", "ans", "ir-doenca-grave"),
    "falta-sus": ("rename", "farmacia-popular", "gratuidade-justica", "ans"),
    "pix-med": ("rotativo-consignado", "negativacao", "cdc", "gratuidade-justica"),
    "rotativo-consignado": ("superendividamento", "pix-med", "negativacao", "inss"),
    "superendividamento": ("rotativo-consignado", "negativacao", "gratuidade-justica", "pix-med"),
    "negativacao": ("superendividamento", "pix-med", "juros-bancarios", "gratuidade-justica"),
    "juros-bancarios": ("ranking-bancos-bcb", "rotativo-consignado", "superendividamento", "cdc"),
    "ranking-bancos-bcb": ("juros-bancarios", "pix-med", "rotativo-consignado", "cdc"),
    "ir-doenca-grave": ("irpf-anual", "inss", "farmacia-popular", "isencao-veiculo-pcd"),
    "irpf-anual": ("salario-liquido", "ir-doenca-grave", "mei", "pensao-alimenticia"),
    "cashback-reforma": ("bolsa-familia", "aneel", "paa", "irpf-anual"),
    "gratuidade-justica": ("pensao-alimenticia", "falta-sus", "cdc", "negativacao"),
    "pensao-alimenticia": ("gratuidade-justica", "irpf-anual", "bolsa-familia", "prouni-fies"),
}


@dataclass(frozen=True)
class RouteSpec:
    """Rota estática e seletores iniciais para uma calculadora do Hub."""

    slug: str
    panel_id: str
    submode_select: str | None = None
    submode_value: str | None = None
    group_attr: str | None = None


@dataclass(frozen=True)
class CalculatorPage:
    """Metadados extraídos de um card do Hub combinados com sua rota canônica."""

    spec: RouteSpec
    title: str
    description: str

    @property
    def slug(self) -> str:
        return self.spec.slug


CARD_ROUTE_SPECS: dict[tuple[str, str | None, str | None], RouteSpec] = {
    ("tab-btn-familia", None, None): RouteSpec("bolsa-familia", "panel-familia"),
    ("tab-btn-emprego", None, None): RouteSpec("emprego", "panel-emprego"),
    ("tab-btn-mcmv", None, None): RouteSpec(
        "mcmv", "panel-mcmv", "moradia-mode", "mcmv", "data-moradia-group"
    ),
    ("tab-btn-mcmv", "moradia-mode", "reforma"): RouteSpec(
        "reforma-casa-brasil", "panel-mcmv", "moradia-mode", "reforma", "data-moradia-group"
    ),
    ("tab-btn-mcmv", "moradia-mode", "inquilinato"): RouteSpec(
        "inquilinato", "panel-mcmv", "moradia-mode", "inquilinato", "data-moradia-group"
    ),
    ("tab-btn-mcmv", "moradia-mode", "distrato"): RouteSpec(
        "distrato-imovel", "panel-mcmv", "moradia-mode", "distrato", "data-moradia-group"
    ),
    ("tab-btn-irrf", None, None): RouteSpec("salario-liquido", "panel-irrf"),
    ("tab-btn-clt", None, None): RouteSpec(
        "rescisao", "panel-clt", "clt-mode", "rescisao", "data-clt-group"
    ),
    ("tab-btn-seguro", None, None): RouteSpec("seguro-desemprego", "panel-seguro"),
    ("tab-btn-abono", None, None): RouteSpec("abono", "panel-abono"),
    ("tab-btn-clt", "clt-mode", "fgts_saque_aniversario"): RouteSpec(
        "fgts-saque-aniversario",
        "panel-clt",
        "clt-mode",
        "fgts_saque_aniversario",
        "data-clt-group",
    ),
    ("tab-btn-clt", "clt-mode", "empregado_domestico"): RouteSpec(
        "empregado-domestico", "panel-clt", "clt-mode", "empregado_domestico", "data-clt-group"
    ),
    ("tab-btn-clt", "clt-mode", "adicionais_clt"): RouteSpec(
        "adicionais-clt", "panel-clt", "clt-mode", "adicionais_clt", "data-clt-group"
    ),
    ("tab-btn-inss", "inss-mode", "aposentadoria"): RouteSpec(
        "inss", "panel-inss", "inss-mode", "aposentadoria", "data-inss-group"
    ),
    ("tab-btn-inss", "inss-mode", "incapacidade"): RouteSpec(
        "incapacidade", "panel-inss", "inss-mode", "incapacidade", "data-inss-group"
    ),
    ("tab-btn-mei", None, None): RouteSpec("mei", "panel-mei", "mei-mode", "mei", "data-mei-group"),
    ("tab-btn-credito", "credito-mode", "acredita"): RouteSpec(
        "acredita", "panel-credito", "credito-mode", "acredita", "data-credito-group"
    ),
    ("tab-btn-credito", "credito-mode", "move_brasil"): RouteSpec(
        "move-brasil", "panel-credito", "credito-mode", "move_brasil", "data-credito-group"
    ),
    ("tab-btn-pronaf", "campo-mode", "pronaf"): RouteSpec(
        "pronaf", "panel-pronaf", "campo-mode", "pronaf", "data-campo-group"
    ),
    ("tab-btn-pronaf", "campo-mode", "paa"): RouteSpec(
        "paa", "panel-pronaf", "campo-mode", "paa", "data-campo-group"
    ),
    ("tab-btn-educacao", "edu-mode", "prouni_fies"): RouteSpec(
        "prouni-fies", "panel-educacao", "edu-mode", "prouni_fies", "data-edu-group"
    ),
    ("tab-btn-educacao", "edu-mode", "pe_de_meia_lic"): RouteSpec(
        "pe-de-meia-licenciaturas",
        "panel-educacao",
        "edu-mode",
        "pe_de_meia_lic",
        "data-edu-group",
    ),
    ("tab-btn-pcd", "pcd-mode", "passe_livre"): RouteSpec(
        "passe-livre-pcd", "panel-pcd", "pcd-mode", "passe_livre", "data-pcd-group"
    ),
    ("tab-btn-pcd", "pcd-mode", "veiculo_pcd"): RouteSpec(
        "isencao-veiculo-pcd", "panel-pcd", "pcd-mode", "veiculo_pcd", "data-pcd-group"
    ),
    ("tab-btn-regionais", "regionais-mode", "cnh_social"): RouteSpec(
        "cnh-social", "panel-regionais", "regionais-mode", "cnh_social", "data-regionais-group"
    ),
    ("tab-btn-regionais", "regionais-mode", "seguro_defeso"): RouteSpec(
        "seguro-defeso",
        "panel-regionais",
        "regionais-mode",
        "seguro_defeso",
        "data-regionais-group",
    ),
    ("tab-btn-regionais", "regionais-mode", "transito_ctb"): RouteSpec(
        "transito-ctb", "panel-regionais", "regionais-mode", "transito_ctb", "data-regionais-group"
    ),
    ("tab-btn-pcd", "pcd-mode", "prioridades_meia_entrada"): RouteSpec(
        "prioridades-meia-entrada",
        "panel-pcd",
        "pcd-mode",
        "prioridades_meia_entrada",
        "data-pcd-group",
    ),
    ("tab-btn-consumidor", "cons-mode", "cdc"): RouteSpec(
        "cdc", "panel-consumidor", "cons-mode", "cdc", "data-cons-group"
    ),
    ("tab-btn-consumidor", "cons-mode", "anac"): RouteSpec(
        "anac", "panel-consumidor", "cons-mode", "anac", "data-cons-group"
    ),
    ("tab-btn-consumidor", "cons-mode", "aneel"): RouteSpec(
        "aneel", "panel-consumidor", "cons-mode", "aneel", "data-cons-group"
    ),
    ("tab-btn-consumidor", "cons-mode", "anatel"): RouteSpec(
        "anatel", "panel-consumidor", "cons-mode", "anatel", "data-cons-group"
    ),
    ("tab-btn-consumidor", "cons-mode", "ans"): RouteSpec(
        "ans", "panel-consumidor", "cons-mode", "ans", "data-cons-group"
    ),
    ("tab-btn-consumidor", "cons-mode", "antt"): RouteSpec(
        "onibus-antt", "panel-consumidor", "cons-mode", "antt", "data-cons-group"
    ),
    ("tab-btn-saude", "saude-mode", "farmacia_popular"): RouteSpec(
        "farmacia-popular", "panel-saude", "saude-mode", "farmacia_popular", "data-saude-group"
    ),
    ("tab-btn-saude", "saude-mode", "rename"): RouteSpec(
        "rename", "panel-saude", "saude-mode", "rename", "data-saude-group"
    ),
    ("tab-btn-saude", "saude-mode", "falta_sus"): RouteSpec(
        "falta-sus", "panel-saude", "saude-mode", "falta_sus", "data-saude-group"
    ),
    ("tab-btn-financeiro", "fin-mode", "pix_med"): RouteSpec(
        "pix-med", "panel-financeiro", "fin-mode", "pix_med", "data-fin-group"
    ),
    ("tab-btn-financeiro", "fin-mode", "rotativo_consignado"): RouteSpec(
        "rotativo-consignado",
        "panel-financeiro",
        "fin-mode",
        "rotativo_consignado",
        "data-fin-group",
    ),
    ("tab-btn-financeiro", "fin-mode", "superendividamento"): RouteSpec(
        "superendividamento",
        "panel-financeiro",
        "fin-mode",
        "superendividamento",
        "data-fin-group",
    ),
    ("tab-btn-financeiro", "fin-mode", "negativacao"): RouteSpec(
        "negativacao", "panel-financeiro", "fin-mode", "negativacao", "data-fin-group"
    ),
    ("tab-btn-financeiro", "fin-mode", "juros_bancarios"): RouteSpec(
        "juros-bancarios", "panel-financeiro", "fin-mode", "juros_bancarios", "data-fin-group"
    ),
    ("tab-btn-financeiro", "fin-mode", "ranking_bancos_bcb"): RouteSpec(
        "ranking-bancos-bcb",
        "panel-financeiro",
        "fin-mode",
        "ranking_bancos_bcb",
        "data-fin-group",
    ),
    ("tab-btn-tributario", "trib-mode", "ir_doenca_grave"): RouteSpec(
        "ir-doenca-grave", "panel-tributario", "trib-mode", "ir_doenca_grave", "data-trib-group"
    ),
    ("tab-btn-tributario", "trib-mode", "irpf_anual"): RouteSpec(
        "irpf-anual", "panel-tributario", "trib-mode", "irpf_anual", "data-trib-group"
    ),
    ("tab-btn-tributario", "trib-mode", "cashback_reforma"): RouteSpec(
        "cashback-reforma",
        "panel-tributario",
        "trib-mode",
        "cashback_reforma",
        "data-trib-group",
    ),
    ("tab-btn-justica", "just-mode", "gratuidade_acesso"): RouteSpec(
        "gratuidade-justica",
        "panel-justica",
        "just-mode",
        "gratuidade_acesso",
        "data-just-group",
    ),
    ("tab-btn-justica", "just-mode", "pensao_alimenticia"): RouteSpec(
        "pensao-alimenticia",
        "panel-justica",
        "just-mode",
        "pensao_alimenticia",
        "data-just-group",
    ),
}

_HUB_CARD_RE = re.compile(r'<button\b[^>]*class="hub-card"[^>]*>(.*?)</button>', re.DOTALL)
_TITLE_RE = re.compile(r'<span\s+class="hub-card-title"[^>]*>(.*?)</span>', re.DOTALL)
_DESC_RE = re.compile(r'<span\s+class="hub-card-desc"[^>]*>(.*?)</span>', re.DOTALL)


def _clean_html_text(raw: str) -> str:
    collapsed = re.sub(r"\s+", " ", html.unescape(raw)).strip()
    return collapsed


def _sub_once(pattern: str, repl: str, text: str, label: str, *, flags: int = 0) -> str:
    updated, count = re.subn(pattern, lambda _m: repl, text, count=1, flags=flags)
    if count != 1:
        raise ValueError(f"Esperado exatamente 1 match para {label}, obtido {count}.")
    return updated


def extract_calculator_pages(index_html: str) -> list[CalculatorPage]:
    """Extrai os 46 cards do Hub e valida cobertura 1:1 com CARD_ROUTE_SPECS."""
    pages: list[CalculatorPage] = []
    seen_keys: set[tuple[str, str | None, str | None]] = set()
    seen_slugs: set[str] = set()

    for match in re.finditer(_HUB_CARD_RE, index_html):
        card_html = match.group(0)
        open_tag = card_html.split(">", 1)[0]
        calc_match = re.search(r'data-open-calc="([^"]+)"', open_tag)
        if calc_match is None:
            raise ValueError(f"Card sem data-open-calc: {open_tag}")
        sub_sel_match = re.search(r'data-submode-select="([^"]+)"', open_tag)
        sub_val_match = re.search(r'data-submode-value="([^"]+)"', open_tag)
        key = (
            calc_match.group(1),
            sub_sel_match.group(1) if sub_sel_match else None,
            sub_val_match.group(1) if sub_val_match else None,
        )
        if key not in CARD_ROUTE_SPECS:
            raise ValueError(f"Card do Hub sem rota mapeada em CARD_ROUTE_SPECS: {key}")
        if key in seen_keys:
            raise ValueError(f"Chave de card duplicada no Hub: {key}")
        seen_keys.add(key)

        spec = CARD_ROUTE_SPECS[key]
        if spec.slug in seen_slugs:
            raise ValueError(f"Slug duplicado: {spec.slug}")
        seen_slugs.add(spec.slug)

        title_match = _TITLE_RE.search(card_html)
        desc_match = _DESC_RE.search(card_html)
        if title_match is None or desc_match is None:
            raise ValueError(f"Card '{spec.slug}' deve conter .hub-card-title e .hub-card-desc.")

        pages.append(
            CalculatorPage(
                spec=spec,
                title=_clean_html_text(title_match.group(1)),
                description=_clean_html_text(desc_match.group(1)),
            )
        )

    missing_keys = set(CARD_ROUTE_SPECS) - seen_keys
    if missing_keys:
        raise ValueError(f"Rotas em CARD_ROUTE_SPECS ausentes do Hub: {sorted(missing_keys)}")
    return pages


def render_sitemap_xml(pages: list[CalculatorPage]) -> str:
    """Renderiza sitemap.xml determinístico com a raiz + 46 calculadoras (47 URLs)."""
    entries = [
        SitemapEntry(
            loc=f"{SITE_BASE_URL}/",
            lastmod=SITEMAP_LASTMOD,
            changefreq="weekly",
            priority="1.0",
        ),
        *[
            SitemapEntry(
                loc=f"{SITE_BASE_URL}/{page.slug}/",
                lastmod=SITEMAP_LASTMOD,
                changefreq="weekly",
                priority="0.8",
            )
            for page in pages
        ],
    ]
    return ecobr_render_sitemap_xml(entries, default_lastmod=SITEMAP_LASTMOD)


_FOOTER_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Família & Moradia",
        (
            "bolsa-familia",
            "emprego",
            "mcmv",
            "reforma-casa-brasil",
            "inquilinato",
            "distrato-imovel",
        ),
    ),
    (
        "Trabalho & INSS",
        (
            "salario-liquido",
            "rescisao",
            "seguro-desemprego",
            "abono",
            "fgts-saque-aniversario",
            "empregado-domestico",
            "adicionais-clt",
            "inss",
            "incapacidade",
        ),
    ),
    (
        "Bancos & Consumidor",
        (
            "pix-med",
            "rotativo-consignado",
            "superendividamento",
            "negativacao",
            "juros-bancarios",
            "ranking-bancos-bcb",
            "cdc",
            "anac",
            "aneel",
            "anatel",
            "ans",
            "onibus-antt",
        ),
    ),
    (
        "Saúde, Tributos & Justiça",
        (
            "farmacia-popular",
            "remedios-sus",
            "falta-sus",
            "isencao-ir-doenca-grave",
            "irpf-anual",
            "cashback-tributario",
            "gratuidade-justica",
            "pensao-alimenticia",
        ),
    ),
    (
        "MEI, Campo, Educação & PcD",
        (
            "mei",
            "acredita",
            "move-brasil",
            "pronaf",
            "paa",
            "prouni-fies",
            "pe-de-meia-licenciaturas",
            "passe-livre-pcd",
            "isencao-pcd",
            "cnh-social",
            "seguro-defeso",
            "multas-ctb",
            "prioridade-meia",
        ),
    ),
)


def render_footer_directory(
    pages: list[CalculatorPage],
    *,
    prefix: str,
    current_slug: str | None,
) -> str:
    """Gera links indexáveis no rodapé organizados em colunas para as 46 ferramentas."""
    by_slug = {page.slug: page for page in pages}
    used: set[str] = set()
    groups_html: list[str] = []

    def _render_group(group_title: str, group_pages: list[CalculatorPage]) -> str:
        items = []
        for page in group_pages:
            current_attr = ' aria-current="page"' if page.slug == current_slug else ""
            href = html.escape(f"{prefix}{page.slug}/", quote=True)
            slug_attr = html.escape(page.slug, quote=True)
            label = html.escape(page.title)
            items.append(
                f'                <li><a href="{href}" data-open-slug="{slug_attr}"{current_attr}>'
                f"{label}</a></li>"
            )
        return "\n".join(
            [
                '            <div class="tool-directory-group">',
                f"              <h3>{html.escape(group_title)} ({len(group_pages)})</h3>",
                '              <ul class="tool-directory-list">',
                *items,
                "              </ul>",
                "            </div>",
            ]
        )

    for group_title, slugs in _FOOTER_GROUPS:
        group_pages = [by_slug[s] for s in slugs if s in by_slug]
        used.update(s for s in slugs if s in by_slug)
        if group_pages:
            groups_html.append(_render_group(group_title, group_pages))

    leftovers = [p for p in pages if p.slug not in used]
    if leftovers:
        groups_html.append(_render_group("Outras ferramentas", leftovers))

    return "\n".join(
        [
            (
                '        <nav class="footer-directory tool-directory" '
                'aria-label="Mapa das 48 ferramentas">'
            ),
            '          <div class="tool-directory-grid">',
            *groups_html,
            "          </div>",
            "        </nav>",
        ]
    )


def _load_reference_bundles(web_dir: Path) -> dict[str, dict[str, Any]]:
    """Carrega a versão vigente 2026-10 dos 6 arquivos JSON em web/data/."""
    bundle_files = {
        "social": "params.json",
        "consumidor": "consumidor.json",
        "saude": "saude.json",
        "financeiro": "financeiro.json",
        "tributario": "tributario.json",
        "justica": "justica.json",
    }
    out: dict[str, dict[str, Any]] = {}
    data_dir = web_dir / "data"
    for key, filename in bundle_files.items():
        raw = json.loads((data_dir / filename).read_text(encoding="utf-8"))
        versions: list[dict[str, Any]] = raw["versions"]
        chosen = next(
            (item for item in versions if item.get("meta", {}).get("version") == "2026-10"),
            versions[-1],
        )
        out[key] = chosen
    return out


def _to_dec(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _fmt_brl(value: Any) -> str:
    dec = _to_dec(value).quantize(Decimal("0.01"))
    formatted = f"{dec:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def _fmt_pct(value: Any) -> str:
    dec = _to_dec(value)
    text = f"{dec:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{text}%"


def _fmt_sm(value: Any) -> str:
    dec = _to_dec(value)
    return f"{dec:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _sm_brl(sm_value: Any, mult: Any) -> str:
    return _fmt_brl(_to_dec(sm_value) * _to_dec(mult))


def _reference_entries_for_slug(
    slug: str,
    bundles: dict[str, dict[str, Any]],
) -> tuple[list[str], str]:
    """Retorna (bullets_2026_2027, base_legal) a partir dos JSONs oficiais para os 46 slugs."""
    p = bundles["social"]
    c = bundles["consumidor"]
    s = bundles["saude"]
    f = bundles["financeiro"]
    t = bundles["tributario"]
    j = bundles["justica"]
    sm = p["salario_minimo"]
    sm_val = sm["valor"]

    if slug == "bolsa-familia":
        bf = p["bolsa_familia"]
        bpc = p["bpc_loas"]
        tsee = p["tarifa_social_energia"]
        pct_prot = int(_to_dec(bf["regra_protecao_percentual"]) * 100)
        return (
            [
                f"Bolsa Família: entrada até {_fmt_brl(bf['limite_entrada_per_capita'])}/pessoa "
                f"(piso familiar {_fmt_brl(bf['piso_familiar'])}; Regra de Proteção {pct_prot}% "
                f"até {_fmt_brl(bf['regra_protecao_atual_limite_per_capita'])} por "
                f"{bf['regra_protecao_atual_meses']}m).",
                f"BPC/LOAS: {_fmt_brl(bpc['valor_mensal'])}/mês para idoso >= "
                f"{bpc['idade_minima_idoso']} anos ou PcD com renda per capita <= 1/4 SM "
                f"({_fmt_brl(bpc['limite_per_capita_administrativo'])}).",
                f"Tarifa Social de Energia, Água, Gás do Povo e Pé-de-Meia: referência "
                f"CadÚnico de 1/2 SM ({_fmt_brl(sm['meio'])}/pessoa) e até "
                f"{tsee['tsee_faixa_gratuita_kwh']} kWh gratuitos na TSEE.",
            ],
            f"{bf['legal_basis']}; {bpc['legal_basis']}",
        )

    if slug == "emprego":
        bf = p["bolsa_familia"]
        pct_prot = int(_to_dec(bf["regra_protecao_percentual"]) * 100)
        return (
            [
                f"Regra de Proteção (Dec. 13.120/2026): mantém {pct_prot}% do Bolsa Família por "
                f"{bf['regra_protecao_atual_meses']} meses se a renda per capita ficar entre "
                f"{_fmt_brl(bf['limite_entrada_per_capita'])} e "
                f"{_fmt_brl(bf['regra_protecao_atual_limite_per_capita'])}.",
                f"Regra anterior (antes de jul/2025): entradas preservam até "
                f"{bf['regra_protecao_legada_meses']} meses com teto de "
                f"{_fmt_brl(bf['regra_protecao_legada_limite_per_capita'])}/pessoa.",
                f"Retorno Garantido: prioridade por {bf['retorno_garantido_meses']} meses se "
                f"houver perda de renda; salário mínimo vigente de {_fmt_brl(sm_val)}.",
            ],
            str(bf["legal_basis"]),
        )

    if slug == "mcmv":
        m = p["mcmv"]
        return (
            [
                f"Faixas urbanas (renda mensal): F1 até {_fmt_brl(m['urbano_faixa_1_limite'])}, "
                f"F2 até {_fmt_brl(m['urbano_faixa_2_limite'])}, F3 até "
                f"{_fmt_brl(m['urbano_faixa_3_limite'])} e F4 até "
                f"{_fmt_brl(m['urbano_faixa_4_limite'])}.",
                f"Tetos de imóvel: {_fmt_brl(m['teto_imovel_f1_f2_min'])} a "
                f"{_fmt_brl(m['teto_imovel_f1_f2_max'])} (F1/F2), até "
                f"{_fmt_brl(m['teto_imovel_f3'])} (F3) e até {_fmt_brl(m['teto_imovel_f4'])} (F4).",
                f"Subsídio F1/F2 até {_fmt_brl(m['subsidio_teto_demais_regioes'])} "
                f"({_fmt_brl(m['subsidio_teto_norte'])} no Norte), prazo até "
                f"{m['prazo_max_meses']}m e parcela até "
                f"{_fmt_pct(m['comprometimento_max_renda_percentual'])} da renda.",
            ],
            str(m["legal_basis"]),
        )

    if slug == "reforma-casa-brasil":
        r = p["reforma_casa_brasil"]
        return (
            [
                f"Faixas de renda mensal: Faixa 1 até {_fmt_brl(r['faixa_1_renda_max'])} "
                f"(juros {_fmt_pct(r['taxa_mensal_faixa_1_pct'])} a.m.) e Faixa 2 até "
                f"{_fmt_brl(r['faixa_2_renda_max'])} ({_fmt_pct(r['taxa_mensal_faixa_2_pct'])} "
                f"a.m.); teto máximo {_fmt_brl(r['renda_maxima_mensal'])}.",
                f"Crédito de {_fmt_brl(r['valor_credito_min'])} a "
                f"{_fmt_brl(r['valor_credito_max'])} em {r['prazo_min_meses']} a "
                f"{r['prazo_max_meses']} meses, limitado a "
                f"{_fmt_pct(r['comprometimento_renda_max_pct'])} da renda familiar.",
                f"Liberação em {r['liberacao_inicial_pct']}% inicial + {r['liberacao_final_pct']}% "
                f"após execução (prazo de {r['prazo_execucao_obra_dias']} dias).",
            ],
            str(r["legal_basis"]),
        )

    if slug == "inquilinato":
        inq = p["inquilinato"]
        return (
            [
                f"Garantias (art. 37): proibido exigir mais de {inq['max_modalidades_garantia']} "
                f"modalidade; caução em dinheiro limitada a {inq['caucao_dinheiro_max_meses']} "
                "meses de aluguel.",
                f"Prazos: isenção de multa por transferência com aviso de "
                f"{inq['aviso_previo_transferencia_dias']}d, indeterminado "
                f"{inq['aviso_previo_prazo_indeterminado_dias']}d, revisional após "
                f"{inq['prazo_acao_revisional_anos']} anos.",
                f"Despesas estruturais/fundo de reserva pertencem ao locador e ordinárias ao "
                f"inquilino (JEC sem advogado até {inq['jec_sem_advogado_sm']} SM = "
                f"{_sm_brl(sm_val, inq['jec_sem_advogado_sm'])}).",
            ],
            str(inq["legal_basis"]),
        )

    if slug == "distrato-imovel":
        d = p["distrato_imovel"]
        return (
            [
                f"Arrependimento em estande de vendas: desistência em até "
                f"{d['arrependimento_estande_dias']} dias garante restituição de 100%.",
                f"Atraso de obra: tolerância contratual de {d['tolerancia_atraso_obra_dias']} "
                f"dias; acima disso cabe 100% em {d['prazo_devolucao_culpa_incorporadora_dias']}d "
                f"+ indenização de {_fmt_pct(d['indenizacao_atraso_mensal_pct'])}/mês.",
                f"Distrato pelo comprador: retenção máxima da multa de "
                f"{_fmt_pct(d['retencao_max_sem_afetacao_pct'])} sem afetação ou "
                f"{_fmt_pct(d['retencao_max_com_afetacao_pct'])} com patrimônio de afetação.",
            ],
            str(d["legal_basis"]),
        )

    if slug == "salario-liquido":
        ir = p["irrf"]
        ic = p["inss_contribuicao"]
        return (
            [
                f"Redutor IRPF 2026 (Lei 15.270/2025): isenção integral até "
                f"{_fmt_brl(ir['reducao_isencao_limite_rendimento'])}/mês e redução gradual até "
                f"{_fmt_brl(ir['reducao_gradual_limite_rendimento'])}/mês.",
                f"INSS progressivo até o teto de {_fmt_brl(ic['faixa_4_limite'])} "
                f"(salário mínimo base de {_fmt_brl(sm_val)}).",
                f"Dedução mensal de {_fmt_brl(ir['deducao_por_dependente'])} por dependente "
                "ou desconto simplificado alternativo de "
                f"{_fmt_brl(ir['desconto_simplificado_mensal'])}.",
            ],
            f"{ir['legal_basis']}; {ic['legal_basis']}",
        )

    if slug == "rescisao":
        ic = p["inss_contribuicao"]
        ir = p["irrf"]
        fgts_pct = _fmt_pct(_to_dec(ic["fgts_aliquota"]) * 100)
        return (
            [
                f"FGTS de {fgts_pct}/mês com multa rescisória de 40% na dispensa sem justa causa "
                "(20% e saque de 80% em acordo mútuo).",
                "Inclui saldo de salário, aviso prévio (proporcional de 30 a 90 dias), "
                "férias + 1/3 e 13º salário proporcional (>= 15 dias no mês conta 1/12).",
                "Descontos incidem conforme INSS progressivo "
                f"(teto {_fmt_brl(ic['faixa_4_limite'])}) "
                f"e redutor IRPF 2026 até {_fmt_brl(ir['reducao_isencao_limite_rendimento'])} "
                f"(piso {_fmt_brl(sm_val)}).",
            ],
            f"{ic['legal_basis']}; CLT arts. 129-145 e 477-487; Lei nº 4.090/1962",
        )

    if slug == "seguro-desemprego":
        seg = p["seguro_desemprego"]
        fator1 = int(_to_dec(seg["faixa_1_fator"]) * 100)
        return (
            [
                f"Valores 2026 (Tabela MTE/CODEFAT): piso de {_fmt_brl(seg['piso'])} e teto de "
                f"{_fmt_brl(seg['teto'])} por parcela.",
                f"Faixas salariais: até {_fmt_brl(seg['faixa_1_limite'])} ({fator1}% da média) e "
                f"até {_fmt_brl(seg['faixa_2_limite'])} ({_fmt_brl(seg['faixa_2_base'])} + 50% do "
                "excedente); acima recebe o teto.",
                f"Empregado doméstico e trabalhador resgatado recebem até "
                f"{seg['parcelas_domestico']} parcelas de 1 SM (doméstico exige >= "
                f"{seg['meses_min_domestico']}m trabalhados).",
            ],
            str(seg["legal_basis"]),
        )

    if slug == "abono":
        ab = p["abono_salarial"]
        return (
            [
                f"Ano-base {ab['ano_base_referencia']}: remuneração média mensal máxima de "
                f"{_fmt_brl(ab['limite_remuneracao_mensal'])} para ter direito ao PIS/PASEP.",
                f"Carência e vínculo: mínimo de {ab['min_anos_cadastro']} anos de inscrição e "
                f"{ab['min_dias_trabalhados']} dias trabalhados com carteira no ano-base.",
                f"Valor pago em avos de 1/12 por mês trabalhado, até o máximo de "
                f"{_fmt_brl(ab['valor_maximo'])} (1 salário mínimo).",
            ],
            str(ab["legal_basis"]),
        )

    if slug == "fgts-saque-aniversario":
        fg = p["fgts_saque_aniversario"]
        return (
            [
                f"Tabela progressiva em {len(fg['faixas'])} faixas anuais "
                "(40% a 5% + parcela fixa), "
                f"liberada por {fg['janela_saque_meses_apos_aniversario']} meses a partir do "
                "mês de aniversário.",
                f"Na demissão sem justa causa, saca apenas a multa de "
                f"{_fmt_pct(fg['multa_sem_justa_causa_pct'])} "
                f"({_fmt_pct(fg['multa_acordo_mutuo_pct'])} no acordo mútuo); "
                "saldo principal fica retido.",
                f"Retorno ao saque-rescisão leva {fg['carencia_retorno_mes_efetivacao']} meses "
                f"(antecipação com carência de {fg['antecipacao_carencia_dias']}d e teto de "
                f"{fg['antecipacao_max_parcelas_pos_transicao']}-{fg['antecipacao_max_parcelas']}x).",
            ],
            str(fg["legal_basis"]),
        )

    if slug == "empregado-domestico":
        dom = p["empregado_domestico"]
        return (
            [
                f"Guia DAE (vence dia {dom['dia_vencimento_dae']}): INSS patronal "
                f"{_fmt_pct(dom['inss_patronal_aliquota'])} + GILRAT "
                f"{_fmt_pct(dom['gilrat_aliquota'])} + FGTS "
                f"{_fmt_pct(dom['fgts_mensal_aliquota'])} "
                f"+ reserva indenizatória {_fmt_pct(dom['fgts_reserva_indenizatoria_aliquota'])}.",
                f"Vínculo CLT doméstico a partir de {dom['dias_semana_vinculo_min']} dias/semana; "
                f"salário mínimo base de {_fmt_brl(sm_val)} com pagamento até dia "
                f"{dom['dia_pagamento_salario']}.",
                f"Desconto máximo de vale-transporte limitado a "
                f"{_fmt_pct(dom['vale_transporte_desconto_max_pct'])} do salário contratual.",
            ],
            str(dom["legal_basis"]),
        )

    if slug == "adicionais-clt":
        ad = p["adicionais_clt"]
        return (
            [
                f"Horas extras: mínimo de {_fmt_pct(ad['hora_extra_padrao_pct'])} (dias úteis) e "
                f"{_fmt_pct(ad['hora_extra_domingo_feriado_pct'])} "
                "(domingos/feriados), com reflexo em DSR.",
                f"Noturno {_fmt_pct(ad['adicional_noturno_urbano_pct'])} urbano "
                f"(hora reduzida {ad['hora_noturna_urbana_minutos']}m) e "
                f"{_fmt_pct(ad['adicional_noturno_rural_pct'])} rural; periculosidade "
                f"{_fmt_pct(ad['periculosidade_pct'])} ou insalubridade "
                f"{_fmt_pct(ad['insalubridade_minimo_pct'])}-"
                f"{_fmt_pct(ad['insalubridade_maximo_pct'])} s/ SM.",
                "Estabilidades: gestante "
                f"({ad['estabilidade_gestante_meses_pos_parto']}m pós-parto), "
                f"acidentária B91 ({ad['estabilidade_acidentaria_meses']}m pós-alta) "
                "e CIPA/sindical "
                f"({ad['estabilidade_cipa_meses_pos_mandato']}m pós-mandato).",
            ],
            str(ad["legal_basis"]),
        )

    if slug == "inss":
        inss = p["inss_aposentadoria"]
        ip_m = int(inss["idade_progressiva_mulher_meses"])
        ip_h = int(inss["idade_progressiva_homem_meses"])
        return (
            [
                f"Limites RGPS 2026: piso de {_fmt_brl(inss['piso'])} e teto de "
                f"{_fmt_brl(inss['teto'])}, com carência mínima de {inss['carencia_meses']} "
                "contribuições.",
                f"Transição 2026: Pontos ({inss['pontos_mulher']}M / {inss['pontos_homem']}H), "
                f"Idade Progressiva ({ip_m // 12}a{ip_m % 12}m M / {ip_h // 12}a{ip_h % 12}m H) e "
                f"Pedágio 100% ({inss['pedagio_100_idade_mulher']}M / "
                f"{inss['pedagio_100_idade_homem']}H anos).",
                f"Aposentadoria por idade urbana ({inss['idade_urbana_mulher']}M / "
                f"{inss['idade_urbana_homem']}H) e rural ({inss['idade_rural_mulher']}M / "
                f"{inss['idade_rural_homem']}H; redutor de {inss['redutor_professor_anos']}a "
                "para professores).",
            ],
            str(inss["legal_basis"]),
        )

    if slug == "incapacidade":
        ib = p["inss_beneficios"]
        inss = p["inss_aposentadoria"]
        pct_inc = int(_to_dec(ib["incapacidade_percentual"]) * 100)
        cota_fam = int(_to_dec(ib["pensao_cota_familiar"]) * 100)
        cota_dep = int(_to_dec(ib["pensao_cota_por_dependente"]) * 100)
        return (
            [
                f"Auxílio por Incapacidade Temporária: {pct_inc}% do salário de benefício "
                f"(teto média 12 salários / {_fmt_brl(inss['teto'])}); carência "
                f"{ib['incapacidade_carencia_meses']}m (empresa paga "
                f"{ib['incapacidade_dias_empregador_clt']}d na CLT).",
                f"Salário-Maternidade: {ib['maternidade_dias_padrao']} dias "
                f"({ib['maternidade_dias_empresa_cidada']}d Empresa Cidadã) com carência de "
                f"{ib['maternidade_carencia_pos_adi2110_meses']} contribuição após STF ADI 2.110.",
                f"Pensão por Morte: {cota_fam}% + {cota_dep}% por dependente (100% com dependente "
                "inválido/PcD grave); vitalícia para cônjuge >= "
                f"{ib['pensao_idade_vitalicia_min']} "
                "anos.",
            ],
            str(ib["legal_basis"]),
        )

    if slug == "mei":
        mei = p["mei"]
        sn = p["simples_nacional"]
        return (
            [
                f"Teto anual MEI: {_fmt_brl(mei['limite_anual_geral'])} (geral) e "
                f"{_fmt_brl(mei['limite_anual_caminhoneiro'])} (caminhoneiro), com tolerância de "
                f"excesso de {_fmt_pct(mei['tolerancia_excesso_percentual'])} e até "
                f"{mei['max_empregados']} empregado.",
                f"DAS sobre SM ({_fmt_brl(sm_val)}): "
                f"{_fmt_pct(_to_dec(mei['inss_aliquota_geral']) * 100)} INSS geral "
                f"({_fmt_pct(_to_dec(mei['inss_aliquota_caminhoneiro']) * 100)} caminhoneiro) + "
                f"ICMS {_fmt_brl(mei['icms_fixo'])} e/ou ISS {_fmt_brl(mei['iss_fixo'])}.",
                f"Simples Nacional (teto {_fmt_brl(sn['teto_anual_simples'])}): Fator R >= "
                f"{int(_to_dec(sn['fator_r_limite']) * 100)}% enquadra serviços no Anexo III "
                "em vez do Anexo V.",
            ],
            f"{mei['legal_basis']}; {sn['legal_basis']}",
        )

    if slug == "acredita":
        ac = p["acredita"]
        return (
            [
                f"Acredita no Primeiro Passo (CadÚnico, {ac['primeiro_passo_idade_min']}-"
                f"{ac['primeiro_passo_idade_max']} anos): crédito de "
                f"{_fmt_brl(ac['primeiro_passo_valor_min'])} a "
                f"{_fmt_brl(ac['primeiro_passo_valor_max'])} com FGO até "
                f"{_fmt_pct(ac['primeiro_passo_garantia_fgo_max_pct'])}.",
                f"ProCred 360 (MEI/ME até {_fmt_brl(ac['procred360_faturamento_max_anual'])}): "
                f"crédito de {_fmt_pct(ac['procred360_percentual_geral_pct'])} do faturamento "
                f"({_fmt_pct(ac['procred360_percentual_mulher_pct'])} para lideradas por mulher), "
                f"teto {_fmt_brl(ac['procred360_teto_por_cnpj'])}.",
                f"Condições ProCred 360: prazo até {ac['procred360_prazo_max_meses']} meses, "
                f"carência até {ac['procred360_carencia_max_meses']}m e juros máx. Selic + "
                f"{_fmt_pct(ac['procred360_spread_max_aa_pct'])} a.a.",
            ],
            str(ac["legal_basis"]),
        )

    if slug == "move-brasil":
        mb = p["move_brasil"]
        return (
            [
                f"Caminhoneiros autônomos: teto de {_fmt_brl(mb['caminhoes_teto_beneficiario'])} "
                f"em até {mb['caminhoes_prazo_max_meses_autonomo']} meses (carência até "
                f"{mb['caminhoes_carencia_max_meses_autonomo']}m, taxa ref. "
                f"{_fmt_pct(mb['caminhoes_taxa_ref_aa_pct'])} a.a.).",
                f"Motoristas de aplicativo: exige >= {mb['aplicativos_min_meses_atividade']}m e "
                f"{mb['aplicativos_min_corridas']} corridas; teto veículo "
                f"{_fmt_brl(mb['aplicativos_teto_veiculo'])}, juros até "
                f"{_fmt_pct(mb['aplicativos_taxa_max_am_geral_pct'])}/mês "
                f"({_fmt_pct(mb['aplicativos_taxa_max_am_mulher_pct'])} mulheres).",
                f"Entregadores/motoboys: >= {mb['entregadores_min_entregas']} entregas ou "
                f"{mb['entregadores_min_meses_clt']}m CLT (moto até "
                f"{mb['entregadores_moto_flex_max_cc']}cc / bike até "
                f"{mb['entregadores_bike_eletrica_max_w']}W); resposta em "
                f"{mb['prazo_resposta_elegibilidade_dias_uteis']}d úteis.",
            ],
            str(mb["legal_basis"]),
        )

    if slug == "pronaf":
        pr = p["pronaf"]
        return (
            [
                f"Elegibilidade CAF/PRONAF: renda bruta anual <= "
                f"{_fmt_brl(pr['limite_renda_bruta_anual_geral'])}, "
                f"até {pr['max_modulos_fiscais']} "
                f"módulos fiscais e mínimo de "
                f"{int(_to_dec(pr['min_percentual_renda_rural']) * 100)}% de renda rural.",
                f"PRONAF B (microcrédito): renda anual <= "
                f"{_fmt_brl(pr['pronaf_b_limite_renda_bruta_anual'])}, juros de "
                f"{_fmt_pct(_to_dec(pr['pronaf_b_juros_anual']) * 100)} a.a. e limite de "
                f"{_fmt_brl(pr['pronaf_b_limite_familia'])}/família.",
                "Custeio Alimentos ("
                f"{_fmt_pct(_to_dec(pr['pronaf_custeio_alimentos_juros_anual']) * 100)} "
                f"a.a. até {_fmt_brl(pr['pronaf_custeio_alimentos_limite'])}) e PRONAF Jovem "
                f"({pr['pronaf_jovem_idade_min']}-{pr['pronaf_jovem_idade_max']} anos, até "
                f"{_fmt_brl(pr['pronaf_jovem_limite'])}).",
            ],
            str(pr["legal_basis"]),
        )

    if slug == "paa":
        paa = p["paa"]
        return (
            [
                f"Limites familiares anuais (com CAF): CDS {_fmt_brl(paa['limite_familia_cds'])}, "
                f"Compra Direta {_fmt_brl(paa['limite_familia_compra_direta'])} e Compra "
                f"Institucional {_fmt_brl(paa['limite_familia_compra_institucional'])}.",
                f"Cooperativas/organizações: até {_fmt_brl(paa['limite_org_cds'])} (CDS/Direta) e "
                f"até {_fmt_brl(paa['limite_org_compra_institucional'])} na Compra Institucional.",
                f"Reserva mínima de {_fmt_pct(paa['percentual_minimo_mulheres_pct'])} para "
                f"mulheres e bônus de até +{_fmt_pct(paa['acrescimo_max_organicos_pct'])} "
                "para produtos orgânicos/agroecológicos.",
            ],
            str(paa["legal_basis"]),
        )

    if slug == "prouni-fies":
        ed = p["educacao_superior"]
        return (
            [
                f"ProUni (ENEM >= {ed['prouni_nota_minima_enem']}): "
                "bolsa 100% com renda per capita <= "
                f"{_fmt_brl(ed['prouni_limite_integral_per_capita'])} (1,5 SM) e 50% <= "
                f"{_fmt_brl(ed['prouni_limite_parcial_per_capita'])} (3 SM).",
                f"FIES / FIES Social (ENEM >= {ed['fies_nota_minima_enem']}): teto regular "
                f"{_fmt_brl(ed['fies_limite_per_capita'])} (3 SM); FIES Social financia até "
                f"{_fmt_pct(ed['fies_social_percentual_financiamento_max'])} para CadÚnico <= "
                f"{_fmt_brl(ed['fies_social_limite_per_capita'])} (1/2 SM).",
                "Estudantes com bolsa ProUni parcial (50%) "
                "podem financiar os 50% restantes pelo FIES.",
            ],
            f"{ed['legal_basis_prouni']}; {ed['legal_basis_fies']}",
        )

    if slug == "pe-de-meia-licenciaturas":
        ed = p["educacao_superior"]
        return (
            [
                f"Critério acadêmico CAPES: média ENEM >= "
                f"{ed['pe_de_meia_lic_nota_minima_enem']} pontos em licenciatura presencial "
                "via SiSU, ProUni ou FIES.",
                f"Valor mensal total de {_fmt_brl(ed['pe_de_meia_lic_total_mensal'])}: "
                f"{_fmt_brl(ed['pe_de_meia_lic_bolsa_mensal'])} saque livre + "
                f"{_fmt_brl(ed['pe_de_meia_lic_poupanca_mensal'])} poupança.",
                f"Duração de até {ed['pe_de_meia_lic_max_meses']} meses; poupança liberada ao "
                f"ingressar na docência pública em até "
                f"{ed['pe_de_meia_lic_prazo_ingresso_docencia_anos']} anos.",
            ],
            str(ed["legal_basis_pe_de_meia_lic"]),
        )

    if slug == "passe-livre-pcd":
        pl = p["passe_livre_pcd"]
        return (
            [
                f"Critério de renda: renda per capita <= "
                f"{_sm_brl(sm_val, pl['renda_per_capita_max_sm'])} "
                f"({_fmt_sm(pl['renda_per_capita_max_sm'])} SM), comprovada via CadÚnico ou INSS.",
                f"Transporte interestadual gratuito: mínimo de "
                f"{pl['vagas_gratuitas_min_por_veiculo']} vagas por veículo, reserva >= "
                f"{pl['antecedencia_minima_reserva_horas']}h antes e acompanhante com laudo.",
                f"Solicitação digital em {pl['portal_url']} com análise em até "
                f"{pl['prazo_analise_dias']} dias.",
            ],
            str(pl["legal_basis"]),
        )

    if slug == "isencao-veiculo-pcd":
        vp = p["isencao_veiculo_pcd"]
        return (
            [
                f"IPI e IOF (regime 2026): veículo até {_fmt_brl(vp['teto_preco_veiculo'])} "
                f"(mín. {vp['min_portas_veiculo']} portas, troca a cada "
                f"{vp['intervalo_aquisicao_anos']} anos; IOF até {vp['iof_potencia_max_cv']} cv).",
                f"Transição IBS/CBS (LC 227/2026): parcela isenta de até "
                f"{_fmt_brl(vp['limite_parcela_beneficio_federal'])} para veículo até "
                f"{_fmt_brl(vp['teto_imposto_seletivo'])}, com adaptação veicular.",
                f"ICMS estadual: referência de {_fmt_brl(vp['icms_ref_teto_isencao_total'])} "
                f"(total) / {_fmt_brl(vp['icms_ref_teto_isencao_parcial'])} (parcial) até "
                f"{vp['icms_convenio_vigente_ate']}; autorização vale "
                f"{vp['validade_carta_autorizacao_dias']}d.",
            ],
            str(vp["legal_basis"]),
        )

    if slug == "cnh-social":
        cnh = p["cnh_social"]
        return (
            [
                f"Requisitos federais (Lei 15.153/2025): idade >= {cnh['idade_minima_anos']} "
                f"anos, alfabetização, CadÚnico ativo e renda per capita <= "
                f"{_sm_brl(sm_val, cnh['renda_per_capita_max_sm'])} "
                f"({_fmt_sm(cnh['renda_per_capita_max_sm'])} SM).",
                f"Teto familiar total equivalente a "
                f"{_fmt_sm(cnh['renda_familiar_total_max_sm'])} SM "
                f"({_sm_brl(sm_val, cnh['renda_familiar_total_max_sm'])}); abertura depende de "
                "edital do Detran estadual.",
                "Custeio com recursos de multas de trânsito (CTB art. 320); toxicológico segue "
                "exigido conforme legislação vigente.",
            ],
            str(cnh["legal_basis"]),
        )

    if slug == "seguro-defeso":
        sd = p["seguro_defeso"]
        return (
            [
                f"Benefício: parcela mensal de {_sm_brl(sm_val, sd['valor_parcela_sm'])} "
                f"({_fmt_sm(sd['valor_parcela_sm'])} SM), até {sd['max_parcelas_anuais']} "
                "parcelas por ano civil.",
                f"Pescador artesanal: RGP homologado há >= {sd['meses_minimos_rgp_homologado']}m e "
                f"venda/GPS em >= {sd['meses_comprovacao_venda_ou_gps_min']} dos últimos "
                f"{sd['janela_apuracao_meses']} meses.",
                f"Exige CadÚnico ativo (sem teto de renda), biometria e REAP regular; pedido entre "
                f"{sd['prazo_pedido_dias_antes_inicio']}d antes e "
                f"{sd['prazo_pedido_dias_apos_inicio']}d após início do defeso.",
            ],
            str(sd["legal_basis"]),
        )

    if slug == "transito-ctb":
        ctb = p["transito_ctb"]
        return (
            [
                f"Multas e pontos CTB: Leve {_fmt_brl(ctb['multa_leve'])} ({ctb['pontos_leve']}p), "
                f"Média {_fmt_brl(ctb['multa_media'])} ({ctb['pontos_media']}p), Grave "
                f"{_fmt_brl(ctb['multa_grave'])} ({ctb['pontos_grave']}p) e Gravíssima "
                f"{_fmt_brl(ctb['multa_gravissima'])} ({ctb['pontos_gravissima']}p).",
                f"Limite em {ctb['janela_pontos_meses']} meses: "
                f"{ctb['teto_pontos_zero_gravissima']} pts (zero gravíssimas ou EAR), "
                f"{ctb['teto_pontos_uma_gravissima']} pts (1 gravíssima) e "
                f"{ctb['teto_pontos_duas_ou_mais_gravissimas']} pts (2+ gravíssimas).",
                f"Desconto de {_fmt_pct(ctb['desconto_pagamento_vencimento_pct'])} no vencimento "
                f"ou {_fmt_pct(ctb['desconto_sne_pct'])} via SNE; expedição da NA em até "
                f"{ctb['prazo_expedicao_na_dias']}d e defesa >= "
                f"{ctb['prazo_minimo_defesa_e_condutor_dias']}d.",
            ],
            str(ctb["legal_basis"]),
        )

    if slug == "prioridades-meia-entrada":
        pm = p["prioridades_meia_entrada"]
        return (
            [
                f"Atendimento prioritário: PcD, TEA (CIPTEA), idosos >= "
                f"{pm['idoso_idade_min_anos']}a (superprioridade >= "
                f"{pm['superprioridade_idade_min_anos']}a), gestantes, lactantes e doadores de "
                f"sangue ({pm['doador_sangue_validade_comprovante_dias']}d).",
                f"Meia-entrada ({_fmt_pct(pm['meia_entrada_desconto_pct'])}, cota "
                f"{_fmt_pct(pm['meia_entrada_cota_eventos_pct'])}): estudantes, PcD, idosos e "
                f"ID Jovem ({pm['id_jovem_idade_min_anos']}-"
                f"{pm['id_jovem_idade_max_anos']}a, renda <= "
                f"{_sm_brl(sm_val, pm['id_jovem_renda_familiar_max_sm'])}).",
                f"Gratuidade transporte urbano federal >= "
                f"{pm['transporte_urbano_gratuito_federal_idade_anos']} anos; reserva de vagas "
                f"{_fmt_pct(pm['vagas_estacionamento_idoso_pct'])} (idoso) e "
                f"{_fmt_pct(pm['vagas_estacionamento_pcd_pct'])} (PcD).",
            ],
            str(pm["legal_basis"]),
        )

    if slug == "cdc":
        cdc = c["cdc"]
        jec = c["jec"]
        return (
            [
                f"Arrependimento fora da loja (online/telefone): desistência em até "
                f"{cdc['arrependimento_dias']} dias do recebimento com reembolso integral.",
                f"Vício e garantia legal: prazo de {cdc['prazo_sanar_vicio_produto_dias']}d para "
                f"conserto; reclamação em {cdc['garantia_legal_nao_duravel_dias']}d (não duráveis) "
                f"ou {cdc['garantia_legal_duravel_dias']}d (duráveis).",
                "Cobrança indevida paga dá restituição em "
                f"{cdc['multiplicador_cobranca_indevida']}x "
                f"(em dobro); JEC sem advogado até {jec['limite_sem_advogado_sm']} SM = "
                f"{_sm_brl(sm_val, jec['limite_sem_advogado_sm'])}.",
            ],
            f"{cdc['legal_basis']}; {jec['legal_basis']}",
        )

    if slug == "anac":
        anac = c["anac"]
        return (
            [
                f"Desistência sem ônus em {anac['desistencia_sem_onus_horas']}h (compra >= "
                f"{anac['desistencia_antecedencia_minima_dias']}d antes do voo); reembolso em até "
                f"{anac['reembolso_prazo_dias']} dias.",
                "Assistência material em atrasos: comunicação "
                f"(> {anac['assistencia_comunicacao_horas']}h), "
                f"alimentação (> {anac['assistencia_alimentacao_horas']}h) e hospedagem "
                f"(> {anac['assistencia_hospedagem_horas']}h).",
                f"Alteração programada exige aviso com {anac['alteracao_aviso_previo_horas']}h "
                f"(tolerância de {anac['alteracao_tolerancia_domestico_min']}m doméstico / "
                f"{anac['alteracao_tolerancia_internacional_min']}m internacional).",
            ],
            str(anac["legal_basis"]),
        )

    if slug == "aneel":
        an = c["aneel"]
        return (
            [
                f"Dano elétrico (PID): prazo de {an['pid_prazo_solicitacao_anos']} "
                "anos para pedir; "
                f"vistoria em {an['pid_vistoria_refrigeracao_dias_uteis']}d útil (geladeira) ou "
                f"{an['pid_vistoria_geral_dias_corridos']}d corridos (geral).",
                f"Resposta PID em {an['pid_resposta_ate_90d_dias_corridos']}d (até 90d do evento) "
                f"ou {an['pid_resposta_apos_90d_dias_corridos']}d, com pagamento em "
                f"{an['pid_pagamento_apos_deferimento_dias_corridos']} dias após deferimento.",
                f"Interrupção prolongada (regra 2026): acima de "
                f"{an['emergencia_compensacao_urbana_horas']}h (urbana) ou "
                f"{an['emergencia_compensacao_rural_horas']}h (rural) gera compensação automática "
                f"na fatura em até {an['compensacao_fatura_meses']} meses.",
                "Calculadora PRODIST Módulo 8 (DIC, FIC, DMIC, DICRI e DISE) com teto 18x "
                "EUSDBmédio e preenchimento opcional pelo catálogo offline ANEEL (ODbL).",
                "Simulador conservador de Tarifa Branca (piso art. 291, break-even e tributos "
                "opcionais) com aviso de transição Tarifa Hora Certa (CP nº 46/2025).",
            ],
            str(an["legal_basis"]),
        )

    if slug == "anatel":
        at = c["anatel"]
        return (
            [
                f"Contestação de fatura (Novo RGC): prazo de até {at['contestacao_prazo_anos']} "
                f"anos; operadora responde em {at['contestacao_resposta_dias_corridos']}d "
                "e devolve "
                f"em dobro em {at['devolucao_prazo_dias_corridos']} dias.",
                f"Cancelamento automatizado sem atendente efetiva em até "
                f"{at['cancelamento_sem_atendente_dias_uteis']} dias úteis; fidelidade PF máxima "
                f"de {at['fidelidade_max_pf_meses']} meses.",
                f"Interrupção gera desconto proporcional (base {at['horas_mes_referencia']}h/mês) "
                "e suspensão parcial exige aviso prévio de "
                f"{at['suspensao_aviso_previo_dias']} dias.",
            ],
            str(at["legal_basis"]),
        )

    if slug == "ans":
        ans = c["ans"]
        return (
            [
                f"Prazos máximos (RN 566/2022, dias úteis): urgência imediata (carência máx. "
                f"{ans['urgencia_carencia_max_horas']}h), exames simples "
                f"{ans['laboratorio_analises_clinicas_dias_uteis']}d, consulta básica "
                f"{ans['consulta_basica_dias_uteis']}d, especialidade "
                f"{ans['consulta_especialidade_dias_uteis']}d e internação "
                f"{ans['internacao_eletiva_dias_uteis']}d.",
                "Negativa (RN 623) obriga justificativa por escrito; reembolso "
                "por indisponibilidade de rede ocorre em até "
                f"{ans['reembolso_indisponibilidade_dias_corridos']}d corridos.",
                "Fora do Rol ANS: cobertura exigível pelos 5 critérios da Lei 14.454/2022 e "
                "STF ADI 7.265.",
            ],
            str(ans["legal_basis"]),
        )

    if slug == "onibus-antt":
        on = p["onibus_antt"]
        return (
            [
                f"Gratuidades (Res. 6.033/2023): idoso >= {on['idoso_idade_min_anos']}a (renda <= "
                f"{_fmt_sm(on['idoso_renda_max_sm'])} SM) tem {on['idoso_vagas_gratuitas']} "
                f"gratuitas + {int(_to_dec(on['idoso_desconto_excedente_pct']))}% desc.; ID Jovem "
                f"({on['id_jovem_idade_min_anos']}-{on['id_jovem_idade_max_anos']}a) tem "
                f"{on['id_jovem_vagas_gratuitas']} gratuitas + {on['id_jovem_vagas_meia']} meia.",
                f"Cancelamento com >= {on['antecedencia_cancelamento_horas']}h: multa máxima de "
                f"{_fmt_pct(on['multa_cancelamento_max_pct'])} e reembolso em até "
                f"{on['prazo_reembolso_dias']} dias (validade {on['validade_bilhete_meses']}m).",
                f"Bagagem inclusa: {on['bagagem_bagageiro_max_kg']} kg (bagageiro) + "
                f"{on['bagagem_porta_embrulhos_max_kg']} kg (cabine); atraso > "
                f"{on['atraso_reacomodacao_horas']}h garante reacomodação.",
            ],
            str(on["legal_basis"]),
        )

    if slug == "farmacia-popular":
        fp = s["farmacia_popular"]
        return (
            [
                f"Gratuidade de {fp['total_itens_gratuitos']} itens em {fp['total_indicacoes']} "
                f"indicações (hipertensão, diabetes, asma, osteoporose, glaucoma, etc.), "
                f"fralda geriátrica (>= {fp['fralda_idade_minima']}a) e Dignidade Menstrual.",
                f"Validade de receita: {fp['validade_receita_geral_dias']}d (contínuos e fraldas) "
                f"e {fp['validade_receita_anticoncepcional_dias']}d "
                "(anticoncepcionais); autorização "
                f"Meu SUS Digital vale {fp['validade_autorizacao_dignidade_dias']}d.",
                f"Retirada em drogarias credenciadas respeita intervalo regular de "
                f"{fp['intervalo_dispensacao_medicamento_dias']} dias.",
            ],
            str(fp["legal_basis"]),
        )

    if slug == "rename":
        rn = s["rename"]
        return (
            [
                f"A lista oficial de medicamentos do SUS ({rn['portaria_rename']}) "
                "divide a entrega entre Componente Básico (UBS), Estratégico (programas MS) "
                "e Farmácia de Alto Custo (estado).",
                f"Alto Custo (Estado/DF): LME vale {rn['lme_validade_protocolo_dias']} dias para "
                "protocolo e autoriza fornecimento por "
                f"{rn['lme_vigencia_autorizacao_meses']} meses.",
                "Pedido de incorporação na CONITEC tem prazo legal de "
                f"{rn['conitec_prazo_analise_dias']}d "
                f"(+{rn['conitec_prorrogacao_dias']}d prorrogáveis).",
            ],
            str(rn["legal_basis"]),
        )

    if slug == "falta-sus":
        fs = s["falta_sus"]
        return (
            [
                f"Registro administrativo: Ouvidoria SUS {fs['ouvidoria_sus_telefone']} responde "
                f"em até {fs['ouvidoria_prazo_resposta_dias']} dias "
                f"(+{fs['ouvidoria_prorrogacao_dias']}d).",
                f"STF Tema 1.234 (SV 60): custo anual >= "
                f"{fs['stf_t1234_competencia_federal_sm_anual']} SM "
                f"({_sm_brl(sm_val, fs['stf_t1234_competencia_federal_sm_anual'])}) "
                "vai para Justiça "
                f"Federal; entre {fs['stf_t1234_ressarcimento_uniao_min_sm_anual']} e "
                f"{fs['stf_t1234_competencia_federal_sm_anual']} SM há ressarcimento federal "
                f"({fs['stf_t1234_ressarcimento_geral_pct']}% / "
                f"{fs['stf_t1234_ressarcimento_oncologico_pct']}% oncológico).",
                f"Juizados da Fazenda/Federal: causas até {fs['juizado_fazenda_limite_sm']} SM "
                f"({_sm_brl(sm_val, fs['juizado_fazenda_limite_sm'])}); Defensoria até "
                f"{fs['defensoria_renda_referencia_sm']} SM.",
            ],
            str(fs["legal_basis"]),
        )

    if slug == "pix-med":
        pm = f["pix_med"]
        return (
            [
                f"Pix MED 2.0 (IN BCB 766/2026): contestação pela vítima em até "
                f"{pm['prazo_vitima_dias']} dias; bloqueio cautelar em até "
                f"{pm['bloqueio_cautelar_horas']}h com rastreamento multicamadas.",
                f"Análise em até {pm['analise_psp_dias']} dias corridos e devolução em até "
                f"{pm['devolucao_apos_analise_horas']}h após deferimento (prazo judicial CDC de "
                f"{pm['prazo_judicial_cdc_anos']} anos).",
                f"Conta Essencial gratuita (Res. CMN 3.919/2010): "
                f"{pm['servicos_essenciais_saques_mes']} saques, "
                f"{pm['servicos_essenciais_extratos_mes']} extratos e "
                f"{pm['servicos_essenciais_transferencias_mes']} transferências gratuitas/mês.",
            ],
            str(pm["legal_basis"]),
        )

    if slug == "rotativo-consignado":
        rc = f["rotativo_consignado"]
        return (
            [
                f"Teto do rotativo e parcelado (Lei 14.690/2023): juros e encargos limitados a "
                f"{_fmt_pct(rc['rotativo_teto_encargos_pct'])} do valor original da dívida.",
                f"Margem INSS de {_fmt_pct(rc['inss_margem_total_pct'])} "
                f"({_fmt_pct(rc['inss_margem_emprestimo_pct'])} empréstimo + "
                f"{_fmt_pct(rc['inss_margem_cartao_credito_pct'])} cartão + "
                f"{_fmt_pct(rc['inss_margem_cartao_beneficio_pct'])} benefício) com teto juros "
                f"{_fmt_pct(rc['inss_teto_juros_emprestimo_am'])} / "
                f"{_fmt_pct(rc['inss_teto_juros_cartao_am'])} a.m.",
                f"Benefício novo INSS tem bloqueio inicial de {rc['inss_bloqueio_inicial_dias']}d; "
                f"BPC/LOAS possui margem de {_fmt_pct(rc['bpc_margem_emprestimo_pct'])} + "
                f"{_fmt_pct(rc['bpc_margem_cartao_pct'])}.",
            ],
            str(rc["legal_basis"]),
        )

    if slug == "superendividamento":
        se = f["superendividamento"]
        return (
            [
                f"Mínimo existencial preservado (Decreto 11.567/2023): "
                f"{_fmt_brl(se['minimo_existencial_decreto'])} mensais protegidos contra cobrança "
                f"(alerta acima de {_fmt_pct(se['comprometimento_alerta_pct'])} da renda).",
                f"Plano de pagamento judicial (Lei 14.181/2021): repactuação em até "
                f"{se['prazo_max_plano_anos']} anos com carência máxima de "
                f"{se['carencia_primeira_parcela_max_dias']} dias na 1ª parcela.",
                f"Nova repactuação global somente após {se['intervalo_nova_repactuacao_anos']} "
                "anos da quitação/homologação anterior.",
            ],
            str(se["legal_basis"]),
        )

    if slug == "negativacao":
        ng = f["negativacao"]
        jec = f["jec"]
        return (
            [
                f"Prazo máximo no SPC/Serasa (CDC art. 43 § 1º): {ng['prazo_max_cadastro_anos']} "
                f"anos ({ng['prazo_max_cadastro_dias']} dias) a contar do vencimento.",
                f"Baixa após pagamento (Súmula 548 STJ): exclusão obrigatória em até "
                f"{ng['prazo_baixa_pos_pagamento_dias_uteis']} dias úteis.",
                f"Comunicação prévia obrigatória (Súmula 359 STJ); JEC sem advogado até "
                f"{jec['limite_sem_advogado_sm']} SM "
                f"({_sm_brl(sm_val, jec['limite_sem_advogado_sm'])}).",
            ],
            f"{ng['legal_basis']}; {jec['legal_basis']}",
        )

    if slug == "juros-bancarios":
        jb = f["juros_bancarios"]
        return (
            [
                "Benchmark oficial BCB SGS: 10 modalidades PF mensais/anuais desde 2011-03 "
                "(juros remuneratórios puros, sem IOF/tarifas/seguros - diferença vs. CET).",
                f"Tema 27 STJ (REsp 1.061.530/RS): faixas prudentes (<=1,0x, "
                f"1,0x-{jb['faixa_discrepancia_relevante_mult']}x, "
                f"{jb['faixa_discrepancia_relevante_mult']}x-"
                f"{jb['faixa_discrepancia_substancial_mult']}x e "
                f">={jb['faixa_discrepancia_substancial_mult']}x).",
                f"Cheque especial limitado a {_fmt_pct(jb['cheque_especial_teto_am'])} a.m. "
                "desde 06/01/2020 (Res. CMN nº 4.765/2019).",
            ],
            str(jb["legal_basis"]),
        )

    if slug == "ranking-bancos-bcb":
        return (
            [
                "BCB RDR (licença ODbL): mede reclamações reguladas procedentes por milhão de "
                "clientes (CCS/SCR) por trimestre - não representa taxa de solução.",
                "Consumidor.gov.br (Senacon/MJSP, 365 dias): solução, satisfação (1-5), prazo "
                "e resposta; adesão voluntária, sem ponderação por clientes e não avaliadas "
                "após 20 dias contam como 'Resolvidas'.",
                "Canal prioritário: descumprimento de norma BCB -> Ouvidoria + BCB RDR; "
                "taxa livre (Tema 27 STJ) -> Portabilidade + Consumidor.gov.br.",
            ],
            "Banco Central do Brasil (RDR, licença ODbL); "
            "Senacon/MJSP (Consumidor.gov.br); Res. CMN nº 4.292/2013; CDC art. 52",
        )

    if slug == "ir-doenca-grave":
        idg = t["ir_doenca_grave"]
        return (
            [
                "Isenção de IRPF (Lei 7.713/88 art. 6º XIV): abrange "
                f"{len(idg['doencas_rol_taxativo'])} doenças graves em proventos "
                "de aposentadoria, reforma ou pensão (não alcança ativa).",
                f"Restituição retroativa de até {idg['prazo_restituicao_anos']} anos "
                f"({idg['prazo_restituicao_meses']} meses) desde o diagnóstico, mesmo sem "
                "sintomas atuais (Súmula 627 STJ).",
                f"Via judicial (Súmula 598 STJ): dispensa laudo oficial; JEF até "
                f"{idg['jef_teto_sm']} SM ({_sm_brl(idg['salario_minimo'], idg['jef_teto_sm'])}).",
            ],
            str(idg["legal_basis"]),
        )

    if slug == "irpf-anual":
        ia = t["irpf_anual"]
        return (
            [
                f"Redução anual Lei 15.270/2025 (ano-calendário {ia['ano_calendario_padrao']}): "
                f"isenção até {_fmt_brl(ia['reducao_anual_isencao_limite'])} e redução gradual até "
                f"{_fmt_brl(ia['reducao_anual_gradual_limite'])}/ano.",
                f"Simplificado ({int(_to_dec(ia['desconto_simplificado_pct']) * 100)}% até "
                f"{_fmt_brl(ia['desconto_simplificado_limite'])}) x Completo "
                f"({_fmt_brl(ia['deducao_dependente_anual'])}/dep., educação até "
                f"{_fmt_brl(ia['limite_educacao_anual_por_pessoa'])}, médicas integrais e PGBL "
                f"{int(_to_dec(ia['limite_pgbl_pct_rendimentos']) * 100)}%).",
                f"Altas rendas: mínimo progressivo entre "
                f"{_fmt_brl(ia['altas_rendas_piso_anual'])} e "
                f"{_fmt_brl(ia['altas_rendas_teto_anual'])} até alíquota efetiva de "
                f"{_fmt_pct(ia['altas_rendas_aliquota_max_pct'])}.",
            ],
            str(ia["legal_basis"]),
        )

    if slug == "cashback-reforma":
        cb = t["cashback_reforma"]
        return (
            [
                f"Público elegível: famílias inscritas no CadÚnico com renda per capita <= "
                f"{_sm_brl(cb['salario_minimo'], cb['limite_renda_per_capita_sm'])} "
                f"({_fmt_sm(cb['limite_renda_per_capita_sm'])} SM).",
                f"Devolução em essenciais (energia, água, gás, telecom): "
                f"{_fmt_pct(cb['cbs_essenciais_devolucao_pct'])} da CBS e "
                f"{_fmt_pct(cb['ibs_essenciais_devolucao_pct'])} do IBS; demais bens devolvem "
                f"{_fmt_pct(cb['cbs_geral_devolucao_pct'])} de ambos.",
                f"Alíquotas de referência estimadas em "
                f"{_fmt_pct(cb['aliquota_ref_cbs_estimada_pct'])} (CBS federal) e "
                f"{_fmt_pct(cb['aliquota_ref_ibs_estimada_pct'])} (IBS estadual/municipal).",
            ],
            str(cb["legal_basis"]),
        )

    if slug == "gratuidade-justica":
        ga = j["gratuidade_acesso"]
        rgps40 = _to_dec(ga["teto_rgps"]) * Decimal("0.40")
        return (
            [
                f"Critério DPU (Res. CSDPU 240/2025): renda familiar <= "
                f"{_sm_brl(ga['salario_minimo'], ga['dpu_renda_familiar_max_sm'])} "
                f"({_fmt_sm(ga['dpu_renda_familiar_max_sm'])} SM) ou per capita <= "
                f"{_sm_brl(ga['salario_minimo'], ga['dpu_renda_per_capita_max_sm'])}; saúde amplia "
                f"para {_fmt_sm(ga['dpu_saude_renda_familiar_max_sm'])} SM.",
                f"Trabalhista/DPE (CLT art. 790 § 3º): presunção até 40% do teto RGPS "
                f"({_fmt_brl(rgps40)}); justiça comum avalia hipossuficiência pelo CPC art. 98.",
                f"Prazo de documento complementar na DPU: {ga['dpu_prazo_doc_complementar_dias']}d "
                f"(recurso em {ga['dpu_prazo_recurso_indeferimento_dias']}d).",
            ],
            str(ga["legal_basis"]),
        )

    if slug == "pensao-alimenticia":
        pa = j["pensao_alimenticia"]
        return (
            [
                f"Rito de prisão civil (CPC art. 528): últimas "
                f"{pa['max_parcelas_anteriores_rito_prisao']} parcelas + vincendas "
                "(pagamento/escusa "
                f"em {pa['prazo_pagamento_ou_justificativa_dias']}d; prisão de "
                f"{pa['prisao_civil_min_meses']} a {pa['prisao_civil_max_meses']} meses).",
                f"Penhora (CPC art. 523) cobre parcelas antigas com multa "
                f"{_fmt_pct(pa['multa_rito_penhora_pct'])} + honorários "
                f"{_fmt_pct(pa['honorarios_rito_penhora_pct'])}; desconto em folha limitado a "
                f"{_fmt_pct(pa['limite_desconto_folha_pct_ganhos_liquidos'])} do líquido.",
                f"Base SM atual {_fmt_brl(pa['salario_minimo'])} (anterior "
                f"{_fmt_brl(pa['salario_minimo_anterior'])}); exoneração aos 18 anos exige ação "
                "judicial própria (Súmula 358 STJ).",
            ],
            str(pa["legal_basis"]),
        )

    raise ValueError(f"Slug sem bloco de referência 2026/2027 configurado: {slug}")


def build_reference_card_html(
    page: CalculatorPage,
    bundles: dict[str, dict[str, Any]],
) -> str:
    """Constrói card estático conciso com parâmetros 2026/2027 e base legal para Search/AI Mode."""
    bullets, legal_basis = _reference_entries_for_slug(page.slug, bundles)
    esc_slug = html.escape(page.slug, quote=True)
    esc_title = html.escape(page.title)
    esc_legal = html.escape(legal_basis)
    items_html = "\n".join(f"          <li>{html.escape(item)}</li>" for item in bullets)
    return "\n".join(
        [
            f'      <aside id="calc-reference-card" class="calc-reference-card no-print" '
            f'data-ref-slug="{esc_slug}" aria-labelledby="calc-ref-heading">',
            '        <div class="calc-reference-head">',
            f'          <h2 id="calc-ref-heading">Regras vigentes (2026/2027) — {esc_title}</h2>',
            '          <span class="calc-reference-badge">Tabela 2026-10</span>',
            "        </div>",
            '        <ul class="calc-reference-list">',
            items_html,
            "        </ul>",
            f'        <p class="calc-reference-legal"><strong>Base legal:</strong> {esc_legal}</p>',
            "      </aside>",
        ]
    )


def _minify_html(html_text: str) -> str:
    """Remove comentários e espaços estruturais preservando pre/textarea/script/style."""
    return minify_html(html_text) + "\n"


def _minify_css(css_text: str) -> str:
    """Compacta CSS removendo comentários e espaços supérfluos sem alterar seletores."""
    return minify_css(css_text) + "\n"


def _compact_json_files(data_dir: Path) -> None:
    """Compacta arquivos JSON estáticos em `_site/data/` removendo indentação."""
    if not data_dir.is_dir():
        return
    for json_file in sorted(data_dir.glob("*.json")):
        payload = json.loads(json_file.read_text(encoding="utf-8"))
        compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        json_file.write_text(compact, encoding="utf-8")


def build_related_card_html(
    page: CalculatorPage,
    pages_by_slug: dict[str, CalculatorPage],
) -> str:
    """Renderiza links contextuais para 3-4 calculadoras relacionadas ao mesmo tema."""
    related_slugs = RELATED_SLUGS[page.slug]
    esc_slug = html.escape(page.slug, quote=True)
    items: list[str] = []
    for rel_slug in related_slugs:
        rel_page = pages_by_slug[rel_slug]
        href = html.escape(f"../{rel_slug}/", quote=True)
        rel_attr = html.escape(rel_slug, quote=True)
        rel_title = html.escape(rel_page.title)
        rel_cat = html.escape(CATEGORY_FOR_SLUG[rel_slug])
        items.append(
            f'          <a class="related-link" href="{href}" data-open-slug="{rel_attr}">'
            f'<span class="related-link-title">{rel_title}</span>'
            f'<span class="related-link-meta">{rel_cat}</span></a>'
        )
    items_html = "\n".join(items)
    return "\n".join(
        [
            f'      <nav id="calc-related-card" class="calc-related-card no-print" '
            f'data-related-slug="{esc_slug}" aria-labelledby="calc-related-heading">',
            '        <h2 id="calc-related-heading">Calculadoras relacionadas</h2>',
            '        <div class="related-links-grid">',
            items_html,
            "        </div>",
            "      </nav>",
        ]
    )


def render_root_html(base_html: str, pages: list[CalculatorPage]) -> str:
    """Injeta o diretório de links no index.html raiz mantendo caminhos relativos `./`."""
    if FOOTER_DIRECTORY_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {FOOTER_DIRECTORY_MARKER}")
    if CALC_REFERENCE_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {CALC_REFERENCE_MARKER}")
    if CALC_RELATED_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {CALC_RELATED_MARKER}")
    directory_html = render_footer_directory(pages, prefix="./", current_slug=None)
    out = base_html.replace(FOOTER_DIRECTORY_MARKER, directory_html, 1)
    out = out.replace(CALC_REFERENCE_MARKER, "", 1)
    out = out.replace(CALC_RELATED_MARKER, "", 1)
    return _minify_html(out)


def _rewrite_jsonld(
    html_text: str,
    page: CalculatorPage,
    page_url: str,
    page_desc: str,
    *,
    bullets: list[str],
    legal_basis: str,
) -> str:
    ld_pattern = re.compile(
        r'(<script\s+type="application/ld\+json">\s*)(.*?)(\s*</script>)',
        re.DOTALL,
    )
    match = ld_pattern.search(html_text)
    if match is None:
        raise ValueError("Bloco JSON-LD não encontrado em web/index.html.")
    data = json.loads(match.group(2))
    graph = data.get("@graph", [])
    base_app = next(
        (
            entry
            for entry in graph
            if isinstance(entry, dict) and entry.get("@type") == "WebApplication"
        ),
        None,
    )
    if base_app is None:
        raise ValueError("Entrada WebApplication ausente no JSON-LD.")

    app_entry = {
        "@type": "WebApplication",
        "name": f"{page.title} — direitos-br",
        "url": page_url,
        "description": page_desc,
        "applicationCategory": base_app.get("applicationCategory", "FinanceApplication"),
        "operatingSystem": base_app.get("operatingSystem", "Any"),
        "browserRequirements": base_app.get("browserRequirements", "Requires JavaScript"),
        "inLanguage": base_app.get("inLanguage", "pt-BR"),
        "isAccessibleForFree": base_app.get("isAccessibleForFree", True),
        "license": base_app.get("license", "https://opensource.org/licenses/MIT"),
        "offers": base_app.get("offers", {"@type": "Offer", "price": "0", "priceCurrency": "BRL"}),
        "featureList": bullets,
    }
    breadcrumb_entry = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": 1,
                "name": "Início",
                "item": f"{SITE_BASE_URL}/",
            },
            {
                "@type": "ListItem",
                "position": 2,
                "name": page.title,
                "item": page_url,
            },
        ],
    }
    faq_entry = {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f"Quais são as regras vigentes (2026/2027) para {page.title}?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": f"{' '.join(bullets)} Base legal: {legal_basis}.",
                },
            },
            {
                "@type": "Question",
                "name": (
                    f"A calculadora de {page.title} pede CPF, NIS ou envia dados para servidores?"
                ),
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        "Não. A simulação roda 100% no seu navegador com aritmética exata em "
                        "centavos (BigInt), sem cadastro, sem coleta de CPF, NIS ou nome e sem "
                        "envio a servidores."
                    ),
                },
            },
        ],
    }
    data["@graph"] = [app_entry, breadcrumb_entry, faq_entry]
    dumped = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", r"<\/")
    return (
        html_text[: match.start()]
        + match.group(1)
        + dumped
        + "</script>"
        + html_text[match.end() :]
    )


def render_calculator_html(
    base_html: str,
    page: CalculatorPage,
    pages: list[CalculatorPage],
    *,
    bundles: dict[str, dict[str, Any]] | None = None,
) -> str:
    """Renderiza página single-panel otimizada para `/<slug>/index.html`."""
    if FOOTER_DIRECTORY_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {FOOTER_DIRECTORY_MARKER}")
    if CALC_REFERENCE_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {CALC_REFERENCE_MARKER}")
    if CALC_RELATED_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {CALC_RELATED_MARKER}")
    resolved_bundles = bundles if bundles is not None else _load_reference_bundles(WEB_DIR)
    pages_by_slug = {p.slug: p for p in pages}

    canonical_url = f"{SITE_BASE_URL}/{page.slug}/"
    og_image_url = f"{SITE_BASE_URL}/og/{page.slug}.png"
    og_alt = f"{page.title} — direitos-br (2026/2027)"
    page_title = f"{page.title} — direitos-br"
    page_desc = (
        f"{page.title}: {page.description} "
        "Simulação 100% gratuita, anônima e offline no navegador com regras federais 2026/2027."
    )
    bullets, legal_basis = _reference_entries_for_slug(page.slug, resolved_bundles)
    category_label = CATEGORY_FOR_SLUG[page.slug]

    esc_title = html.escape(page.title)
    esc_cat = html.escape(category_label)
    esc_page_title = html.escape(page_title, quote=True)
    esc_page_desc = html.escape(page_desc, quote=True)
    esc_url = html.escape(canonical_url, quote=True)
    esc_og_img = html.escape(og_image_url, quote=True)
    esc_og_alt = html.escape(og_alt, quote=True)
    esc_slug = html.escape(page.slug, quote=True)

    out = base_html.replace(
        FOOTER_DIRECTORY_MARKER,
        render_footer_directory(pages, prefix="../", current_slug=page.slug),
        1,
    )
    out = out.replace(
        CALC_REFERENCE_MARKER,
        build_reference_card_html(page, resolved_bundles),
        1,
    )
    out = out.replace(
        CALC_RELATED_MARKER,
        build_related_card_html(page, pages_by_slug),
        1,
    )

    # Ajusta caminhos relativos de ativos da subpasta /<slug>/ para a raiz ../
    asset_replacements = (
        ('href="llms.txt"', 'href="../llms.txt"'),
        ('href="./llms.txt"', 'href="../llms.txt"'),
        ('href="./manifest.webmanifest"', 'href="../manifest.webmanifest"'),
        ('href="./icons/', 'href="../icons/'),
        ('src="./icons/', 'src="../icons/'),
        ('href="./vendor/ecobr/', 'href="../vendor/ecobr/'),
        ('src="./vendor/ecobr/', 'src="../vendor/ecobr/'),
        ('href="./styles.css', 'href="../styles.css'),
        ('src="./app.js', 'src="../app.js'),
        (
            '<a class="eco-pill" href="./" aria-current="page">',
            '<a class="eco-pill" href="../" aria-current="page">',
        ),
        (
            '<a href="./" class="brand brand-home-link eco-brand-link" id="brand-home-link">',
            '<a href="../" class="brand brand-home-link eco-brand-link" id="brand-home-link">',
        ),
        (
            '<a href="./" aria-current="page">Direitos</a>',
            '<a href="../">Direitos</a>',
        ),
        (
            '<h1 class="brand-title">direitos-br</h1>',
            '<span class="brand-title">direitos-br</span>',
        ),
    )
    for old, new in asset_replacements:
        if old not in out:
            raise ValueError(
                f"Trecho esperado ausente ao reescrever caminhos em '{page.slug}': {old}"
            )
        out = out.replace(old, new)

    # Metadados SEO + OG específico + JSON-LD da calculadora
    out = _sub_once(
        r"<title>.*?</title>", f"<title>{esc_page_title}</title>", out, "<title>", flags=re.DOTALL
    )
    out = _sub_once(
        r'<meta\s+name="description"\s+content="[^"]*"\s*/>',
        f'<meta name="description" content="{esc_page_desc}" />',
        out,
        'meta[name="description"]',
        flags=re.DOTALL,
    )
    out = _sub_once(
        r'<meta\s+property="og:title"\s+content="[^"]*"\s*/>',
        f'<meta property="og:title" content="{esc_page_title}" />',
        out,
        'meta[property="og:title"]',
    )
    out = _sub_once(
        r'<meta\s+property="og:description"\s+content="[^"]*"\s*/>',
        f'<meta property="og:description" content="{esc_page_desc}" />',
        out,
        'meta[property="og:description"]',
        flags=re.DOTALL,
    )
    out = _sub_once(
        r'<meta\s+property="og:url"\s+content="[^"]*"\s*/>',
        f'<meta property="og:url" content="{esc_url}" />',
        out,
        'meta[property="og:url"]',
    )
    out = _sub_once(
        r'<meta\s+property="og:image"\s+content="[^"]*"\s*/>',
        f'<meta property="og:image" content="{esc_og_img}" />',
        out,
        'meta[property="og:image"]',
    )
    out = _sub_once(
        r'<meta\s+property="og:image:alt"\s+content="[^"]*"\s*/>',
        f'<meta property="og:image:alt" content="{esc_og_alt}" />',
        out,
        'meta[property="og:image:alt"]',
    )
    out = _sub_once(
        r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/>',
        f'<meta name="twitter:title" content="{esc_page_title}" />',
        out,
        'meta[name="twitter:title"]',
    )
    out = _sub_once(
        r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/>',
        f'<meta name="twitter:description" content="{esc_page_desc}" />',
        out,
        'meta[name="twitter:description"]',
        flags=re.DOTALL,
    )
    out = _sub_once(
        r'<meta\s+name="twitter:image"\s+content="[^"]*"\s*/>',
        f'<meta name="twitter:image" content="{esc_og_img}" />',
        out,
        'meta[name="twitter:image"]',
    )
    out = _sub_once(
        r'<meta\s+name="twitter:image:alt"\s+content="[^"]*"\s*/>',
        f'<meta name="twitter:image:alt" content="{esc_og_alt}" />',
        out,
        'meta[name="twitter:image:alt"]',
    )
    out = _sub_once(
        r'<link\s+rel="canonical"\s+href="[^"]*"\s*/>',
        f'<link rel="canonical" href="{esc_url}" />',
        out,
        'link[rel="canonical"]',
    )
    out = _rewrite_jsonld(
        out,
        page,
        canonical_url,
        page_desc,
        bullets=bullets,
        legal_basis=legal_basis,
    )

    # Estado inicial single-panel, Hero compacto, Barra ativa e remoção do Hub
    out = _sub_once(
        r"<body>",
        f'<body class="is-tool-mode" data-initial-calc="{esc_slug}" data-page-mode="single">',
        out,
        "<body>",
    )
    if page.spec.panel_id in {
        "panel-familia",
        "panel-emprego",
        "panel-seguro",
        "panel-abono",
        "panel-inss",
        "panel-irrf",
        "panel-clt",
        "panel-mei",
        "panel-tributario",
    }:
        out = out.replace(
            '<div id="param-bar" class="param-bar no-print" hidden>',
            '<div id="param-bar" class="param-bar no-print">',
            1,
        )
    out = _sub_once(
        r'<h2 id="active-calc-title" class="active-calc-title" hidden></h2>',
        f'<h1 id="active-calc-title" class="active-calc-title">{esc_title}</h1>',
        out,
        "active-calc-title",
    )
    out = _sub_once(
        r'<div id="active-calc-bar" class="active-calc-bar" hidden>',
        '<div id="active-calc-bar" class="active-calc-bar">',
        out,
        "active-calc-bar",
    )
    out = _sub_once(
        r'<span id="active-calc-breadcrumb" class="active-calc-breadcrumb"></span>',
        '<span id="active-calc-breadcrumb" class="active-calc-breadcrumb">'
        f'<a href="../" class="breadcrumb-home">Início</a> &rsaquo; {esc_cat} &rsaquo; '
        f"<strong>{esc_title}</strong></span>",
        out,
        "active-calc-breadcrumb",
    )

    quick_re = re.compile(
        r'(<select\b[^>]*\bid="quick-calc-select"[^>]*>)(.*?)(</select>)',
        re.DOTALL,
    )
    quick_match = quick_re.search(out)
    if quick_match is None:
        raise ValueError("Select #quick-calc-select não encontrado em web/index.html.")
    quick_opts = re.sub(r"\s+selected\b", "", quick_match.group(2))
    quick_opt_re = re.compile(rf'(<option\b[^>]*\bvalue="{re.escape(page.slug)}"[^>]*)>')
    quick_opts, quick_count = quick_opt_re.subn(r"\1 selected>", quick_opts, count=1)
    if quick_count != 1:
        raise ValueError(f"Option '{page.slug}' não encontrada em #quick-calc-select.")
    out = (
        out[: quick_match.start()]
        + quick_match.group(1)
        + quick_opts
        + quick_match.group(3)
        + out[quick_match.end() :]
    )

    if 'id="calc-hub"' not in out:
        raise ValueError("Seção #calc-hub não encontrada para poda em subpágina.")

    # Mantém apenas o painel alvo (sem `hidden`) e remove os outros 18 painéis não utilizados
    panel_ids = re.findall(r'<section\b[^>]*\bid="(panel-[^"]+)"', out)
    if page.spec.panel_id not in panel_ids:
        raise ValueError(f"Painel alvo esperado '{page.spec.panel_id}', encontrados: {panel_ids}")
    prune_ids = [
        "calc-hub",
        *[pid for pid in panel_ids if pid != page.spec.panel_id],
    ]
    out = remove_elements_by_id(out, prune_ids)
    out = set_element_hidden(out, page.spec.panel_id, hidden=False)

    # Exibe somente o submodo alvo e marca a option correspondente no select
    if page.spec.group_attr and page.spec.submode_select and page.spec.submode_value:
        group_attr = page.spec.group_attr
        target_val = page.spec.submode_value
        group_re = re.compile(rf'<div\b([^>]*\b{re.escape(group_attr)}="([^"]+)"[^>]*)>')

        def _toggle_group(m: re.Match[str]) -> str:
            attrs = re.sub(r"\s+hidden\b", "", m.group(1)).rstrip()
            val = m.group(2)
            if val == target_val:
                return f"<div {attrs.strip()}>"
            return f"<div {attrs.strip()} hidden>"

        out, group_count = group_re.subn(_toggle_group, out)
        if group_count == 0:
            raise ValueError(f"Nenhum grupo encontrado para {group_attr}.")

        select_re = re.compile(
            rf'(<select\b[^>]*\bid="{re.escape(page.spec.submode_select)}"[^>]*>)(.*?)(</select>)',
            re.DOTALL,
        )
        sel_match = select_re.search(out)
        if sel_match is None:
            raise ValueError(f"Select de submodo não encontrado: {page.spec.submode_select}")
        opts_body = re.sub(r"\s+selected\b", "", sel_match.group(2))
        opt_re = re.compile(rf'(<option\b[^>]*\bvalue="{re.escape(target_val)}"[^>]*)>')
        opts_body, opt_count = opt_re.subn(r"\1 selected>", opts_body, count=1)
        if opt_count != 1:
            raise ValueError(
                f"Option '{target_val}' não encontrada em select '{page.spec.submode_select}'."
            )
        out = (
            out[: sel_match.start()]
            + sel_match.group(1)
            + opts_body
            + sel_match.group(3)
            + out[sel_match.end() :]
        )

    balance_errors = check_balanced_tags(out)
    if balance_errors:
        raise ValueError(f"Tags HTML desbalanceadas em '{page.slug}': {', '.join(balance_errors)}")

    return _minify_html(out)


def build_site(
    web_dir: Path,
    output_dir: Path,
    *,
    generate_og_cards: bool = True,
) -> list[CalculatorPage]:
    """Copia web/ para output_dir, compacta ativos e gera raiz + 46 páginas + OGs + sitemap."""
    base_html = (web_dir / "index.html").read_text(encoding="utf-8")
    pages = extract_calculator_pages(base_html)
    bundles = _load_reference_bundles(web_dir)

    if output_dir.exists():
        shutil.rmtree(output_dir)
    shutil.copytree(web_dir, output_dir)

    _compact_json_files(output_dir / "data")
    css_out = output_dir / "styles.css"
    if css_out.is_file():
        css_out.write_text(_minify_css(css_out.read_text(encoding="utf-8")), encoding="utf-8")

    (output_dir / "index.html").write_text(render_root_html(base_html, pages), encoding="utf-8")
    for page in pages:
        sub_dir = output_dir / page.slug
        sub_dir.mkdir(parents=True, exist_ok=True)
        (sub_dir / "index.html").write_text(
            render_calculator_html(base_html, page, pages, bundles=bundles),
            encoding="utf-8",
        )
    if generate_og_cards:
        from scripts.generate_og_cards import generate_site_og_cards

        og_specs = [
            (page.slug, page.title, page.description, CATEGORY_FOR_SLUG[page.slug])
            for page in pages
        ]
        generate_site_og_cards(og_specs, output_dir, write_root=False)

    (output_dir / "sitemap.xml").write_text(render_sitemap_xml(pages), encoding="utf-8")
    return pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera páginas estáticas full-shell e valida web/sitemap.xml."
    )
    parser.add_argument(
        "--sync-sitemap",
        action="store_true",
        help="Atualiza web/sitemap.xml com as 49 URLs (raiz + 48 calculadoras).",
    )
    parser.add_argument(
        "--check-sitemap",
        action="store_true",
        help="Verifica se web/sitemap.xml está sincronizado com os 48 cards do Hub.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Diretório de saída do site completo compilado (ex.: _site).",
    )
    parser.add_argument(
        "--skip-og-cards",
        action="store_true",
        help="Não gera os cartões OG PNG por subpágina em <output-dir>/og/.",
    )
    args = parser.parse_args(argv)

    base_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    pages = extract_calculator_pages(base_html)
    expected_sitemap = render_sitemap_xml(pages)
    sitemap_path = WEB_DIR / "sitemap.xml"

    if args.sync_sitemap:
        sitemap_path.write_text(expected_sitemap, encoding="utf-8")
        print(f"OK: {sitemap_path} atualizado com {len(pages) + 1} URLs.")

    if args.check_sitemap:
        current = sitemap_path.read_text(encoding="utf-8")
        if current != expected_sitemap:
            print(
                f"ERRO: {sitemap_path} desatualizado. Execute "
                "`uv run python scripts/build_web_pages.py --sync-sitemap`.",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {sitemap_path} sincronizado ({len(pages) + 1} URLs).")

    if args.output_dir is not None:
        built_pages = build_site(
            WEB_DIR,
            args.output_dir,
            generate_og_cards=not args.skip_og_cards,
        )
        print(
            f"OK: site compilado em {args.output_dir} "
            f"(raiz + {len(built_pages)} calculadoras + sitemap.xml)."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
