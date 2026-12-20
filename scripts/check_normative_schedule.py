"""Auditoria periódica (anual/Q4) das tabelas normativas TOML e *scaffolds* do ano seguinte."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_DIRS: tuple[tuple[str, Path], ...] = (
    ("social_trabalho", Path("src/direitos_br/data")),
    ("consumidor", Path("src/direitos_br/domains/consumidor/data")),
    ("saude", Path("src/direitos_br/domains/saude/data")),
    ("financeiro", Path("src/direitos_br/domains/financeiro/data")),
    ("tributario", Path("src/direitos_br/domains/tributario/data")),
    ("justica", Path("src/direitos_br/domains/justica/data")),
)


def _is_provisional(toml_data: dict[str, Any]) -> bool:
    if bool(toml_data.get("provisional", False)):
        return True
    meta = toml_data.get("meta")
    if isinstance(meta, dict):
        return bool(meta.get("provisional", False))
    return False


def audit_normative_tables(
    root_dir: Path,
    *,
    target_year: int,
    require_next_year_scaffold: bool = False,
) -> dict[str, Any]:
    """Audita arquivos TOML do `target_year` e verifica existência do *scaffold* seguinte."""
    if target_year < 2024 or target_year > 2100:
        raise ValueError(f"Ano-alvo fora da faixa esperada: {target_year}")

    next_year = target_year + 1
    year_prefix = f"{target_year}-"
    next_scaffold_name = f"{next_year}-01.toml"

    target_tables: list[dict[str, Any]] = []
    missing_target_years: list[str] = []
    provisional_tables: list[str] = []
    todo_tables: list[dict[str, Any]] = []
    next_year_scaffolds: list[dict[str, Any]] = []
    missing_next_year_scaffolds: list[str] = []

    for domain_label, rel_dir in DATA_DIRS:
        data_dir = root_dir / rel_dir
        matches = sorted(data_dir.glob(f"{year_prefix}*.toml"))
        if not matches:
            missing_target_years.append(str(rel_dir / f"{target_year}-01.toml"))

        for path in matches:
            rel_path = str(path.relative_to(root_dir))
            raw_text = path.read_text(encoding="utf-8")
            parsed = tomllib.loads(raw_text)
            provisional = _is_provisional(parsed)
            todo_lines = sum(1 for line in raw_text.splitlines() if "TODO" in line)

            entry = {
                "domain": domain_label,
                "path": rel_path,
                "provisional": provisional,
                "todo_lines": todo_lines,
            }
            target_tables.append(entry)
            if provisional:
                provisional_tables.append(rel_path)
            if todo_lines > 0:
                todo_tables.append({"path": rel_path, "todo_lines": todo_lines})

        next_path = data_dir / next_scaffold_name
        next_rel = str(rel_dir / next_scaffold_name)
        exists_next = next_path.is_file()
        next_year_scaffolds.append(
            {
                "domain": domain_label,
                "path": next_rel,
                "exists": exists_next,
            }
        )
        if not exists_next:
            missing_next_year_scaffolds.append(next_rel)

    needs_action = bool(missing_target_years or provisional_tables)
    if require_next_year_scaffold and missing_next_year_scaffolds:
        needs_action = True

    return {
        "target_year": target_year,
        "next_year": next_year,
        "require_next_year_scaffold": require_next_year_scaffold,
        "needs_action": needs_action,
        "target_tables": target_tables,
        "missing_target_years": missing_target_years,
        "provisional_tables": provisional_tables,
        "todo_tables": todo_tables,
        "next_year_scaffolds": next_year_scaffolds,
        "missing_next_year_scaffolds": missing_next_year_scaffolds,
    }


def render_audit_markdown(report: dict[str, Any]) -> str:
    """Renderiza checklist Markdown em português com o estado das tabelas normativas."""
    year = int(report["target_year"])
    next_year = int(report["next_year"])
    lines: list[str] = [
        f"## Auditoria Normativa Anual — `{year}-01` (e *scaffold* `{next_year}-01`)",
        "",
        f"- **Ação necessária (`needs_action`):** `{'SIM' if report['needs_action'] else 'NÃO'}`",
        "",
        f"### 1. Tabelas encontradas para `{year}`",
        "",
        "| Domínio | Arquivo | `provisional` | Marcadores `TODO` |",
        "| --- | --- | --- | --- |",
    ]

    for tbl in report["target_tables"]:
        prov_badge = "⚠️ `true`" if tbl["provisional"] else "✅ `false`"
        lines.append(
            f"| `{tbl['domain']}` | `{tbl['path']}` | {prov_badge} | {tbl['todo_lines']} |"
        )

    if report["missing_target_years"]:
        lines.extend(["", f"### Tabelas ausentes para `{year}`", ""])
        for rel in report["missing_target_years"]:
            lines.append(f"- [ ] Criar `{rel}`")

    lines.extend(
        [
            "",
            f"### 2. Preparação do ano seguinte (`{next_year}-01.toml`)",
            "",
        ]
    )
    for scf in report["next_year_scaffolds"]:
        mark = "x" if scf["exists"] else " "
        lines.append(f"- [{mark}] `{scf['path']}` (`{scf['domain']}`)")

    lines.extend(
        [
            "",
            "### 3. Checklist após publicação no DOU",
            "",
            f"- [ ] Confirmar Salário Mínimo `{year}` (Decreto Presidencial) e faixas "
            "INSS / Salário-Família (Portaria MPS/MF).",
            f"- [ ] Atualizar seguro-desemprego / abono MTE `{year}` e parâmetros "
            "FIES / ProUni / PFPB / ANAC.",
            "- [ ] Alterar `provisional = false`, remover `TODO`s resolvidos e rodar "
            "`uv run python scripts/export_web_params.py`.",
            "- [ ] Validar `uv run pytest -v` (incluindo paridade Python e Node.js) antes da tag.",
        ]
    )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verifica tabelas TOML anuais provisórias e scaffolds do próximo ano."
    )
    parser.add_argument(
        "--year",
        type=int,
        default=datetime.now(UTC).year,
        help="Ano normativo alvo (padrão: ano UTC corrente).",
    )
    parser.add_argument(
        "--require-next-year-scaffold",
        action="store_true",
        help="Marca needs_action=true também se faltar `(year + 1)-01.toml`.",
    )
    parser.add_argument("--json", action="store_true", help="Emite relatório estruturado JSON.")
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=None,
        help="Grava relatório Markdown no caminho informado.",
    )
    parser.add_argument(
        "--fail-if-action-needed",
        action="store_true",
        help="Retorna código de saída 2 se needs_action for true.",
    )
    args = parser.parse_args(argv)

    report = audit_normative_tables(
        ROOT_DIR,
        target_year=args.year,
        require_next_year_scaffold=bool(args.require_next_year_scaffold),
    )

    if args.markdown_out is not None:
        args.markdown_out.write_text(render_audit_markdown(report), encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"Auditoria {report['target_year']}: "
            f"tables={len(report['target_tables'])}, "
            f"provisional={len(report['provisional_tables'])}, "
            f"missing_next_scaffolds={len(report['missing_next_year_scaffolds'])}, "
            f"needs_action={report['needs_action']}"
        )

    if args.fail_if_action_needed and report["needs_action"]:
        print("Ação normativa necessária para o ano-alvo.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
