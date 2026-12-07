"""Testes de contratos de distribuição (Official MCP Registry, Glama, Docker e Cloud Run)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]


def _extract_run_blocks(workflow_text: str) -> list[str]:
    """Extrai o conteúdo de blocos `run:` em workflows GitHub Actions para checagem CodeQL."""
    lines = workflow_text.splitlines()
    blocks: list[str] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        match = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", line)
        if match:
            base_indent = len(match.group(1))
            trailing = match.group(2).strip()
            if trailing in ("|", "|-", "|+", ">", ">-"):
                collected: list[str] = []
                idx += 1
                while idx < len(lines):
                    nxt = lines[idx]
                    if nxt.strip() == "":
                        collected.append(nxt)
                        idx += 1
                        continue
                    nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                    if nxt_indent <= base_indent:
                        break
                    collected.append(nxt)
                    idx += 1
                blocks.append("\n".join(collected))
                continue
            else:
                blocks.append(trailing)
        idx += 1
    return blocks


def test_server_json_and_glama_json_metadata() -> None:
    pyproject_data: dict[str, Any] = tomllib.loads(
        (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    expected_ver = str(pyproject_data["project"]["version"])

    server_data: dict[str, Any] = json.loads((ROOT_DIR / "server.json").read_text(encoding="utf-8"))
    assert (
        server_data["$schema"]
        == "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
    )
    assert server_data["name"] == "io.github.vstiago/direitos-br"
    assert server_data["version"] == expected_ver
    assert 1 <= len(str(server_data["description"])) <= 100

    packages = server_data["packages"]
    assert isinstance(packages, list) and len(packages) >= 1
    pkg = packages[0]
    assert pkg["registryType"] == "pypi"
    assert pkg["identifier"] == "direitos-br"
    assert pkg["version"] == expected_ver
    assert pkg["runtimeHint"] == "uvx"
    assert pkg["transport"] == {"type": "stdio"}

    remotes = server_data["remotes"]
    assert isinstance(remotes, list) and len(remotes) >= 1
    remote = remotes[0]
    assert remote["type"] == "streamable-http"
    assert remote["url"] == "https://direitos-br-osrkci2akq-rj.a.run.app/mcp"

    glama_data: dict[str, Any] = json.loads((ROOT_DIR / "glama.json").read_text(encoding="utf-8"))
    assert glama_data["$schema"] == "https://glama.ai/mcp/schemas/server.json"
    assert "vstiago" in glama_data["maintainers"]


def test_publish_workflow_has_cosign_oidc_mcp_registry_job() -> None:
    publish_yml = (ROOT_DIR / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    assert "publish_mcp_registry:" in publish_yml
    assert "publish-mcp-registry:" in publish_yml
    assert "id-token: write" in publish_yml
    assert "MCP_PUBLISHER_VERSION: v" in publish_yml
    assert "sigstore/cosign-installer" in publish_yml
    assert "cosign verify-blob" in publish_yml
    assert "./mcp-publisher validate server.json" in publish_yml
    assert "./mcp-publisher login github-oidc" in publish_yml
    assert "./mcp-publisher publish" in publish_yml

    for block in _extract_run_blocks(publish_yml):
        assert "${{" not in block, f"Interpolação direta insegura em bloco `run:`: {block!r}"


def test_opt_in_saude_catalog_docker_and_cloudrun_contracts() -> None:
    dockerignore = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
    assert "etl/" in dockerignore
    assert "etl_out/" in dockerignore

    dockerfile = (ROOT_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG INSTALL_SAUDE_DADOS=0" in dockerfile
    assert "ARG SAUDE_DATA_REPO=vstiago/direitos-br" in dockerfile
    assert 'ARG SAUDE_DATA_TAG=""' in dockerfile
    assert "--extra saude-dados" in dockerfile
    assert "direitos-br data sync saude" in dockerfile
    assert "DIREITOS_BR_DATA_DIR=/app/data" in dockerfile

    cloudbuild = (ROOT_DIR / "deploy" / "cloudbuild.yaml").read_text(encoding="utf-8")
    assert "_INSTALL_SAUDE_DADOS" in cloudbuild
    assert "_SAUDE_DATA_TAG" in cloudbuild
    assert "--build-arg=INSTALL_SAUDE_DADOS=${_INSTALL_SAUDE_DADOS}" in cloudbuild

    deploy_sh = (ROOT_DIR / "deploy" / "cloudrun-deploy.sh").read_text(encoding="utf-8")
    assert "ENABLE_SAUDE_CATALOG" in deploy_sh
    assert "SAUDE_DATA_TAG" in deploy_sh
    assert "--memory 256Mi" in deploy_sh
    assert "--memory 512Mi" in deploy_sh
    assert "--max-instances 2" in deploy_sh

    cloudrun_yml = (ROOT_DIR / ".github" / "workflows" / "cloudrun.yml").read_text(encoding="utf-8")
    assert "enable_saude_catalog:" in cloudrun_yml
    assert "saude_data_tag:" in cloudrun_yml
    assert "CLOUDRUN_ENABLE_SAUDE_CATALOG" in cloudrun_yml
    assert "--memory=256Mi" in cloudrun_yml
    assert "--memory=512Mi" in cloudrun_yml
    assert "--max-instances=2" in cloudrun_yml
    assert "/api/v1/saude/catalogo/status" in cloudrun_yml

    for block in _extract_run_blocks(cloudrun_yml):
        assert "${{" not in block, f"Interpolação direta insegura em bloco `run:`: {block!r}"
