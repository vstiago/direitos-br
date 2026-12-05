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
    assert "./engine.js" in urls
    assert "./data/params.json" in urls

    for asset in urls:
        rel = asset.removeprefix("./")
        target = WEB_DIR / ("index.html" if rel == "" else rel)
        assert target.exists(), f"Ativo em PRECACHE_URLS ausente em web/: {asset}"

    for skipped_prefix in ("/api/", "/mcp", "/webhooks/"):
        assert skipped_prefix in sw_text

    for js_file in (sw_path, app_path):
        proc = subprocess.run(
            ["node", "--check", str(js_file)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"Erro de sintaxe JS em {js_file.name}: {proc.stderr}"
