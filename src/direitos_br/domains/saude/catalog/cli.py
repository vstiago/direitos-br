"""Subgrupo CLI Click `direitos-br data` para sincronização e status de catálogos offline."""

from __future__ import annotations

import json
from pathlib import Path

import click

from direitos_br.domains.saude.catalog.store import (
    SaudeCatalogUnavailableError,
    get_saude_catalog_status,
    resolve_saude_db_path,
)
from direitos_br.domains.saude.catalog.sync import sync_saude_catalog


@click.group("data")
def data_group() -> None:
    """Gerencia bases opcionais offline (ex.: catálogo ANVISA + CNES `[saude-dados]`)."""


@data_group.group("sync")
def data_sync_group() -> None:
    """Baixa e valida snapshots versionados com checksum SHA-256."""


@data_sync_group.command("saude")
@click.option("--repo", default=None, help="Repositório GitHub (padrão: vstiago/direitos-br).")
@click.option("--tag", default=None, help="Tag específica de dados (ex.: data-saude-2026-12).")
@click.option(
    "--from-dir",
    "from_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help="Diretório local contendo manifest.json e saude.sqlite.gz (modo offline).",
)
@click.option("--manifest-url", default=None, help="URL direta do manifest.json.")
@click.option("--archive-url", default=None, help="URL direta do saude.sqlite.gz.")
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório de destino local (sobrescreve platformdirs / DIREITOS_BR_DATA_DIR).",
)
@click.option("--force", is_flag=True, default=False, help="Reinstala mesmo se SHA-256 coincidir.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def data_sync_saude_cmd(
    repo: str | None,
    tag: str | None,
    from_dir: Path | None,
    manifest_url: str | None,
    archive_url: str | None,
    data_dir: Path | None,
    force: bool,
    as_json: bool,
) -> None:
    """Baixa ou instala o catálogo SQLite offline ANVISA + CNES verificado por SHA-256."""
    try:
        res = sync_saude_catalog(
            repo=repo,
            tag=tag,
            manifest_url=manifest_url,
            archive_url=archive_url,
            local_dir=from_dir,
            target_dir=data_dir,
            force=force,
        )
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    acao = "Atualizado" if res.atualizado else "Já atualizado"
    click.echo(
        f"[{acao}] Catálogo Saúde `{res.snapshot_tag}` | ANVISA: "
        f"{res.total_medicamentos_anvisa} | CNES: {res.total_unidades_cnes}"
    )
    click.echo(f"  SQLite: {res.sqlite_path}")


@data_group.command("status")
@click.argument("dataset", default="saude", required=False)
@click.option(
    "--db",
    "db_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Caminho explícito do arquivo `saude.sqlite`.",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def data_status_cmd(dataset: str, db_path: Path | None, as_json: bool) -> None:
    """Exibe status e integridade do catálogo offline instalado (`saude`)."""
    if dataset != "saude":
        raise click.ClickException(f"Dataset desconhecido: '{dataset}'. Suportado: saude.")
    try:
        status = get_saude_catalog_status(db_path=db_path)
    except SaudeCatalogUnavailableError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(status.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    resolved = resolve_saude_db_path(db_path)
    if not status.disponivel:
        click.echo(f"Catálogo `{dataset}` não disponível em {resolved}.")
        click.echo(status.instrucao_sync)
        return
    click.echo(
        f"Catálogo `{dataset}` ativo ({status.snapshot_tag}) | Motor fuzzy: "
        f"{status.fuzzy_engine} | ANVISA: {status.total_medicamentos_anvisa} | "
        f"CNES: {status.total_unidades_cnes}"
    )


__all__ = ["data_group"]
