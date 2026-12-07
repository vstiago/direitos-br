"""Gera páginas full-shell por calculadora e sincroniza web/sitemap.xml."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
SITE_BASE_URL = "https://vstiago.github.io/direitos-br"
SITEMAP_LASTMOD = "2026-12-07"
FOOTER_DIRECTORY_MARKER = "<!-- BUILD:FOOTER_DIRECTORY -->"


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
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        "  <url>",
        f"    <loc>{SITE_BASE_URL}/</loc>",
        f"    <lastmod>{SITEMAP_LASTMOD}</lastmod>",
        "    <changefreq>weekly</changefreq>",
        "    <priority>1.0</priority>",
        "  </url>",
    ]
    for page in pages:
        lines.extend(
            [
                "  <url>",
                f"    <loc>{SITE_BASE_URL}/{page.slug}/</loc>",
                f"    <lastmod>{SITEMAP_LASTMOD}</lastmod>",
                "    <changefreq>weekly</changefreq>",
                "    <priority>0.8</priority>",
                "  </url>",
            ]
        )
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def render_footer_directory(
    pages: list[CalculatorPage],
    *,
    prefix: str,
    current_slug: str | None,
) -> str:
    """Gera links indexáveis no rodapé para acesso direto às 46 calculadoras."""
    items = []
    for page in pages:
        current_attr = ' aria-current="page"' if page.slug == current_slug else ""
        href = html.escape(f"{prefix}{page.slug}/", quote=True)
        slug_attr = html.escape(page.slug, quote=True)
        label = html.escape(page.title)
        items.append(
            f'            <li><a href="{href}" data-open-slug="{slug_attr}"{current_attr}>'
            f"{label}</a></li>"
        )
    return "\n".join(
        [
            '        <nav class="footer-directory" aria-label="Acesso direto às 46 calculadoras">',
            '          <p class="footer-directory-title">Acesso direto às 46 calculadoras:</p>',
            '          <ul class="footer-directory-list">',
            *items,
            "          </ul>",
            "        </nav>",
        ]
    )


def render_root_html(base_html: str, pages: list[CalculatorPage]) -> str:
    """Injeta o diretório de links no index.html raiz mantendo caminhos relativos `./`."""
    if FOOTER_DIRECTORY_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {FOOTER_DIRECTORY_MARKER}")
    directory_html = render_footer_directory(pages, prefix="./", current_slug=None)
    return base_html.replace(FOOTER_DIRECTORY_MARKER, directory_html, 1)


def _rewrite_jsonld(html_text: str, page: CalculatorPage, page_url: str, page_desc: str) -> str:
    ld_pattern = re.compile(
        r'(<script\s+type="application/ld\+json">\s*)(.*?)(\s*</script>)',
        re.DOTALL,
    )
    match = ld_pattern.search(html_text)
    if match is None:
        raise ValueError("Bloco JSON-LD não encontrado em web/index.html.")
    data = json.loads(match.group(2))
    graph = data.get("@graph", [])
    updated = False
    for entry in graph:
        if isinstance(entry, dict) and entry.get("@type") == "WebApplication":
            entry["name"] = f"{page.title} — direitos-br"
            entry["url"] = page_url
            entry["description"] = page_desc
            updated = True
            break
    if not updated:
        raise ValueError("Entrada WebApplication ausente no JSON-LD.")
    dumped = json.dumps(data, ensure_ascii=False, indent=2)
    indented = "\n".join("      " + line if line else line for line in dumped.splitlines())
    return (
        html_text[: match.start()]
        + match.group(1)
        + "\n"
        + indented
        + "\n    </script>"
        + html_text[match.end() :]
    )


def render_calculator_html(
    base_html: str,
    page: CalculatorPage,
    pages: list[CalculatorPage],
) -> str:
    """Renderiza uma página full-shell para `/<slug>/index.html`."""
    if FOOTER_DIRECTORY_MARKER not in base_html:
        raise ValueError(f"Marcador ausente em web/index.html: {FOOTER_DIRECTORY_MARKER}")

    canonical_url = f"{SITE_BASE_URL}/{page.slug}/"
    page_title = f"{page.title} — direitos-br"
    page_desc = (
        f"{page.title}: {page.description} "
        "Simulação 100% gratuita, anônima e offline no navegador com regras federais 2026/2027."
    )

    esc_title = html.escape(page.title)
    esc_page_title = html.escape(page_title, quote=True)
    esc_desc = html.escape(page.description)
    esc_page_desc = html.escape(page_desc, quote=True)
    esc_url = html.escape(canonical_url, quote=True)
    esc_slug = html.escape(page.slug, quote=True)

    out = base_html.replace(
        FOOTER_DIRECTORY_MARKER,
        render_footer_directory(pages, prefix="../", current_slug=page.slug),
        1,
    )

    # Ajusta caminhos relativos de ativos da subpasta /<slug>/ para a raiz ../
    asset_replacements = (
        ('href="llms.txt"', 'href="../llms.txt"'),
        ('href="./llms.txt"', 'href="../llms.txt"'),
        ('href="./manifest.webmanifest"', 'href="../manifest.webmanifest"'),
        ('href="./icons/', 'href="../icons/'),
        ('href="./styles.css', 'href="../styles.css'),
        ('src="./app.js', 'src="../app.js'),
        (
            '<a href="./" class="brand" id="brand-home-link">',
            '<a href="../" class="brand" id="brand-home-link">',
        ),
    )
    for old, new in asset_replacements:
        if old not in out:
            raise ValueError(
                f"Trecho esperado ausente ao reescrever caminhos em '{page.slug}': {old}"
            )
        out = out.replace(old, new)

    # Metadados SEO + JSON-LD específicos da calculadora
    out = _sub_once(
        r"<title>.*?</title>", f"<title>{esc_page_title}</title>", out, "<title>", flags=re.DOTALL
    )
    out = _sub_once(
        r'<meta\s+name="description"\s+content="[^"]*"\s*/>',
        f'<meta\n      name="description"\n      content="{esc_page_desc}"\n    />',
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
        f'<meta\n      property="og:description"\n      content="{esc_page_desc}"\n    />',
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
        r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/>',
        f'<meta name="twitter:title" content="{esc_page_title}" />',
        out,
        'meta[name="twitter:title"]',
    )
    out = _sub_once(
        r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/>',
        f'<meta\n      name="twitter:description"\n      content="{esc_page_desc}"\n    />',
        out,
        'meta[name="twitter:description"]',
        flags=re.DOTALL,
    )
    out = _sub_once(
        r'<link\s+rel="canonical"\s+href="[^"]*"\s*/>',
        f'<link rel="canonical" href="{esc_url}" />',
        out,
        'link[rel="canonical"]',
    )
    out = _rewrite_jsonld(out, page, canonical_url, page_desc)

    # Estado inicial do body, Hero compacto, Barra ativa e Hub oculto
    out = _sub_once(r"<body>", f'<body data-initial-calc="{esc_slug}">', out, "<body>")
    out = _sub_once(
        r'<section class="hero" id="hero-section">',
        '<section class="hero is-compact" id="hero-section">',
        out,
        "hero-section",
    )
    out = _sub_once(r"<h1>.*?</h1>", f"<h1>{esc_title}</h1>", out, "<h1>", flags=re.DOTALL)
    out = _sub_once(
        r'<p class="hero-subtitle">.*?</p>',
        f'<p class="hero-subtitle">{esc_desc}</p>',
        out,
        "hero-subtitle",
        flags=re.DOTALL,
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
        f"Início &rsaquo; {esc_title}</span>",
        out,
        "active-calc-breadcrumb",
    )
    out = _sub_once(
        r'<section id="calc-hub" class="calc-hub"',
        '<section id="calc-hub" class="calc-hub" hidden',
        out,
        "calc-hub",
    )

    # Exibe o painel alvo removendo hidden da tag <section id="...">
    panel_re = re.compile(
        rf'(<section\b[^>]*\bid="{re.escape(page.spec.panel_id)}"[^>]*)(>)',
        re.DOTALL,
    )
    panel_match = panel_re.search(out)
    if panel_match is None:
        raise ValueError(f"Painel alvo não encontrado: {page.spec.panel_id}")
    panel_open = re.sub(r"\s+hidden\b", "", panel_match.group(1))
    out = out[: panel_match.start()] + panel_open + panel_match.group(2) + out[panel_match.end() :]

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

    return out


def build_site(web_dir: Path, output_dir: Path) -> list[CalculatorPage]:
    """Copia web/ para output_dir e gera raiz + 46 páginas full-shell + sitemap.xml."""
    base_html = (web_dir / "index.html").read_text(encoding="utf-8")
    pages = extract_calculator_pages(base_html)

    if output_dir.exists():
        shutil.rmtree(output_dir)
    shutil.copytree(web_dir, output_dir)

    (output_dir / "index.html").write_text(render_root_html(base_html, pages), encoding="utf-8")
    for page in pages:
        sub_dir = output_dir / page.slug
        sub_dir.mkdir(parents=True, exist_ok=True)
        (sub_dir / "index.html").write_text(
            render_calculator_html(base_html, page, pages),
            encoding="utf-8",
        )
    (output_dir / "sitemap.xml").write_text(render_sitemap_xml(pages), encoding="utf-8")
    return pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera páginas estáticas full-shell e valida web/sitemap.xml."
    )
    parser.add_argument(
        "--sync-sitemap",
        action="store_true",
        help="Atualiza web/sitemap.xml com as 47 URLs (raiz + 46 calculadoras).",
    )
    parser.add_argument(
        "--check-sitemap",
        action="store_true",
        help="Verifica se web/sitemap.xml está sincronizado com os 46 cards do Hub.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Diretório de saída do site completo compilado (ex.: _site).",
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
        built_pages = build_site(WEB_DIR, args.output_dir)
        print(
            f"OK: site compilado em {args.output_dir} "
            f"(raiz + {len(built_pages)} calculadoras + sitemap.xml)."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
