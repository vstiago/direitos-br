"""Testes unitários e de versionamento do domínio `saude` (PFPB, RENAME e Falta no SUS)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br import run_checkup
from direitos_br.domains.saude import (
    FaltaSusInput,
    FarmaciaPopularInput,
    RenameInput,
    SaudeStatus,
    list_saude_parameter_versions,
    load_saude_params,
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.models import HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.direitos_extras import evaluate_farmacia_popular


def _assert_no_double_brl(result: object) -> None:
    assert "R$ R$" not in str(result)


def test_saude_params_version_date_routing() -> None:
    versions = list_saude_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].provisional is False
    assert versions[1].provisional is False
    assert versions[2].provisional is True

    jun = load_saude_params(date(2026, 6, 15))
    assert jun.meta.version == "2026-01"
    assert jun.farmacia_popular.versao_regulamento == "anexo_lxxvii_portaria_6613_2025"

    oct_res = load_saude_params(date(2026, 10, 15))
    assert oct_res.meta.version == "2026-10"
    assert oct_res.farmacia_popular.versao_regulamento == "anexo_lxxvii_a_portaria_12091_2026"
    assert oct_res.farmacia_popular.total_itens_gratuitos == 41

    jan27 = load_saude_params(date(2027, 1, 15))
    assert jan27.meta.version == "2027-01"
    assert jan27.meta.provisional is True

    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_saude_params(date(2025, 12, 31))


def test_farmacia_popular_medicamentos_validades_e_terceiros() -> None:
    ok_jun = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="hipertensao",
            idade=58,
            origem_receita="sus",
            dias_desde_emissao_receita=20,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert ok_jun.status == SaudeStatus.DIREITO_CONFIGURADO
    assert ok_jun.elegivel is True
    assert ok_jun.gratuidade_percentual == 100
    assert ok_jun.total_itens_gratuitos_programa == 41
    assert ok_jun.versao_regulamento == "anexo_lxxvii_portaria_6613_2025"
    assert any("Anexo LXXVII)" in c.norma for c in ok_jun.citacoes)
    _assert_no_double_brl(ok_jun.model_dump())

    ok_oct = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="diabetes_dcv_dapagliflozina",
            indicacao_clinica="diabetes_dcv",
            idade=66,
            origem_receita="particular",
            dias_desde_emissao_receita=45,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ok_oct.status == SaudeStatus.DIREITO_CONFIGURADO
    assert ok_oct.versao_regulamento == "anexo_lxxvii_a_portaria_12091_2026"
    assert any("12.091/2026" in c.norma for c in ok_oct.citacoes)

    receita_vencida = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="diabetes",
            dias_desde_emissao_receita=181,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert receita_vencida.status == SaudeStatus.REQUER_DOCUMENTACAO
    assert receita_vencida.elegivel is False
    assert receita_vencida.documento_dentro_validade is False

    anticoncepcional_ok = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="anticoncepcional",
            indicacao_clinica="anticoncepcao",
            idade=26,
            dias_desde_emissao_receita=300,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert anticoncepcional_ok.status == SaudeStatus.DIREITO_CONFIGURADO
    assert anticoncepcional_ok.validade_documento_dias == 365

    anticoncepcional_vencido = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="anticoncepcional",
            indicacao_clinica="anticoncepcao",
            idade=26,
            dias_desde_emissao_receita=366,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert anticoncepcional_vencido.status == SaudeStatus.REQUER_DOCUMENTACAO

    terceiro_sem_proc = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="asma",
            retirada_por_terceiro=True,
            possui_procuracao_ou_responsavel_legal=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert terceiro_sem_proc.status == SaudeStatus.REQUER_DOCUMENTACAO

    terceiro_com_proc = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="asma",
            retirada_por_terceiro=True,
            possui_procuracao_ou_responsavel_legal=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert terceiro_com_proc.status == SaudeStatus.DIREITO_CONFIGURADO


def test_farmacia_popular_fraldas_e_dignidade_menstrual() -> None:
    fralda_60_plus = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="fralda_geriatrica",
            indicacao_clinica="incontinencia_fraldas",
            idade=72,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert fralda_60_plus.status == SaudeStatus.DIREITO_CONFIGURADO
    assert "40 unidades" in fralda_60_plus.quantidade_orientativa

    fralda_pcd = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="fralda_geriatrica",
            indicacao_clinica="incontinencia_fraldas",
            idade=34,
            pcd_com_laudo=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert fralda_pcd.status == SaudeStatus.DIREITO_CONFIGURADO

    fralda_sem_criterio = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="fralda_geriatrica",
            indicacao_clinica="incontinencia_fraldas",
            idade=34,
            pcd_com_laudo=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert fralda_sem_criterio.status == SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO
    assert fralda_sem_criterio.gratuidade_percentual == 0

    dig_geral_ok = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=24,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            cadunico_ativo=True,
            renda_familiar_total=Decimal("436.00"),
            numero_membros_familia=2,
            possui_autorizacao_meu_sus=True,
            dias_desde_emissao_autorizacao=10,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert dig_geral_ok.status == SaudeStatus.DIREITO_CONFIGURADO
    assert "40 absorventes" in dig_geral_ok.quantidade_orientativa

    dig_estudante_menor16 = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=15,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            cadunico_ativo=True,
            estudante_rede_publica=True,
            renda_familiar_total=Decimal("1400.00"),
            numero_membros_familia=2,
            possui_autorizacao_meu_sus=True,
            dias_desde_emissao_autorizacao=20,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert dig_estudante_menor16.status == SaudeStatus.DIREITO_CONFIGURADO
    assert any("Menores de 16 anos" in item for item in dig_estudante_menor16.criterios_atendidos)

    dig_rua_ok = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=32,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            situacao_rua=True,
            cadunico_ativo=False,
            renda_familiar_total=Decimal("3000.00"),
            possui_autorizacao_meu_sus=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert dig_rua_ok.status == SaudeStatus.DIREITO_CONFIGURADO

    dig_fora_renda = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=28,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            cadunico_ativo=True,
            estudante_rede_publica=True,
            renda_familiar_total=Decimal("3000.00"),
            numero_membros_familia=2,
            possui_autorizacao_meu_sus=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert dig_fora_renda.status == SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO

    fora_elenco = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="outra_fora_elenco",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert fora_elenco.status == SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO


def test_social_delegation_and_checkup_no_duplication() -> None:
    params = load_params(date(2026, 10, 15))
    profile = HouseholdProfile(
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=6,
        membros=[
            PersonProfile(idade=65, renda_mensal=Decimal("0.00")),
            PersonProfile(
                idade=17,
                pessoa_que_menstrua=True,
                estudante_ensino_medio_publico=True,
            ),
        ],
    )
    direct_res = evaluate_farmacia_popular(profile, params)
    checkup = run_checkup(profile, reference_date=date(2026, 10, 15))
    fp_items = [p for p in checkup.programas if p.programa_id == "farmacia_popular"]
    assert len(fp_items) == 1
    assert fp_items[0].model_dump() == direct_res.model_dump()


def test_rename_componente_routing_all_paths() -> None:
    cbaf = run_rename_componente(
        RenameInput(
            componente_suspeito="nao_sei",
            perfil_doenca="atencao_primaria_comum",
            consta_farmacia_popular=True,
            receita_origem_particular=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert cbaf.componente_roteado == "cbaf"
    assert cbaf.exige_lme_pcdt is False
    assert cbaf.alternativa_farmacia_popular is True
    assert cbaf.status == SaudeStatus.DIREITO_CONFIGURADO

    cesaf = run_rename_componente(
        RenameInput(
            componente_suspeito="cesaf_estrategico",
            perfil_doenca="doenca_endemica_programa",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert cesaf.componente_roteado == "cesaf"
    assert cesaf.status == SaudeStatus.DIREITO_CONFIGURADO

    ceaf_ok = run_rename_componente(
        RenameInput(
            componente_suspeito="ceaf_especializado",
            perfil_doenca="doenca_rara_cronica_alto_custo",
            grupo_ceaf="grupo_1a",
            possui_lme_preenchido=True,
            dias_desde_emissao_lme=45,
            possui_exames_pcdt=True,
            possui_termo_esclarecimento_tcle=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ceaf_ok.componente_roteado == "ceaf_1a"
    assert ceaf_ok.exige_lme_pcdt is True
    assert ceaf_ok.lme_valido_para_entrada is True
    assert ceaf_ok.vigencia_autorizacao_meses == 6
    assert ceaf_ok.status == SaudeStatus.DIREITO_CONFIGURADO

    ceaf_lme_vencido = run_rename_componente(
        RenameInput(
            componente_suspeito="ceaf_especializado",
            perfil_doenca="doenca_rara_cronica_alto_custo",
            grupo_ceaf="grupo_1b",
            possui_lme_preenchido=True,
            dias_desde_emissao_lme=95,
            possui_exames_pcdt=True,
            possui_termo_esclarecimento_tcle=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ceaf_lme_vencido.componente_roteado == "ceaf_1b"
    assert ceaf_lme_vencido.lme_valido_para_entrada is False
    assert ceaf_lme_vencido.status == SaudeStatus.REQUER_DOCUMENTACAO

    ceaf_g3 = run_rename_componente(
        RenameInput(
            componente_suspeito="ceaf_especializado",
            grupo_ceaf="grupo_3",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ceaf_g3.componente_roteado == "ceaf_3"
    assert ceaf_g3.exige_lme_pcdt is False

    onco = run_rename_componente(
        RenameInput(
            componente_suspeito="oncologia_cacon_unacon",
            perfil_doenca="cancer_oncologia",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert onco.componente_roteado == "oncologia_cacon_unacon"
    assert len(onco.prazos_legais) == 2

    hosp = run_rename_componente(
        RenameInput(
            componente_suspeito="hospitalar",
            perfil_doenca="internacao_hospitalar",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert hosp.componente_roteado == "hospitalar_aih"

    nao_inc_com_anvisa = run_rename_componente(
        RenameInput(
            componente_suspeito="nao_incorporado",
            consta_na_rename=False,
            possui_registro_anvisa=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert nao_inc_com_anvisa.componente_roteado == "nao_incorporado_conitec"
    assert nao_inc_com_anvisa.status == SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL

    nao_inc_sem_anvisa = run_rename_componente(
        RenameInput(
            componente_suspeito="nao_incorporado",
            consta_na_rename=False,
            possui_registro_anvisa=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert nao_inc_sem_anvisa.status == SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO


def test_falta_sus_competencia_tema6_tema500_e_stf_1234() -> None:
    cbaf = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="incorporado_em_falta",
            componente_incorporado="cbaf_municipal",
            custo_anual_estimado_pmvg=Decimal("2400.00"),
            possui_negativa_ou_protocolo_administrativo=True,
            ja_registrou_ouvidoria_136=True,
            renda_familiar_mensal=Decimal("1621.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert cbaf.status == SaudeStatus.DIREITO_CONFIGURADO
    assert cbaf.requisitos_tema6_cumpridos == 0
    assert cbaf.requisitos_tema6_total == 0
    assert cbaf.competencia_judicial.justica_competente == "justica_estadual"
    assert cbaf.competencia_judicial.defensoria_indicada == "dpe"
    assert cbaf.competencia_judicial.rito_juizado == "juizado_especial_fazenda_publica"

    ceaf_1a = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="incorporado_atraso_ceaf",
            componente_incorporado="ceaf_1a_uniao",
            custo_anual_estimado_pmvg=Decimal("60000.00"),
            urgencia_risco_vida_ou_agravamento=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ceaf_1a.competencia_judicial.justica_competente == "justica_federal"
    assert ceaf_1a.competencia_judicial.defensoria_indicada == "dpu"
    assert ceaf_1a.competencia_judicial.rito_juizado == "juizado_especial_federal"
    assert ceaf_1a.competencia_judicial.percentual_ressarcimento_uniao == 100
    assert ceaf_1a.requisitos_tema6_total == 0

    t1234_federal = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("400000.00"),
            possui_negativa_ou_protocolo_administrativo=True,
            ilegalidade_ou_mora_conitec=True,
            sem_substituto_no_sus=True,
            evidencia_cientifica_alto_nivel=True,
            laudo_imprescindibilidade_clinica=True,
            incapacidade_financeira_paciente=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert t1234_federal.status == SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL
    assert t1234_federal.requisitos_tema6_cumpridos == 6
    assert t1234_federal.requisitos_tema6_total == 6
    assert t1234_federal.competencia_judicial.justica_competente == "justica_federal"
    assert t1234_federal.competencia_judicial.percentual_ressarcimento_uniao == 100
    assert t1234_federal.competencia_judicial.juizado_especial_cabivel is False

    t1234_estadual_onco = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("50000.00"),
            medicamento_oncologico=True,
            possui_negativa_ou_protocolo_administrativo=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert t1234_estadual_onco.status == SaudeStatus.REQUER_DOCUMENTACAO
    assert t1234_estadual_onco.requisitos_tema6_cumpridos == 1
    assert t1234_estadual_onco.requisitos_tema6_total == 6
    assert t1234_estadual_onco.competencia_judicial.justica_competente == "justica_estadual"
    assert t1234_estadual_onco.competencia_judicial.percentual_ressarcimento_uniao == 80

    t1234_estadual_geral = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("50000.00"),
            medicamento_oncologico=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert t1234_estadual_geral.competencia_judicial.percentual_ressarcimento_uniao == 65

    t1234_abaixo_7_sm = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("5000.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert t1234_abaixo_7_sm.competencia_judicial.percentual_ressarcimento_uniao == 0

    tema500_ok = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento="sem_registro_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("600000.00"),
            possui_negativa_ou_protocolo_administrativo=True,
            sem_substituto_no_sus=True,
            laudo_imprescindibilidade_clinica=True,
            incapacidade_financeira_paciente=True,
            mora_anvisa_ou_doenca_rara_sem_substituto=True,
            registro_agencia_estrangeira_renomada=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert tema500_ok.status == SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL
    assert tema500_ok.competencia_judicial.justica_competente == "justica_federal"
    assert tema500_ok.requisitos_tema6_cumpridos == 0
    assert tema500_ok.requisitos_tema6_total == 0
    _assert_no_double_brl(tema500_ok.model_dump())


@pytest.mark.parametrize(
    "pii_key",
    [
        "cpf",
        "cns",
        "cartao_sus",
        "numero_cns",
        "prontuario",
        "cid",
        "cid10",
        "cid11",
        "numero_lme",
        "numero_receita",
    ],
)
def test_saude_models_reject_pii(pii_key: str) -> None:
    with pytest.raises(ValidationError):
        FarmaciaPopularInput.model_validate({pii_key: "SENSIVEL"})
    with pytest.raises(ValidationError):
        RenameInput.model_validate({pii_key: "SENSIVEL"})
    with pytest.raises(ValidationError):
        FaltaSusInput.model_validate({pii_key: "SENSIVEL"})
