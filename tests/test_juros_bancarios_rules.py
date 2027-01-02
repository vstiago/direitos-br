"""Testes das regras determinísticas de juros PF (Tema 27 STJ) e consulta BCB RDR."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from direitos_br.domains.financeiro import (
    AVISO_NAO_COMERCIAL_BCB_RDR,
    ConsultarInstituicaoBcbRdrInput,
    FinanceiroStatus,
    JurosBancariosInput,
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
)
from direitos_br.domains.financeiro.catalog import clear_bcb_catalog_cache
from direitos_br.domains.financeiro.models import ModalidadeCreditoPf

ALL_MODALIDADES: tuple[ModalidadeCreditoPf, ...] = (
    "veiculos_pf",
    "outros_bens_pf",
    "pessoal_nao_consignado",
    "composicao_dividas",
    "consignado_inss",
    "consignado_publico",
    "consignado_privado",
    "cheque_especial",
    "cartao_rotativo",
    "cartao_parcelado",
)


@pytest.mark.parametrize("modalidade", ALL_MODALIDADES)
def test_all_10_modalidades_work_against_live_snapshot(modalidade: ModalidadeCreditoPf) -> None:
    inp = JurosBancariosInput(
        modalidade=modalidade,
        data_contratacao=date(2026, 6, 15),
        taxa_informada_pct=Decimal("2.50"),
        valor_financiado=Decimal("10000.00"),
        numero_parcelas=0 if modalidade in ("cheque_especial", "cartao_rotativo") else 24,
    )
    res = run_juros_bancarios(inp, reference_date=date(2026, 11, 1))
    assert res.modalidade == modalidade
    assert res.fonte_dados_bcb == "catalogo_local"
    assert res.taxa_media_bcb_am_pct is not None
    assert res.taxa_media_bcb_aa_pct is not None
    assert res.taxa_contrato_aa_pct is not None
    if modalidade in ("cheque_especial", "cartao_rotativo"):
        assert res.tipo_amortizacao == "rotativo"
        assert res.parcela_teorica_contrato is None
        assert res.parcela_referencia_bcb is None
    else:
        assert res.tipo_amortizacao == "price_prefixado"
        assert res.parcela_teorica_contrato is not None
        assert res.parcela_referencia_bcb is not None


def test_tema_27_bands_compound_conversion_and_cet_guard() -> None:
    # Manual BCB = 2.00% a.m. -> 26.82% a.a.
    base = JurosBancariosInput(
        modalidade="veiculos_pf",
        data_contratacao=date(2026, 6, 15),
        taxa_informada_pct=Decimal("2.00"),
        taxa_media_bcb_manual_am_pct=Decimal("2.00"),
        valor_financiado=Decimal("30000.00"),
        numero_parcelas=48,
        parcelas_pagas=12,
    )
    r_ok = run_juros_bancarios(base, reference_date=date(2026, 11, 1))
    assert r_ok.enquadramento_tema_27 == "dentro_ou_abaixo_media"
    assert r_ok.status == FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
    assert r_ok.taxa_contrato_aa_pct == Decimal("26.82")
    assert r_ok.razao_sobre_media_bcb == Decimal("1.00")

    r_comum = run_juros_bancarios(
        base.model_copy(update={"taxa_informada_pct": Decimal("2.60")}),
        reference_date=date(2026, 11, 1),
    )
    assert r_comum.enquadramento_tema_27 == "acima_media_faixa_comum"
    assert r_comum.status == FinanceiroStatus.ELEGIVEL_COM_RESSALVAS

    r_rel = run_juros_bancarios(
        base.model_copy(update={"taxa_informada_pct": Decimal("3.20")}),
        reference_date=date(2026, 11, 1),
    )
    assert r_rel.enquadramento_tema_27 == "discrepancia_relevante"

    r_sub = run_juros_bancarios(
        base.model_copy(update={"taxa_informada_pct": Decimal("4.20")}),
        reference_date=date(2026, 11, 1),
    )
    assert r_sub.enquadramento_tema_27 == "discrepancia_substancial"
    assert r_sub.confianca_comparacao == "alta_juros_remuneratorios"
    assert r_sub.economia_mensal_estimada > Decimal("0.00")
    assert r_sub.economia_total_nominal_estimada == (
        r_sub.diferenca_nominal_pagas + r_sub.economia_estimada_vincendas
    )

    # CET deve rebaixar confiança e bloquear enquadramento forte (PENDENTE_ANALISE_OU_PRAZO).
    r_cet = run_juros_bancarios(
        base.model_copy(
            update={
                "tipo_taxa_informada": "cet",
                "taxa_informada_pct": Decimal("4.50"),
            }
        ),
        reference_date=date(2026, 11, 1),
    )
    assert r_cet.confianca_comparacao == "preliminar_cet_ou_estimada"
    assert r_cet.status == FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
    assert "[PRELIMINAR" in r_cet.resumo


def test_tir_grace_period_divergence_tema_972_and_sumulas_530_541() -> None:
    # Primeiro calcula parcela teórica com carência de 60 dias.
    ref = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("3.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            valor_financiado=Decimal("10000.00"),
            numero_parcelas=24,
            dias_ate_primeira_parcela=60,
            taxa_anual_contrato_pct=Decimal("42.58"),  # > 12 * 3.00 = 36.00
        ),
        reference_date=date(2026, 11, 1),
    )
    assert ref.capitalizacao_mensal_sumula_541 is True
    assert ref.parcela_teorica_contrato is not None

    # Estima a taxa de volta a partir da parcela real (TIR) com mesma carência.
    tir = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            data_contratacao=date(2026, 6, 15),
            tipo_taxa_informada="estimada_pela_parcela",
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            valor_financiado=Decimal("10000.00"),
            numero_parcelas=24,
            parcela_real_contrato=ref.parcela_teorica_contrato,
            dias_ate_primeira_parcela=60,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tir.confianca_comparacao == "preliminar_cet_ou_estimada"
    assert tir.taxa_contrato_am_pct == Decimal("3.00")

    # Divergência > 3% entre parcela real e teórica (alerta Tema 972 STJ).
    div = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("2.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            valor_financiado=Decimal("10000.00"),
            numero_parcelas=24,
            parcela_real_contrato=Decimal("620.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert div.divergencia_parcela_detectada is True
    assert any("Tema 972" in r for r in div.ressalvas)

    # Súmula 530 STJ: contrato sem taxa expressa.
    s530 = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            contrato_sem_taxa_expressa=True,
            taxa_media_bcb_manual_am_pct=Decimal("1.95"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert s530.confianca_comparacao == "sem_taxa_expressa_sumula_530"
    assert s530.status == FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
    assert any("Súmula 530" in d for d in s530.direitos_aplicaveis)


def test_regulatory_caps_cheque_especial_and_inss() -> None:
    # Cheque especial antes de 2020-01-06: sem teto de 8%.
    pre = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2019, 12, 15),
            taxa_informada_pct=Decimal("12.00"),
            taxa_media_bcb_manual_am_pct=Decimal("11.50"),
            valor_financiado=Decimal("1000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert pre.violacao_teto_regulatorio is False
    assert pre.teto_regulatorio_am_pct is None

    # Cheque especial após 2020-01-06: teto objetivo de 8% a.m. (Res. CMN 4.765/2019).
    post = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("9.50"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            valor_financiado=Decimal("2000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert post.violacao_teto_regulatorio is True
    assert post.teto_regulatorio_am_pct == Decimal("8.00")
    assert post.enquadramento_tema_27 == "teto_regulatorio_excedido"
    assert post.status == FinanceiroStatus.DIREITO_CONFIGURADO
    cmn_4765 = next(c for c in post.citacoes if "4.765/2019" in c.norma)
    assert "Art. 3º" in cmn_4765.dispositivo
    assert "art. 7º" in cmn_4765.dispositivo

    # Cheque especial anual exato no teto (151,82% a.a.) -> conforme (sem falso positivo).
    aa_ok = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            periodicidade_taxa="anual",
            taxa_informada_pct=Decimal("151.82"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            valor_financiado=Decimal("2000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert aa_ok.violacao_teto_regulatorio is False
    assert aa_ok.enquadramento_tema_27 != "teto_regulatorio_excedido"

    # Cheque especial anual acima do teto (151,83% a.a.) -> violação objetiva.
    aa_over = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            periodicidade_taxa="anual",
            taxa_informada_pct=Decimal("151.83"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            valor_financiado=Decimal("2000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert aa_over.violacao_teto_regulatorio is True
    assert aa_over.enquadramento_tema_27 == "teto_regulatorio_excedido"

    # Consignado INSS vigente (>= effective_from 2026-10-26) acima do teto CNPS.
    inss_over = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="consignado_inss",
            data_contratacao=date(2026, 11, 1),
            taxa_informada_pct=Decimal("2.10"),
            taxa_media_bcb_manual_am_pct=Decimal("1.75"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert inss_over.violacao_teto_regulatorio is True
    assert inss_over.enquadramento_tema_27 == "teto_regulatorio_excedido"

    # Consignado INSS histórico (ex.: 2022-06-15 a 2,10% a.m.) não deve acusar violação retroativa.
    inss_hist = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="consignado_inss",
            data_contratacao=date(2022, 6, 15),
            taxa_informada_pct=Decimal("2.10"),
            taxa_media_bcb_manual_am_pct=Decimal("1.95"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert inss_hist.violacao_teto_regulatorio is False
    assert inss_hist.teto_regulatorio_am_pct is None
    assert inss_hist.enquadramento_tema_27 != "teto_regulatorio_excedido"
    assert any("CNPS/INSS" in r and "retroativamente" in r for r in inss_hist.ressalvas)


def test_consultar_instituicao_bcb_rdr_and_missing_catalog_and_zero_pii(tmp_path: Path) -> None:
    clear_bcb_catalog_cache()
    res = run_consultar_instituicao_bcb_rdr(
        ConsultarInstituicaoBcbRdrInput(consulta="itau", porte="todos", limite=5)
    )
    assert res.fonte_dados == "catalogo_local"
    assert res.total_encontrado >= 1
    assert res.aviso_nao_comercial == AVISO_NAO_COMERCIAL_BCB_RDR
    assert "NÃO faz recomendação comercial" in res.aviso_nao_comercial
    assert "resolutividade" in res.aviso_nao_comercial
    assert res.consumidor_gov_disponivel is True
    assert res.consumidor_gov_periodo_dias == 365
    assert res.total_consumidor_gov_encontrado >= 1
    assert len(res.resultados_consumidor_gov) >= 1
    assert "voluntária" in res.aviso_metodologico_consumidor_gov
    assert "20 dias" in res.aviso_metodologico_consumidor_gov

    # Live snapshot: aliases de conglomerados (sem CNPJ IF no CSV oficial do BCB 2026-T3)
    by_alias = run_consultar_instituicao_bcb_rdr(
        ConsultarInstituicaoBcbRdrInput(consulta="nubank", porte="todos", limite=5)
    )
    assert by_alias.total_encontrado >= 1
    assert by_alias.consumidor_gov_disponivel is True
    assert by_alias.total_consumidor_gov_encontrado >= 1

    # Fallback determinístico CNPJ8 -> nome normalizado RDR no Consumidor.gov.br
    from etl.bcb.build import build_snapshot_from_data
    from etl.bcb.schema import SGS_MODALIDADES, index_to_ym, normalize_institution_key
    from etl.bcb.sources import ConsumidorGovRawRow, RdrPeriodRef, RdrRawRow

    syn_dir = tmp_path / "syn_cnpj8"
    s_am = {s.slug: {index_to_ym(i): 200 for i in range(185)} for s in SGS_MODALIDADES}
    aa_bps = round(((1.0 + 0.02) ** 12 - 1.0) * 10_000.0)
    s_aa = {s.slug: {index_to_ym(i): aa_bps for i in range(185)} for s in SGS_MODALIDADES}
    build_snapshot_from_data(
        series_am=s_am,
        series_aa=s_aa,
        rdr_periods=[RdrPeriodRef(2026, "Trimestral", 3, "Bancos e financeiras")],
        rdr_rows=[
            RdrRawRow(
                "2026-T3",
                "18236120",
                "NU (conglomerado)",
                normalize_institution_key("NU (conglomerado)"),
                "conglomerado",
                "top15",
                780,
                80,
                15,
                0,
                95,
                70_000_000,
            )
        ],
        output_dir=syn_dir,
        snapshot_tag="data-bcb-2027-01",
        as_of="2027-01-02",
        min_months=180,
        min_instituicoes=1,
        check_required_banks=False,
        consumidor_gov_rows=[
            ConsumidorGovRawRow(
                "2",
                "Nubank",
                "Nu Financeira S.A.",
                "bancos_financeiras_cartoes",
                "solucao",
                8080,
            )
        ],
        min_consumidor_gov_empresas=1,
        check_required_consumidor_gov_banks=False,
    )
    by_cnpj = run_consultar_instituicao_bcb_rdr(
        ConsultarInstituicaoBcbRdrInput(consulta="18236120", porte="todos", limite=5),
        data_dir=syn_dir,
    )
    assert by_cnpj.total_encontrado == 1
    assert by_cnpj.consumidor_gov_disponivel is True
    assert by_cnpj.total_consumidor_gov_encontrado == 1
    assert by_cnpj.resultados_consumidor_gov[0].nome_fantasia == "Nubank"

    missing = run_consultar_instituicao_bcb_rdr(
        ConsultarInstituicaoBcbRdrInput(consulta="itau"),
        data_dir=tmp_path / "does-not-exist",
    )
    assert missing.fonte_dados == "catalogo_nao_baixado"
    assert missing.resultados == []
    assert missing.consumidor_gov_disponivel is False
    assert missing.resultados_consumidor_gov == []
    assert "voluntária" in missing.aviso_metodologico_consumidor_gov

    # Rejeição Zero-PII nos novos modelos
    with pytest.raises(ValidationError):
        JurosBancariosInput.model_validate(
            {
                "modalidade": "veiculos_pf",
                "taxa_informada_pct": "2.50",
                "cpf": "12345678900",
            }
        )
    with pytest.raises(ValidationError):
        ConsultarInstituicaoBcbRdrInput.model_validate(
            {"consulta": "itau", "conta_bancaria": "123"}
        )


@pytest.mark.parametrize(
    "pii_field,pii_value",
    [
        ("cpf", "12345678900"),
        ("nis", "12345678901"),
        ("nome", "Maria Silva"),
        ("rg", "123456789"),
        ("email", "maria@example.com"),
        ("endereco", "Rua A, 100"),
        ("conta_bancaria", "12345-6"),
        ("contrato", "CCB-2026-999"),
    ],
)
def test_zero_pii_full_matrix_rejected(pii_field: str, pii_value: str) -> None:
    with pytest.raises(ValidationError):
        JurosBancariosInput.model_validate(
            {"modalidade": "veiculos_pf", "taxa_informada_pct": "2.50", pii_field: pii_value}
        )
    with pytest.raises(ValidationError):
        ConsultarInstituicaoBcbRdrInput.model_validate({"consulta": "itau", pii_field: pii_value})


@pytest.mark.parametrize(
    "bad_consulta",
    [
        "123.456.789-00",
        "10.506.341/0001-00",
        "contato@banco.com.br",
    ],
)
def test_consulta_rejects_pii_like_text(bad_consulta: str) -> None:
    with pytest.raises(ValidationError):
        ConsultarInstituicaoBcbRdrInput.model_validate({"consulta": bad_consulta})


def test_edge_cases_boundaries_tir_and_gating(tmp_path: Path) -> None:
    # M-044: cheque_especial exact date boundary 2020-01-05 vs 2020-01-06
    d_pre = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2020, 1, 5),
            taxa_informada_pct=Decimal("8.50"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert d_pre.violacao_teto_regulatorio is False
    assert d_pre.teto_regulatorio_am_pct is None

    d_exact = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2020, 1, 6),
            taxa_informada_pct=Decimal("8.00"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert d_exact.violacao_teto_regulatorio is False
    assert d_exact.teto_regulatorio_am_pct == Decimal("8.00")

    d_over = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2020, 1, 6),
            taxa_informada_pct=Decimal("8.01"),
            taxa_media_bcb_manual_am_pct=Decimal("7.50"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert d_over.violacao_teto_regulatorio is True
    assert d_over.enquadramento_tema_27 == "teto_regulatorio_excedido"

    # M-044: reject estimada_pela_parcela on revolving modalities
    for rev_mod in ("cheque_especial", "cartao_rotativo"):
        with pytest.raises(ValidationError):
            JurosBancariosInput(
                modalidade=rev_mod,
                tipo_taxa_informada="estimada_pela_parcela",
                valor_financiado=Decimal("1000.00"),
                numero_parcelas=12,
                parcela_real_contrato=Decimal("100.00"),
            )

    # M-043 / M-044: zero-rate (pmt * n == pv), pmt * n < pv, n = 1, TIR > 100% a.m.
    tir_zero = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            tipo_taxa_informada="estimada_pela_parcela",
            valor_financiado=Decimal("1200.00"),
            numero_parcelas=12,
            parcela_real_contrato=Decimal("100.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tir_zero.taxa_contrato_am_pct == Decimal("0.00")

    tir_neg = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            tipo_taxa_informada="estimada_pela_parcela",
            valor_financiado=Decimal("1200.00"),
            numero_parcelas=12,
            parcela_real_contrato=Decimal("90.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tir_neg.taxa_contrato_am_pct == Decimal("0.00")
    assert any("inferior ao valor financiado" in r for r in tir_neg.ressalvas)

    tir_n1 = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            tipo_taxa_informada="estimada_pela_parcela",
            valor_financiado=Decimal("1000.00"),
            numero_parcelas=1,
            parcela_real_contrato=Decimal("1050.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tir_n1.taxa_contrato_am_pct == Decimal("5.00")

    tir_huge = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            tipo_taxa_informada="estimada_pela_parcela",
            valor_financiado=Decimal("1000.00"),
            numero_parcelas=2,
            parcela_real_contrato=Decimal("2500.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tir_huge.taxa_contrato_am_pct is None
    assert any("> 100,00% a.m." in r for r in tir_huge.ressalvas)

    # M-044: fora_da_janela_bcb (< 2011-03) and catalogo_nao_baixado
    pre_bcb = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2010, 6, 15),
            taxa_informada_pct=Decimal("2.50"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert pre_bcb.fonte_dados_bcb == "fora_da_janela_bcb"

    missing_cat = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("2.50"),
        ),
        reference_date=date(2026, 11, 1),
        data_dir=tmp_path / "missing-bcb",
    )
    assert missing_cat.fonte_dados_bcb == "catalogo_nao_baixado"

    # M-041: preliminar (CET) must NOT recommend Defensoria/Procon/Perícia revisional action
    cet_sub = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            tipo_taxa_informada="cet",
            taxa_informada_pct=Decimal("5.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            taxa_anual_contrato_pct=Decimal("79.59"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert cet_sub.enquadramento_tema_27 == "discrepancia_substancial"
    assert not any("ação revisional" in s.acao for s in cet_sub.passos_acao)
    # M-042: CET must NOT populate Súmula 541 check
    assert cet_sub.capitalizacao_mensal_sumula_541 is None

    # Non-preliminar substantial discrepancy includes revisional step and avoids simplistic label
    pure_sub = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            tipo_taxa_informada="juros_remuneratorios",
            taxa_informada_pct=Decimal("5.00"),
            taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            taxa_anual_contrato_pct=Decimal("79.59"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert any("ação revisional" in s.acao for s in pure_sub.passos_acao)
    assert pure_sub.capitalizacao_mensal_sumula_541 is True
    assert "juros abusivos" not in pure_sub.resumo.lower()
    assert not any("juros abusivos" in d.lower() for d in pure_sub.direitos_aplicaveis)
    assert not any("juros abusivos" in r.lower() for r in pure_sub.ressalvas)

    # M-045: version-selected consignado_inss cap (2026-11-01 vs 2027-01-02)
    inss_2026_11 = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="consignado_inss",
            data_contratacao=date(2026, 11, 1),
            taxa_informada_pct=Decimal("1.90"),
            taxa_media_bcb_manual_am_pct=Decimal("1.75"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert inss_2026_11.versao_parametros == "2026-10"
    assert inss_2026_11.violacao_teto_regulatorio is True

    # Under 2027-01 table (effective_from=2027-01-01), 2026-11-01 is historical (non-retroactive)
    inss_2027_ref = run_juros_bancarios(
        JurosBancariosInput(
            modalidade="consignado_inss",
            data_contratacao=date(2026, 11, 1),
            taxa_informada_pct=Decimal("1.90"),
            taxa_media_bcb_manual_am_pct=Decimal("1.75"),
        ),
        reference_date=date(2027, 1, 2),
    )
    assert inss_2027_ref.versao_parametros == "2027-01"
    assert inss_2027_ref.violacao_teto_regulatorio is False
    assert inss_2027_ref.teto_regulatorio_am_pct is None
