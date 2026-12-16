"""Verifica consistência da versão e metadados do Official MCP Registry em todo o repositório."""

from __future__ import annotations

import sys
from pathlib import Path

from ecobr_kit.versions import VersionCheckConfig, check_project_versions

ROOT_DIR = Path(__file__).resolve().parents[1]


def main() -> int:
    config = VersionCheckConfig(
        root=ROOT_DIR,
        init_file_rel="src/direitos_br/__init__.py",
        mcp_server_rel="src/direitos_br/mcp_server.py",
        server_json_rel="server.json",
        expected_mcp_name="io.github.vstiago/direitos-br",
        glama_json_rel="glama.json",
        expected_maintainer="vstiago",
        readme_rel="README.md",
        require_mcp_name_in_readme=True,
        index_html_rel="web/index.html",
        sw_js_rel="web/sw.js",
        sw_cache_prefix="direitos-br-",
    )
    errors = check_project_versions(config)
    if errors:
        for err in errors:
            print(f"ERRO: {err}", file=sys.stderr)
        return 1
    print("OK: todas as versões e metadados MCP estão sincronizados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
