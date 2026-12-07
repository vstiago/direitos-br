"""Exporta as tabelas normativas TOML para `web/data/params.json` e `web/data/consumidor.json`."""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

from direitos_br.domains.consumidor.params import _load_all_consumidor_versions
from direitos_br.domains.financeiro.params import _load_all_financeiro_versions
from direitos_br.domains.justica.params import _load_all_justica_versions
from direitos_br.domains.saude.params import _load_all_saude_versions
from direitos_br.domains.tributario.params import _load_all_tributario_versions
from direitos_br.params import _load_all_versions

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT_DIR / "web" / "data" / "params.json"
CONSUMIDOR_OUTPUT = ROOT_DIR / "web" / "data" / "consumidor.json"
SAUDE_OUTPUT = ROOT_DIR / "web" / "data" / "saude.json"
FINANCEIRO_OUTPUT = ROOT_DIR / "web" / "data" / "financeiro.json"
TRIBUTARIO_OUTPUT = ROOT_DIR / "web" / "data" / "tributario.json"
JUSTICA_OUTPUT = ROOT_DIR / "web" / "data" / "justica.json"


def render_params_json() -> str:
    """Serializa todas as tabelas normativas TOML sociais em JSON determinístico."""
    versions = _load_all_versions()
    payload = {
        "generated_from": "src/direitos_br/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_consumidor_params_json() -> str:
    """Serializa todas as tabelas normativas TOML de `consumidor` em JSON determinístico."""
    versions = _load_all_consumidor_versions()
    payload = {
        "generated_from": "src/direitos_br/domains/consumidor/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_saude_params_json() -> str:
    """Serializa todas as tabelas normativas TOML de `saude` em JSON determinístico."""
    versions = _load_all_saude_versions()
    payload = {
        "generated_from": "src/direitos_br/domains/saude/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_financeiro_params_json() -> str:
    """Serializa todas as tabelas normativas TOML de `financeiro` em JSON determinístico."""
    versions = _load_all_financeiro_versions()
    payload = {
        "generated_from": "src/direitos_br/domains/financeiro/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_tributario_params_json() -> str:
    """Serializa todas as tabelas normativas TOML de `tributario` em JSON determinístico."""
    versions = _load_all_tributario_versions()
    payload = {
        "generated_from": "src/direitos_br/domains/tributario/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_justica_params_json() -> str:
    """Serializa todas as tabelas normativas TOML de `justica` em JSON determinístico."""
    versions = _load_all_justica_versions()
    payload = {
        "generated_from": "src/direitos_br/domains/justica/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _sync_target(output_path: Path, expected: str, source_label: str, *, check: bool) -> int:
    if check:
        if not output_path.exists():
            print(
                f"ERRO: {output_path} não existe. Execute scripts/export_web_params.py.",
                file=sys.stderr,
            )
            return 1
        actual = output_path.read_text(encoding="utf-8")
        if actual != expected:
            diff = "".join(
                difflib.unified_diff(
                    actual.splitlines(keepends=True),
                    expected.splitlines(keepends=True),
                    fromfile=str(output_path),
                    tofile="expected (from TOML)",
                )
            )
            print(
                f"ERRO: {output_path} está desatualizado em relação às tabelas TOML:\n{diff}",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {output_path} está sincronizado com {source_label}.")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(expected, encoding="utf-8")
    print(f"Gerado: {output_path} ({len(expected)} bytes)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compila tabelas normativas TOML para params.json, consumidor.json, saude.json, "
            "financeiro.json, tributario.json e justica.json."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Caminho personalizado para o JSON social (omite outros domínios se definido).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verifica se os arquivos existentes correspondem exatamente às tabelas TOML.",
    )
    args = parser.parse_args(argv)

    if args.output is not None:
        return _sync_target(
            args.output,
            render_params_json(),
            "src/direitos_br/data/*.toml",
            check=args.check,
        )

    rcs = [
        _sync_target(
            DEFAULT_OUTPUT,
            render_params_json(),
            "src/direitos_br/data/*.toml",
            check=args.check,
        ),
        _sync_target(
            CONSUMIDOR_OUTPUT,
            render_consumidor_params_json(),
            "src/direitos_br/domains/consumidor/data/*.toml",
            check=args.check,
        ),
        _sync_target(
            SAUDE_OUTPUT,
            render_saude_params_json(),
            "src/direitos_br/domains/saude/data/*.toml",
            check=args.check,
        ),
        _sync_target(
            FINANCEIRO_OUTPUT,
            render_financeiro_params_json(),
            "src/direitos_br/domains/financeiro/data/*.toml",
            check=args.check,
        ),
        _sync_target(
            TRIBUTARIO_OUTPUT,
            render_tributario_params_json(),
            "src/direitos_br/domains/tributario/data/*.toml",
            check=args.check,
        ),
        _sync_target(
            JUSTICA_OUTPUT,
            render_justica_params_json(),
            "src/direitos_br/domains/justica/data/*.toml",
            check=args.check,
        ),
    ]
    return 1 if any(rc != 0 for rc in rcs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
