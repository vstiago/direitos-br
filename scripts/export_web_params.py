"""Exporta as tabelas normativas TOML de `direitos_br.data` para `web/data/params.json`."""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

from direitos_br.params import _load_all_versions

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT_DIR / "web" / "data" / "params.json"


def render_params_json() -> str:
    """Serializa todas as tabelas normativas TOML em JSON determinístico."""
    versions = _load_all_versions()
    payload = {
        "generated_from": "src/direitos_br/data/*.toml",
        "versions": [item.model_dump(mode="json") for item in versions],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compila tabelas normativas TOML para web/data/params.json."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Caminho do arquivo JSON de saída (padrão: web/data/params.json).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verifica se o arquivo existente corresponde exatamente às tabelas TOML.",
    )
    args = parser.parse_args(argv)

    output_path: Path = args.output
    expected = render_params_json()

    if args.check:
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
        print(f"OK: {output_path} está sincronizado com src/direitos_br/data/*.toml.")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(expected, encoding="utf-8")
    print(f"Gerado: {output_path} ({len(expected)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
