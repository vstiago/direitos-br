"""Subgrupo CLI Click do domínio `saude` (Farmácia Popular, RENAME e Falta no SUS)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import click
from pydantic import BaseModel, ValidationError

from direitos_br.domains.saude._deprecation import SAUDE_DEPRECATION_SHORT_NOTE
from direitos_br.domains.saude.catalog import (
    AnvisaGenericosInput,
    CnesUnidadesInput,
    SaudeCatalogUnavailableError,
    query_anvisa_genericos,
    query_cnes_unidades,
)
from direitos_br.domains.saude.engine import (
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.saude.models import (
    FaltaSusInput,
    FarmaciaPopularInput,
    RenameInput,
)
from direitos_br.domains.saude.params import (
    list_saude_parameter_versions,
    load_saude_params,
)


def _parse_optional_date(raw_date: str | None) -> date | None:
    if raw_date is None:
        return None
    try:
        return date.fromisoformat(raw_date)
    except ValueError as exc:
        raise click.ClickException(
            f"Data inválida '{raw_date}'. Utilize o formato YYYY-MM-DD."
        ) from exc


def _parse_decimal(raw_val: str, *, label: str) -> Decimal:
    normalized = raw_val.strip().replace(",", ".")
    try:
        return Decimal(normalized)
    except InvalidOperation as exc:
        raise click.ClickException(f"Valor numérico inválido para {label}: '{raw_val}'.") from exc


def _load_or_build_model[ModelT: BaseModel](
    input_json: Path | None,
    model_cls: type[ModelT],
    payload: dict[str, Any],
) -> ModelT:
    try:
        if input_json is not None:
            raw_text = input_json.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            return model_cls.model_validate(parsed)
        return model_cls.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc


def _render_saude_text(title: str, result: BaseModel) -> str:
    data = result.model_dump(mode="json")
    lines = [
        f"{title} | Versão: {data['versao_parametros']} | Status: {str(data['status']).upper()}",
        str(data["resumo"]),
        "-" * 78,
    ]
    criterios = cast(list[str], data.get("criterios_atendidos", []))
    if criterios:
        lines.append("Critérios atendidos:")
        for item in criterios:
            lines.append(f"  - {item}")
    fundamentos = cast(list[str], data.get("fundamentos_principais", []))
    if fundamentos:
        lines.append("Fundamentos principais:")
        for item in fundamentos:
            lines.append(f"  - {item}")
    docs = cast(
        list[str],
        data.get("documentos_necessarios") or data.get("documentos_dossie_defensoria") or [],
    )
    if docs:
        lines.append("Documentação:")
        for doc in docs:
            lines.append(f"  - {doc}")
    pendencias = cast(list[str], data.get("pendencias", []))
    if pendencias:
        lines.append("Pendências:")
        for pend in pendencias:
            lines.append(f"  * {pend}")
    prazos = cast(list[dict[str, Any]], data.get("prazos_legais", []))
    if prazos:
        lines.append("Prazos legais:")
        for p in prazos:
            lines.append(
                f"  - {p['descricao']}: {p['prazo_quantidade']} {p['unidade']} ({p['base_legal']})"
            )
    passos = cast(list[dict[str, Any]], data.get("passos_praticos", []))
    if passos:
        lines.append("Roteiro prático:")
        for st in passos:
            lines.append(f"  {st['ordem']}. [{st['canal']}] {st['acao']}")
    lines.append("-" * 78)
    lines.append(str(data["aviso_legal"]))
    return "\n".join(lines)


def _emit_result(title: str, result: BaseModel, *, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(_render_saude_text(title, result))


@click.group("saude")
def saude_group() -> None:
    """Saúde & SUS (Farmácia Popular, RENAME CBAF/CESAF/CEAF e Falta de Medicamento)."""
    click.echo(SAUDE_DEPRECATION_SHORT_NOTE, err=True)


@saude_group.command("params")
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_params_cmd(reference_date_str: str | None, as_json: bool) -> None:
    """Lista tabelas normativas vigentes e histórico do domínio `saude`."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_saude_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    versions = list_saude_parameter_versions()
    if as_json:
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in versions],
        }
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    click.echo(
        f"Saúde vigente: {active.meta.version} "
        f"(PFPB: {active.farmacia_popular.versao_regulamento}, {active.rename.edicao_rename})"
    )
    for ver in versions:
        flag = " [provisória]" if ver.provisional else ""
        click.echo(f"  - {ver.version} (desde {ver.effective_from.isoformat()}){flag}")


