"""Subgrupo CLI Click desacoplado `direitos-br data` (catálogos offline `saude` e `aneel`)."""

from __future__ import annotations

import json
from pathlib import Path

import click

from direitos_br.domains.consumidor.catalog.store import (
    AneelCatalogUnavailableError,
    get_aneel_catalog_status,
    resolve_aneel_data_dir,
)
from direitos_br.domains.consumidor.catalog.sync import sync_aneel_catalog
from direitos_br.domains.financeiro.catalog.store import (
    BcbCatalogUnavailableError,
    get_bcb_catalog_status,
    resolve_bcb_data_dir,
)
from direitos_br.domains.financeiro.catalog.sync import sync_bcb_catalog
from direitos_br.domains.saude.catalog.store import (
    SaudeCatalogUnavailableError,
    get_saude_catalog_status,
    resolve_saude_db_path,
)
from direitos_br.domains.saude.catalog.sync import sync_saude_catalog


@click.group("data")
def data_group() -> None:
    """Gerencia bases opcionais offline (catálogos `saude`, `aneel` e `bcb`)."""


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


@data_sync_group.command("aneel")
@click.option("--repo", default=None, help="Repositório GitHub (padrão: vstiago/direitos-br).")
@click.option("--tag", default=None, help="Tag específica de dados (ex.: data-aneel-2026-12).")
@click.option(
    "--from-dir",
    "from_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help="Diretório local contendo manifest.json e aneel-tarifas.v1.json.gz (modo offline).",
)
@click.option(
    "--manifest-url",
    default=None,
    help="URL direta do manifest.json (somente hosts HTTPS de GitHub Releases).",
)
@click.option("--archive-url", default=None, help="URL direta do aneel-tarifas.v1.json.gz.")
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório de destino local (sobrescreve platformdirs / DIREITOS_BR_ANEEL_DATA_DIR).",
)
@click.option("--force", is_flag=True, default=False, help="Reinstala mesmo se SHA-256 coincidir.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def data_sync_aneel_cmd(
    repo: str | None,
    tag: str | None,
    from_dir: Path | None,
    manifest_url: str | None,
    archive_url: str | None,
    data_dir: Path | None,
    force: bool,
    as_json: bool,
) -> None:
    """Baixa ou instala o snapshot offline de tarifas ANEEL verificado por SHA-256."""
    try:
        res = sync_aneel_catalog(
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
        f"[{acao}] Catálogo ANEEL `{res.snapshot_tag}` | Distribuidoras: {res.total_distribuidoras}"
    )
    click.echo(f"  Arquivo: {res.archive_path}")


@data_sync_group.command("bcb")
@click.option("--repo", default=None, help="Repositório GitHub (padrão: vstiago/direitos-br).")
@click.option("--tag", default=None, help="Tag específica de dados (ex.: data-bcb-2027-01).")
@click.option(
    "--from-dir",
    "from_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help="Diretório local contendo manifest.json e bcb-credito.v1.json.gz (modo offline).",
)
@click.option(
    "--manifest-url",
    default=None,
    help="URL direta do manifest.json (somente hosts HTTPS de GitHub Releases).",
)
@click.option("--archive-url", default=None, help="URL direta do bcb-credito.v1.json.gz.")
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório de destino local (sobrescreve platformdirs / DIREITOS_BR_BCB_DATA_DIR).",
)
@click.option("--force", is_flag=True, default=False, help="Reinstala mesmo se SHA-256 coincidir.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def data_sync_bcb_cmd(
    repo: str | None,
    tag: str | None,
    from_dir: Path | None,
    manifest_url: str | None,
    archive_url: str | None,
    data_dir: Path | None,
    force: bool,
    as_json: bool,
) -> None:
    """Baixa ou instala o snapshot offline BCB Crédito PF (SGS + RDR) verificado por SHA-256."""
    if from_dir is not None and (tag or manifest_url or archive_url):
        raise click.ClickException(
            "`--from-dir` não pode ser combinado com `--tag`, `--manifest-url` ou `--archive-url`."
        )
    try:
        res = sync_bcb_catalog(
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
        f"[{acao}] Catálogo BCB `{res.snapshot_tag}` | SGS: {res.sgs_start_ym}..{res.sgs_end_ym} "
        f"({res.total_modalidades} modalidades) | RDR: {res.total_instituicoes_rdr} instituições "
        f"({res.rdr_ultimo_trimestre})"
    )
    click.echo(f"  Arquivo: {res.archive_path}")


