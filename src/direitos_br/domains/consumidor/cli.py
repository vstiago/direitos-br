"""Subgrupo CLI Click do domínio `consumidor` (CDC, ANAC, ANEEL, ANATEL e ANS)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal, cast

import click
from pydantic import BaseModel, ValidationError

from direitos_br.domains.consumidor.catalog import (
    AneelCatalogUnavailableError,
    AneelDistribuidoraTarifa,
    find_distribuidora_by_cnpj,
    find_distribuidora_by_sigla,
    get_aneel_catalog_status,
    list_distribuidoras_by_uf,
)
from direitos_br.domains.consumidor.engine import (
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_aneel_tarifa_branca,
    run_ans_plano_saude,
    run_cdc,
)
from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelEnergiaInput,
    AneelTarifaBrancaInput,
    AnsPlanoSaudeInput,
    CdcInput,
    ProdistCompensacaoInput,
    ProdistEventoInput,
)
from direitos_br.domains.consumidor.params import (
    list_consumidor_parameter_versions,
    load_consumidor_params,
)


def _lookup_distribuidora(
    identifier: str,
    *,
    data_dir: Path | None = None,
) -> AneelDistribuidoraTarifa:
    cleaned = identifier.strip()
    digits = "".join(ch for ch in cleaned if ch.isdigit())
    try:
        dist = (
            find_distribuidora_by_cnpj(cleaned, data_dir=data_dir)
            if len(digits) in {11, 14}
            else find_distribuidora_by_sigla(cleaned, data_dir=data_dir)
        )
    except (AneelCatalogUnavailableError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    if dist is None:
        raise click.ClickException(
            f"Distribuidora '{identifier}' não encontrada no catálogo offline ANEEL."
        )
    return dist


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


def _render_consumidor_text(title: str, result: BaseModel) -> str:
    data = result.model_dump(mode="json")
    lines = [
        f"{title} | Versão: {data['versao_parametros']} | Status: {str(data['status']).upper()}",
        str(data["resumo"]),
        "-" * 78,
    ]
    direitos = cast(list[str], data.get("direitos_aplicaveis", []))
    if direitos:
        lines.append("Direitos aplicáveis:")
        for item in direitos:
            lines.append(f"  - {item}")
    prazos = cast(list[dict[str, Any]], data.get("prazos", []))
    if prazos:
        lines.append("Prazos:")
        for p in prazos:
            lines.append(
                f"  - {p['descricao']}: {p['prazo_quantidade']} {p['unidade']} ({p['base_legal']})"
            )
    jec = cast(dict[str, Any], data["juizado_especial"])
    lines.append(f"JEC / Via sugerida: {jec['resumo']}")
    passos = cast(list[dict[str, Any]], data.get("passos_acao", []))
    if passos:
        lines.append("Checklist de ação:")
        for st in passos:
            lines.append(f"  {st['ordem']}. [{st['canal']}] {st['acao']}")
    ressalvas = cast(list[str], data.get("ressalvas", []))
    if ressalvas:
        lines.append("Ressalvas:")
        for note in ressalvas:
            lines.append(f"  * {note}")
    lines.append("-" * 78)
    lines.append(str(data["aviso_legal"]))
    return "\n".join(lines)


def _emit_result(title: str, result: BaseModel, *, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(_render_consumidor_text(title, result))


@click.group("consumidor")
def consumidor_group() -> None:
    """Direitos do Consumidor (CDC, ANAC Res. 400, ANEEL REN 1.000, ANATEL RGC e ANS)."""


@consumidor_group.command("params")
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def consumidor_params_cmd(reference_date_str: str | None, as_json: bool) -> None:
    """Lista tabelas normativas vigentes e histórico do domínio `consumidor`."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_consumidor_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    versions = list_consumidor_parameter_versions()
    if as_json:
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in versions],
        }
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    click.echo(f"Consumidor vigente: {active.meta.version} (ANAC: {active.anac.versao_regras})")
    for ver in versions:
        flag = " [provisória]" if ver.provisional else ""
        click.echo(f"  - {ver.version} (desde {ver.effective_from.isoformat()}){flag}")