@saude_group.command("farmacia-popular")
@click.option(
    "--input",
    "input_json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option(
    "--tipo",
    type=click.Choice(
        [
            "medicamento_continuo",
            "anticoncepcional",
            "diabetes_dcv_dapagliflozina",
            "fralda_geriatrica",
            "dignidade_menstrual",
        ]
    ),
    default="medicamento_continuo",
    show_default=True,
)
@click.option(
    "--indicacao",
    type=click.Choice(
        [
            "hipertensao",
            "diabetes",
            "asma",
            "osteoporose",
            "dislipidemia",
            "rinite",
            "parkinson",
            "glaucoma",
            "diabetes_dcv",
            "anticoncepcao",
            "incontinencia_fraldas",
            "dignidade_menstrual",
            "outra_fora_elenco",
        ]
    ),
    default="hipertensao",
    show_default=True,
)
@click.option("--idade", type=int, default=40, show_default=True)
@click.option("--sem-cpf-regular", is_flag=True, default=False)
@click.option("--sem-receita", is_flag=True, default=False)
@click.option(
    "--origem-receita",
    type=click.Choice(["sus", "particular", "sem_receita"]),
    default="sus",
    show_default=True,
)
@click.option("--dias-receita", type=int, default=15, show_default=True)
@click.option("--pcd-laudo", is_flag=True, default=False)
@click.option("--terceiro", is_flag=True, default=False)
@click.option("--com-procuracao", is_flag=True, default=False)
@click.option("--menstrua", is_flag=True, default=False)
@click.option("--cadunico", is_flag=True, default=False)
@click.option("--renda-total", default="0.00", show_default=True)
@click.option("--membros", type=int, default=1, show_default=True)
@click.option("--estudante-publica", is_flag=True, default=False)
@click.option("--situacao-rua", is_flag=True, default=False)
@click.option("--com-autorizacao", is_flag=True, default=False)
@click.option("--dias-autorizacao", type=int, default=0, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_farmacia_popular_cmd(
    input_json: Path | None,
    tipo: str,
    indicacao: str,
    idade: int,
    sem_cpf_regular: bool,
    sem_receita: bool,
    origem_receita: str,
    dias_receita: int,
    pcd_laudo: bool,
    terceiro: bool,
    com_procuracao: bool,
    menstrua: bool,
    cadunico: bool,
    renda_total: str,
    membros: int,
    estudante_publica: bool,
    situacao_rua: bool,
    com_autorizacao: bool,
    dias_autorizacao: int,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Farmácia Popular (41 itens gratuitos, fraldas e Dignidade Menstrual)."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "tipo_solicitacao": tipo,
        "indicacao_clinica": indicacao,
        "idade": idade,
        "cpf_regular": not sem_cpf_regular,
        "possui_receita_valida": not sem_receita,
        "origem_receita": "sem_receita" if sem_receita else origem_receita,
        "dias_desde_emissao_receita": dias_receita,
        "pcd_com_laudo": pcd_laudo,
        "retirada_por_terceiro": terceiro,
        "possui_procuracao_ou_responsavel_legal": com_procuracao,
        "pessoa_que_menstrua": menstrua,
        "cadunico_ativo": cadunico,
        "renda_familiar_total": _parse_decimal(renda_total, label="--renda-total"),
        "numero_membros_familia": membros,
        "estudante_rede_publica": estudante_publica,
        "situacao_rua": situacao_rua,
        "possui_autorizacao_meu_sus": com_autorizacao,
        "dias_desde_emissao_autorizacao": dias_autorizacao,
    }
    model = _load_or_build_model(input_json, FarmaciaPopularInput, payload)
    try:
        res = run_farmacia_popular(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("Farmácia Popular & Dignidade Menstrual", res, as_json=as_json)


@saude_group.command("rename")
@click.option(
    "--input",
    "input_json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option(
    "--componente",
    type=click.Choice(
        [
            "nao_sei",
            "cbaf_basico",
            "cesaf_estrategico",
            "ceaf_especializado",
            "oncologia_cacon_unacon",
            "hospitalar",
            "nao_incorporado",
        ]
    ),
    default="nao_sei",
    show_default=True,
)
@click.option(
    "--perfil",
    type=click.Choice(
        [
            "atencao_primaria_comum",
            "doenca_endemica_programa",
            "doenca_rara_cronica_alto_custo",
            "cancer_oncologia",
            "internacao_hospitalar",
            "fora_pcdt_ou_sem_incorporacao",
        ]
    ),
    default="atencao_primaria_comum",
    show_default=True,
)
@click.option(
    "--grupo-ceaf",
    type=click.Choice(["nao_informado", "grupo_1a", "grupo_1b", "grupo_2", "grupo_3"]),
    default="nao_informado",
    show_default=True,
)
@click.option("--fora-rename", is_flag=True, default=False)
@click.option("--sem-anvisa", is_flag=True, default=False)
@click.option("--farmacia-popular", is_flag=True, default=False)
@click.option("--sem-dcb", is_flag=True, default=False)
@click.option("--lme", is_flag=True, default=False)
@click.option("--dias-lme", type=int, default=0, show_default=True)
@click.option("--exames-pcdt", is_flag=True, default=False)
@click.option("--tcle", is_flag=True, default=False)
@click.option("--particular", is_flag=True, default=False)
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_rename_cmd(
    input_json: Path | None,
    componente: str,
    perfil: str,
    grupo_ceaf: str,
    fora_rename: bool,
    sem_anvisa: bool,
    farmacia_popular: bool,
    sem_dcb: bool,
    lme: bool,
    dias_lme: int,
    exames_pcdt: bool,
    tcle: bool,
    particular: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Roteia medicamento prescrito para CBAF, CESAF, CEAF (1A/1B/2/3), CACON ou CONITEC."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "componente_suspeito": componente,
        "perfil_doenca": perfil,
        "grupo_ceaf": grupo_ceaf,
        "consta_na_rename": not fora_rename,
        "possui_registro_anvisa": not sem_anvisa,
        "consta_farmacia_popular": farmacia_popular,
        "possui_prescricao_dcb": not sem_dcb,
        "possui_lme_preenchido": lme,
        "dias_desde_emissao_lme": dias_lme,
        "possui_exames_pcdt": exames_pcdt,
        "possui_termo_esclarecimento_tcle": tcle,
        "receita_origem_particular": particular,
    }
    model = _load_or_build_model(input_json, RenameInput, payload)
    try:
        res = run_rename_componente(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("RENAME / Roteamento SUS", res, as_json=as_json)


@saude_group.command("falta-sus")
@click.option(
    "--input",
    "input_json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option(
    "--situacao",
    type=click.Choice(
        [
            "incorporado_em_falta",
            "incorporado_atraso_ceaf",
            "nao_incorporado_com_anvisa",
            "sem_registro_anvisa",
            "oncologico_incorporado_ou_fora",
        ]
    ),
    default="incorporado_em_falta",
    show_default=True,
)
@click.option(
    "--componente",
    type=click.Choice(
        [
            "nao_aplica",
            "cbaf_municipal",
            "cesaf_estrategico",
            "ceaf_1a_uniao",
            "ceaf_1b_estado",
            "ceaf_2_estado",
            "oncologia_sus",
        ]
    ),
    default="cbaf_municipal",
    show_default=True,
)
@click.option("--custo-anual", default="0.00", show_default=True)
@click.option("--oncologico", is_flag=True, default=False)
@click.option("--urgencia", is_flag=True, default=False)
@click.option("--negativa", is_flag=True, default=False)
@click.option("--ouvidoria-136", is_flag=True, default=False)
@click.option("--dias-falta", type=int, default=0, show_default=True)
@click.option("--renda-familiar", default="0.00", show_default=True)
@click.option("--conitec-mora", is_flag=True, default=False)
@click.option("--sem-substituto", is_flag=True, default=False)
@click.option("--evidencia", is_flag=True, default=False)
@click.option("--laudo", is_flag=True, default=False)
@click.option("--incapacidade-financeira", is_flag=True, default=False)
@click.option("--anvisa-mora", is_flag=True, default=False)
@click.option("--agencia-estrangeira", is_flag=True, default=False)
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_falta_sus_cmd(
    input_json: Path | None,
    situacao: str,
    componente: str,
    custo_anual: str,
    oncologico: bool,
    urgencia: bool,
    negativa: bool,
    ouvidoria_136: bool,
    dias_falta: int,
    renda_familiar: str,
    conitec_mora: bool,
    sem_substituto: bool,
    evidencia: bool,
    laudo: bool,
    incapacidade_financeira: bool,
    anvisa_mora: bool,
    agencia_estrangeira: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Orientação para falta no SUS, Ouvidoria 136, Defensoria e STF (Temas 6/500/1234)."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "situacao_medicamento": situacao,
        "componente_incorporado": componente,
        "custo_anual_estimado_pmvg": _parse_decimal(custo_anual, label="--custo-anual"),
        "medicamento_oncologico": oncologico,
        "urgencia_risco_vida_ou_agravamento": urgencia,
        "possui_negativa_ou_protocolo_administrativo": negativa,
        "ja_registrou_ouvidoria_136": ouvidoria_136,
        "dias_sem_fornecimento": dias_falta,
        "renda_familiar_mensal": _parse_decimal(renda_familiar, label="--renda-familiar"),
        "ilegalidade_ou_mora_conitec": conitec_mora,
        "sem_substituto_no_sus": sem_substituto,
        "evidencia_cientifica_alto_nivel": evidencia,
        "laudo_imprescindibilidade_clinica": laudo,
        "incapacidade_financeira_paciente": incapacidade_financeira,
        "mora_anvisa_ou_doenca_rara_sem_substituto": anvisa_mora,
        "registro_agencia_estrangeira_renomada": agencia_estrangeira,
    }
    model = _load_or_build_model(input_json, FaltaSusInput, payload)
    try:
        res = run_falta_sus(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("Falta de Medicamento no SUS / Defensoria / STF", res, as_json=as_json)


@saude_group.command("anvisa-genericos")
@click.option("--consulta", required=True, help="Princípio ativo ou nome comercial (sem PII).")
@click.option(
    "--somente-genericos",
    is_flag=True,
    default=False,
    help="Lista apenas genéricos registrados (oculta similares).",
)
@click.option("--limite", type=int, default=15, show_default=True)
@click.option(
    "--db",
    "db_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Caminho explícito do `saude.sqlite` local.",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_anvisa_genericos_cmd(
    consulta: str,
    somente_genericos: bool,
    limite: int,
    db_path: Path | None,
    as_json: bool,
) -> None:
    """Consulta equivalentes genéricos e similares no catálogo offline ANVISA."""
    model = _load_or_build_model(
        None,
        AnvisaGenericosInput,
        {
            "consulta": consulta,
            "somente_genericos": somente_genericos,
            "limite": limite,
        },
    )
    try:
        res = query_anvisa_genericos(model, db_path=db_path)
    except (SaudeCatalogUnavailableError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    click.echo(f"ANVISA Genéricos ({res.fuzzy_engine}) | Consulta: {res.consulta_normalizada}")
    click.echo(res.resumo)
    for item in res.equivalentes_genericos:
        click.echo(
            f"  [GENÉRICO] {item.nome_produto} ({item.principio_ativo}) | "
            f"Reg: {item.numero_registro}"
        )
    click.echo("-" * 78)
    click.echo(res.aviso_legal)


@saude_group.command("cnes-unidades")
@click.option("--uf", default=None, help="Sigla UF (ex.: SP).")
@click.option("--ibge", "codigo_ibge", default=None, help="Código IBGE municipal (6 ou 7 dígitos).")
@click.option("--lat", "latitude", type=float, default=None, help="Latitude aproximada.")
@click.option("--lon", "longitude", type=float, default=None, help="Longitude aproximada.")
@click.option("--raio-km", type=float, default=10.0, show_default=True)
@click.option(
    "--categoria",
    type=click.Choice(
        [
            "todas",
            "ubs",
            "upa",
            "caps",
            "farmacia_sus",
            "hospital",
            "pronto_socorro",
            "policlinica",
            "unidade_mista",
        ]
    ),
    default="todas",
    show_default=True,
)
@click.option("--limite", type=int, default=10, show_default=True)
@click.option(
    "--db",
    "db_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Caminho explícito do `saude.sqlite` local.",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def saude_cnes_unidades_cmd(
    uf: str | None,
    codigo_ibge: str | None,
    latitude: float | None,
    longitude: float | None,
    raio_km: float,
    categoria: str,
    limite: int,
    db_path: Path | None,
    as_json: bool,
) -> None:
    """Localiza UBS, UPA, CAPS e Farmácias SUS no catálogo offline CNES."""
    model = _load_or_build_model(
        None,
        CnesUnidadesInput,
        {
            "uf": uf,
            "codigo_ibge": codigo_ibge,
            "latitude": latitude,
            "longitude": longitude,
            "raio_km": raio_km,
            "categoria": categoria,
            "limite": limite,
        },
    )
    try:
        res = query_cnes_unidades(model, db_path=db_path)
    except (SaudeCatalogUnavailableError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return

    click.echo(f"CNES SUS | Categoria: {res.categoria_filtrada}")
    click.echo(res.resumo)
    for unit in res.unidades:
        dist_txt = f" ({unit.distancia_km} km)" if unit.distancia_km is not None else ""
        click.echo(
            f"  [{unit.categoria.upper()}] {unit.nome_fantasia} — "
            f"{unit.municipio or unit.codigo_ibge}/{unit.uf}{dist_txt}"
        )
    click.echo("-" * 78)
    click.echo(res.aviso_legal)


__all__ = ["saude_group"]