@data_group.command("status")
@click.argument("dataset", default="saude", required=False)
@click.option(
    "--db",
    "db_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Caminho explícito do arquivo `saude.sqlite` (dataset `saude`).",
)
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório local do snapshot ANEEL ou BCB (datasets `aneel` e `bcb`).",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def data_status_cmd(
    dataset: str,
    db_path: Path | None,
    data_dir: Path | None,
    as_json: bool,
) -> None:
    """Exibe status e integridade do catálogo offline instalado (`saude`, `aneel` ou `bcb`)."""
    if dataset == "saude":
        try:
            saude_status = get_saude_catalog_status(db_path=db_path)
        except SaudeCatalogUnavailableError as exc:
            raise click.ClickException(str(exc)) from exc

        if as_json:
            click.echo(
                json.dumps(saude_status.model_dump(mode="json"), ensure_ascii=False, indent=2)
            )
            return

        resolved_db = resolve_saude_db_path(db_path)
        if not saude_status.disponivel:
            click.echo(f"Catálogo `{dataset}` não disponível em {resolved_db}.")
            click.echo(saude_status.instrucao_sync)
            return
        click.echo(
            f"Catálogo `{dataset}` ativo ({saude_status.snapshot_tag}) | Motor fuzzy: "
            f"{saude_status.fuzzy_engine} | ANVISA: {saude_status.total_medicamentos_anvisa} | "
            f"CNES: {saude_status.total_unidades_cnes}"
        )
        return

    if dataset == "aneel":
        if db_path is not None:
            raise click.ClickException(
                "Opção `--db` aplica-se apenas a `saude`; para `aneel`, use `--data-dir`."
            )
        try:
            aneel_status = get_aneel_catalog_status(data_dir=data_dir)
        except AneelCatalogUnavailableError as exc:
            raise click.ClickException(str(exc)) from exc

        if as_json:
            click.echo(
                json.dumps(aneel_status.model_dump(mode="json"), ensure_ascii=False, indent=2)
            )
            return

        resolved_dir = resolve_aneel_data_dir(data_dir)
        if not aneel_status.disponivel:
            if aneel_status.erro_integridade is not None:
                click.echo(
                    f"Catálogo `{dataset}` corrompido ou inválido em {resolved_dir}: "
                    f"{aneel_status.erro_integridade}"
                )
            else:
                click.echo(f"Catálogo `{dataset}` não disponível em {resolved_dir}.")
            click.echo(aneel_status.instrucao_sync)
            return
        click.echo(
            f"Catálogo `{dataset}` ativo ({aneel_status.snapshot_tag}) | Distribuidoras: "
            f"{aneel_status.total_distribuidoras} | as_of: {aneel_status.as_of} | "
            f"Licença: {aneel_status.license or 'ODbL'} (ANEEL)"
        )
        return

    if dataset == "bcb":
        if db_path is not None:
            raise click.ClickException(
                "Opção `--db` aplica-se apenas a `saude`; para `bcb`, use `--data-dir`."
            )
        try:
            bcb_status = get_bcb_catalog_status(data_dir=data_dir)
        except BcbCatalogUnavailableError as exc:
            raise click.ClickException(str(exc)) from exc

        if as_json:
            click.echo(json.dumps(bcb_status.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return

        resolved_dir = resolve_bcb_data_dir(data_dir)
        if not bcb_status.disponivel:
            if bcb_status.erro_integridade is not None:
                click.echo(
                    f"Catálogo `{dataset}` corrompido ou inválido em {resolved_dir}: "
                    f"{bcb_status.erro_integridade}"
                )
            else:
                click.echo(f"Catálogo `{dataset}` não disponível em {resolved_dir}.")
            click.echo(bcb_status.instrucao_sync)
            return
        click.echo(
            f"Catálogo `{dataset}` ativo ({bcb_status.snapshot_tag}) | SGS: "
            f"{bcb_status.sgs_start_ym}..{bcb_status.sgs_end_ym} "
            f"({bcb_status.total_modalidades} modalidades) | RDR: "
            f"{bcb_status.total_instituicoes_rdr} instituições "
            f"({bcb_status.rdr_ultimo_trimestre}) | Licença: {bcb_status.license or 'ODbL'} (BCB)"
        )
        return

    raise click.ClickException(f"Dataset desconhecido: '{dataset}'. Suportados: saude, aneel, bcb.")


__all__ = ["data_group"]
