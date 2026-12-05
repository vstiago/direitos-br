"""Verifica consistência da versão e metadados do Official MCP Registry em todo o repositório."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]


def _extract_single(pattern: str, text: str, label: str) -> str:
    match = re.search(pattern, text)
    if match is None:
        raise ValueError(f"Padrão de versão não encontrado em {label}: {pattern}")
    return match.group(1)


def main() -> int:
    pyproject_data: dict[str, Any] = tomllib.loads(
        (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    expected = str(pyproject_data["project"]["version"])

    init_ver = _extract_single(
        r'__version__\s*=\s*"([^"]+)"',
        (ROOT_DIR / "src" / "direitos_br" / "__init__.py").read_text(encoding="utf-8"),
        "src/direitos_br/__init__.py",
    )
    mcp_ver = _extract_single(
        r'version="([^"]+)"',
        (ROOT_DIR / "src" / "direitos_br" / "mcp_server.py").read_text(encoding="utf-8"),
        "src/direitos_br/mcp_server.py",
    )
    html_ver = _extract_single(
        r"v([0-9]+\.[0-9]+\.[0-9]+)\s*·\s*Zero-PII",
        (ROOT_DIR / "web" / "index.html").read_text(encoding="utf-8"),
        "web/index.html",
    )
    sw_ver = _extract_single(
        r'CACHE_NAME\s*=\s*"direitos-br-v([0-9]+\.[0-9]+\.[0-9]+)(?:-[a-z0-9]+)?"',
        (ROOT_DIR / "web" / "sw.js").read_text(encoding="utf-8"),
        "web/sw.js",
    )

    server_data: dict[str, Any] = json.loads((ROOT_DIR / "server.json").read_text(encoding="utf-8"))
    server_ver = str(server_data["version"])

    checks: dict[str, str] = {
        "pyproject.toml": expected,
        "src/direitos_br/__init__.py": init_ver,
        "src/direitos_br/mcp_server.py": mcp_ver,
        "web/index.html": html_ver,
        "web/sw.js": sw_ver,
        "server.json (root)": server_ver,
    }
    packages = server_data.get("packages", [])
    if not isinstance(packages, list) or not packages:
        raise ValueError("server.json deve conter ao menos um pacote em `packages`.")
    for idx, pkg in enumerate(packages):
        checks[f"server.json (packages[{idx}])"] = str(pkg.get("version", ""))

    mismatches = {k: v for k, v in checks.items() if v != expected}
    if mismatches:
        print(f"ERRO: divergência de versão (esperado {expected}):", mismatches, file=sys.stderr)
        return 1

    expected_name = "io.github.vstiago/direitos-br"
    if server_data.get("name") != expected_name:
        print(
            f"ERRO: server.json name={server_data.get('name')!r}, esperado {expected_name!r}",
            file=sys.stderr,
        )
        return 1

    desc = str(server_data.get("description", ""))
    if not desc or len(desc) > 100:
        print(
            f"ERRO: server.json description deve ter 1..100 caracteres (atual: {len(desc)}).",
            file=sys.stderr,
        )
        return 1

    readme_text = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
    marker = f"mcp-name: {expected_name}"
    if marker not in readme_text:
        print(f"ERRO: marcador obrigatório '{marker}' ausente em README.md.", file=sys.stderr)
        return 1

    print(f"OK: todas as versões e metadados MCP estão sincronizados em {expected}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
