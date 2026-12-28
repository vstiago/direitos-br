"""Testes determinísticos e Zero-PII para o Programa de Aquisição de Alimentos (PAA)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import EligibilityStatus, PaaInput
from direitos_br.params import load_params
from direitos_br.rules.paa import evaluate_paa


def test_paa_all_five_modalities_and_org_caps_2026() -> None:
    params = load_params(date(2026, 10, 15))
    p = params.paa

    cds_fam = evaluate_paa(
        PaaInput(
            modalidade="compra_doacao_simultanea",
            perfil_fornecedor="unidade_familiar",
            possui_caf_ativo=True,
            producao_organica_ou_agroecologica=True,
            mulher_agricultora=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert cds_fam.status == EligibilityStatus.ELIGIBLE
    assert cds_fam.elegivel is True
    assert cds_fam.limite_anual_base == p.limite_familia_cds
    assert cds_fam.limite_anual_aplicavel == p.limite_familia_cds
    assert cds_fam.saldo_disponivel_ano == p.limite_familia_cds
    assert cds_fam.acrescimo_organico_max_pct == Decimal("30.00")
    assert any("50" in item for item in cds_fam.prioridades_selecao)

    cd_fam = evaluate_paa(
        PaaInput(
            modalidade="compra_direta",
            perfil_fornecedor="unidade_familiar",
            possui_dap_ativa=True,
            valor_ja_vendido_ano=Decimal("5000.00"),
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert cd_fam.status == EligibilityStatus.ELIGIBLE
    assert cd_fam.limite_anual_aplicavel == p.limite_familia_compra_direta
    assert cd_fam.saldo_disponivel_ano == p.limite_familia_compra_direta - Decimal("5000.00")

    est_org_first = evaluate_paa(
        PaaInput(
            modalidade="formacao_estoques",
            perfil_fornecedor="organizacao_fornecedora",
            primeira_operacao_estoques=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert est_org_first.status == EligibilityStatus.ELIGIBLE
    assert est_org_first.limite_anual_base == p.limite_org_formacao_estoques
    assert est_org_first.limite_anual_aplicavel == Decimal("500000.00")

    leite = evaluate_paa(
        PaaInput(
            modalidade="paa_leite",
            perfil_fornecedor="unidade_familiar",
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert leite.status == EligibilityStatus.ELIGIBLE
    assert leite.limite_anual_aplicavel == p.limite_familia_paa_leite

    inst_org = evaluate_paa(
        PaaInput(
            modalidade="compra_institucional",
            perfil_fornecedor="organizacao_fornecedora",
            numero_orgaos_compradores=3,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert inst_org.status == EligibilityStatus.ELIGIBLE
    assert inst_org.limite_anual_aplicavel == p.limite_org_compra_institucional * Decimal("3")


def test_paa_dual_cds_emergency_and_priorities() -> None:
    params = load_params(date(2026, 10, 15))

    dupla_cds = evaluate_paa(
        PaaInput(
            modalidade="compra_doacao_simultanea",
            perfil_fornecedor="unidade_familiar",
            participacao_dupla_cds=True,
            fornecimento_cozinha_solidaria=True,
            jovem_rural_18_29=True,
            assentado_reforma_agraria=True,
            cadunico_ativo=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert dupla_cds.limite_anual_aplicavel == Decimal("30000.00")
    assert len(dupla_cds.prioridades_selecao) == 4

    emerg_fam = evaluate_paa(
        PaaInput(
            modalidade="compra_doacao_simultanea",
            perfil_fornecedor="unidade_familiar",
            situacao_emergencial_ou_especial=True,
            participacao_dupla_cds=False,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert emerg_fam.limite_anual_aplicavel == Decimal("30000.00")

    emerg_org = evaluate_paa(
        PaaInput(
            modalidade="compra_direta",
            perfil_fornecedor="organizacao_fornecedora",
            situacao_emergencial_ou_especial=True,
            valor_ja_vendido_ano=Decimal("6500000.00"),
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert emerg_org.limite_anual_aplicavel == Decimal("6000000.00")
    assert emerg_org.saldo_disponivel_ano == Decimal("0.00")
    assert emerg_org.excedeu_limite is True


def test_paa_documentation_exemption_pending_and_ineligible() -> None:
    params = load_params(date(2026, 6, 15))

    coletivo_indigena = evaluate_paa(
        PaaInput(
            modalidade="compra_doacao_simultanea",
            perfil_fornecedor="organizacao_fornecedora",
            possui_caf_ativo=False,
            possui_dap_ativa=False,
            povo_indigena_ou_comunidade_tradicional=True,
        ),
        params,
        reference_date=date(2026, 6, 15),
    )
    assert coletivo_indigena.status == EligibilityStatus.ELIGIBLE
    assert coletivo_indigena.elegivel is True
    assert any("dispensa" in a.lower() for a in coletivo_indigena.alerts)

    sem_caf = evaluate_paa(
        PaaInput(
            modalidade="compra_direta",
            perfil_fornecedor="unidade_familiar",
            possui_caf_ativo=False,
            possui_dap_ativa=False,
        ),
        params,
        reference_date=date(2026, 6, 15),
    )
    assert sem_caf.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert sem_caf.elegivel is False
    assert sem_caf.pendencias

    nao_familiar = evaluate_paa(
        PaaInput(
            agricultor_familiar_lei_11326=False,
        ),
        params,
        reference_date=date(2026, 6, 15),
    )
    assert nao_familiar.status == EligibilityStatus.INELIGIBLE
    assert nao_familiar.elegivel is False
    assert nao_familiar.limite_anual_aplicavel == Decimal("0.00")


def test_paa_zero_pii_rejects_identifiers() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        PaaInput(cpf="12345678900")  # type: ignore[call-arg]
