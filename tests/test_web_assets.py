"""Testes estáticos para ativos PWA, Service Worker e integridade dos scripts Web."""

from __future__ import annotations

import gzip
import html
import json
import os
import re
import struct
import subprocess
from pathlib import Path
from xml.etree import ElementTree

from scripts.build_web_pages import build_site
from scripts.build_web_pages import main as build_pages_main

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"


def _png_dimensions(path: Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n", f"PNG inválido: {path}"
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def test_pwa_manifest_and_icons_valid() -> None:
    manifest_path = WEB_DIR / "manifest.webmanifest"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["start_url"] == "./"
    assert manifest["scope"] == "./"
    assert manifest["display"] == "standalone"
    assert manifest["theme_color"] == "#146341"

    icons = manifest["icons"]
    assert len(icons) >= 3
    for icon in icons:
        src = str(icon["src"]).removeprefix("./")
        icon_file = WEB_DIR / src
        assert icon_file.is_file(), f"Ícone ausente: {icon_file}"
        expected_w, expected_h = (int(v) for v in str(icon["sizes"]).split("x", 1))
        assert _png_dimensions(icon_file) == (expected_w, expected_h)

    assert (WEB_DIR / "icons" / "icon.svg").is_file()


def _all_app_js() -> str:
    app_parts = [(WEB_DIR / "app.js").read_text(encoding="utf-8")]
    app_parts.extend(p.read_text(encoding="utf-8") for p in sorted((WEB_DIR / "app").glob("*.js")))
    return "\n".join(app_parts)


def test_service_worker_precache_and_js_syntax() -> None:
    sw_path = WEB_DIR / "sw.js"
    sw_runtime_path = WEB_DIR / "vendor" / "ecobr" / "sw-runtime.js"
    app_path = WEB_DIR / "app.js"
    sw_text = sw_path.read_text(encoding="utf-8")
    sw_combined = sw_text + "\n" + sw_runtime_path.read_text(encoding="utf-8")

    match = re.search(r"PRECACHE_URLS\s*=\s*\[(.*?)\];", sw_text, re.DOTALL)
    assert match is not None
    urls = re.findall(r'"([^"]+)"', match.group(1))
    assert "./vendor/ecobr/theme-init.js" in urls
    assert "./vendor/ecobr/prefs.js" in urls
    assert "./vendor/ecobr/sw-runtime.js" in urls
    assert "./shared-state.js" in urls
    assert "./qrcode.js" in urls
    assert "./share-state.js" in urls
    assert "./report-tools.js" in urls
    assert "./engine.js" in urls
    for app_mod in sorted((WEB_DIR / "app").glob("*.js")):
        assert f"./app/{app_mod.name}" in urls
    for engine_mod in sorted((WEB_DIR / "engines").glob("*.js")):
        assert f"./engines/{engine_mod.name}" in urls
    assert "./data/params.json" in urls
    assert "./data/consumidor.json" in urls
    assert "./data/saude.json" in urls
    assert "./data/financeiro.json" in urls
    assert "./data/tributario.json" in urls
    assert "./data/justica.json" in urls

    for asset in urls:
        rel = asset.removeprefix("./")
        target = WEB_DIR / ("index.html" if rel == "" else rel)
        assert target.exists(), f"Ativo em PRECACHE_URLS ausente em web/: {asset}"

    for skipped_prefix in ("/api/", "/mcp", "/webhooks/"):
        assert skipped_prefix in sw_text

    for network_first_asset in (
        "/index.html",
        "/app.js",
        "/shared-state.js",
        "/qrcode.js",
        "/share-state.js",
        "/report-tools.js",
        "/engine.js",
        "/engines/consumidor.js",
        "/engines/saude.js",
        "/engines/financeiro.js",
        "/engines/tributario.js",
        "/engines/justica.js",
        "/engines/contratos_trabalho.js",
        "/engines/mobilidade_cidadania.js",
        "/styles.css",
        "/data/params.json",
        "/data/consumidor.json",
        "/data/saude.json",
        "/data/financeiro.json",
        "/data/tributario.json",
        "/data/justica.json",
    ):
        assert network_first_asset in sw_text

    assert "./webmcp.js" not in urls
    assert "/webmcp.js" in sw_text
    assert "/vendor/ecobr/" in sw_text
    assert "/app/" in sw_text
    assert "/engines/" in sw_text
    assert "ignoreSearch: true" in sw_combined
    assert 'cache: "no-cache"' in sw_combined

    for js_file in (
        sw_path,
        app_path,
        WEB_DIR / "webmcp.js",
        WEB_DIR / "shared-state.js",
        WEB_DIR / "qrcode.js",
        WEB_DIR / "share-state.js",
        WEB_DIR / "report-tools.js",
        WEB_DIR / "engine.js",
        *sorted((WEB_DIR / "app").glob("*.js")),
        *sorted((WEB_DIR / "engines").glob("*.js")),
        *sorted((WEB_DIR / "vendor" / "ecobr").glob("*.js")),
    ):
        proc = subprocess.run(
            ["node", "--check", str(js_file)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"Erro de sintaxe JS em {js_file.name}: {proc.stderr}"

    cons_json = json.loads((WEB_DIR / "data" / "consumidor.json").read_text(encoding="utf-8"))
    assert [v["meta"]["version"] for v in cons_json["versions"]] == [
        "2026-01",
        "2026-10",
        "2027-01",
    ]
    saude_json = json.loads((WEB_DIR / "data" / "saude.json").read_text(encoding="utf-8"))
    assert [v["meta"]["version"] for v in saude_json["versions"]] == [
        "2026-01",
        "2026-10",
        "2027-01",
    ]
    fin_json = json.loads((WEB_DIR / "data" / "financeiro.json").read_text(encoding="utf-8"))
    assert [v["meta"]["version"] for v in fin_json["versions"]] == [
        "2026-01",
        "2026-10",
        "2027-01",
    ]
    trib_json = json.loads((WEB_DIR / "data" / "tributario.json").read_text(encoding="utf-8"))
    assert [v["meta"]["version"] for v in trib_json["versions"]] == [
        "2026-01",
        "2026-10",
        "2027-01",
    ]
    just_json = json.loads((WEB_DIR / "data" / "justica.json").read_text(encoding="utf-8"))
    assert [v["meta"]["version"] for v in just_json["versions"]] == [
        "2026-01",
        "2026-10",
        "2027-01",
    ]


def test_seo_jsonld_og_image_and_tab_presets() -> None:
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    app_js = _all_app_js()

    ld_match = re.search(
        r'<script\s+type="application/ld\+json">\s*(.*?)\s*</script>',
        index_html,
        re.DOTALL,
    )
    assert ld_match is not None, "Bloco JSON-LD ausente em web/index.html"
    ld_data = json.loads(ld_match.group(1))
    assert ld_data["@context"] == "https://schema.org"
    graph_types = {entry.get("@type") for entry in ld_data["@graph"]}
    assert {"WebApplication", "FAQPage"}.issubset(graph_types)

    assert "https://vstiago.github.io/direitos-br/og-image.png" in index_html
    og_path = WEB_DIR / "og-image.png"
    assert og_path.is_file()
    assert _png_dimensions(og_path) == (1200, 630)
    assert og_path.stat().st_size < 35_000

    preset_ids = re.findall(r'data-tab-preset="([^"]+)"', index_html)
    assert len(preset_ids) >= 26
    for preset_id in preset_ids:
        assert f'"{preset_id}"' in app_js, f"Preset ausente em web/app.js: {preset_id}"

    for expected_hash in (
        "familia",
        "emprego",
        "irrf",
        "clt",
        "mei",
        "mcmv",
        "seguro",
        "abono",
        "inss",
        "pronaf",
        "educacao",
    ):
        assert expected_hash in app_js


def test_card_hub_accessibility_and_folded_dev_section() -> None:
    from scripts.build_web_pages import CARD_ROUTE_SPECS

    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    app_js = _all_app_js()
    styles_css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")

    for required_attr in (
        'id="calc-hub"',
        'id="hub-search"',
        'id="hub-search-status"',
        'id="active-calc-bar"',
        'id="btn-back-hub"',
        'id="btn-font-inc"',
        'id="main-content"',
        'id="btn-download-share-card"',
        'class="skip-link"',
        'href="https://vstiago.github.io/dev/"',
        'aria-label="Destaques do portal"',
        'property="og:site_name"',
        'property="og:locale"',
        'property="og:image:alt"',
        'name="twitter:image:alt"',
        'media="(prefers-color-scheme: light)"',
        'media="(prefers-color-scheme: dark)"',
        "./styles.css?v=",
        "./app.js?v=",
    ):
        assert required_attr in index_html

    quick_m = re.search(
        r'<select\b[^>]*\bid="quick-calc-select"[^>]*>(.*?)</select>',
        index_html,
        re.DOTALL,
    )
    assert quick_m is not None
    quick_vals = re.findall(r'<option\s+value="([^"]+)"', quick_m.group(1))
    assert sorted(quick_vals) == sorted({spec.slug for spec in CARD_ROUTE_SPECS.values()})
    assert len(quick_vals) == 48

    page_404 = WEB_DIR / "404.html"
    assert page_404.is_file()
    assert "telegram" not in page_404.read_text(encoding="utf-8").lower()

    assert '<details class="dev-details" open' not in index_html
    assert 'aria-labelledby="tab-btn-' not in index_html
    assert "telegram" not in index_html.lower()
    assert index_html.count("https://vstiago.github.io/mei-br/") >= 3
    assert index_html.count("https://vstiago.github.io/estudante-br/") >= 3
    llms_txt = (WEB_DIR / "llms.txt").read_text(encoding="utf-8")
    assert "https://vstiago.github.io/mei-br/" in llms_txt
    assert "https://vstiago.github.io/estudante-br/" in llms_txt
    for est_slug in (
        "sisu",
        "cotas",
        "fies",
        "bolsas",
        "tecnico",
        "catalogo-tecnico",
        "eja",
        "frequencia",
        "basica",
        "escolas",
        "material-escolar",
        "estagio",
        "aprendiz",
        "meia-entrada",
    ):
        est_url = f"https://vstiago.github.io/estudante-br/{est_slug}/"
        assert est_url in index_html, f"URL {est_url} ausente em web/index.html"
        assert est_url in llms_txt, f"URL {est_url} ausente em web/llms.txt"

    tokens_css = (WEB_DIR / "vendor" / "ecobr" / "tokens.css").read_text(encoding="utf-8")
    components_css = (WEB_DIR / "vendor" / "ecobr" / "components.css").read_text(encoding="utf-8")
    combined_css = f"{tokens_css}\n{components_css}\n{styles_css}"
    assert "[hidden]" in styles_css
    assert "display: none !important;" in styles_css
    defined_vars = set(re.findall(r"(--[a-z0-9-]+)\s*:", combined_css))
    used_vars = set(re.findall(r"var\((--[a-z0-9-]+)\)", combined_css))
    undefined_vars = sorted(used_vars - defined_vars)
    assert not undefined_vars, f"Variáveis CSS indefinidas em web/styles.css: {undefined_vars}"

    hub_targets = re.findall(r'data-open-calc="([^"]+)"', index_html)
    assert len(hub_targets) >= 13
    for target in hub_targets:
        assert f'"{target}"' in app_js, f"Card hub target ausente em web/app.js: {target}"


def test_wave2_hub_cards_presets_and_hashes() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    app_js = _all_app_js()
    sw_js = (WEB_DIR / "sw.js").read_text(encoding="utf-8")

    hub_cards = re.findall(r'class="hub-card"', html)
    assert len(hub_cards) >= 48, f"Esperado >= 48 cards no hub, encontrado {len(hub_cards)}"

    presets = re.findall(r'data-tab-preset="([^"]+)"', html)
    assert len(presets) >= 103, f"Esperado >= 103 presets na UI, encontrado {len(presets)}"
    for preset in presets:
        assert f'"{preset}"' in app_js, f"Preset ausente de TAB_PRESETS: {preset}"

    for token in (
        'paa: "tab-btn-pronaf"',
        "acredita",
        "move-brasil",
        "reforma-casa-brasil",
        "fgts-saque-aniversario",
        "moradia-mode",
        "inquilinato",
        "distrato-imovel",
        "empregado-domestico",
        "adicionais-clt",
        "tab-btn-pcd",
        "tab-btn-regionais",
        "panel-pcd",
        "panel-regionais",
        "passe-livre-pcd",
        "veiculo-pcd",
        "prioridades-meia-entrada",
        "cnh-social",
        "seguro-defeso",
        "transito-ctb",
        "tab-btn-consumidor",
        "panel-consumidor",
        "cons-mode",
        "onibus-antt",
        "tab-btn-saude",
        "panel-saude",
        "saude-mode",
        "tab-btn-financeiro",
        "panel-financeiro",
        "fin-mode",
        "tab-btn-tributario",
        "panel-tributario",
        "trib-mode",
        "tab-btn-justica",
        "panel-justica",
        "just-mode",
        "hub-category-filters",
        "session-sync-bar",
        "btn-new-session",
        "hub-triage",
        "print-dossier-header",
        "print-dossier-footer",
        "share-modal",
        "protocol-modal",
        "v0.25.0",
    ):
        assert token in html or token in app_js

    assert "direitos-br-v0.25.0" in sw_js
    assert "telegram" not in html.lower()


def _rel_luminance(hex_color: str) -> float:
    cleaned = hex_color.lstrip("#")
    channels = [int(cleaned[idx : idx + 2], 16) / 255.0 for idx in (0, 2, 4)]
    linear = [ch / 12.92 if ch <= 0.03928 else ((ch + 0.055) / 1.055) ** 2.4 for ch in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    lum1 = _rel_luminance(fg)
    lum2 = _rel_luminance(bg)
    lighter, darker = (lum1, lum2) if lum1 >= lum2 else (lum2, lum1)
    return (lighter + 0.05) / (darker + 0.05)


def test_web_css_contrast_and_dark_mode_safety() -> None:
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    styles_css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    tokens_css = (WEB_DIR / "vendor" / "ecobr" / "tokens.css").read_text(encoding="utf-8")
    combined_css = f"{tokens_css}\n{styles_css}"

    assert '<meta name="color-scheme" content="light dark"' in index_html
    assert "color-scheme: light dark;" in tokens_css
    assert "@media (prefers-color-scheme: dark)" in tokens_css
    assert '.field input[type="date"]' in styles_css
    assert "select option" in styles_css

    print_match = re.search(r"@media print\s*\{(.*)\}\s*$", styles_css, re.DOTALL)
    assert print_match is not None
    assert "color-scheme: light;" in print_match.group(1)

    share_input_match = re.search(r"\.share-url-row input\s*\{([^}]*)\}", styles_css)
    protocol_text_match = re.search(r"\.protocol-draft-text\s*\{([^}]*)\}", styles_css)
    assert share_input_match is not None
    assert protocol_text_match is not None
    for label, block in (
        (".share-url-row input", share_input_match.group(1)),
        (".protocol-draft-text", protocol_text_match.group(1)),
    ):
        assert "var(--bg-code)" not in block, f"{label} não pode usar fundo escuro --bg-code"
        assert "var(--bg-subtle)" in block, f"{label} deve usar var(--bg-subtle)"
        assert "var(--ink-primary)" in block, f"{label} deve usar var(--ink-primary)"

    light_root_match = re.match(r":root\s*\{([^}]*)\}", tokens_css)
    styles_light_match = re.match(r":root\s*\{([^}]*)\}", styles_css)
    dark_pat = (
        r"@media \(prefers-color-scheme: dark\)\s*\{\s*"
        r':root:not\(\[data-theme="light"\]\)\s*\{([^}]*)\}'
    )
    dark_root_match = re.search(dark_pat, tokens_css, re.DOTALL)
    styles_dark_match = re.search(dark_pat, styles_css, re.DOTALL)
    assert light_root_match is not None and styles_light_match is not None
    assert dark_root_match is not None and styles_dark_match is not None
    assert "@media print" in combined_css

    for theme_name, root_body in (
        ("light", f"{light_root_match.group(1)}\n{styles_light_match.group(1)}"),
        ("dark", f"{dark_root_match.group(1)}\n{styles_dark_match.group(1)}"),
    ):
        tokens = dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", root_body))
        pairs = [
            ("--ink-primary", "--bg-canvas"),
            ("--ink-primary", "--bg-surface"),
            ("--ink-primary", "--bg-subtle"),
            ("--ink-primary", "--bg-eligible"),
            ("--ink-secondary", "--bg-surface"),
            ("--ink-secondary", "--bg-subtle"),
            ("--ink-muted", "--bg-surface"),
            ("--ink-muted", "--bg-canvas"),
            ("--civic-green", "--bg-surface"),
            ("--civic-green", "--civic-green-soft"),
            ("--civic-green-ink", "--civic-green-soft"),
            ("--civic-amber", "--civic-amber-soft"),
            ("--civic-blue", "--civic-blue-soft"),
            ("--civic-red", "--civic-red-soft"),
            ("--civic-red", "--bg-surface"),
        ]
        for fg_tok, bg_tok in pairs:
            ratio = _contrast_ratio(tokens[fg_tok], tokens[bg_tok])
            assert ratio >= 4.5, f"[{theme_name}] Contraste baixo {fg_tok} em {bg_tok}: {ratio:.2f}"
        for btn_tok in ("--civic-green-btn", "--civic-green-btn-hover"):
            ratio = _contrast_ratio("#ffffff", tokens[btn_tok])
            assert ratio >= 4.5, f"[{theme_name}] Contraste baixo #ffffff em {btn_tok}: {ratio:.2f}"
        code_ratio = _contrast_ratio("#e6edf3", tokens["--bg-code"])
        assert code_ratio >= 4.5, (
            f"[{theme_name}] Contraste baixo #e6edf3 em --bg-code: {code_ratio:.2f}"
        )


def test_build_web_pages_and_47_url_sitemap(tmp_path: Path) -> None:
    sitemap_text = (WEB_DIR / "sitemap.xml").read_text(encoding="utf-8")
    root = ElementTree.fromstring(sitemap_text)
    assert root.tag == "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"
    locs = [
        node.text
        for node in root.findall(
            "{http://www.sitemaps.org/schemas/sitemap/0.9}url/"
            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        )
        if node.text
    ]
    assert len(locs) == 49, f"Esperado 49 URLs no sitemap, obtido {len(locs)}"
    assert len(set(locs)) == 49
    assert locs[0] == "https://vstiago.github.io/direitos-br/"
    assert all(
        url.startswith("https://vstiago.github.io/direitos-br/") and url.endswith("/")
        for url in locs
    )

    assert build_pages_main(["--check-sitemap"]) == 0

    from scripts.build_web_pages import CARD_ROUTE_SPECS, CATEGORY_FOR_SLUG, RELATED_SLUGS

    all_slugs = {spec.slug for spec in CARD_ROUTE_SPECS.values()}
    assert set(CATEGORY_FOR_SLUG) == all_slugs
    assert set(RELATED_SLUGS) == all_slugs
    for slug, rels in RELATED_SLUGS.items():
        assert 3 <= len(rels) <= 4, (slug, rels)
        assert slug not in rels, f"Auto-link proibido em RELATED_SLUGS[{slug!r}]"
        assert set(rels).issubset(all_slugs), (slug, rels)
        assert len(set(rels)) == len(rels), (slug, rels)

    out_dir = tmp_path / "_site"
    pages = build_site(WEB_DIR, out_dir)
    assert len(pages) == 48
    assert (out_dir / "404.html").is_file()
    html_404 = (out_dir / "404.html").read_text(encoding="utf-8")
    assert "telegram" not in html_404.lower()
    assert "/direitos-br/" in html_404

    root_html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "<!-- BUILD:FOOTER_DIRECTORY -->" not in root_html
    assert "<!-- BUILD:CALC_REFERENCE -->" not in root_html
    assert "<!-- BUILD:CALC_RELATED -->" not in root_html
    assert 'id="calc-reference-card"' not in root_html
    assert 'id="calc-related-card"' not in root_html
    assert '<nav class="footer-directory' in root_html
    for page in pages:
        assert f'href="./{page.slug}/"' in root_html

    assert (out_dir / "sitemap.xml").read_text(encoding="utf-8") == sitemap_text

    built_params_bytes = (out_dir / "data" / "params.json").read_bytes()
    assert len(gzip.compress(built_params_bytes)) < 14_000

    src_css_bytes = (WEB_DIR / "styles.css").read_bytes()
    built_css = (out_dir / "styles.css").read_text(encoding="utf-8")
    assert len(built_css.encode("utf-8")) < len(src_css_bytes)
    assert "@media print" in built_css
    assert "prefers-color-scheme:dark" in built_css

    app_js = _all_app_js()
    expected_estudante_links: dict[str, tuple[str, ...]] = {
        "prouni-fies": (
            "",
            "sisu/",
            "cotas/",
            "fies/",
            "bolsas/",
            "tecnico/",
            "catalogo-tecnico/",
        ),
        "pe-de-meia-licenciaturas": ("sisu/", "bolsas/", "estagio/"),
        "bolsa-familia": (
            "",
            "frequencia/",
            "eja/",
            "basica/",
            "escolas/",
            "tecnico/",
            "aprendiz/",
            "bolsas/",
        ),
        "emprego": ("aprendiz/", "estagio/", "bolsas/"),
        "salario-liquido": ("estagio/", "aprendiz/"),
        "rescisao": ("estagio/", "aprendiz/"),
        "prioridades-meia-entrada": ("meia-entrada/",),
        "passe-livre-pcd": ("basica/", "escolas/", "meia-entrada/"),
        "cdc": ("material-escolar/",),
        "pensao-alimenticia": (
            "",
            "sisu/",
            "cotas/",
            "fies/",
            "bolsas/",
            "tecnico/",
            "catalogo-tecnico/",
            "estagio/",
        ),
    }

    for page in pages:
        assert f'"{page.slug}"' in app_js or f"{page.slug}:" in app_js
        og_card_file = out_dir / "og" / f"{page.slug}.png"
        assert og_card_file.is_file(), f"Card OG ausente em _site/og/: {page.slug}.png"
        assert _png_dimensions(og_card_file) == (1200, 630), page.slug
        assert og_card_file.stat().st_size < 35_000, (page.slug, og_card_file.stat().st_size)

        sub_file = out_dir / page.slug / "index.html"
        assert sub_file.is_file(), f"Página ausente para calculadora '{page.slug}'"
        sub_html = sub_file.read_text(encoding="utf-8")
        sub_bytes = sub_html.encode("utf-8")
        sub_gz = gzip.compress(sub_bytes)

        expected_url = f"https://vstiago.github.io/direitos-br/{page.slug}/"
        expected_og_img = f"https://vstiago.github.io/direitos-br/og/{page.slug}.png"
        assert "<!-- BUILD:FOOTER_DIRECTORY -->" not in sub_html
        assert "<!-- BUILD:CALC_REFERENCE -->" not in sub_html
        assert "<!-- BUILD:CALC_RELATED -->" not in sub_html
        assert 'data-page-mode="single"' in sub_html
        assert 'id="calc-hub"' not in sub_html
        assert f'data-initial-calc="{page.slug}"' in sub_html
        assert f'<link rel="canonical" href="{expected_url}" />' in sub_html
        assert f'<meta property="og:url" content="{expected_url}" />' in sub_html
        assert f'<meta property="og:image" content="{expected_og_img}" />' in sub_html
        assert f'<meta name="twitter:image" content="{expected_og_img}" />' in sub_html
        assert 'property="og:image:alt"' in sub_html
        assert 'name="twitter:image:alt"' in sub_html
        assert f'data-open-slug="{page.slug}" aria-current="page"' in sub_html
        assert 'href="../styles.css?v=0.25.0-eco5"' in sub_html
        assert 'src="../app.js?v=0.25.0"' in sub_html
        assert 'href="../manifest.webmanifest"' in sub_html
        assert 'href="../icons/icon.svg"' in sub_html
        assert 'href="../llms.txt"' in sub_html
        assert (
            '<a href="../" class="brand brand-home-link eco-brand-link" id="brand-home-link">'
            in sub_html
        )
        assert '<a href="../" class="breadcrumb-home">Início</a>' in sub_html
        assert f'<option value="{page.slug}" selected>' in sub_html
        assert f">{page.title}<" in sub_html or page.title in html.unescape(sub_html)
        assert re.findall(r'<section\b[^>]*\bid="(panel-[^"]+)"[^>]*>', sub_html) == [
            page.spec.panel_id
        ]
        assert len(sub_bytes) < 65_000, (page.slug, len(sub_bytes))
        assert len(sub_gz) < 16_000, (page.slug, len(sub_gz))
        for est_subpath in expected_estudante_links.get(page.slug, ()):
            assert f"https://vstiago.github.io/estudante-br/{est_subpath}" in sub_html, (
                page.slug,
                est_subpath,
            )

        ref_match = re.search(
            r'<aside id="calc-reference-card"\s[^>]*>.*?</aside>',
            sub_html,
            re.DOTALL,
        )
        assert ref_match is not None, f"Reference card ausente em /{page.slug}/"
        ref_html = ref_match.group(0)
        assert f'data-ref-slug="{page.slug}"' in ref_html
        assert "Regras vigentes (2026/2027)" in ref_html
        assert "Base legal:" in ref_html
        assert len(ref_html.encode("utf-8")) < 3000, (page.slug, len(ref_html.encode("utf-8")))

        rel_match = re.search(
            r'<nav id="calc-related-card"\s[^>]*>.*?</nav>',
            sub_html,
            re.DOTALL,
        )
        assert rel_match is not None, f"Related card ausente em /{page.slug}/"
        rel_html = rel_match.group(0)
        assert f'data-related-slug="{page.slug}"' in rel_html
        for rel_slug in RELATED_SLUGS[page.slug]:
            assert f'href="../{rel_slug}/"' in rel_html

        panel_match = re.search(
            rf'<section\b[^>]*\bid="{re.escape(page.spec.panel_id)}"[^>]*>',
            sub_html,
            re.DOTALL,
        )
        assert panel_match is not None
        assert not re.search(r"\bhidden\b", panel_match.group(0)), (
            f"Painel {page.spec.panel_id} permaneceu hidden em /{page.slug}/"
        )

        if page.spec.group_attr and page.spec.submode_select and page.spec.submode_value:
            for div_m in re.finditer(
                rf'<div\b([^>]*\b{re.escape(page.spec.group_attr)}="([^"]+)"[^>]*)>',
                sub_html,
            ):
                attrs, val = div_m.group(1), div_m.group(2)
                if val == page.spec.submode_value:
                    assert not re.search(r"\bhidden\b", attrs), (
                        f"Grupo alvo {val} ficou hidden em /{page.slug}/"
                    )
                else:
                    assert re.search(r"\bhidden\b", attrs), (
                        f"Grupo não selecionado {val} não ficou hidden em /{page.slug}/"
                    )

            sel_m = re.search(
                rf'<select\b[^>]*\bid="{re.escape(page.spec.submode_select)}"[^>]*>(.*?)</select>',
                sub_html,
                re.DOTALL,
            )
            assert sel_m is not None
            assert f'value="{page.spec.submode_value}" selected>' in sel_m.group(1)

        ld_match = re.search(
            r'<script\s+type="application/ld\+json">\s*(.*?)\s*</script>',
            sub_html,
            re.DOTALL,
        )
        assert ld_match is not None
        ld_data = json.loads(ld_match.group(1))
        graph = ld_data["@graph"]
        assert {e.get("@type") for e in graph} == {"WebApplication", "BreadcrumbList", "FAQPage"}
        web_app = next(e for e in graph if e.get("@type") == "WebApplication")
        assert web_app["url"] == expected_url
        assert 1 <= len(web_app["featureList"]) <= 5
        bc = next(e for e in graph if e.get("@type") == "BreadcrumbList")
        assert len(bc["itemListElement"]) == 2
        assert bc["itemListElement"][0]["item"] == "https://vstiago.github.io/direitos-br/"
        assert bc["itemListElement"][1]["item"] == expected_url
        faq = next(e for e in graph if e.get("@type") == "FAQPage")
        faq_questions = [q["name"] for q in faq["mainEntity"]]
        assert "Como funciona a isenção de IRRF até R$ 5.000 em 2026?" not in faq_questions


def test_webmcp_controller_and_all_46_calculators() -> None:
    from scripts.build_web_pages import CARD_ROUTE_SPECS

    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    assert 'import(new URL("webmcp.js?v=0.25.0"' in app_js
    assert 'from "./webmcp.js"' not in app_js
    assert 'from "./engines/' not in app_js
    assert "document.modelContext" in app_js

    expected_slugs = sorted({spec.slug for spec in CARD_ROUTE_SPECS.values()})
    assert len(expected_slugs) == 48

    node_script = """
import fs from "node:fs";
import { createWebMcpController, WEBMCP_CATALOG, WEBMCP_SLUG_TOOLS } from "./web/webmcp.js";

const expectedSlugs = JSON.parse(process.env.EXPECTED_SLUGS);
const loadJson = (name) => JSON.parse(fs.readFileSync(`./web/data/${name}`, "utf8"));
const bundles = {
  social: loadJson("params.json"),
  consumidor: loadJson("consumidor.json"),
  saude: loadJson("saude.json"),
  financeiro: loadJson("financeiro.json"),
  tributario: loadJson("tributario.json"),
  justica: loadJson("justica.json"),
};

const catalogSlugs = WEBMCP_CATALOG.map((item) => item.slug).sort();
if (JSON.stringify(catalogSlugs) !== JSON.stringify(expectedSlugs)) {
  throw new Error(`Slug mismatch: ${catalogSlugs.length} vs ${expectedSlugs.length}`);
}

const registered = new Map();
const modelContext = {
  async registerTool(toolDef, opts = {}) {
    await new Promise((r) => setTimeout(r, 1));
    if (opts.signal?.aborted) return;
    registered.set(toolDef.name, toolDef);
    if (opts.signal) {
      opts.signal.addEventListener("abort", () => registered.delete(toolDef.name), { once: true });
    }
  },
};

let currentSlug = null;
const ctrl = createWebMcpController({
  modelContext,
  bundles,
  openCalculator: (slug) => {
    currentSlug = slug;
    void ctrl.syncActiveSlug(slug);
  },
  getActiveSlug: () => currentSlug,
});

await ctrl.init(null);
if (registered.size !== 3) {
  throw new Error(`Esperado 3 core tools no Hub, obtido ${registered.size}`);
}

const listRes = await registered.get("listar_calculadoras").execute({ busca: "voo" });
if (!listRes.ok || listRes.total < 1) {
  throw new Error(`Falha em listar_calculadoras: ${JSON.stringify(listRes)}`);
}
const listAll = await registered.get("listar_calculadoras").execute({});
if (!listAll.ok || listAll.total !== 48) {
  throw new Error(`Esperado 48 calculadoras no catálogo, obtido ${listAll.total}`);
}

const paramsRes = await registered.get("consultar_parametros_vigentes").execute({});
if (!paramsRes.ok || !paramsRes.dados?.salario_minimo?.valor) {
  throw new Error(`Falha em consultar_parametros_vigentes: ${JSON.stringify(paramsRes)}`);
}

let executedTools = 0;
let prevCalcTools = [];
for (const slug of expectedSlugs) {
  const openRes = await registered.get("abrir_calculadora").execute({ slug });
  if (!openRes.ok) {
    throw new Error(`abrir_calculadora falhou para ${slug}: ${JSON.stringify(openRes)}`);
  }
  for (const oldName of prevCalcTools) {
    if (registered.has(oldName)) {
      throw new Error(`Tool antiga ${oldName} não foi desregistrada ao abrir ${slug}`);
    }
  }
  if (registered.size < 4 || registered.size > 6) {
    throw new Error(`Total de tools fora da faixa [4..6] em ${slug}: ${registered.size}`);
  }
  for (const toolName of openRes.ferramentas_ativas) {
    const out = await registered.get(toolName).execute(
      toolName === "consultar_instituicao_bcb_rdr" ? { consulta: "banco" } : {},
    );
    if (!out.ok || !out.resultado) {
      throw new Error(`Execução de ${toolName} (${slug}) falhou: ${JSON.stringify(out)}`);
    }
    JSON.stringify(out);
    executedTools += 1;
  }
  prevCalcTools = openRes.ferramentas_ativas;
}

if (executedTools !== 53) {
  throw new Error(`Esperado 53 ferramentas executadas, obtido ${executedTools}`);
}

const badSlug = await registered.get("abrir_calculadora").execute({ slug: "inexistente" });
if (badSlug.ok || !badSlug.error) {
  throw new Error(`Slug inexistente deveria retornar erro estruturado`);
}

const sampleTool = registered.get(prevCalcTools[0]);
const piiCpf = await sampleTool.execute({ cpf: "123.456.789-00" });
const piiEmail = await sampleTool.execute({ observacao: "meu@email.com" });
if (piiCpf.ok || piiEmail.ok) {
  throw new Error(`Política Zero-PII falhou no WebMCP`);
}

ctrl.destroy();
if (registered.size !== 0) {
  throw new Error(`destroy() deveria limpar todas as tools (restaram ${registered.size})`);
}
console.log(JSON.stringify({ slugs: expectedSlugs.length, executedTools }));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=ROOT_DIR,
        env={**os.environ, "EXPECTED_SLUGS": json.dumps(expected_slugs)},
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Erro WebMCP Node harness:\n{proc.stderr}\n{proc.stdout}"
    summary = json.loads(proc.stdout.strip().splitlines()[-1])
    assert summary == {"slugs": 48, "executedTools": 53}


def test_eco_wbs_1_3_wave1_regressions() -> None:
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert "fonts.googleapis.com" not in index_html
    assert "fonts.gstatic.com" not in index_html
    assert 'http-equiv="Content-Security-Policy"' in index_html
    assert "default-src 'self'" in index_html

    styles_css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    assert '"Fraunces"' not in styles_css
    assert '"Inter"' not in styles_css

    sw_js = (WEB_DIR / "sw.js").read_text(encoding="utf-8")
    assert '"./icons/icon-maskable-512.png"' in sw_js

    manifest = json.loads((WEB_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["id"] == "/direitos-br/"
    assert len(manifest.get("shortcuts", [])) >= 4

    node_script = """
import assert from "node:assert/strict";
import { encodeShareFragment, parseShareFragment } from "./web/share-state.js";
import { containsPiiInInput } from "./web/webmcp.js";

const frag = encodeShareFragment({
  tabHash: "mcmv",
  fields: {
    "mcmv-renda": "2500.00",
    "cep": "01310100",
    "campo-num-11": 12345678901,
    "campo-num-14": 12345678000195,
    "campo-livre-1": "123.456.789-00",
    "campo-livre-2": "pessoa@exemplo.com",
    "campo-livre-3": "(11) 99999-8888",
    "campo-livre-4": "11 99876-5432",
    "campo-livre-5": "+55 11 99876-5432",
  },
  members: [
    { renda_mensal: "123.456.789-00", modalidade_ensino_medio: "foo@bar.com", idade: 12345678901 },
  ],
});
const parsed = parseShareFragment(frag);
assert.equal(parsed.ok, true);
assert.equal(parsed.fields["mcmv-renda"], "2500.00");
for (const k of [
  "cep",
  "campo-num-11",
  "campo-num-14",
  "campo-livre-1",
  "campo-livre-2",
  "campo-livre-3",
  "campo-livre-4",
  "campo-livre-5",
]) {
  assert.equal(parsed.fields[k], undefined, `Expected ${k} to be stripped`);
}
assert.equal(parsed.members[0].renda_mensal, "0.00");
assert.equal(parsed.members[0].modalidade_ensino_medio, "nenhuma");
assert.equal(parsed.members[0].idade, 30);

const craftedV2 =
  "#bolsa-familia&s=" +
  Buffer.from(
    JSON.stringify({
      v: 2,
      f: {
        cep: "01310100",
        num11: 12345678901,
        phone: "11 99876-5432",
        renda: "1412.00",
      },
      m: [{ r: "123.456.789-00", em: "foo@bar.com", i: 12345678901 }],
    }),
  ).toString("base64url");
const decodedV2 = parseShareFragment(craftedV2);
assert.equal(decodedV2.ok, true);
assert.equal(decodedV2.fields.cep, undefined);
assert.equal(decodedV2.fields.num11, undefined);
assert.equal(decodedV2.fields.phone, undefined);
assert.equal(decodedV2.fields.renda, "1412.00");
assert.equal(decodedV2.members[0].r ?? decodedV2.members[0].renda_mensal, "0.00");
assert.equal(decodedV2.members[0].modalidade_ensino_medio, "nenhuma");
assert.equal(decodedV2.members[0].idade, 30);

const craftedV1 =
  "#bolsa-familia&s=" +
  Buffer.from(
    JSON.stringify({
      v: 1,
      m: [
        {
          renda_mensal: "123.456.789-00",
          modalidade_ensino_medio: "foo@bar.com",
          idade: 12345678901,
        },
      ],
    }),
  ).toString("base64url");
const decodedV1 = parseShareFragment(craftedV1);
assert.equal(decodedV1.ok, true);
assert.equal(decodedV1.members[0].renda_mensal, undefined);
assert.equal(decodedV1.members[0].modalidade_ensino_medio, undefined);
assert.equal(decodedV1.members[0].idade, undefined);

assert.ok(containsPiiInInput({ texto: "12.345.678/0001-95" }));
assert.ok(containsPiiInInput({ texto: "(11) 99876-5432" }));
assert.ok(containsPiiInInput({ texto: "11 99876-5432" }));
assert.ok(containsPiiInInput({ texto: "+55 11 99876-5432" }));
assert.ok(containsPiiInInput({ renda_mensal: 12345678901 }));
assert.ok(containsPiiInInput({ receita: 12345678000195 }));
assert.ok(containsPiiInInput({ texto: "01310-100" }));
assert.ok(containsPiiInInput({ texto: "123e4567-e89b-12d3-a456-426614174000" }));
assert.equal(
  containsPiiInInput({ salario_bruto: 3500.5, ibge: 3550308, data: "2026-10-01", uf: "SP" }),
  null,
);
console.log(JSON.stringify({ ok: true }));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=ROOT_DIR,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(proc.stdout)["ok"] is True


def test_eco_wbs_2_2_wave2_regressions(tmp_path: Path) -> None:
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    styles_css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    sw_js = (WEB_DIR / "sw.js").read_text(encoding="utf-8")
    manifest = json.loads((WEB_DIR / "manifest.webmanifest").read_text(encoding="utf-8"))
    page_404 = (WEB_DIR / "404.html").read_text(encoding="utf-8")
    tokens_css = (WEB_DIR / "vendor" / "ecobr" / "tokens.css").read_text(encoding="utf-8")
    components_css = (WEB_DIR / "vendor" / "ecobr" / "components.css").read_text(encoding="utf-8")
    prefs_js = (WEB_DIR / "vendor" / "ecobr" / "prefs.js").read_text(encoding="utf-8")
    combined_css = f"{tokens_css}\n{components_css}\n{styles_css}"

    # 1. Anti-FOUC theme-init & synchronized ecobr:theme / ecobr:font controls
    assert (WEB_DIR / "vendor" / "ecobr" / "theme-init.js").is_file()
    assert '<script src="./vendor/ecobr/theme-init.js"' in index_html
    assert '"./vendor/ecobr/theme-init.js"' in sw_js
    assert 'id="btn-theme-toggle"' in index_html
    assert 'id="btn-cmd-palette"' in index_html
    assert "initEcoPrefs" in app_js
    assert "ecobr:theme" in prefs_js and "ecobr:font" in prefs_js
    assert ':root[data-theme="dark"]' in tokens_css and ':root[data-theme="light"]' in tokens_css

    # 2. Ecosystem Micro-Bar (Hub + atlas-risco-br + Dev & MCP),
    #    same-tab sibling links & Moradia CTA
    assert '<nav class="eco-microbar' in index_html
    assert 'href="https://vstiago.github.io/"' in index_html
    assert 'href="https://vstiago.github.io/campo-br/"' in index_html
    assert 'href="https://vstiago.github.io/atlas-risco-br/"' in index_html
    assert 'href="https://vstiago.github.io/dev/"' in index_html
    assert not re.search(
        r'href="https://vstiago\.github\.io/[^"]*"[^>]*target="_blank"', index_html
    )
    mcmv_slice = index_html.split('id="panel-mcmv"', 1)[1].split('id="mcmv-results"', 1)[0]
    assert 'href="https://vstiago.github.io/atlas-risco-br/"' in mcmv_slice

    # 3. Above-the-fold layout: search + chips before collapsed <details id="hub-triage">,
    #    dev-section migrated to /dev/, hidden #param-bar & #ref-date-select in header
    hub_slice = index_html.split('id="calc-hub"', 1)[1].split('data-hub-cat="familia"', 1)[0]
    assert hub_slice.index('id="hub-search"') < hub_slice.index('<details id="hub-triage"')
    assert hub_slice.index('<details id="hub-triage"') < hub_slice.index(
        'id="hub-category-filters"'
    )
    assert not re.search(r'<details\b[^>]*id="hub-triage"[^>]*\bopen\b', index_html)
    assert '<section class="dev-section"' not in index_html
    assert 'href="https://vstiago.github.io/dev/"' in index_html
    assert 'href="./llms.txt"' in index_html

    header_slice = index_html.split("<header", 1)[1].split("</header>", 1)[0]
    assert 'id="hero-section"' not in index_html
    assert 'id="ref-date-select"' in header_slice
    assert 'class="badges-row"' in header_slice
    assert '<div id="param-bar" class="param-bar no-print" hidden>' in index_html
    assert '<div id="session-sync-bar" class="session-sync-bar no-print" hidden>' in index_html

    # 4. Mobile responsive active-calc-bar, session-sync-bar at 920px & triage chevron
    assert styles_css.index(".session-sync-bar {") < styles_css.index("@media (max-width: 920px)")
    mob_match = re.search(r"@media \(max-width:\s*920px\)\s*\{(.*?)\n\}", styles_css, re.DOTALL)
    assert mob_match is not None
    assert "position: static;" in mob_match.group(1)
    assert ".session-sync-bar" in mob_match.group(1)
    assert ".eco-util-btn:disabled" in combined_css
    assert ".dev-grid" not in styles_css and ".font-controls" not in styles_css
    assert ".triage-head::after" in styles_css
    print_section = styles_css.split("@media print", 1)[1]
    assert ':root:not([data-theme="light"])' in print_section
    assert "#active-calc-title" in print_section
    assert "direitos-br-v0.25.0-eco5" in sw_js
    header_pad = re.search(
        r"\.container\.eco-header-inner\s*\{[^}]*padding-block:\s*0\.9rem", styles_css
    )
    assert header_pad is not None, ".container zera o padding-block do cabeçalho"

    all_app_js = _all_app_js()

    # 5. Plain-language hygiene (excluding internal search keywords, option values, and element IDs)
    visible_html = re.sub(r'\s(?:data-search-terms|value|id|for)="[^"]*"', "", index_html)
    for forbidden in (
        "Zero-PII",
        "zero-PII",
        "#fragmento",
        ".toml",
        "(PAPI)",
        "CBAF",
        "CESAF",
        "CEAF",
        "Coorte",
        "RENAME",
        "Legada",
    ):
        assert forbidden not in visible_html, f"Jargon {forbidden!r} left in web/index.html"
    assert "Zero-PII" not in page_404 and "zero-PII" not in page_404
    assert "Zero-PII" not in json.dumps(manifest)
    assert "humanizeCitizenText" in all_app_js
    assert "humanizeCitizenText(s.canal)" in all_app_js
    assert "humanizeCitizenText(comp.orientacao_competencia)" in all_app_js
    assert "humanizeCitizenText(comp.ente_polo_passivo_principal)" in all_app_js
    assert "k === null ||" in prefs_js
    assert "snippet-cloudrun" not in all_app_js and "data-copy-target" not in all_app_js

    # 6. Subroute build sets visible H1 (single), is-tool-mode,
    #    fixed footer Direitos link & #param-bar
    out_dir = tmp_path / "_site"
    build_site(WEB_DIR, out_dir)
    sub_bf = (out_dir / "bolsa-familia" / "index.html").read_text(encoding="utf-8")
    sub_cdc = (out_dir / "cdc" / "index.html").read_text(encoding="utf-8")
    sub_rename = (out_dir / "rename" / "index.html").read_text(encoding="utf-8")
    assert '<script src="../vendor/ecobr/theme-init.js"' in sub_bf
    assert 'id="hero-section"' not in sub_bf
    assert 'id="hero-section"' not in sub_cdc
    assert 'class="is-tool-mode"' in sub_bf
    assert '<a href="../">Direitos</a>' in sub_bf
    assert sub_bf.count("<h1") == 1
    assert '<h1 id="active-calc-title" class="active-calc-title">' in sub_bf
    assert '<h1 id="active-calc-title" class="active-calc-title">' in sub_cdc
    assert 'id="active-calc-title" class="active-calc-title" hidden' not in sub_bf
    assert '<div id="param-bar" class="param-bar no-print">' in sub_bf
    assert '<div id="param-bar" class="param-bar no-print" hidden>' in sub_cdc
    assert "RENAME 2024 (Portaria" not in sub_rename
    assert "A lista oficial de medicamentos do SUS" in sub_rename

    # 7. Node behavioral regression check for humanizeCitizenText against real engine outputs
    import shutil

    node_bin = shutil.which("node")
    if node_bin is not None:
        render_utils_js = (WEB_DIR / "app" / "render-utils.js").read_text(encoding="utf-8")
        m_fn = re.search(
            r"export\s+(function humanizeCitizenText\(value\)\s*\{.*?\n\})",
            render_utils_js,
            flags=re.DOTALL,
        )
        assert m_fn is not None
        template = """
import fs from "node:fs";
import assert from "node:assert/strict";
import * as eng from "__ENGINE_URI__";
import * as saude from "__SAUDE_URI__";

__FN_SRC__

const socialBundle = JSON.parse(fs.readFileSync("__PARAMS_PATH__", "utf8"));
const saudeBundle = JSON.parse(fs.readFileSync("__SAUDE_PATH__", "utf8"));

const renameCases = [
  {
    componente_suspeito: "ceaf_especializado",
    perfil_doenca: "doenca_rara_cronica_alto_custo",
    grupo_ceaf: "grupo_1a",
    possui_lme_preenchido: true,
    dias_desde_emissao_lme: 15,
    possui_exames_pcdt: true,
    possui_termo_esclarecimento_tcle: true,
  },
  {
    componente_suspeito: "nao_incorporado",
    perfil_doenca: "fora_pcdt_ou_sem_incorporacao",
    consta_na_rename: false,
    possui_registro_anvisa: true,
  },
];
const faltaCases = [
  {
    situacao_medicamento: "incorporado_em_falta",
    componente_incorporado: "cbaf_municipal",
    custo_anual_estimado_pmvg: "2400.00",
    dias_sem_fornecimento: 18,
    renda_familiar_mensal: "1621.00",
  },
  {
    situacao_medicamento: "incorporado_atraso_ceaf",
    componente_incorporado: "ceaf_1a_uniao",
    custo_anual_estimado_pmvg: "85000.00",
    dias_sem_fornecimento: 40,
    renda_familiar_mensal: "3200.00",
  },
  {
    situacao_medicamento: "nao_incorporado_com_anvisa",
    componente_incorporado: "nao_aplica",
    custo_anual_estimado_pmvg: "420000.00",
    possui_negativa_ou_protocolo_administrativo: true,
    ilegalidade_ou_mora_conitec: true,
    sem_substituto_no_sus: true,
    evidencia_cientifica_alto_nivel: true,
    laudo_imprescindibilidade_clinica: true,
    incapacidade_financeira_paciente: true,
  },
];

const outputs = [];
for (const inp of renameCases) {
  outputs.push(saude.evaluateRenameComponente(saudeBundle, inp, "2026-06-15"));
}
for (const inp of faltaCases) {
  outputs.push(saude.evaluateFaltaSus(saudeBundle, socialBundle, inp, "2026-06-15"));
}
const hh = {
  membros: [
    { idade: 30, estudante: false, gestante: false, nutriz: false },
    { idade: 10, estudante: true },
  ],
  renda_familiar_mensal: 300,
  bolsa_familia_coorte_protecao: "post_2025_07",
};
outputs.push(eng.evaluateBolsaFamilia(socialBundle, hh, "2026-06-15"));
outputs.push(
  eng.simulateBolsaFamiliaJobTransition(
    socialBundle,
    hh,
    "1621.00",
    "2026-06-15",
    "post_2025_07",
  ),
);
outputs.push(
  eng.simulateBolsaFamiliaJobTransition(
    socialBundle,
    hh,
    "1621.00",
    "2026-06-15",
    "pre_2025_07",
  ),
);

const strings = [];
const keys = [
  "resumo",
  "motivo",
  "fundamentacao_tecnica",
  "fundamentos_principais",
  "pendencias",
  "proximos_passos",
  "documentos_necessarios",
  "documentos_dossie_defensoria",
  "passos_praticos",
];
for (const res of outputs) {
  for (const key of keys) {
    const val = res?.[key];
    if (typeof val === "string") strings.push(val);
    else if (Array.isArray(val)) {
      for (const item of val) {
        if (typeof item === "string") strings.push(item);
        else if (item && typeof item === "object") {
          if (item.canal) strings.push(item.canal);
          if (item.acao) strings.push(item.acao);
        }
      }
    }
  }
  if (res?.competencia_judicial_sugerida) {
    strings.push(res.competencia_judicial_sugerida.orientacao_competencia);
    strings.push(res.competencia_judicial_sugerida.ente_polo_passivo_principal);
  }
}

const forbidden = [
  "CBAF",
  "CESAF",
  "CEAF",
  "RENAME",
  "coorte post_2025_07",
  "coorte pre_2025_07",
  "fora na ",
  "SUS/PCDT",
  "processo Farmácia",
];
for (const raw of strings) {
  const hum = humanizeCitizenText(raw);
  for (const bad of forbidden) {
    assert.ok(!hum.includes(bad), `Unexpected ${bad} in humanized text: ${hum}`);
  }
}
assert.equal(
  humanizeCitizenText(
    "Medicamento fora da RENAME/PCDT e já incorporado à RENAME/PCDT",
  ),
  "Medicamento fora da lista oficial e protocolo do SUS e " +
    "já incorporado à lista oficial e protocolo do SUS",
);
assert.equal(
  humanizeCitizenText("(CEAF Grupo 1A ou CESAF)"),
  "(Alto Custo Grupo 1A ou Programa Especial do Ministério da Saúde)",
);
console.log(JSON.stringify({ checkedStrings: strings.length }));
"""
        harness = (
            template.replace("__ENGINE_URI__", (WEB_DIR / "engine.js").as_uri())
            .replace("__SAUDE_URI__", (WEB_DIR / "engines" / "saude.js").as_uri())
            .replace("__PARAMS_PATH__", str(WEB_DIR / "data" / "params.json"))
            .replace("__SAUDE_PATH__", str(WEB_DIR / "data" / "saude.json"))
            .replace("__FN_SRC__", m_fn.group(0))
        )
        proc = subprocess.run(
            [node_bin, "--input-type=module", "-e", harness],
            capture_output=True,
            text=True,
            check=True,
        )
        assert json.loads(proc.stdout)["checkedStrings"] > 20


def test_eco_wbs_3_4_ecobr_kit_adoption(tmp_path: Path) -> None:
    import shutil

    from ecobr_kit.audit import WebAuditConfig, audit_web_dir
    from ecobr_kit.sync import sync_web_assets

    sync_res = sync_web_assets(WEB_DIR / "vendor" / "ecobr", profile="core", check=True)
    assert sync_res.ok, f"Ativos vendored fora de sincronia: {sync_res}"

    audit_issues = audit_web_dir(
        WebAuditConfig(
            web_dir=WEB_DIR,
            cache_prefix="direitos-br-",
            require_all_js_precached=False,
        )
    )
    errors = [issue for issue in audit_issues if issue.level == "error"]
    assert not errors, f"Auditoria ecobr-kit falhou: {errors}"

    out_dir = tmp_path / "built_site"
    pages = build_site(WEB_DIR, out_dir, generate_og_cards=False)
    assert len(pages) == 48
    for page in pages:
        sub_html = (out_dir / page.slug / "index.html").read_bytes()
        gz_html = gzip.compress(sub_html)
        assert len(sub_html) < 65_000, f"Subpágina {page.slug} excedeu 65 KB: {len(sub_html)}"
        assert len(gz_html) < 16_000, f"Subpágina {page.slug} gz excedeu 16 KB: {len(gz_html)}"

    node_bin = shutil.which("node")
    assert node_bin is not None
    node_script = """
import assert from "node:assert/strict";
import { buildDireitosShareCardPayload } from "./report-tools.js";
import { compareScenarios, createScenarioSnapshot } from "./vendor/ecobr/compare-core.js";

const cardRes = buildDireitosShareCardPayload({
  slug: "bolsa-familia",
  calcTitle: "Check-up Familiar",
  calcCategory: "Família & Moradia",
  refDateLabel: "Tabela 2026-10",
  highlights: ["Estimativa mensal: R$ 691,00", "Elegível ao Bolsa Família"],
  legalNotice: "Decreto nº 13.120/2026",
  shareUrl: "https://vstiago.github.io/direitos-br/#bolsa-familia&s=abc",
});
assert.equal(cardRes.ok, true);
assert.equal(cardRes.payload.siteId, "direitos");
assert.equal(cardRes.payload.highlights.length, 2);

const snapA = createScenarioSnapshot({
  id: "irrf",
  label: "Atual",
  metrics: [{ key: "liquido", label: "Salário líquido", kind: "money", value: "3000.00" }],
});
const snapB = createScenarioSnapshot({
  id: "irrf",
  label: "Novo",
  metrics: [{ key: "liquido", label: "Salário líquido", kind: "money", value: "3300.00" }],
});
const diff = compareScenarios(snapA, snapB);
assert.equal(diff.rows.length, 1);
assert.equal(diff.rows[0].deltaCents, 30000n);
assert.equal(diff.rows[0].pctFormatted, "+10,00%");
console.log(JSON.stringify({ ok: true }));
"""
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", node_script],
        cwd=WEB_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout)["ok"] is True


def test_wave3_r1_regressions() -> None:
    import shutil

    sw_text = (WEB_DIR / "sw.js").read_text(encoding="utf-8")
    assert 'CACHE_NAME = "direitos-br-v0.25.0-eco5"' in sw_text
    for absent in (
        "./webmcp.js",
        "./vendor/ecobr/ecosystem.json",
        "./vendor/ecobr/shared-state-core.js",
        "./vendor/ecobr/webmcp-core.js",
    ):
        assert absent not in sw_text

    og_script = (ROOT_DIR / "scripts" / "generate_og_cards.py").read_text(encoding="utf-8")
    assert "Zero-PII" not in og_script
    assert "ZERO-PII" not in og_script

    styles_text = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".eco-microbar {" not in styles_text
    assert ".btn.is-active" in styles_text
    assert "#eco-compare-slot" in styles_text

    app_text = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    all_app_text = _all_app_js()
    presets_text = (WEB_DIR / "app" / "presets.js").read_text(encoding="utf-8")
    report_actions_text = (WEB_DIR / "app" / "report-actions.js").read_text(encoding="utf-8")
    assert "PALETTE_FALLBACK_KEYWORDS" in presets_text
    assert 'ctx.resultEl.closest?.(".split-grid")' in report_actions_text
    assert "downloadSummaryCardPng" not in all_app_text
    assert "ecoPrefsController" not in app_text and "ecoPrefsController" not in all_app_text

    node_bin = shutil.which("node")
    assert node_bin is not None
    node_script = r"""
import assert from "node:assert/strict";
import { mountReportToolbar } from "./report-tools.js";
import { sanitizeMembers } from "./share-state.js";
import { containsPiiInInput } from "./webmcp.js";

// 1. ecobr-kit v0.1.1 native ciptea, numeric, BigInt, and UUIDv7 detection via webmcp.js
assert.ok(containsPiiInInput({ ciptea: "1234" }));
assert.ok(containsPiiInInput({ cpf_num: 12345678901 }));
assert.ok(containsPiiInInput({ cpf_big: 12345678901n }));
assert.ok(containsPiiInInput({ id: "018f4b2c-1234-7000-8000-123456789abc" }));

// 2. share-state.js delegates UUID v1-v8 blocking natively to ecobr-kit v0.1.1
const cleaned = sanitizeMembers([
  { papel: "titular", fonte_renda: "018f4b2c-1234-7000-8000-123456789abc" },
]);
assert.equal(cleaned.length, 1);
assert.equal("fonte_renda" in cleaned[0], false);

// 3. mountReportToolbar supports canCompare:false and persistent toggleable clear button
function makeEl(tag) {
  return {
    tagName: tag.toUpperCase(),
    id: "",
    className: "",
    textContent: "",
    type: "",
    checked: false,
    hidden: false,
    disabled: false,
    title: "",
    children: [],
    setAttribute() {},
    addEventListener() {},
    append(...els) { this.children.push(...els); },
    appendChild(el) { this.children.push(el); return el; },
    replaceChildren(...els) { this.children = [...els]; },
  };
}
const host = {
  children: [],
  ownerDocument: { createElement: (t) => makeEl(t) },
  replaceChildren(...els) { this.children = [...els]; },
};
const bar = mountReportToolbar(host, {
  hasPinnedScenario: false,
  canCompare: false,
  onPinCompare: () => {},
  onClearCompare: () => {},
});
const btns = bar.children[0].children;
const btnCompare = btns.find((b) => b.id === "btn-report-compare");
const btnClear = btns.find((b) => b.id === "btn-report-clear-compare");
assert.equal(btnCompare.disabled, true);
assert.ok(btnCompare.title.includes("métricas"));
assert.equal(btnClear.hidden, true);
console.log(JSON.stringify({ ok: true }));
"""
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", node_script],
        cwd=WEB_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout)["ok"] is True


def test_wave3_r2_regressions() -> None:
    import shutil

    app_text = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    reset_block = app_text.split("function resetAllSessionState()", 1)[1].split(
        "isProgrammaticUpdate = true;", 1
    )[0]
    assert "pinnedScenario = null;" in reset_block

    report_actions_text = (WEB_DIR / "app" / "report-actions.js").read_text(encoding="utf-8")
    toolbar_block = report_actions_text.split("function mountActiveReportToolbar(", 1)[1].split(
        "mountReportToolbar(", 1
    )[0]
    assert "btnCompare.disabled = !canCompare;" in toolbar_block
    assert "!canCompare && !hasPin" not in toolbar_block

    report_text = (WEB_DIR / "report-tools.js").read_text(encoding="utf-8")
    assert "btnCompare.disabled = !canCompare;" in report_text
    assert "!canCompare && !hasPinnedScenario" not in report_text

    node_bin = shutil.which("node")
    assert node_bin is not None
    node_script = r"""
import assert from "node:assert/strict";
import { createScenarioSnapshot } from "./vendor/ecobr/compare-core.js";
import { buildSafeCardPayload } from "./vendor/ecobr/share-card.js";
import { extractKpiSnapshot } from "./app/report-actions.js";
import { mountReportToolbar } from "./report-tools.js";

const cases = [
  ["Desconto", "-R$ 150,00"],
  ["Estorno", "R$ -150,00"],
  ["Saldo", "R$ 1.200,50"],
  ["Aliquota BR", "12,5%"],
  ["Acumulado BR", "1.234,50%"],
  ["FGTS Dot", "116.03%"],
  ["Adicional Pos", "+30.00%"],
  ["Taxa Base", "25.00%"],
  ["Razao", "66.67%"],
  ["Dias Pos", "+5"],
  ["Dias Neg", "-2"],
];
const boxes = cases.map(([label, value]) => ({
  querySelector(sel) {
    if (sel === ".kpi-label") return { textContent: label };
    if (sel === ".kpi-value") return { textContent: value };
    return null;
  },
}));
const snap = extractKpiSnapshot(
  {
    calcKey: "teste",
    submode: "",
    meta: { title: "Simulação Teste" },
    refDateLabel: "2026",
    resultEl: {
      querySelectorAll(sel) {
        return sel === ".kpi-box" ? boxes : [];
      },
    },
  },
  { createScenarioSnapshot },
);

assert.equal(snap.metrics.length, cases.length);
const byLabel = new Map(snap.metrics.map((m) => [m.label, m]));
assert.equal(byLabel.get("Desconto").rawCents, -15000n);
assert.equal(byLabel.get("Estorno").rawCents, -15000n);
assert.equal(byLabel.get("Saldo").rawCents, 120050n);
assert.equal(byLabel.get("Aliquota BR").rawCents, 1250n);
assert.equal(byLabel.get("Acumulado BR").rawCents, 123450n);
assert.equal(byLabel.get("FGTS Dot").rawCents, 11603n);
assert.equal(byLabel.get("FGTS Dot").formatted, "116,03%");
assert.equal(byLabel.get("Adicional Pos").rawCents, 3000n);
assert.equal(byLabel.get("Taxa Base").rawCents, 2500n);
assert.equal(byLabel.get("Razao").rawCents, 6667n);
assert.equal(byLabel.get("Dias Pos").rawCents, 5n);
assert.equal(byLabel.get("Dias Pos").kind, "int");
assert.equal(byLabel.get("Dias Neg").rawCents, -2n);
assert.equal(byLabel.get("Dias Neg").kind, "int");

// mountReportToolbar disables compare button & keeps clear visible when pinned and canCompare=false
function mkEl(tag) {
  return {
    tagName: tag,
    children: [],
    className: "",
    id: "",
    type: "",
    textContent: "",
    disabled: false,
    hidden: false,
    title: "",
    dataset: {},
    setAttribute() {},
    addEventListener() {},
    append(...xs) { this.children.push(...xs); },
    appendChild(x) { this.children.push(x); return x; },
    replaceChildren(...xs) { this.children = [...xs]; },
    querySelectorAll() { return []; },
  };
}
const host = mkEl("div");
host.ownerDocument = { createElement: (t) => mkEl(t) };
mountReportToolbar(host, {
  hasPinnedScenario: true,
  canCompare: false,
  onPinCompare: () => {},
  onClearCompare: () => {},
});
const btns = host.children[0].children[0].children;
const btnCompare = btns.find((b) => b.id === "btn-report-compare");
const btnClear = btns.find((b) => b.id === "btn-report-clear-compare");
assert.equal(btnCompare.disabled, true);
assert.equal(btnClear.hidden, false);

// Share card blocks query string and malformed fragment PII
for (const badUrl of [
  "https://vstiago.github.io/direitos-br/#s=123.456.789-00",
  "https://vstiago.github.io/direitos-br/?a=1&s=12345678900",
]) {
  const res = buildSafeCardPayload({
    siteId: "direitos",
    slug: "rescisao",
    title: "Rescisão CLT",
    shareUrl: badUrl,
  });
  assert.equal(res.ok, false, `Bypass de PII detectado em: ${badUrl}`);
}
console.log(JSON.stringify({ ok: true }));
"""
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", node_script],
        cwd=WEB_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
    assert json.loads(proc.stdout)["ok"] is True


def test_eco_wbs_4_1_modular_app_and_engine() -> None:
    import shutil

    app_entry = (WEB_DIR / "app.js").resolve()
    engine_entry = (WEB_DIR / "engine.js").resolve()
    app_text = app_entry.read_text(encoding="utf-8")
    engine_text = engine_entry.read_text(encoding="utf-8")

    assert len(app_text.splitlines()) < 900
    assert len(app_text.encode("utf-8")) < 35_000
    assert len(engine_text.splitlines()) < 100
    assert 'from "./engines/' not in app_text

    static_re = re.compile(
        r"""(?:import|export)\s+[^;]*?from\s+["'](\.[^"']+)["']|import\s+["'](\.[^"']+)["']""",
        re.S,
    )
    visited: set[Path] = set()
    stack: list[Path] = [app_entry]
    while stack:
        cur = stack.pop()
        if cur in visited or not cur.is_file():
            continue
        visited.add(cur)
        txt = cur.read_text(encoding="utf-8")
        for match in static_re.finditer(txt):
            rel = match.group(1) or match.group(2)
            stack.append((cur.parent / rel).resolve())

    js_token_re = re.compile(
        r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|/\*[\s\S]*?\*/|//[^\n]*',
    )

    def _strip_js_comments(source: str) -> str:
        return js_token_re.sub(
            lambda m: "" if m.group(0).startswith(("//", "/*")) else m.group(0),
            source,
        )

    boot_bytes = sum(p.stat().st_size for p in visited)
    code_bytes = sum(
        len(_strip_js_comments(p.read_text(encoding="utf-8")).encode("utf-8")) for p in visited
    )
    assert code_bytes < 90_000, f"Static boot closure code too large: {code_bytes} B"
    assert boot_bytes < 105_000, f"Static boot closure raw bytes too large: {boot_bytes} B"

    visited_names = {p.name for p in visited}
    lazy_targets = {
        "engine.js",
        "report-tools.js",
        "qrcode.js",
        "share-state.js",
        "shared-state.js",
        "webmcp.js",
        "compare-core.js",
        "report-core.js",
        "share-card.js",
        "share-state-core.js",
        "presets.js",
        "report-actions.js",
        "render-utils.js",
    }
    for p in visited:
        assert p.name not in lazy_targets, f"Boot leaked lazy module: {p}"
        assert "engines" not in p.relative_to(WEB_DIR).parts, f"Boot leaked engine: {p}"
        assert not p.name.startswith("render-"), f"Boot leaked renderer: {p}"
    assert "engine.js" not in visited_names

    renderer_files = sorted((WEB_DIR / "app").glob("render-*.js"))
    isolated_chunks = [
        *renderer_files,
        WEB_DIR / "app" / "presets.js",
        WEB_DIR / "app" / "report-actions.js",
    ]
    for chunk_path in isolated_chunks:
        chunk_txt = chunk_path.read_text(encoding="utf-8")
        refs = {
            (chunk_path.parent / (m.group(1) or m.group(2))).resolve()
            for m in static_re.finditer(chunk_txt)
        }
        for target in refs:
            assert target.name != "engine.js", f"{chunk_path.name} statically imports engine.js"
            assert "engines" not in target.relative_to(WEB_DIR).parts, (
                f"{chunk_path.name} statically imports engine {target.name}"
            )
            if chunk_path.name.startswith("render-") and chunk_path.name != "render-utils.js":
                assert not (
                    target.name.startswith("render-") and target.name != "render-utils.js"
                ), f"{chunk_path.name} statically imports sibling {target.name}"

    precache_match = re.search(
        r"PRECACHE_URLS\s*=\s*\[(.*?)\];", (WEB_DIR / "sw.js").read_text(), re.S
    )
    assert precache_match is not None
    sw_urls = set(re.findall(r'"([^"]+)"', precache_match.group(1)))
    for mod in sorted((WEB_DIR / "app").glob("*.js")):
        assert f"./app/{mod.name}" in sw_urls
    for eng_mod in sorted((WEB_DIR / "engines").glob("*.js")):
        assert f"./engines/{eng_mod.name}" in sw_urls

    node_bin = shutil.which("node")
    assert node_bin is not None
    node_script = r"""
import assert from "node:assert/strict";
import * as eng from "./engine.js";
import { CALC_META } from "./app/meta.js";
import {
  clearLoaderCacheForTests,
  ensureResources,
  getDomainEngine,
  getRendererChunk,
  getRequiredResourcesForCalc,
  hasRequiredResources,
  loadDomainBundle,
  loadDomainEngine,
  loadPresetsModule,
  loadRendererChunk,
  loadReportActions,
  loadReportTools,
  loadShareState,
  loadSharedState,
  loadQrCode,
  loadCompareCore,
} from "./app/loaders.js";

const expectedExports = [
  "AVISO_LEGAL",
  "FORBIDDEN_PII_KEYS",
  "assertZeroPii",
  "computeInssProgressivo",
  "computeIrrf2026",
  "evaluateAbonoSalarial",
  "evaluateAcredita",
  "evaluateBolsaFamilia",
  "evaluateBpcLoas",
  "evaluateCnhSocial",
  "evaluateComparadorCltPj",
  "evaluateDecimoTerceiro",
  "evaluateFerias",
  "evaluateFgtsSaqueAniversario",
  "evaluateIncapacidadeTemporaria",
  "evaluateInssRetirement",
  "evaluateIsencaoVeiculoPcd",
  "evaluateJecRouting",
  "evaluateMcmv",
  "evaluateMei",
  "evaluateMoveBrasil",
  "evaluatePaa",
  "evaluatePasseLivrePcd",
  "evaluatePeDeMeiaLicenciaturas",
  "evaluatePensaoMorte",
  "evaluatePronaf",
  "evaluateProuniFies",
  "evaluateReformaCasaBrasil",
  "evaluateRescisaoClt",
  "evaluateSalarioLiquido",
  "evaluateSalarioMaternidade",
  "evaluateSeguroDefeso",
  "evaluateSeguroDesemprego",
  "formatBrlFromCents",
  "formatBrlStr",
  "fromCents",
  "fromScaled",
  "loadParams",
  "parseDecimalParts",
  "runCheckup",
  "simulateBolsaFamiliaJobTransition",
  "toCents",
  "toScaled",
];
const actualExports = Object.keys(eng).sort();
assert.deepEqual(actualExports, expectedExports.sort());
assert.equal(actualExports.length, 43);

const calcKeys = Object.keys(CALC_META);
assert.equal(calcKeys.length, 19);
for (const key of calcKeys) {
  const req = getRequiredResourcesForCalc(key, "");
  assert.ok(req.engines.length > 0, `Missing engines for ${key}`);
  assert.ok(req.renderers.length > 0, `Missing renderers for ${key}`);
}

const origFetch = globalThis.fetch;
let fetchAttempts = 0;
globalThis.fetch = async (url) => {
  fetchAttempts += 1;
  if (fetchAttempts === 1) {
    throw new Error("Transient offline failure");
  }
  return {
    ok: true,
    json: async () => ({
      versions: [{ meta: { version: "2026-10", effective_from: "2026-10-01" } }],
    }),
  };
};
try {
  await assert.rejects(() => loadDomainBundle("consumidor"), /Transient offline/);
  const loadedAfterRetry = await loadDomainBundle("consumidor");
  assert.equal(loadedAfterRetry.versions[0].meta.version, "2026-10");
} finally {
  globalThis.fetch = origFetch;
}

await assert.rejects(() => loadDomainEngine("inexistente.js"), /desconhecido/i);
await assert.rejects(() => loadRendererChunk("inexistente.js"), /desconhecido/i);
await assert.rejects(() => loadDomainBundle("inexistente"), /desconhecido/i);

clearLoaderCacheForTests();
assert.equal(
  hasRequiredResources({
    engines: ["familia_social.js"],
    renderers: ["render-familia-social.js"],
    bundles: [],
  }),
  false
);
const famA = await loadDomainEngine("familia_social.js");
const famB = await loadDomainEngine("familia_social.js");
assert.equal(famA, famB);
assert.equal(getDomainEngine("familia_social.js"), famA);

const rendA = await loadRendererChunk("render-familia-social.js");
const rendB = await loadRendererChunk("render-familia-social.js");
assert.equal(rendA, rendB);
assert.equal(getRendererChunk("render-familia-social.js"), rendA);
assert.equal(
  hasRequiredResources({
    engines: ["familia_social.js"],
    renderers: ["render-familia-social.js"],
    bundles: [],
  }),
  true
);

await ensureResources({
  engines: ["clt_renda.js"],
  renderers: ["render-trabalho-inss.js"],
  bundles: [],
});
assert.equal(typeof getDomainEngine("clt_renda.js").computeIrrf2026, "function");

const lazyLoaders = [
  loadPresetsModule,
  loadReportActions,
  loadShareState,
  loadSharedState,
  loadReportTools,
  loadQrCode,
  loadCompareCore,
];
for (const fn of lazyLoaders) {
  const m1 = await fn();
  const m2 = await fn();
  assert.equal(m1, m2);
}
console.log(
  JSON.stringify({ ok: true, exportsCount: actualExports.length, calcsCount: calcKeys.length })
);
"""
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", node_script],
        cwd=WEB_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
    assert json.loads(proc.stdout) == {"ok": True, "exportsCount": 43, "calcsCount": 19}


def test_eco_wbs_4_1_runtime_all_calculators_presets_and_webmcp() -> None:
    import shutil
    from html.parser import HTMLParser
    from typing import Any

    node_bin = shutil.which("node")
    assert node_bin is not None

    void_tags = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    class _DomBuilder(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.root: dict[str, Any] = {"tag": "ROOT", "attrs": {}, "children": []}
            self.stack: list[dict[str, Any]] = [self.root]
            self.skip_depth = 0

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            low = tag.lower()
            if self.skip_depth > 0 or low in {"script", "style"}:
                if low in {"script", "style"}:
                    self.skip_depth += 1
                return
            node: dict[str, Any] = {
                "tag": low,
                "attrs": {k: ("" if v is None else v) for k, v in attrs},
                "children": [],
            }
            self.stack[-1]["children"].append(node)
            if low not in void_tags:
                self.stack.append(node)

        def handle_endtag(self, tag: str) -> None:
            low = tag.lower()
            if low in {"script", "style"} and self.skip_depth > 0:
                self.skip_depth -= 1
                return
            if self.skip_depth > 0 or low in void_tags:
                return
            for i in range(len(self.stack) - 1, 0, -1):
                if self.stack[i]["tag"] == low:
                    del self.stack[i:]
                    break

        def handle_data(self, data: str) -> None:
            if self.skip_depth > 0 or not data:
                return
            self.stack[-1]["children"].append({"text": data})

    parser = _DomBuilder()
    parser.feed((WEB_DIR / "index.html").read_text(encoding="utf-8"))
    dom_json = json.dumps(parser.root, ensure_ascii=False)

    node_script = r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const domTree = JSON.parse(readFileSync(process.env.DOM_TREE_PATH, "utf8"));
const webDir = process.cwd();

function makeStorage(onUse) {
  const store = new Map();
  return {
    get length() { return store.size; },
    key(i) { return Array.from(store.keys())[i] ?? null; },
    getItem(k) { onUse?.("get", k); return store.has(k) ? store.get(k) : null; },
    setItem(k, v) { onUse?.("set", k); store.set(String(k), String(v)); },
    removeItem(k) { onUse?.("remove", k); store.delete(String(k)); },
    clear() { onUse?.("clear", ""); store.clear(); },
  };
}

const sessionKeys = new Set();
const localKeys = new Set();
const sessionMock = makeStorage((_, k) => { if (k) sessionKeys.add(k); });
const localMock = makeStorage((_, k) => { if (k) localKeys.add(k); });

class MockEvent {
  constructor(type, init = {}) {
    this.type = type;
    this.bubbles = Boolean(init.bubbles);
    this.key = init.key || "";
    this.ctrlKey = Boolean(init.ctrlKey);
    this.metaKey = Boolean(init.metaKey);
    this.altKey = Boolean(init.altKey);
    this.shiftKey = Boolean(init.shiftKey);
    this.button = init.button ?? 0;
    this.defaultPrevented = false;
    this.cancelBubble = false;
    this.target = null;
  }
  preventDefault() { this.defaultPrevented = true; }
  stopPropagation() { this.cancelBubble = true; }
}

const VOID_TAGS = new Set(["area","base","br","col","embed","hr","img","input","link","meta"]);
const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'", apos: "'" };
const unesc = (s) => s.replace(/&([a-z0-9#]+);/gi, (m, c) => ENT[c.toLowerCase()] || m);
const toKebab = (k) => k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`);

function parseHtml(html) {
  const nodes = [];
  const root = { children: [] };
  const stack = [root];
  const re = /<(\/?)([a-zA-Z0-9-]+)([^>]*?)(\/?)>/g;
  let last = 0;
  let m;
  while ((m = re.exec(html))) {
    if (m.index > last) {
      stack[stack.length - 1].children.push({ _text: unesc(html.slice(last, m.index)) });
    }
    const isClose = m[1] === "/";
    const tag = m[2].toLowerCase();
    const selfClose = m[4] === "/" || VOID_TAGS.has(tag);
    if (isClose) {
      for (let i = stack.length - 1; i > 0; i -= 1) {
        if (stack[i].tagName?.toLowerCase() === tag) { stack.length = i; break; }
      }
    } else {
      const attrs = {};
      const attrRe = /([a-zA-Z0-9_:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;
      let am;
      while ((am = attrRe.exec(m[3]))) {
        attrs[am[1]] = unesc(am[2] ?? am[3] ?? am[4] ?? "");
      }
      const elNode = new MockElement(tag, attrs);
      const top = stack[stack.length - 1];
      top.children.push(elNode);
      if (top instanceof MockElement) elNode.parentElement = top;
      if (!selfClose) stack.push(elNode);
    }
    last = re.lastIndex;
  }
  if (last < html.length) {
    stack[stack.length - 1].children.push({ _text: unesc(html.slice(last)) });
  }
  return root.children;
}

function splitTop(str, sep) {
  const out = [];
  let depth = 0;
  let q = "";
  let cur = "";
  for (const ch of str) {
    if (q) { cur += ch; if (ch === q) q = ""; }
    else if (ch === '"' || ch === "'") { q = ch; cur += ch; }
    else if (ch === "(" || ch === "[") { depth += 1; cur += ch; }
    else if (ch === ")" || ch === "]") { depth -= 1; cur += ch; }
    else if (depth === 0 && ch === sep) { out.push(cur); cur = ""; }
    else cur += ch;
  }
  if (cur.trim()) out.push(cur);
  return out;
}

function matchesCompound(el, raw) {
  let rest = raw.trim();
  const tagM = /^([a-zA-Z0-9-]+|\*)/.exec(rest);
  if (tagM) {
    if (tagM[1] !== "*" && el.tagName !== tagM[1].toUpperCase()) return false;
    rest = rest.slice(tagM[0].length);
  }
  while (rest.length) {
    if (rest.startsWith(":not(")) {
      let depth = 0;
      let i = 4;
      for (; i < rest.length; i += 1) {
        if (rest[i] === "(") depth += 1;
        else if (rest[i] === ")") { depth -= 1; if (depth === 0) break; }
      }
      const inner = rest.slice(5, i);
      if (splitTop(inner, ",").some((s) => matchesCompound(el, s))) return false;
      rest = rest.slice(i + 1);
    } else if (rest.startsWith("#")) {
      const m = /^#([a-zA-Z0-9_-]+)/.exec(rest);
      if (!m || el.id !== m[1]) return false;
      rest = rest.slice(m[0].length);
    } else if (rest.startsWith(".")) {
      const m = /^\.([a-zA-Z0-9_-]+)/.exec(rest);
      if (!m || !el.classList.contains(m[1])) return false;
      rest = rest.slice(m[0].length);
    } else if (rest.startsWith("[")) {
      const m = /^\[([a-zA-Z0-9_:-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]+)))?\]/.exec(rest);
      if (!m) return false;
      const val = el.getAttribute(m[1]);
      if (val === null) return false;
      const exp = m[2] ?? m[3] ?? m[4];
      if (exp !== undefined && val !== exp) return false;
      rest = rest.slice(m[0].length);
    } else {
      return false;
    }
  }
  return true;
}

function matchesSelector(el, sel) {
  return splitTop(sel, ",").some((branch) => {
    const parts = branch.trim().split(/\s+/).filter((p) => p !== ">");
    if (!parts.length || !matchesCompound(el, parts[parts.length - 1])) return false;
    let cur = el.parentElement;
    for (let i = parts.length - 2; i >= 0; i -= 1) {
      while (cur && !matchesCompound(cur, parts[i])) cur = cur.parentElement;
      if (!cur) return false;
      cur = cur.parentElement;
    }
    return true;
  });
}

class MockElement {
  constructor(tag, attrs = {}) {
    this.tagName = String(tag).toUpperCase();
    this.attrs = { ...attrs };
    this._nodes = [];
    this.parentElement = null;
    this._listeners = new Map();
    this._valueSet = false;
    this._value = attrs.value ?? "";
    this._checked = Object.prototype.hasOwnProperty.call(attrs, "checked");
    this.open = Object.prototype.hasOwnProperty.call(attrs, "open");
    this.style = {
      display: "",
      _props: new Map(),
      setProperty(k, v) { this._props.set(k, v); },
      getPropertyValue(k) { return this._props.get(k) || ""; },
    };
    this.classList = {
      contains: (c) => this._classes().has(c),
      add: (...cs) => {
        const s = this._classes(); cs.forEach((c) => c && s.add(c));
        this.attrs.class = Array.from(s).join(" ");
      },
      remove: (...cs) => {
        const s = this._classes(); cs.forEach((c) => s.delete(c));
        this.attrs.class = Array.from(s).join(" ");
      },
      toggle: (c, force) => {
        const want = force === undefined ? !this._classes().has(c) : Boolean(force);
        if (want) this.classList.add(c); else this.classList.remove(c);
        return want;
      },
    };
    this.dataset = new Proxy({}, {
      get: (_, prop) => typeof prop === "string" ? this.attrs[`data-${toKebab(prop)}`] : undefined,
      set: (_, prop, val) => { this.attrs[`data-${toKebab(prop)}`] = String(val); return true; },
      deleteProperty: (_, prop) => { delete this.attrs[`data-${toKebab(prop)}`]; return true; },
    });
  }
  _classes() {
    return new Set(String(this.attrs.class || "").split(/\s+/).filter(Boolean));
  }
  get id() { return this.attrs.id || ""; }
  set id(v) { this.attrs.id = String(v); }
  get className() { return this.attrs.class || ""; }
  set className(v) { this.attrs.class = String(v); }
  get href() { return this.attrs.href || ""; }
  set href(v) { this.attrs.href = String(v); }
  get label() { return this.attrs.label || ""; }
  get placeholder() { return this.attrs.placeholder || ""; }
  set placeholder(v) { this.attrs.placeholder = String(v ?? ""); }
  get type() {
    if (this.attrs.type) return this.attrs.type;
    if (this.tagName === "TEXTAREA") return "textarea";
    if (this.tagName === "SELECT") return "select-one";
    if (this.tagName === "INPUT") return "text";
    return "button";
  }
  set type(v) { this.attrs.type = String(v ?? ""); }
  get ownerDocument() { return docMock; }
  get parentNode() { return this.parentElement; }
  get hidden() { return Object.prototype.hasOwnProperty.call(this.attrs, "hidden"); }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  get children() { return this._nodes.filter((n) => n instanceof MockElement); }
  get firstElementChild() { return this.children[0] || null; }
  get options() { return this.querySelectorAll("option"); }
  get selectedOptions() {
    const val = this.value;
    const opts = this.options.filter((o) => o.value === val);
    return opts.length ? opts : this.options.slice(0, 1);
  }
  get value() {
    if (this.tagName === "SELECT") {
      if (this._valueSet) return this._value;
      const opts = this.options;
      const sel = opts.find((o) => Object.prototype.hasOwnProperty.call(o.attrs, "selected"));
      return (sel || opts[0])?.value ?? "";
    }
    if (this.tagName === "OPTION") {
      return Object.prototype.hasOwnProperty.call(this.attrs, "value")
        ? this.attrs.value
        : this.textContent.trim();
    }
    if (this.tagName === "TEXTAREA" && !this._valueSet) return this.textContent;
    return this._value;
  }
  set value(v) { this._value = String(v ?? ""); this._valueSet = true; }
  get checked() { return this._checked; }
  set checked(v) { this._checked = Boolean(v); }
  get textContent() {
    return this._nodes.map((n) => (n instanceof MockElement ? n.textContent : n._text)).join("");
  }
  set textContent(v) { this._nodes = v === "" || v == null ? [] : [{ _text: String(v) }]; }
  get innerHTML() {
    return this._nodes.map((n) => {
      if (!(n instanceof MockElement)) return n._text;
      return `<${n.tagName.toLowerCase()}>${n.innerHTML}</${n.tagName.toLowerCase()}>`;
    }).join("");
  }
  set innerHTML(v) {
    this._nodes = [];
    this.append(...parseHtml(String(v ?? "")));
  }
  getAttribute(k) {
    return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null;
  }
  setAttribute(k, v) { this.attrs[k] = String(v ?? ""); }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  removeAttribute(k) { delete this.attrs[k]; }
  append(...items) {
    for (const item of items) {
      if (item == null) continue;
      if (item instanceof MockElement) { item.parentElement = this; this._nodes.push(item); }
      else if (typeof item === "object" && "_text" in item) this._nodes.push(item);
      else this._nodes.push({ _text: String(item) });
    }
  }
  prepend(...items) {
    const added = [];
    for (const item of items) {
      if (item == null) continue;
      if (item instanceof MockElement) { item.parentElement = this; added.push(item); }
      else if (typeof item === "object" && "_text" in item) added.push(item);
      else added.push({ _text: String(item) });
    }
    this._nodes.unshift(...added);
  }
  insertBefore(item, ref) {
    if (item instanceof MockElement) item.parentElement = this;
    const idx = ref ? this._nodes.indexOf(ref) : -1;
    if (idx === -1) this._nodes.push(item);
    else this._nodes.splice(idx, 0, item);
    return item;
  }
  appendChild(item) { this.append(item); return item; }
  replaceChildren(...items) { this._nodes = []; this.append(...items); }
  insertAdjacentHTML(pos, html) {
    if (pos === "beforeend") this.append(...parseHtml(String(html ?? "")));
  }
  remove() {
    if (!this.parentElement) return;
    this.parentElement._nodes = this.parentElement._nodes.filter((x) => x !== this);
    this.parentElement = null;
  }
  focus() {}
  select() {}
  scrollIntoView() {}
  showModal() { this.open = true; this.attrs.open = ""; }
  close() { this.open = false; delete this.attrs.open; }
  querySelectorAll(sel) {
    const out = [];
    const walk = (node) => {
      for (const ch of node.children) {
        if (matchesSelector(ch, sel)) out.push(ch);
        walk(ch);
      }
    };
    walk(this);
    return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  closest(sel) {
    let cur = this;
    while (cur) {
      if (matchesSelector(cur, sel)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }
  addEventListener(type, fn) {
    if (!this._listeners.has(type)) this._listeners.set(type, []);
    this._listeners.get(type).push(fn);
  }
  dispatchEvent(ev) {
    if (!ev.target) ev.target = this;
    let cur = this;
    while (cur && !ev.cancelBubble) {
      for (const fn of cur._listeners.get(ev.type) || []) fn.call(cur, ev);
      if (!ev.bubbles && ev.type !== "click" && ev.type !== "input" && ev.type !== "change") {
        break;
      }
      cur = cur.parentElement;
    }
    return !ev.defaultPrevented;
  }
}

function hydrateTree(raw) {
  const el = new MockElement(raw.tag === "ROOT" ? "div" : raw.tag, raw.attrs || {});
  for (const ch of raw.children || []) {
    if ("text" in ch) el.append({ _text: ch.text });
    else el.append(hydrateTree(ch));
  }
  return el;
}

const rootWrapper = hydrateTree(domTree);
const docEl = rootWrapper.querySelector("html") || rootWrapper;
const bodyEl = rootWrapper.querySelector("body") || rootWrapper;
const docListeners = new Map();
const winListeners = new Map();
const idIndex = new Map();
function reindex(node) {
  if (node.id) idIndex.set(node.id, node);
  node.children.forEach(reindex);
}
reindex(docEl);

const pushCalls = [];
const replaceCalls = [];
const registeredTools = new Map();

const docMock = {
  documentElement: docEl,
  body: bodyEl,
  head: rootWrapper.querySelector("head") || new MockElement("head"),
  title: "",
  execCommand: () => false,
  getElementById(id) {
    const cached = idIndex.get(id);
    if (cached) return cached;
    const found = docEl.querySelector(`#${id}`);
    if (found) idIndex.set(id, found);
    return found;
  },
  querySelector: (sel) => docEl.querySelector(sel),
  querySelectorAll: (sel) => docEl.querySelectorAll(sel),
  createElement: (tag) => new MockElement(tag),
  createElementNS: (_ns, tag) => new MockElement(tag),
  createTextNode: (t) => ({ _text: String(t ?? "") }),
  addEventListener(type, fn) {
    if (!docListeners.has(type)) docListeners.set(type, []);
    docListeners.get(type).push(fn);
  },
  dispatchEvent(ev) {
    if (!ev.target) ev.target = docEl;
    for (const fn of docListeners.get(ev.type) || []) fn.call(docMock, ev);
  },
};

const origParentAdd = MockElement.prototype.dispatchEvent;
MockElement.prototype.dispatchEvent = function (ev) {
  origParentAdd.call(this, ev);
  if (!ev.cancelBubble && (ev.bubbles || ["click", "input", "change"].includes(ev.type))) {
    for (const fn of docListeners.get(ev.type) || []) fn.call(docMock, ev);
  }
  return !ev.defaultPrevented;
};

const locMock = {
  protocol: "https:",
  origin: "https://vstiago.github.io",
  pathname: "/direitos-br/",
  search: "",
  hash: "",
  href: "https://vstiago.github.io/direitos-br/",
  assign(url) { throw new Error(`Unexpected window.location.assign(${url})`); },
};

const histMock = {
  pushState(_st, _t, url) {
    pushCalls.push(String(url));
    const parsed = new URL(String(url), locMock.origin);
    locMock.pathname = parsed.pathname;
    locMock.hash = parsed.hash;
    locMock.href = parsed.href;
  },
  replaceState(_st, _t, url) {
    replaceCalls.push(String(url));
    const parsed = new URL(String(url), locMock.origin);
    locMock.pathname = parsed.pathname;
    locMock.hash = parsed.hash;
    locMock.href = parsed.href;
  },
};

const winMock = {
  location: locMock,
  history: histMock,
  sessionStorage: sessionMock,
  localStorage: localMock,
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  scrollTo() {},
  addEventListener(type, fn) {
    if (!winListeners.has(type)) winListeners.set(type, []);
    winListeners.get(type).push(fn);
  },
  dispatchEvent(ev) {
    for (const fn of winListeners.get(ev.type) || []) fn.call(winMock, ev);
  },
};

const navMock = {
  clipboard: null,
  modelContext: {
    registerTool(def) { registeredTools.set(def.name, def); },
    unregisterTool(name) { registeredTools.delete(name); },
  },
};

for (const [k, v] of Object.entries({
  HTMLElement: MockElement,
  Element: MockElement,
  Event: MockEvent,
  CustomEvent: MockEvent,
  document: docMock,
  window: winMock,
  navigator: navMock,
  location: locMock,
  history: histMock,
  sessionStorage: sessionMock,
  localStorage: localMock,
  matchMedia: winMock.matchMedia,
})) {
  Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true });
}

globalThis.fetch = async (urlObj) => {
  const u = new URL(String(urlObj), "https://vstiago.github.io/direitos-br/");
  const rel = u.pathname.replace(/^\/direitos-br\//, "");
  const disk = resolve(webDir, rel);
  return { ok: true, status: 200, json: async () => JSON.parse(readFileSync(disk, "utf8")) };
};

const flush = async (n = 8) => {
  for (let i = 0; i < n; i += 1) {
    await new Promise((r) => setTimeout(r, 15));
  }
};

await import("./app.js");
const { TAB_PRESETS } = await import("./app/presets.js");
const { encodeShareFragment } = await import("./share-state.js");
const { appState } = await import("./app/state.js");
const { CALC_META } = await import("./app/meta.js");

docMock.dispatchEvent(new MockEvent("DOMContentLoaded"));
await flush(12);

const banner = docMock.getElementById("param-banner");
assert.ok(banner, "Missing #param-banner");
assert.equal(banner.querySelector(".error-box"), null, `Banner error: ${banner.textContent}`);
const bannerText = banner.textContent;
for (const token of ["SM:", "1/4 SM (BPC):", "1/2 SM:", "Piso Bolsa Fam\u00edlia:"]) {
  assert.ok(bannerText.includes(token), `Banner missing '${token}': ${bannerText}`);
}
assert.ok(banner.querySelectorAll(".param-pill").length >= 5);

const quickSel = docMock.getElementById("quick-calc-select");
const allSlugs = quickSel.options.map((o) => o.value).filter(Boolean);
assert.equal(allSlugs.length, 48);
pushCalls.length = 0;
for (const slug of allSlugs) {
  quickSel.value = slug;
  quickSel.dispatchEvent(new MockEvent("change", { bubbles: true }));
  await flush(6);
  const meta = CALC_META[appState.activeCalcKey];
  assert.ok(meta, `Slug ${slug} did not activate a calculator`);
  const resEl = docMock.getElementById(meta.resultsId);
  assert.ok(resEl && resEl.innerHTML.trim().length > 0, `Empty result for ${slug}`);
  const errBox = resEl.querySelector(".error-box");
  assert.equal(errBox, null, `Error on ${slug}: ${errBox?.textContent}`);
  const bc = docMock.getElementById("active-calc-breadcrumb");
  assert.ok(bc?.querySelector("a.breadcrumb-home"), `Missing breadcrumb link on ${slug}`);
}
assert.ok(pushCalls.length >= 48, `Expected pushState navigation calls, got ${pushCalls.length}`);

const presetBtns = docEl.querySelectorAll("[data-tab-preset]");
assert.equal(presetBtns.length, Object.keys(TAB_PRESETS).length);
const panelToCalc = Object.fromEntries(Object.entries(CALC_META).map(([k, v]) => [v.panelId, k]));
const mainEl = docMock.getElementById("main-content");
for (const btn of presetBtns) {
  const panel = btn.closest(".tab-panel");
  const calcKey = panelToCalc[panel.id];
  locMock.hash = `#${CALC_META[calcKey].hash}`;
  winMock.dispatchEvent(new MockEvent("hashchange"));
  await flush(4);
  btn.dispatchEvent(new MockEvent("click", { bubbles: true }));
  await flush(6);
  const resEl = docMock.getElementById(CALC_META[calcKey].resultsId);
  const errBox = resEl?.querySelector(".error-box");
  assert.equal(errBox, null, `Preset ${btn.dataset.tabPreset} failed: ${errBox?.textContent}`);
}

const frag = encodeShareFragment({
  tabHash: "fgts-saque-aniversario",
  refDate: "2026-10-15",
  fields: { "fgts-saldo": "12000.00" },
});
locMock.hash = frag;
winMock.dispatchEvent(new MockEvent("hashchange"));
await flush(8);
assert.equal(docMock.getElementById("clt-mode").value, "fgts_saque_aniversario");
assert.equal(docMock.getElementById("fgts-saldo").value, "12000.00");
const snap = appState.sharedStore.getStateSnapshot();
assert.ok(snap.editedControls.includes("fgts-saldo"));
assert.ok(
  docMock.getElementById("session-sync-status").textContent.includes("link/QR")
);

locMock.hash = "#clt&s=invalid!!!";
winMock.dispatchEvent(new MockEvent("hashchange"));
await flush(6);
assert.equal(docMock.getElementById("session-sync-bar").hidden, false);
assert.ok(docMock.getElementById("session-sync-status").textContent.length > 0);

locMock.hash = "#constructor&s=eyJ2IjoyLCJmIjp7IngiOiIxIn19";
winMock.dispatchEvent(new MockEvent("hashchange"));
await flush(6);
assert.equal(docMock.getElementById("calc-hub").hidden, false);

docMock.getElementById("btn-back-hub")?.dispatchEvent(new MockEvent("click"));
await flush(3);
assert.equal(docMock.getElementById("calc-hub").hidden, false);
const triageBtn = docEl.querySelector(".triage-btn[data-triage]");
triageBtn.dispatchEvent(new MockEvent("click", { bubbles: true }));
await flush(6);
const triagePanel = docMock.getElementById("hub-triage-panel");
assert.equal(triageBtn.classList.contains("is-active"), true);
assert.equal(triagePanel.hidden, false);
assert.ok(triagePanel.querySelector(".triage-shortcuts-grid"));
assert.ok(triagePanel.querySelector(".triage-shortcut-title"));
triageBtn.dispatchEvent(new MockEvent("click", { bubbles: true }));
await flush(3);
assert.equal(triageBtn.classList.contains("is-active"), false);
assert.equal(triagePanel.hidden, true);

locMock.hash = "#consumidor";
winMock.dispatchEvent(new MockEvent("hashchange"));
await flush(6);
appState.membersState = [{ idade: 45, renda_mensal: "0.00" }];
appState.householdFallback = { renda_total: "0.00" };
docMock.getElementById("btn-new-session").dispatchEvent(new MockEvent("click"));
await flush(6);
assert.equal(appState.membersState.length, 4);
assert.equal(appState.membersState[0].idade, 31);
assert.equal(appState.householdFallback, null);
assert.ok(sessionKeys.has("direitos_br_shared_v1"));
assert.equal(localKeys.has("direitos_br_shared_v1"), false);
assert.ok(docMock.getElementById("session-sync-status").textContent.includes("Atendimento limpo"));

locMock.hash = "#bolsa-familia";
winMock.dispatchEvent(new MockEvent("hashchange"));
await flush(8);
const paramTool = registeredTools.get("consultar_parametros_vigentes");
const checkupTool = registeredTools.get("simular_checkup_familiar");
assert.ok(paramTool && checkupTool, "WebMCP tools not registered");
const pOut = await paramTool.execute({ tema: "social" }, {});
assert.equal(pOut.ok, true);
const cOut = await checkupTool.execute({ numero_membros: 3, renda_familiar_mensal: 400 }, {});
assert.ok(cOut && !cOut.isError && !cOut.error, `Checkup error: ${JSON.stringify(cOut)}`);

console.log(JSON.stringify({
  ok: true,
  slugs: allSlugs.length,
  presets: presetBtns.length,
  tools: registeredTools.size,
}));
"""
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as dom_file:
        dom_file.write(dom_json)
        dom_file.flush()
        proc = subprocess.run(
            [node_bin, "--input-type=module", "-e", node_script],
            cwd=WEB_DIR,
            env={**os.environ, "DOM_TREE_PATH": dom_file.name},
            capture_output=True,
            text=True,
            check=False,
        )
    assert proc.returncode == 0, f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["slugs"] == 48
    assert payload["presets"] == 105


def test_contextual_crosslinks_to_campo_br_and_saude_br() -> None:
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    expected_urls = (
        "https://vstiago.github.io/campo-br/compras-publicas/",
        "https://vstiago.github.io/campo-br/contratos-agrarios/",
        "https://vstiago.github.io/campo-br/trabalho-rural/",
        "https://vstiago.github.io/campo-br/energia-irrigacao/",
        "https://vstiago.github.io/campo-br/renegociacao-credito/",
        "https://vstiago.github.io/campo-br/irpf-lcdpr/",
        "https://vstiago.github.io/campo-br/reforma-rural/",
        "https://vstiago.github.io/saude-br/manutencao-demitido-aposentado-ans/",
        "https://vstiago.github.io/saude-br/vacinas/",
    )
    for url in expected_urls:
        assert f'href="{url}"' in index_html, f"Cross-link contextual ausente: {url}"
    assert not re.search(
        r'href="https://vstiago\.github\.io/[^"]*"[^>]*target="_blank"', index_html
    )
