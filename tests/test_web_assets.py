"""Testes estáticos para ativos PWA, Service Worker e integridade dos scripts Web."""

from __future__ import annotations

import json
import re
import struct
import subprocess
from pathlib import Path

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


def test_service_worker_precache_and_js_syntax() -> None:
    sw_path = WEB_DIR / "sw.js"
    app_path = WEB_DIR / "app.js"
    sw_text = sw_path.read_text(encoding="utf-8")

    match = re.search(r"PRECACHE_URLS\s*=\s*\[(.*?)\];", sw_text, re.DOTALL)
    assert match is not None
    urls = re.findall(r'"([^"]+)"', match.group(1))
    assert "./shared-state.js" in urls
    assert "./qrcode.js" in urls
    assert "./share-state.js" in urls
    assert "./report-tools.js" in urls
    assert "./engine.js" in urls
    assert "./engines/consumidor.js" in urls
    assert "./engines/saude.js" in urls
    assert "./engines/financeiro.js" in urls
    assert "./engines/tributario.js" in urls
    assert "./engines/justica.js" in urls
    assert "./engines/contratos_trabalho.js" in urls
    assert "./engines/mobilidade_cidadania.js" in urls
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

    assert "ignoreSearch: true" in sw_text
    assert 'cache: "no-cache"' in sw_text

    for js_file in (
        sw_path,
        app_path,
        WEB_DIR / "shared-state.js",
        WEB_DIR / "qrcode.js",
        WEB_DIR / "share-state.js",
        WEB_DIR / "report-tools.js",
        WEB_DIR / "engine.js",
        WEB_DIR / "engines" / "consumidor.js",
        WEB_DIR / "engines" / "saude.js",
        WEB_DIR / "engines" / "financeiro.js",
        WEB_DIR / "engines" / "tributario.js",
        WEB_DIR / "engines" / "justica.js",
        WEB_DIR / "engines" / "contratos_trabalho.js",
        WEB_DIR / "engines" / "mobilidade_cidadania.js",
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
    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")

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
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    styles_css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")

    for required_attr in (
        'id="calc-hub"',
        'id="hub-search"',
        'id="active-calc-bar"',
        'id="btn-back-hub"',
        'id="btn-font-inc"',
        'class="dev-details"',
        'class="norm-picker"',
        "./styles.css?v=",
        "./app.js?v=",
    ):
        assert required_attr in index_html

    assert '<details class="dev-details" open' not in index_html
    assert 'aria-labelledby="tab-btn-' not in index_html
    assert "telegram" not in index_html.lower()

    assert "[hidden]" in styles_css
    assert "display: none !important;" in styles_css
    defined_vars = set(re.findall(r"(--[a-z0-9-]+)\s*:", styles_css))
    used_vars = set(re.findall(r"var\((--[a-z0-9-]+)\)", styles_css))
    undefined_vars = sorted(used_vars - defined_vars)
    assert not undefined_vars, f"Variáveis CSS indefinidas em web/styles.css: {undefined_vars}"

    hub_targets = re.findall(r'data-open-calc="([^"]+)"', index_html)
    assert len(hub_targets) >= 13
    for target in hub_targets:
        assert f'"{target}"' in app_js, f"Card hub target ausente em web/app.js: {target}"


def test_wave2_hub_cards_presets_and_hashes() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    sw_js = (WEB_DIR / "sw.js").read_text(encoding="utf-8")

    hub_cards = re.findall(r'class="hub-card"', html)
    assert len(hub_cards) >= 46, f"Esperado >= 46 cards no hub, encontrado {len(hub_cards)}"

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
        "v0.23.0",
    ):
        assert token in html or token in app_js

    assert "direitos-br-v0.23.0" in sw_js
    assert "telegram" not in html.lower()
