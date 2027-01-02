"""Testes unitários do ETL offline BCB (`etl.bcb`: SGS JSON + RDR CSV + invariantes)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from etl.bcb.build import (
    assemble_consumidor_gov_block,
    assemble_rdr_block,
    assemble_sgs_block,
    build_snapshot_from_data,
)
from etl.bcb.schema import (
    SGS_MODALIDADES,
    compute_semantic_sha256,
    index_to_ym,
    normalize_cnpj8,
    normalize_institution_key,
    resolve_curated_aliases,
)
from etl.bcb.sources import (
    ConsumidorGovRawRow,
    RdrPeriodRef,
    RdrRawRow,
    _http_get_bytes,
    fetch_consumidor_gov_banking,
    fetch_sgs_series,
    iter_sgs_date_blocks,
    parse_consumidor_gov_page,
    parse_rdr_csv,
    parse_sgs_json_rows,
    select_latest_rdr_quarters,
)


def _make_synthetic_sgs(
    months: int = 185,
) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, int]]]:
    """Gera 10 pares de séries mensais/anuais coerentes a partir de 2011-03."""
    series_am: dict[str, dict[str, int]] = {}
    series_aa: dict[str, dict[str, int]] = {}
    base_am_bps = {
        "veiculos_pf": 180,
        "outros_bens_pf": 260,
        "pessoal_nao_consignado": 420,
        "composicao_dividas": 310,
        "consignado_inss": 175,
        "consignado_publico": 160,
        "consignado_privado": 240,
        "cheque_especial": 750,
        "cartao_rotativo": 1350,
        "cartao_parcelado": 540,
    }
    for spec in SGS_MODALIDADES:
        am_bps = base_am_bps[spec.slug]
        i_m = am_bps / 10_000.0
        aa_bps = round(((1.0 + i_m) ** 12 - 1.0) * 10_000.0)
        series_am[spec.slug] = {index_to_ym(i): am_bps for i in range(months)}
        series_aa[spec.slug] = {index_to_ym(i): aa_bps for i in range(months)}
    return series_am, series_aa


def _make_synthetic_rdr() -> tuple[list[RdrPeriodRef], list[RdrRawRow]]:
    periods = [
        RdrPeriodRef(ano=2025, periodicidade="Trimestral", periodo=4, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=1, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=2, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=3, tipo="Bancos e financeiras"),
    ]
    banks = [
        (None, "ITAU (conglomerado)", "conglomerado", "top15", 50_000_000, 1234),
        ("00000000", "BB (conglomerado)", "conglomerado", "top15", 48_000_000, 1050),
        ("00360305", "CAIXA ECONOMICA FEDERAL", "banco_financeira", "top15", 80_000_000, 990),
        (None, "BRADESCO (conglomerado)", "conglomerado", "top15", 45_000_000, 1180),
        ("90400888", "SANTANDER (conglomerado)", "conglomerado", "top15", 35_000_000, 1420),
        ("18236120", "NU (conglomerado)", "conglomerado", "top15", 70_000_000, 820),
        ("00416968", "BANCO INTER S.A.", "banco_financeira", "demais", 12_000_000, None),
    ]
    rows: list[RdrRawRow] = []
    for p in periods:
        for cnpj8, nome, tipo, porte, clientes, indice in banks:
            rows.append(
                RdrRawRow(
                    periodo_label=p.label,
                    cnpj8=cnpj8,
                    nome=nome,
                    nome_key=normalize_institution_key(nome),
                    tipo=tipo,
                    porte=porte,
                    indice_x100=indice,
                    reg_procedentes=100,
                    reg_outras=50,
                    nao_reguladas=0,
                    total_reclamacoes=150,
                    clientes_ccs_scr=clientes,
                )
            )
    return periods, rows


def test_iter_sgs_date_blocks_and_parse_rows() -> None:
    blocks = iter_sgs_date_blocks("2011-03", end_date=date(2027, 1, 2))
    assert blocks[0] == ("01/03/2011", "31/12/2018")
    assert blocks[1] == ("01/01/2019", "31/12/2026")
    assert blocks[2] == ("01/01/2027", "02/01/2027")

    parsed = parse_sgs_json_rows(
        [
            {"data": "01/03/2011", "valor": "1.97"},
            {"data": "01/04/2011", "valor": "2,05"},
            {"data": "01/05/2011", "valor": "-"},
            {"data": "01/03/2011", "valor": "1.98"},  # dedup mantém o mais recente
        ]
    )
    assert parsed == {"2011-03": 198, "2011-04": 205}


def test_fetch_sgs_series_skips_404_empty_block_and_fast_fails_other_4xx(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    sleep_calls: list[float] = []
    monkeypatch.setattr("etl.bcb.sources.time.sleep", lambda s: sleep_calls.append(s))

    def handler(request: httpx.Request) -> httpx.Response:
        di = request.url.params.get("dataInicial", "")
        calls.append(di)
        if di == "01/01/2027":
            return httpx.Response(404, json={"erro": "sem dados"})
        if di == "01/03/2011":
            return httpx.Response(200, json=[{"data": "01/03/2011", "valor": "1.90"}])
        return httpx.Response(200, json=[{"data": "01/06/2026", "valor": "1.85"}])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        data = fetch_sgs_series(client, 25471, start_ym="2011-03", end_date=date(2027, 1, 2))
    assert data == {"2011-03": 190, "2026-06": 185}
    assert "01/01/2027" in calls
    # HTTP 404 não deve acionar retry sleep.
    assert sleep_calls == []

    def bad_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="bad request")

    with (
        httpx.Client(transport=httpx.MockTransport(bad_handler)) as client,
        pytest.raises(httpx.HTTPStatusError) as exc_info,
    ):
        _http_get_bytes(client, "https://api.bcb.gov.br/dados/serie/bcdata.sgs.25471/dados")
    assert exc_info.value.response.status_code == 400
    assert sleep_calls == []


def test_parse_rdr_csv_2026_layout_cp1252_and_blank_fields() -> None:
    header = (
        "Ano;Trimestre;Categoria;Tipo;CNPJ IF;Instituição financeira;Índice;"
        "Quantidade total de reclamações respondidas;Quantidade de reclamações procedentes;"
        "Quantidade de reclamações procedentes extrapoladas;"
        "Quantidade total de reclamações analisadas;"
        "Quantidade total de clientes \u2013 CCS e SCR;"
        "Quantidade total de clientes \u2013 CCS;"
        "Quantidade total de clientes \u2013 SCR;"
    )
    row_conglom = (
        "2026;3º;Top 15 - Bancos e financeiras;Conglomerado; ;"
        "ITAU (conglomerado);12,34;500;120;130;400;50.000.000;40.000.000;10.000.000;"
    )
    row_small = (
        "2026;3º;Demais Bancos, Financeiras e Instituições de Pagamento;Instituição;"
        "00416968;BANCO PEQUENO S.A.; ;20;0;5;15;250000;200000;50000;"
    )
    row_endash = (
        "2026;3º;Demais Bancos, Financeiras e Instituições de Pagamento;Instituição;"
        "12345678;BANCO TRACO S.A.;\u2013;10;\u2013;\u2013;10;100000;80000;20000;"
    )
    raw_bytes = "\n".join([header, row_conglom, row_small, row_endash]).encode("cp1252")

    rows = parse_rdr_csv(raw_bytes, "2026-T3")
    assert len(rows) == 3

    itau = rows[0]
    assert itau.cnpj8 is None
    assert itau.tipo == "conglomerado"
    assert itau.porte == "top15"
    assert itau.nome_key == "ITAU"
    assert itau.indice_x100 == 1234
    assert itau.reg_procedentes == 120
    assert itau.total_reclamacoes == 500
    assert itau.clientes_ccs_scr == 50_000_000

    small = rows[1]
    assert small.cnpj8 == "00416968"
    assert small.porte == "demais"
    assert small.indice_x100 is None
    # Layout 2026 sem proc -> usa extrapoladas (5)
    assert small.reg_procedentes == 5
    assert small.reg_outras == 15
    assert small.nao_reguladas == 0

    endash = rows[2]
    assert endash.cnpj8 == "12345678"
    assert endash.indice_x100 is None
    assert endash.reg_procedentes == 0
    assert endash.reg_outras == 10
    assert endash.total_reclamacoes == 10


def test_select_latest_rdr_quarters_and_aliases() -> None:
    listing: dict[str, Any] = {
        "anos": [
            {
                "ano": 2025,
                "periodicidades": [
                    {
                        "periodicidade": "Trimestral",
                        "periodos": [
                            {"periodo": 3, "tipos": [{"tipo": "Bancos e financeiras"}]},
                            {"periodo": 4, "tipos": [{"tipo": "Bancos e financeiras"}]},
                        ],
                    }
                ],
            },
            {
                "ano": 2026,
                "periodicidades": [
                    {
                        "periodicidade": "Trimestral",
                        "periodos": [
                            {"periodo": 1, "tipos": [{"tipo": "Bancos e financeiras"}]},
                            {"periodo": 2, "tipos": [{"tipo": "Consórcios"}]},
                            {"periodo": 3, "tipos": [{"tipo": "Bancos e financeiras"}]},
                        ],
                    }
                ],
            },
        ]
    }
    selected = select_latest_rdr_quarters(listing, keep=2)
    assert [p.label for p in selected] == ["2026-T1", "2026-T3"]

    assert normalize_cnpj8("90.400.888/0001-42") == "90400888"
    assert normalize_cnpj8("   ") is None
    assert "NUBANK" in resolve_curated_aliases("NU (conglomerado)")


def test_build_snapshot_invariants_and_semantic_sha_determinism(tmp_path: Path) -> None:
    s_am, s_aa = _make_synthetic_sgs(185)
    periods, rows = _make_synthetic_rdr()

    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    m1 = build_snapshot_from_data(
        series_am=s_am,
        series_aa=s_aa,
        rdr_periods=periods,
        rdr_rows=rows,
        output_dir=out_a,
        snapshot_tag="data-bcb-2027-01",
        as_of="2027-01-02",
        min_months=180,
        min_instituicoes=5,
        check_required_banks=True,
    )
    m2 = build_snapshot_from_data(
        series_am=s_am,
        series_aa=s_aa,
        rdr_periods=periods,
        rdr_rows=rows,
        output_dir=out_b,
        snapshot_tag="data-bcb-2027-01",
        as_of="2027-01-03",  # muda as_of, mas semantic_sha256 não depende de as_of
        min_months=180,
        min_instituicoes=5,
        check_required_banks=True,
    )
    assert m1["semantic_sha256"] == m2["semantic_sha256"]
    assert m1["archive_bytes"] < 150_000
    assert (out_a / "bcb-credito.v1.json.gz").is_file()
    manifest_disk = json.loads((out_a / "manifest.json").read_text(encoding="utf-8"))
    assert manifest_disk["total_modalidades"] == 10
    assert manifest_disk["sources"]["consumidor_gov_incluido"] is False

    # Rejeição: compute_semantic_sha256 é determinístico para mesma estrutura.
    base_payload = {
        "schema_version": 1,
        "dataset": "bcb-credito",
        "license": "ODbL",
        "scale_rate_bps": 100,
        "scale_index_x100": 100,
        "sgs": {"a": 1},
        "rdr": {"b": 2},
        "as_of": "2027-01-01",
    }
    alt_payload = {
        "as_of": "2027-02-01",
        "rdr": {"b": 2},
        "sgs": {"a": 1},
        "scale_index_x100": 100,
        "scale_rate_bps": 100,
        "license": "ODbL",
        "dataset": "bcb-credito",
        "schema_version": 1,
    }
    assert compute_semantic_sha256(base_payload) == compute_semantic_sha256(alt_payload)

    # Rejeição fail-closed: taxa mensal absurda (> 35% a.m.)
    bad_am = {k: dict(v) for k, v in s_am.items()}
    bad_am["veiculos_pf"]["2026-01"] = 5000
    with pytest.raises(ValueError, match="fora da faixa plausível"):
        assemble_sgs_block(bad_am, s_aa, min_months=180)

    # Rejeição fail-closed: incoerência mensal vs. anual
    bad_aa = {k: dict(v) for k, v in s_aa.items()}
    bad_aa["veiculos_pf"][index_to_ym(184)] = 9999
    with pytest.raises(ValueError, match="Inconsistência mensal/anual"):
        assemble_sgs_block(s_am, bad_aa, min_months=180)

    # Rejeição fail-closed: banco de varejo obrigatório ausente
    no_itau = [r for r in rows if "ITAU" not in r.nome]
    with pytest.raises(ValueError, match="obrigatórios ausentes"):
        assemble_rdr_block(periods, no_itau, min_instituicoes=5, check_required_banks=True)

    # Rejeição fail-closed: excesso de nulos recentes
    null_am = {k: dict(v) for k, v in s_am.items()}
    for i in range(180, 184):
        null_am["veiculos_pf"].pop(index_to_ym(i), None)
    with pytest.raises(ValueError, match="Muitos nulos recentes"):
        assemble_sgs_block(null_am, s_aa, min_months=180)

    # Rejeição fail-closed: orçamento de bytes gzip
    with pytest.raises(ValueError, match="excedeu orçamento máximo"):
        build_snapshot_from_data(
            series_am=s_am,
            series_aa=s_aa,
            rdr_periods=periods,
            rdr_rows=rows,
            output_dir=tmp_path / "tiny",
            snapshot_tag="data-bcb-2027-01",
            min_months=180,
            min_instituicoes=5,
            max_archive_bytes=50,
            check_required_banks=True,
        )


def test_consumidor_gov_parse_pagination_invariants_and_semantic_hash() -> None:
    page_1 = {
        "validacoes": {},
        "dados": {
            "iTotalRecords": 2,
            "aaData": [
                {
                    "numeroIdentificacao": "1",
                    "nomeFantasia": "Banco Itaú Unibanco",
                    "nome": "Itaú Unibanco S.A.",
                    "valor": "78.7",
                }
            ],
        },
    }
    rows_p1, total = parse_consumidor_gov_page(
        page_1, segmento="bancos_financeiras_cartoes", metrica="solucao"
    )
    assert total == 2
    assert len(rows_p1) == 1
    assert rows_p1[0].valor_scaled == 7870

    seen_offsets: list[tuple[str, str, str]] = []

    def cg_handler(request: httpx.Request) -> httpx.Response:
        seg = request.url.params.get("segmento", "")
        tipo = request.url.params.get("tipo", "")
        start = request.url.params.get("iDisplayStart", "0")
        seen_offsets.append((seg, tipo, start))
        if seg == "5" and tipo == "solucao":
            if start == "0":
                return httpx.Response(200, json=page_1)
            return httpx.Response(
                200,
                json={
                    "validacoes": {},
                    "dados": {
                        "iTotalRecords": 2,
                        "aaData": [
                            {
                                "numeroIdentificacao": "2",
                                "nomeFantasia": "Nubank",
                                "nome": "Nu Financeira S.A.",
                                "valor": "80.8",
                            }
                        ],
                    },
                },
            )
        return httpx.Response(
            200,
            json={"validacoes": {}, "dados": {"iTotalRecords": 0, "aaData": []}},
        )

    with httpx.Client(transport=httpx.MockTransport(cg_handler)) as client:
        fetched = fetch_consumidor_gov_banking(client)
    assert ("5", "solucao", "0") in seen_offsets
    assert ("5", "solucao", "1") in seen_offsets
    assert {r.id_empresa for r in fetched} == {"1", "2"}

    # Deactivated rows filtered out; bounds enforced fail-closed.
    cg_rows = [
        ConsumidorGovRawRow(
            "1",
            "Banco Itaú Unibanco",
            "Itaú Unibanco S.A.",
            "bancos_financeiras_cartoes",
            "solucao",
            7870,
        ),
        ConsumidorGovRawRow(
            "1",
            "Banco Itaú Unibanco",
            "Itaú Unibanco S.A.",
            "bancos_financeiras_cartoes",
            "satisfacao",
            340,
        ),
        ConsumidorGovRawRow(
            "1",
            "Banco Itaú Unibanco",
            "Itaú Unibanco S.A.",
            "bancos_financeiras_cartoes",
            "prazo",
            420,
        ),
        ConsumidorGovRawRow(
            "1",
            "Banco Itaú Unibanco",
            "Itaú Unibanco S.A.",
            "bancos_financeiras_cartoes",
            "respondidas",
            9900,
        ),
        ConsumidorGovRawRow(
            "2",
            "Nexoos (Desativada)",
            "Nexoos S.A.",
            "bancos_financeiras_cartoes",
            "solucao",
            10000,
        ),
    ]
    block = assemble_consumidor_gov_block(
        cg_rows,
        coleta_em="2027-01-02",
        min_empresas=1,
        check_required_banks=False,
    )
    assert len(block["empresas"]) == 1
    assert block["empresas"][0]["id"] == "1"

    # semantic_sha256 ignora `coleta_em` dentro de `consumidor_gov_opcional`.
    p_a = {
        "schema_version": 1,
        "dataset": "bcb-credito",
        "license": "ODbL",
        "scale_rate_bps": 100,
        "scale_index_x100": 100,
        "sgs": {},
        "rdr": {},
        "consumidor_gov_opcional": {**block, "coleta_em": "2027-01-02"},
    }
    p_b = {
        **p_a,
        "consumidor_gov_opcional": {**block, "coleta_em": "2027-02-05"},
    }
    assert compute_semantic_sha256(p_a) == compute_semantic_sha256(p_b)

    # Rejeição fail-closed de métrica fora da faixa.
    bad_sat = [
        ConsumidorGovRawRow(
            "9",
            "Banco Teste",
            "Banco Teste S.A.",
            "bancos_financeiras_cartoes",
            "satisfacao",
            600,
        )
    ]
    with pytest.raises(ValueError, match="Satisfação fora da faixa"):
        assemble_consumidor_gov_block(bad_sat, min_empresas=1, check_required_banks=False)

    bad_banks = [
        ConsumidorGovRawRow(
            "9",
            "Banco Unico",
            "Banco Unico S.A.",
            "bancos_financeiras_cartoes",
            "solucao",
            5000,
        )
    ]
    with pytest.raises(ValueError, match=r"obrigatórios ausentes no Consumidor\.gov\.br"):
        assemble_consumidor_gov_block(bad_banks, min_empresas=1, check_required_banks=True)


def test_committed_phase2_snapshot_integrity_and_zero_floats() -> None:
    import gzip
    import hashlib

    snap_dir = Path("web/data/bcb")
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    gz_bytes = (snap_dir / manifest["archive_filename"]).read_bytes()
    raw_json = gzip.decompress(gz_bytes)
    payload = json.loads(raw_json.decode("utf-8"))

    assert manifest["archive_bytes"] == len(gz_bytes) < 150_000
    assert manifest["json_bytes"] == len(raw_json)
    assert manifest["archive_sha256"] == hashlib.sha256(gz_bytes).hexdigest()
    assert manifest["json_sha256"] == hashlib.sha256(raw_json).hexdigest()
    assert manifest["semantic_sha256"] == compute_semantic_sha256(payload)
    assert payload["scale_rate_bps"] == 100
    assert payload["scale_index_x100"] == 100
    assert manifest["sources"]["consumidor_gov_incluido"] is True
    assert manifest["total_empresas_consumidor_gov"] == 397
    assert payload["consumidor_gov_opcional"] is not None

    def _assert_no_floats(obj: Any) -> None:
        if isinstance(obj, float):
            raise AssertionError(f"Float proibido encontrado no snapshot: {obj!r}")
        if isinstance(obj, dict):
            for v in obj.values():
                _assert_no_floats(v)
        elif isinstance(obj, list):
            for item in obj:
                _assert_no_floats(item)

    _assert_no_floats(payload)


def test_alias_splitting_exact_rdr_type_and_retry_behavior(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # M-020: split on '/' and reverse alias PAGSEGURO -> PAGBANK
    btg_aliases = resolve_curated_aliases("BTG PACTUAL/BANCO PAN (conglomerado)")
    assert "BTG" in btg_aliases
    assert "BTG PACTUAL" in btg_aliases
    assert "BANCO PAN" in btg_aliases
    assert "PAGBANK" in resolve_curated_aliases("PAGSEGURO INTERNET S.A.")

    # M-024: exact normalized match for "BANCOS E FINANCEIRAS" (reject substrings)
    listing: dict[str, Any] = {
        "anos": [
            {
                "ano": 2026,
                "periodicidades": [
                    {
                        "periodicidade": "Trimestral",
                        "periodos": [
                            {
                                "periodo": 2,
                                "tipos": [
                                    {"tipo": "Bancos de Investimento"},
                                    {"tipo": "Bancos e financeiras"},
                                ],
                            },
                            {
                                "periodo": 3,
                                "tipos": [{"tipo": "Cooperativas e Bancos Regionais"}],
                            },
                        ],
                    }
                ],
            }
        ]
    }
    selected = select_latest_rdr_quarters(listing, keep=4)
    assert [(p.periodo, p.tipo) for p in selected] == [(2, "Bancos e financeiras")]

    # M-017: fetch_rdr_recent_quarters passes query params via httpx `params=`
    from etl.bcb.sources import fetch_rdr_recent_quarters

    captured_params: dict[str, str] = {}

    def rdr_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/ranking"):
            return httpx.Response(200, json=listing)
        captured_params.update(dict(request.url.params))
        csv_body = (
            "Ano;Trimestre;Categoria;Tipo;CNPJ IF;Instituição financeira;Índice;"
            "Quantidade total de reclamações respondidas;Quantidade de reclamações procedentes;"
            "Quantidade total de clientes \u2013 CCS e SCR;\n"
            "2026;2º;Demais;Instituição;12345678;BANCO EXEMPLO; ;10;2;500000;\n"
        ).encode("cp1252")
        return httpx.Response(200, content=csv_body)

    with httpx.Client(transport=httpx.MockTransport(rdr_handler)) as client:
        periods, rows = fetch_rdr_recent_quarters(client, keep=1)
    assert len(periods) == 1
    assert len(rows) == 1
    assert captured_params["tipo"] == "Bancos e financeiras"
    assert captured_params["periodo"] == "2"

    # M-023: retry on 429 and 503 with backoff, no retry on 404
    sleeps: list[float] = []
    monkeypatch.setattr("etl.bcb.sources.time.sleep", lambda s: sleeps.append(s))
    attempts = {"count": 0}

    def retry_handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(429, text="rate limited")
        if attempts["count"] == 2:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, text="ok")

    with httpx.Client(transport=httpx.MockTransport(retry_handler)) as client:
        body = _http_get_bytes(client, "https://api.bcb.gov.br/dados/serie/bcdata.sgs.25471/dados")
    assert body == b"ok"
    assert attempts["count"] == 3
    assert len(sleeps) == 2


def test_builder_hardening_invariants_and_cgov_limits() -> None:
    # M-023: min_months fail-closed
    s_am, s_aa = _make_synthetic_sgs(120)
    with pytest.raises(ValueError, match="Janela SGS insuficiente"):
        assemble_sgs_block(s_am, s_aa, min_months=180)

    # M-018: duplicate row in same quarter keeps higher (clientes, total_reclamacoes)
    # and merges 4-quarter history across cnpj8=None <-> populated transition
    periods = [
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=1, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=2, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=3, tipo="Bancos e financeiras"),
    ]
    rdr_rows = [
        RdrRawRow(
            "2026-T1",
            None,
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            700,
            10,
            5,
            0,
            15,
            60_000_000,
        ),
        RdrRawRow(
            "2026-T2",
            "18236120",
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            750,
            12,
            5,
            0,
            17,
            65_000_000,
        ),
        # Duplicate in 2026-T3 (lower vs higher clientes)
        RdrRawRow(
            "2026-T3",
            "18236120",
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            999,
            1,
            1,
            0,
            2,
            100,
        ),
        RdrRawRow(
            "2026-T3",
            "18236120",
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            800,
            20,
            10,
            0,
            30,
            70_000_000,
        ),
    ]
    rdr_block = assemble_rdr_block(
        periods, rdr_rows, min_instituicoes=1, check_required_banks=False
    )
    assert len(rdr_block["instituicoes"]) == 1
    nu = rdr_block["instituicoes"][0]
    assert nu["indice_x100"] == 800
    assert nu["clientes_ccs_scr"] == 70_000_000
    assert nu["hist_indice_x100"] == [700, 750, 800]

    # M-022: word-boundary check rejects "BBX" masquerading as "BB"
    _, base_rows = _make_synthetic_rdr()
    fake_bb = [
        RdrRawRow(
            r.periodo_label,
            r.cnpj8,
            "BBX FINANCEIRA S.A." if r.nome.startswith("BB ") else r.nome,
            "BBX FINANCEIRA" if r.nome.startswith("BB ") else r.nome_key,
            r.tipo,
            r.porte,
            r.indice_x100,
            r.reg_procedentes,
            r.reg_outras,
            r.nao_reguladas,
            r.total_reclamacoes,
            r.clientes_ccs_scr,
        )
        for r in base_rows
    ]
    with pytest.raises(ValueError, match=r"\['BB'\]"):
        assemble_rdr_block(
            [
                RdrPeriodRef(2025, "Trimestral", 4, "Bancos e financeiras"),
                RdrPeriodRef(2026, "Trimestral", 1, "Bancos e financeiras"),
                RdrPeriodRef(2026, "Trimestral", 2, "Bancos e financeiras"),
                RdrPeriodRef(2026, "Trimestral", 3, "Bancos e financeiras"),
            ],
            fake_bb,
            min_instituicoes=5,
            check_required_banks=True,
        )

    # M-058: stringified iTotalRecords ("600") and bool ignored
    _, total_str = parse_consumidor_gov_page(
        {"dados": {"iTotalRecords": "600", "aaData": []}},
        segmento="bancos_financeiras_cartoes",
        metrica="solucao",
    )
    assert total_str == 600
    _, total_bool = parse_consumidor_gov_page(
        {"dados": {"iTotalRecords": True, "aaData": []}},
        segmento="bancos_financeiras_cartoes",
        metrica="solucao",
    )
    assert total_bool == 0

    # M-057: _MAX_CG_PAGES fail-closed on runaway pagination
    def endless_cg_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "dados": {
                    "iTotalRecords": 99_999,
                    "aaData": [
                        {
                            "numeroIdentificacao": "1",
                            "nomeFantasia": "Banco Loop",
                            "nome": "Banco Loop S.A.",
                            "valor": "80.0",
                        }
                    ],
                }
            },
        )

    with (
        httpx.Client(transport=httpx.MockTransport(endless_cg_handler)) as client,
        pytest.raises(ValueError, match="limite seguro de 20 páginas"),
    ):
        fetch_consumidor_gov_banking(client)

    # M-059: word-boundary DESATIVADO filter keeps normal words like "DESATIVADORA"
    cg_mixed = [
        ConsumidorGovRawRow(
            "1", "Banco (Desativada)", "Banco X", "bancos_financeiras_cartoes", "solucao", 5000
        ),
        ConsumidorGovRawRow(
            "2", "Banco Ativo", "Banco Ativo S.A.", "bancos_financeiras_cartoes", "solucao", 7500
        ),
        ConsumidorGovRawRow(
            "3", "Desativadora Pay", "Desativadora S.A.", "pagamentos_eletronicos", "solucao", 8000
        ),
    ]
    cg_block = assemble_consumidor_gov_block(cg_mixed, min_empresas=1, check_required_banks=False)
    assert [e["id"] for e in cg_block["empresas"]] == ["2", "3"]

    # Out-of-range solucao & prazo rejected fail-closed
    with pytest.raises(ValueError, match="solução fora da faixa"):
        assemble_consumidor_gov_block(
            [
                ConsumidorGovRawRow(
                    "3", "Banco A", "Banco A S.A.", "bancos_financeiras_cartoes", "solucao", 10_500
                )
            ],
            min_empresas=1,
            check_required_banks=False,
        )
    with pytest.raises(ValueError, match="Prazo médio fora da faixa"):
        assemble_consumidor_gov_block(
            [
                ConsumidorGovRawRow(
                    "4", "Banco B", "Banco B S.A.", "bancos_financeiras_cartoes", "prazo", 1_200
                )
            ],
            min_empresas=1,
            check_required_banks=False,
        )


def test_non_ascii_itotalrecords_and_canonical_cnpj_carry() -> None:
    # M-076: superscript digit "²" must not crash or parse as int
    _, total_sup = parse_consumidor_gov_page(
        {"dados": {"iTotalRecords": "²", "aaData": []}},
        segmento="bancos_financeiras_cartoes",
        metrica="solucao",
    )
    assert total_sup == 0

    # M-078: cnpj8 populated in 2026-T2 then blank in 2026-T3 carries canonical_cnpj forward
    periods = [
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=2, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=3, tipo="Bancos e financeiras"),
    ]
    rows = [
        RdrRawRow(
            "2026-T2",
            "18236120",
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            750,
            12,
            5,
            0,
            17,
            65_000_000,
        ),
        RdrRawRow(
            "2026-T3",
            None,
            "NU (conglomerado)",
            "NU",
            "conglomerado",
            "top15",
            800,
            20,
            10,
            0,
            30,
            70_000_000,
        ),
    ]
    block = assemble_rdr_block(periods, rows, min_instituicoes=1, check_required_banks=False)
    assert len(block["instituicoes"]) == 1
    assert block["instituicoes"][0]["cnpj8"] == "18236120"
    assert block["instituicoes"][0]["hist_indice_x100"] == [750, 800]