@consumidor_group.command("cdc")
@click.option(
    "--tipo-caso",
    type=click.Choice(["arrependimento", "vicio_produto", "vicio_servico", "cobranca_indevida"]),
    default="arrependimento",
    show_default=True,
)
@click.option("--compra-fora-estabelecimento", is_flag=True, default=False)
@click.option("--dias-desde-recebimento", type=int, default=0, show_default=True)
@click.option("--bem-duravel/--nao-duravel", default=True, show_default=True)
@click.option("--vicio-oculto", is_flag=True, default=False)
@click.option("--dias-desde-constatacao", type=int, default=0, show_default=True)
@click.option("--garantia-contratual", type=int, default=0, show_default=True)
@click.option("--produto-essencial", is_flag=True, default=False)
@click.option("--dias-em-reparo", type=int, default=0, show_default=True)
@click.option("--valor-pago", default="0.00", show_default=True)
@click.option("--valor-frete", default="0.00", show_default=True)
@click.option("--valor-cobrado-indevidamente", default="0.00", show_default=True)
@click.option("--ja-pagou", is_flag=True, default=False)
@click.option("--engano-justificavel", is_flag=True, default=False)
@click.option("--servico-nao-solicitado", is_flag=True, default=False)
@click.option(
    "--input-json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_cdc_cmd(
    tipo_caso: str,
    compra_fora_estabelecimento: bool,
    dias_desde_recebimento: int,
    bem_duravel: bool,
    vicio_oculto: bool,
    dias_desde_constatacao: int,
    garantia_contratual: int,
    produto_essencial: bool,
    dias_em_reparo: int,
    valor_pago: str,
    valor_frete: str,
    valor_cobrado_indevidamente: str,
    ja_pagou: bool,
    engano_justificavel: bool,
    servico_nao_solicitado: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia direitos do Código de Defesa do Consumidor (arts. 18, 20, 26, 42 e 49)."""
    ref_date = _parse_optional_date(reference_date_str)
    model = _load_or_build_model(
        input_json,
        CdcInput,
        {
            "tipo_caso": cast(
                Literal["arrependimento", "vicio_produto", "vicio_servico", "cobranca_indevida"],
                tipo_caso,
            ),
            "compra_fora_estabelecimento": compra_fora_estabelecimento,
            "dias_desde_recebimento_ou_assinatura": dias_desde_recebimento,
            "bem_duravel": bem_duravel,
            "vicio_oculto": vicio_oculto,
            "dias_desde_constatacao_vicio": dias_desde_constatacao,
            "garantia_contratual_dias": garantia_contratual,
            "produto_essencial": produto_essencial,
            "dias_em_reparo": dias_em_reparo,
            "valor_pago": _parse_decimal(valor_pago, label="valor-pago"),
            "valor_frete": _parse_decimal(valor_frete, label="valor-frete"),
            "valor_cobrado_indevidamente": _parse_decimal(
                valor_cobrado_indevidamente,
                label="valor-cobrado-indevidamente",
            ),
            "ja_pagou_cobranca_indevida": ja_pagou,
            "engano_justificavel": engano_justificavel,
            "servico_nao_solicitado": servico_nao_solicitado,
        },
    )
    try:
        res = run_cdc(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("CDC — Defesa do Consumidor", res, as_json=as_json)


@consumidor_group.command("anac")
@click.option(
    "--tipo-ocorrencia",
    type=click.Choice(
        [
            "atraso",
            "cancelamento",
            "pretericao",
            "alteracao_programada",
            "desistencia_24h",
            "bagagem_extraviada",
            "bagagem_avariada",
        ]
    ),
    default="atraso",
    show_default=True,
)
@click.option(
    "--tipo-voo",
    type=click.Choice(["domestico", "internacional"]),
    default="domestico",
    show_default=True,
)
@click.option("--horas-espera", default="0.0", show_default=True)
@click.option("--necessita-pernoite", is_flag=True, default=False)
@click.option("--no-domicilio", is_flag=True, default=False)
@click.option("--forca-maior", is_flag=True, default=False)
@click.option("--fechamento-fronteira", is_flag=True, default=False)
@click.option("--valor-passagem", default="0.00", show_default=True)
@click.option("--cotacao-des", default=None)
@click.option("--dias-antecedencia-compra", type=int, default=0, show_default=True)
@click.option("--horas-desde-compra", default="0.0", show_default=True)
@click.option("--horas-aviso-previo", default="72.0", show_default=True)
@click.option("--minutos-alteracao", type=int, default=0, show_default=True)
@click.option("--dias-bagagem-extraviada", type=int, default=0, show_default=True)
@click.option("--dias-desde-recebimento-bagagem", type=int, default=0, show_default=True)
@click.option("--despesas-emergenciais-bagagem", default="0.00", show_default=True)
@click.option("--declaracao-especial-valor", is_flag=True, default=False)
@click.option(
    "--input-json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_anac_cmd(
    tipo_ocorrencia: str,
    tipo_voo: str,
    horas_espera: str,
    necessita_pernoite: bool,
    no_domicilio: bool,
    forca_maior: bool,
    fechamento_fronteira: bool,
    valor_passagem: str,
    cotacao_des: str | None,
    dias_antecedencia_compra: int,
    horas_desde_compra: str,
    horas_aviso_previo: str,
    minutos_alteracao: int,
    dias_bagagem_extraviada: int,
    dias_desde_recebimento_bagagem: int,
    despesas_emergenciais_bagagem: str,
    declaracao_especial_valor: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia direitos do passageiro aéreo (Resolução ANAC nº 400/2016 e 813/2026)."""
    ref_date = _parse_optional_date(reference_date_str)
    des_dec = _parse_decimal(cotacao_des, label="cotacao-des") if cotacao_des is not None else None
    model = _load_or_build_model(
        input_json,
        AnacVooInput,
        {
            "tipo_ocorrencia": tipo_ocorrencia,
            "tipo_voo": tipo_voo,
            "horas_espera": _parse_decimal(horas_espera, label="horas-espera"),
            "necessita_pernoite": necessita_pernoite,
            "no_domicilio": no_domicilio,
            "forca_maior_ou_clima": forca_maior,
            "fechamento_fronteira_aeroporto": fechamento_fronteira,
            "valor_passagem": _parse_decimal(valor_passagem, label="valor-passagem"),
            "cotacao_des_brl": des_dec,
            "dias_antecedencia_compra": dias_antecedencia_compra,
            "horas_desde_compra": _parse_decimal(horas_desde_compra, label="horas-desde-compra"),
            "horas_aviso_previo_alteracao": _parse_decimal(
                horas_aviso_previo,
                label="horas-aviso-previo",
            ),
            "minutos_alteracao_horario": minutos_alteracao,
            "dias_bagagem_extraviada": dias_bagagem_extraviada,
            "dias_desde_recebimento_bagagem": dias_desde_recebimento_bagagem,
            "despesas_emergenciais_bagagem": _parse_decimal(
                despesas_emergenciais_bagagem,
                label="despesas-emergenciais-bagagem",
            ),
            "fez_declaracao_especial_valor": declaracao_especial_valor,
        },
    )
    try:
        res = run_anac_voo(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("ANAC Res. 400 — Passageiro Aéreo", res, as_json=as_json)


@consumidor_group.command("aneel")
@click.option(
    "--tipo-ocorrencia",
    type=click.Choice(
        [
            "dano_eletrico_pid",
            "interrupcao_continuidade",
            "corte_indevido",
            "religacao_atrasada",
        ]
    ),
    default="dano_eletrico_pid",
    show_default=True,
)
@click.option("--zona", type=click.Choice(["urbana", "rural"]), default="urbana", show_default=True)
@click.option("--dias-desde-dano", type=int, default=0, show_default=True)
@click.option("--refrigeracao", is_flag=True, default=False)
@click.option("--valor-dano", default="0.00", show_default=True)
@click.option("--horas-sem-energia", default="0.0", show_default=True)
@click.option("--origem-externa", is_flag=True, default=False)
@click.option("--violou-dic-fic-dmic", is_flag=True, default=False)
@click.option("--horas-religacao", default="0.0", show_default=True)
@click.option("--dic", default=None, help="DIC apurado (horas) para PRODIST Mód. 8.")
@click.option("--dic-limite", default=None, help="Limite DICp (horas).")
@click.option("--fic", type=int, default=None, help="FIC apurado (interrupções).")
@click.option("--fic-limite", type=int, default=None, help="Limite FICp (interrupções).")
@click.option("--dmic", default=None, help="DMIC apurado (horas).")
@click.option("--dmic-limite", default=None, help="Limite DMICp (horas).")
@click.option("--dicri", default=None, help="Duração em dia crítico DICRI (horas).")
@click.option("--dicri-limite", default=None, help="Limite DICRI (horas).")
@click.option("--dise", default=None, help="Duração em situação de emergência DISE (horas).")
@click.option("--dise-limite", default=None, help="Reservado para documentação de limite DISE.")
@click.option(
    "--janela",
    type=click.Choice(["mensal", "trimestral", "anual"]),
    default="mensal",
    show_default=True,
)
@click.option(
    "--tensao",
    type=click.Choice(["bt", "mt", "at"]),
    default="bt",
    show_default=True,
)
@click.option("--eusdb", default=None, help="EUSDBmédio direto em R$.")
@click.option("--consumo-kwh", default=None, help="Consumo médio mensal (kWh).")
@click.option("--distribuidora", default=None, help="Sigla ou CNPJ da distribuidora (offline).")
@click.option("--ja-compensado", default="0.00", show_default=True)
@click.option("--data-evento", default=None, help="Data do evento DICRI/DISE (YYYY-MM-DD).")
@click.option(
    "--data-dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório opcional do catálogo offline ANEEL.",
)
@click.option(
    "--input-json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_aneel_cmd(
    tipo_ocorrencia: str,
    zona: str,
    dias_desde_dano: int,
    refrigeracao: bool,
    valor_dano: str,
    horas_sem_energia: str,
    origem_externa: bool,
    violou_dic_fic_dmic: bool,
    horas_religacao: str,
    dic: str | None,
    dic_limite: str | None,
    fic: int | None,
    fic_limite: int | None,
    dmic: str | None,
    dmic_limite: str | None,
    dicri: str | None,
    dicri_limite: str | None,
    dise: str | None,
    dise_limite: str | None,
    janela: str,
    tensao: str,
    eusdb: str | None,
    consumo_kwh: str | None,
    distribuidora: str | None,
    ja_compensado: str,
    data_evento: str | None,
    data_dir: Path | None,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia direitos em energia elétrica (ANEEL REN nº 1.000/2021 e PRODIST Mód. 8)."""
    ref_date = _parse_optional_date(reference_date_str)
    ev_date = _parse_optional_date(data_evento)

    if dise_limite is not None:
        click.echo(
            "Aviso: `--dise-limite` é informativo e ignorado no cálculo (DISE usa o "
            "gatilho regulamentar urbano/rural).",
            err=True,
        )

    bt_fallback_note: str | None = None
    compensacao_prodist: ProdistCompensacaoInput | None = None
    has_prodist = any(
        x is not None
        for x in (dic, dic_limite, fic, fic_limite, dmic, dmic_limite, dicri, dise, eusdb)
    ) or (distribuidora is not None and tipo_ocorrencia == "interrupcao_continuidade")
    if input_json is None and has_prodist:
        resolved_eusdb = _parse_decimal(eusdb, label="eusdb") if eusdb is not None else None
        resolved_consumo = (
            _parse_decimal(consumo_kwh, label="consumo-kwh") if consumo_kwh is not None else None
        )
        tusd_fio_b_kwh: Decimal | None = None
        if resolved_eusdb is None and distribuidora is not None:
            if tensao != "bt":
                raise click.ClickException(
                    f"Fallback `--distribuidora` usa TUSD_FioB B1 (Baixa Tensão) e não se aplica "
                    f"a `--tensao {tensao}`. Informe `--eusdb` diretamente da fatura."
                )
            if resolved_consumo is None:
                raise click.ClickException(
                    "Informe `--consumo-kwh` junto com `--distribuidora` para estimar EUSDBmédio."
                )
            dist = _lookup_distribuidora(distribuidora, data_dir=data_dir)
            if dist.b1 is None or dist.b1.fio_b_kwh is None:
                raise click.ClickException(
                    f"Distribuidora '{dist.sigla}' sem TUSD Fio B B1 no catálogo offline."
                )
            tusd_fio_b_kwh = dist.b1.fio_b_kwh
            bt_fallback_note = (
                f"EUSDBmédio estimado via TUSD_FioB B1 homologada de '{dist.sigla}' "
                "(sem tributos, licença ODbL — não substitui o valor da fatura)."
            )
            click.echo(f"Aviso: {bt_fallback_note}", err=True)

        eventos: list[ProdistEventoInput] = []
        if dicri is not None:
            eventos.append(
                ProdistEventoInput(
                    duracao_horas=_parse_decimal(dicri, label="dicri"),
                    dicri_limite_horas=(
                        _parse_decimal(dicri_limite, label="dicri-limite")
                        if dicri_limite is not None
                        else None
                    ),
                    dia_critico=True,
                    data_evento=ev_date,
                )
            )
        if dise is not None:
            eventos.append(
                ProdistEventoInput(
                    duracao_horas=_parse_decimal(dise, label="dise"),
                    situacao_emergencia=True,
                    data_evento=ev_date,
                )
            )
        compensacao_prodist = ProdistCompensacaoInput(
            grupo_tensao=cast(Literal["bt", "mt", "at"], tensao),
            janela=cast(Literal["mensal", "trimestral", "anual"], janela),
            dic_apurado_horas=(
                _parse_decimal(dic, label="dic") if dic is not None else Decimal("0.0")
            ),
            dic_limite_horas=(
                _parse_decimal(dic_limite, label="dic-limite") if dic_limite is not None else None
            ),
            fic_apurado=fic,
            fic_limite=fic_limite,
            dmic_apurado_horas=(
                _parse_decimal(dmic, label="dmic") if dmic is not None else Decimal("0.0")
            ),
            dmic_limite_horas=(
                _parse_decimal(dmic_limite, label="dmic-limite")
                if dmic_limite is not None
                else None
            ),
            ja_compensado_na_janela_brl=_parse_decimal(ja_compensado, label="ja-compensado"),
            eusdb_medio_brl=resolved_eusdb,
            consumo_medio_kwh=resolved_consumo if resolved_eusdb is None else None,
            tusd_fio_b_kwh=tusd_fio_b_kwh,
            eventos=eventos,
        )

    model = _load_or_build_model(
        input_json,
        AneelEnergiaInput,
        {
            "tipo_ocorrencia": tipo_ocorrencia,
            "zona": zona,
            "dias_desde_dano": dias_desde_dano,
            "equipamento_refrigeracao_ou_medicamento": refrigeracao,
            "valor_estimado_dano": _parse_decimal(valor_dano, label="valor-dano"),
            "horas_sem_energia": _parse_decimal(horas_sem_energia, label="horas-sem-energia"),
            "origem_externa_distribuicao": origem_externa,
            "violou_limite_dic_fic_dmic": violou_dic_fic_dmic,
            "horas_desde_pedido_religacao": _parse_decimal(
                horas_religacao,
                label="horas-religacao",
            ),
            "compensacao_prodist": compensacao_prodist,
        },
    )
    try:
        res = run_aneel_energia(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    if bt_fallback_note is not None:
        res = res.model_copy(update={"ressalvas": [*res.ressalvas, bt_fallback_note]})
    _emit_result("ANEEL REN 1.000 — Energia Elétrica", res, as_json=as_json)


@consumidor_group.command("aneel-tarifa-branca")
@click.option("--consumo-kwh", required=True, help="Consumo médio mensal (kWh).")
@click.option(
    "--ligacao",
    type=click.Choice(["monofasico", "bifasico", "trifasico"]),
    default="monofasico",
    show_default=True,
)
@click.option("--distribuidora", default=None, help="Sigla ou CNPJ da distribuidora (offline).")
@click.option("--tarifa-conv", default=None, help="Tarifa Convencional TUSD+TE (R$/kWh).")
@click.option("--tarifa-ponta", default=None, help="Tarifa Branca Ponta (R$/kWh).")
@click.option("--tarifa-inter", default=None, help="Tarifa Branca Intermediário (R$/kWh).")
@click.option("--tarifa-fp", default=None, help="Tarifa Branca Fora Ponta (R$/kWh).")
@click.option("--ponta-pct", default=None, help="Percentual opcional na Ponta (0-100).")
@click.option("--inter-pct", default=None, help="Percentual opcional no Intermediário (0-100).")
@click.option("--icms", default=None, help="Alíquota ICMS decimal (ex.: 0.18).")
@click.option("--piscofins", default=None, help="Alíquota PIS/COFINS decimal (ex.: 0.05).")
@click.option("--cosip", default="0.00", show_default=True, help="COSIP fixa mensal (R$).")
@click.option("--gd", is_flag=True, default=False, help="Possui geração distribuída (SCEE).")
@click.option("--tsee", is_flag=True, default=False, help="Elegível TSEE / Desconto Social.")
@click.option(
    "--data-dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório opcional do catálogo offline ANEEL.",
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_aneel_tarifa_branca_cmd(
    consumo_kwh: str,
    ligacao: str,
    distribuidora: str | None,
    tarifa_conv: str | None,
    tarifa_ponta: str | None,
    tarifa_inter: str | None,
    tarifa_fp: str | None,
    ponta_pct: str | None,
    inter_pct: str | None,
    icms: str | None,
    piscofins: str | None,
    cosip: str,
    gd: bool,
    tsee: bool,
    data_dir: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simulador conservador de Tarifa Branca e aviso Tarifa Hora Certa (CP 46/2025)."""
    ref_date = _parse_optional_date(reference_date_str)
    conv_v = _parse_decimal(tarifa_conv, label="tarifa-conv") if tarifa_conv else None
    ponta_v = _parse_decimal(tarifa_ponta, label="tarifa-ponta") if tarifa_ponta else None
    inter_v = _parse_decimal(tarifa_inter, label="tarifa-inter") if tarifa_inter else None
    fp_v = _parse_decimal(tarifa_fp, label="tarifa-fp") if tarifa_fp else None

    if distribuidora is not None and any(v is None for v in (conv_v, ponta_v, inter_v, fp_v)):
        dist = _lookup_distribuidora(distribuidora, data_dir=data_dir)
        b1 = dist.b1
        branca = b1.branca if b1 is not None else None
        if conv_v is None and b1 is not None and b1.conv is not None:
            conv_v = b1.conv.total_kwh
        if ponta_v is None and branca is not None and branca.p is not None:
            ponta_v = branca.p.total_kwh
        if inter_v is None and branca is not None and branca.i is not None:
            inter_v = branca.i.total_kwh
        if fp_v is None and branca is not None and branca.fp is not None:
            fp_v = branca.fp.total_kwh

    if conv_v is None or ponta_v is None or inter_v is None or fp_v is None:
        raise click.ClickException(
            "Informe `--tarifa-conv`, `--tarifa-ponta`, `--tarifa-inter` e `--tarifa-fp` "
            "ou use `--distribuidora` com catálogo offline disponível."
        )

    try:
        model = AneelTarifaBrancaInput(
            consumo_mensal_kwh=_parse_decimal(consumo_kwh, label="consumo-kwh"),
            tipo_ligacao=cast(Literal["monofasico", "bifasico", "trifasico"], ligacao),
            tarifa_convencional_kwh=conv_v,
            tarifa_ponta_kwh=ponta_v,
            tarifa_intermediario_kwh=inter_v,
            tarifa_fora_ponta_kwh=fp_v,
            pct_ponta_informado=_parse_decimal(ponta_pct, label="ponta-pct") if ponta_pct else None,
            pct_inter_informado=_parse_decimal(inter_pct, label="inter-pct") if inter_pct else None,
            icms_aliquota=_parse_decimal(icms, label="icms") if icms is not None else None,
            piscofins_aliquota=(
                _parse_decimal(piscofins, label="piscofins") if piscofins is not None else None
            ),
            cosip_fixa_brl=_parse_decimal(cosip, label="cosip"),
            possui_geracao_distribuida=gd,
            elegivel_tsee_ou_desconto_social=tsee,
        )
        res = run_aneel_tarifa_branca(model, reference_date=ref_date)
    except (ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return
    click.echo("ANEEL — Simulador Conservador de Tarifa Branca")
    click.echo(
        "  Atenção: sem curva horária real de consumo, a Tarifa Branca pode encarecer a fatura."
    )
    if distribuidora is not None:
        click.echo(
            f"  Origem tarifas: catálogo offline ANEEL '{distribuidora}' "
            "(valores homologados sem tributos, licença ODbL)."
        )
    click.echo(f"  Recomendação: {res.recomendacao}")
    click.echo(f"  Resumo: {res.resumo}")
    if res.pct_ponta_equilibrio_max is not None:
        click.echo(f"  Break-even ponta máx.: {res.pct_ponta_equilibrio_max}%")
    if res.cenarios:
        click.echo("  Cenários simulados:")
        for c in res.cenarios:
            flag = "vantajosa" if c.vantajosa else "não vantajosa"
            click.echo(
                f"    - {c.nome}: Branca R$ {c.valor_branca_brl} vs. Conv. "
                f"R$ {c.valor_convencional_brl} (dif. R$ {c.diferenca_brl} — {flag})"
            )
    if res.aviso_hora_certa:
        click.echo(f"  Hora Certa: {res.aviso_hora_certa}")
    if res.aviso_geracao_distribuida:
        click.echo(f"  GD/SCEE: {res.aviso_geracao_distribuida}")
    if res.ressalvas:
        click.echo("  Ressalvas:")
        for item in res.ressalvas:
            click.echo(f"    - {item}")


@consumidor_group.command("aneel-tarifas")
@click.option("--uf", default=None, help="Filtra distribuidoras por UF (ex.: SP).")
@click.option("--sigla", default=None, help="Busca distribuidora por sigla normalizada.")
@click.option("--cnpj", default=None, help="Busca distribuidora por CNPJ (14 dígitos).")
@click.option(
    "--data-dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório opcional do catálogo offline ANEEL.",
)
@click.option("--json", "as_json", is_flag=True)
def consumidor_aneel_tarifas_cmd(
    uf: str | None,
    sigla: str | None,
    cnpj: str | None,
    data_dir: Path | None,
    as_json: bool,
) -> None:
    """Consulta o catálogo offline verificado de tarifas ANEEL (ODbL)."""
    if not uf and not sigla and not cnpj:
        raise click.ClickException("Informe ao menos `--uf`, `--sigla` ou `--cnpj`.")
    try:
        items: list[AneelDistribuidoraTarifa]
        if cnpj:
            found = find_distribuidora_by_cnpj(cnpj, data_dir=data_dir)
            items = [found] if found is not None else []
        elif sigla:
            found = find_distribuidora_by_sigla(sigla, data_dir=data_dir)
            items = [found] if found is not None else []
        else:
            assert uf is not None
            items = list_distribuidoras_by_uf(uf, data_dir=data_dir)
        st = get_aneel_catalog_status(data_dir=data_dir)
    except (AneelCatalogUnavailableError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc

    nota_tributos = "Valores homologados sem tributos (ICMS, PIS/COFINS e COSIP)."
    nota_a4 = (
        "No Grupo A4 do snapshot v1, a4.*.fio_b == 0 em energia (R$/kWh), pois TUSD_FioB "
        "no Grupo A4 incide sobre demanda (R$/kW); a4.*.cde > 0 em energia."
    )
    if as_json:
        click.echo(
            json.dumps(
                {
                    "total": len(items),
                    "license": st.license or "ODbL",
                    "snapshot_tag": st.snapshot_tag,
                    "as_of": st.as_of,
                    "nota_tributos": nota_tributos,
                    "nota_a4": nota_a4,
                    "distribuidoras": [d.model_dump(mode="json") for d in items],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if not items:
        click.echo("Nenhuma distribuidora encontrada para o filtro informado.")
        return
    click.echo(
        f"Catálogo ANEEL ({st.license or 'ODbL'}, {st.snapshot_tag}, as_of={st.as_of}) — "
        f"{len(items)} distribuidora(s):"
    )
    click.echo(f"  Nota: {nota_tributos}")
    click.echo(f"  Nota A4: {nota_a4}")
    for dist in items:
        b1_str = (
            f"B1={dist.b1.conv.total_kwh}/kWh"
            if dist.b1 is not None and dist.b1.conv is not None
            else "B1=N/A"
        )
        fio_b_str = (
            f"FioB={dist.b1.fio_b_kwh}/kWh"
            if dist.b1 is not None and dist.b1.fio_b_kwh is not None
            else "FioB=N/A"
        )
        if dist.ponta:
            ia = (
                f"{dist.ponta.inter_antes_min}m"
                if dist.ponta.inter_antes_min is not None
                else "não confirmado"
            )
            idp = (
                f"{dist.ponta.inter_depois_min}m"
                if dist.ponta.inter_depois_min is not None
                else "não confirmado"
            )
            ponta_str = (
                f"ponta={dist.ponta.ini}-{dist.ponta.fim} (interm. antes={ia}, depois={idp})"
            )
        else:
            ponta_str = "ponta=não confirmado"
        click.echo(
            f"  - {dist.sigla} ({','.join(dist.ufs) or 'N/A'}) | {b1_str} | "
            f"{fio_b_str} | {ponta_str}"
        )


@consumidor_group.command("anatel")
@click.option(
    "--tipo-ocorrencia",
    type=click.Choice(
        [
            "contestacao_fatura",
            "cancelamento",
            "interrupcao_servico",
            "suspensao_indevida",
        ]
    ),
    default="contestacao_fatura",
    show_default=True,
)
@click.option(
    "--servico",
    type=click.Choice(
        ["banda_larga", "telefonia_movel", "telefonia_fixa", "tv_assinatura", "combo"]
    ),
    default="banda_larga",
    show_default=True,
)
@click.option("--dias-desde-cobranca", type=int, default=0, show_default=True)
@click.option("--valor-contestado", default="0.00", show_default=True)
@click.option("--ja-pagou", is_flag=True, default=False)
@click.option("--dias-sem-resposta", type=int, default=0, show_default=True)
@click.option("--engano-justificavel", is_flag=True, default=False)
@click.option(
    "--canal-cancelamento",
    type=click.Choice(["com_atendente", "sem_atendente_digital"]),
    default="sem_atendente_digital",
    show_default=True,
)
@click.option("--em-fidelidade", is_flag=True, default=False)
@click.option("--meses-fidelidade-total", type=int, default=12, show_default=True)
@click.option("--meses-restantes", type=int, default=0, show_default=True)
@click.option("--multa-integral", default="0.00", show_default=True)
@click.option("--descumprimento-operadora", is_flag=True, default=False)
@click.option("--horas-sem-servico", default="0.0", show_default=True)
@click.option("--valor-mensal", default="0.00", show_default=True)
@click.option("--recebeu-aviso-15d", is_flag=True, default=False)
@click.option("--havia-contestacao-aberta", is_flag=True, default=False)
@click.option(
    "--input-json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_anatel_cmd(
    tipo_ocorrencia: str,
    servico: str,
    dias_desde_cobranca: int,
    valor_contestado: str,
    ja_pagou: bool,
    dias_sem_resposta: int,
    engano_justificavel: bool,
    canal_cancelamento: str,
    em_fidelidade: bool,
    meses_fidelidade_total: int,
    meses_restantes: int,
    multa_integral: str,
    descumprimento_operadora: bool,
    horas_sem_servico: str,
    valor_mensal: str,
    recebeu_aviso_15d: bool,
    havia_contestacao_aberta: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia direitos em telecomunicações (Novo RGC Anatel Res. 765/2023)."""
    ref_date = _parse_optional_date(reference_date_str)
    model = _load_or_build_model(
        input_json,
        AnatelTelecomInput,
        {
            "tipo_ocorrencia": tipo_ocorrencia,
            "servico": servico,
            "dias_desde_cobranca": dias_desde_cobranca,
            "valor_contestado": _parse_decimal(valor_contestado, label="valor-contestado"),
            "ja_pagou_valor_contestado": ja_pagou,
            "dias_sem_resposta_contestacao": dias_sem_resposta,
            "engano_justificavel": engano_justificavel,
            "canal_cancelamento": canal_cancelamento,
            "em_fidelidade": em_fidelidade,
            "meses_fidelidade_total": meses_fidelidade_total,
            "meses_restantes_fidelidade": meses_restantes,
            "valor_multa_fidelidade_integral": _parse_decimal(
                multa_integral,
                label="multa-integral",
            ),
            "descumprimento_operadora_ou_aumento_indevido": descumprimento_operadora,
            "horas_sem_servico": _parse_decimal(horas_sem_servico, label="horas-sem-servico"),
            "valor_mensal_plano": _parse_decimal(valor_mensal, label="valor-mensal"),
            "recebeu_aviso_previo_15d": recebeu_aviso_15d,
            "havia_contestacao_aberta": havia_contestacao_aberta,
        },
    )
    try:
        res = run_anatel_telecom(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("ANATEL Novo RGC — Telecomunicações", res, as_json=as_json)


@consumidor_group.command("ans")
@click.option(
    "--tipo-demanda",
    type=click.Choice(
        [
            "prazo_atendimento",
            "negativa_cobertura_rol",
            "negativa_fora_do_rol",
            "atraso_autorizacao_ou_reembolso",
        ]
    ),
    default="prazo_atendimento",
    show_default=True,
)
@click.option(
    "--categoria",
    type=click.Choice(
        [
            "urgencia_emergencia",
            "laboratorio_analises_clinicas",
            "consulta_basica",
            "consulta_odontologica",
            "terapias_multidisciplinares",
            "exames_diagnostico_terapia_ambulatorial",
            "hospital_dia",
            "consulta_especialidade",
            "procedimento_alta_complexidade",
            "internacao_eletiva",
        ]
    ),
    default="consulta_especialidade",
    show_default=True,
)
@click.option("--dias-espera", type=int, default=0, show_default=True)
@click.option("--dias-sem-resposta", type=int, default=0, show_default=True)
@click.option("--carencia-cumprida/--sem-carencia", default=True, show_default=True)
@click.option(
    "--segmentacao-compativel/--segmentacao-incompativel",
    default=True,
    show_default=True,
)
@click.option("--valor", default="0.00", show_default=True)
@click.option("--prescricao/--sem-prescricao", default=True, show_default=True)
@click.option("--sem-negativa-ans/--com-negativa-ans", default=True, show_default=True)
@click.option("--sem-alternativa-rol/--com-alternativa-rol", default=True, show_default=True)
@click.option("--evidencia-cientifica/--sem-evidencia-cientifica", default=True, show_default=True)
@click.option("--registro-anvisa/--sem-registro-anvisa", default=True, show_default=True)
@click.option("--pedido-previo/--sem-pedido-previo", default=True, show_default=True)
@click.option(
    "--input-json",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
)
@click.option("--date", "reference_date_str", default=None)
@click.option("--json", "as_json", is_flag=True)
def consumidor_ans_cmd(
    tipo_demanda: str,
    categoria: str,
    dias_espera: int,
    dias_sem_resposta: int,
    carencia_cumprida: bool,
    segmentacao_compativel: bool,
    valor: str,
    prescricao: bool,
    sem_negativa_ans: bool,
    sem_alternativa_rol: bool,
    evidencia_cientifica: bool,
    registro_anvisa: bool,
    pedido_previo: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia prazos e negativa de cobertura em planos de saúde (ANS / ADI 7.265)."""
    ref_date = _parse_optional_date(reference_date_str)
    model = _load_or_build_model(
        input_json,
        AnsPlanoSaudeInput,
        {
            "tipo_demanda": tipo_demanda,
            "categoria_atendimento": categoria,
            "dias_uteis_espera": dias_espera,
            "dias_uteis_sem_resposta_operadora": dias_sem_resposta,
            "carencia_cumprida": carencia_cumprida,
            "plano_segmentacao_compativel": segmentacao_compativel,
            "valor_procedimento_ou_reembolso": _parse_decimal(valor, label="valor"),
            "prescricao_profissional_habilitado": prescricao,
            "sem_negativa_expressa_ou_par_ans": sem_negativa_ans,
            "sem_alternativa_adequada_no_rol": sem_alternativa_rol,
            "evidencia_cientifica_alto_nivel": evidencia_cientifica,
            "registro_anvisa": registro_anvisa,
            "houve_pedido_previo_operadora": pedido_previo,
        },
    )
    try:
        res = run_ans_plano_saude(model, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit_result("ANS — Plano de Saúde", res, as_json=as_json)


__all__ = ["consumidor_group"]
