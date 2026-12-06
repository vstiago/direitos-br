"""Remove releases antigos de snapshots de dados (`data-saude-*`), preservando os recentes."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Sequence
from typing import Any


def select_releases_to_prune(
    releases: list[dict[str, Any]],
    *,
    prefix: str = "data-saude-",
    keep: int = 3,
    protect_tags: set[str] | None = None,
) -> list[str]:
    """Seleciona tags antigas de snapshot de dados para exclusão sem tocar releases `v*`."""
    if not prefix or not prefix.strip():
        raise ValueError("O prefixo da release de dados não pode ser vazio.")
    if keep < 1:
        raise ValueError("`keep` deve ser >= 1 para preservar ao menos um snapshot ativo.")

    protected = set(protect_tags or ())
    matching = [
        rel
        for rel in releases
        if not bool(rel.get("isDraft", False))
        and isinstance(rel.get("tagName"), str)
        and str(rel["tagName"]).startswith(prefix)
    ]
    matching.sort(
        key=lambda rel: (str(rel.get("createdAt") or ""), str(rel["tagName"])),
        reverse=True,
    )

    kept_tags = {str(rel["tagName"]) for rel in matching[:keep]} | protected
    stale_desc = [str(rel["tagName"]) for rel in matching if str(rel["tagName"]) not in kept_tags]
    return list(reversed(stale_desc))


def _fetch_releases(repo: str | None) -> list[dict[str, Any]]:
    cmd = ["gh", "release", "list", "--limit", "100", "--json", "tagName,createdAt,isDraft"]
    if repo:
        cmd.extend(["--repo", repo])
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    data = json.loads(proc.stdout)
    if not isinstance(data, list):
        raise ValueError("Saída inesperada de `gh release list`: esperado array JSON.")
    return [item for item in data if isinstance(item, dict)]


def _delete_release(tag: str, *, repo: str | None) -> None:
    cmd = ["gh", "release", "delete", tag, "--yes", "--cleanup-tag"]
    if repo:
        cmd.extend(["--repo", repo])
    subprocess.run(cmd, check=True)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mantém os `N` snapshots mais recentes de um prefixo e remove os mais antigos."
    )
    parser.add_argument("--prefix", default="data-saude-", help="Prefixo de tag alvo.")
    parser.add_argument("--keep", type=int, default=3, help="Quantidade mínima a manter (>= 1).")
    parser.add_argument(
        "--protect-tag",
        action="append",
        default=[],
        help="Tag específica protegida contra remoção (pode repetir).",
    )
    parser.add_argument("--repo", default=None, help="Repositório GitHub (owner/repo).")
    parser.add_argument("--dry-run", action="store_true", help="Apenas exibe sem apagar.")
    args = parser.parse_args(argv)

    releases = _fetch_releases(args.repo)
    matching_tags = [
        str(rel["tagName"])
        for rel in releases
        if not bool(rel.get("isDraft", False))
        and isinstance(rel.get("tagName"), str)
        and str(rel["tagName"]).startswith(args.prefix)
    ]
    to_prune = select_releases_to_prune(
        releases,
        prefix=args.prefix,
        keep=args.keep,
        protect_tags=set(args.protect_tag),
    )
    prune_set = set(to_prune)
    kept = [tag for tag in matching_tags if tag not in prune_set]

    print(
        f"Snapshot prefix='{args.prefix}' keep={args.keep} "
        f"protected={sorted(args.protect_tag)}: mantidos={kept}, remover={to_prune}"
    )

    if args.dry_run:
        return 0

    for tag in to_prune:
        print(f"Removendo release/tag antiga: {tag}")
        _delete_release(tag, repo=args.repo)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
