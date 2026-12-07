"""Orquestrador determinístico de check-up completo e módulos especializados."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.core.citations import AVISO_LEGAL as AVISO_LEGAL
from direitos_br.models import (
    AbonoSalarialInput,
    AbonoSalarialResult,
    AcreditaInput,
    AcreditaResult,
    AdicionaisCltInput,
    AdicionaisCltResult,
    CheckupReport,
    CnhSocialInput,
    CnhSocialResult,
    ComparadorCltPjInput,
    ComparadorCltPjResult,
    DecimoTerceiroInput,
    DecimoTerceiroResult,
    DistratoImovelInput,
    DistratoImovelResult,
    EducacaoEExtrasResult,
    EligibilityStatus,
    EmpregadoDomesticoInput,
    EmpregadoDomesticoResult,
    FeriasInput,
    FeriasResult,
    FgtsSaqueAniversarioInput,
    FgtsSaqueAniversarioResult,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    IncapacidadeTemporariaResult,
    InquilinatoInput,
    InquilinatoResult,
    InssProfile,
    InssSimulationResult,
    IsencaoVeiculoPcdInput,
    IsencaoVeiculoPcdResult,
    McmvInput,
    McmvResult,
    MeiInput,
    MeiResult,
    MoveBrasilInput,
    MoveBrasilResult,
    OnibusAnttInput,
    OnibusAnttResult,
    PaaInput,
    PaaResult,
    PasseLivrePcdInput,
    PasseLivrePcdResult,
    PeDeMeiaLicenciaturasInput,
    PeDeMeiaLicenciaturasResult,
    PensaoMorteInput,
    PensaoMorteResult,
    PrioridadesMeiaEntradaInput,
    PrioridadesMeiaEntradaResult,
    ProgramResult,
    PronafProfile,
    PronafResult,
    ProuniFiesInput,
    ProuniFiesResult,
    ReformaCasaBrasilInput,
    ReformaCasaBrasilResult,
    RescisaoCltInput,
    RescisaoCltResult,
    SalarioLiquidoInput,
    SalarioLiquidoResult,
    SalarioMaternidadeInput,
    SalarioMaternidadeResult,
    SeguroDefesoInput,
    SeguroDefesoResult,
    SeguroDesempregoInput,
    SeguroDesempregoResult,
    TarifasEGasResult,
    TransitoCtbInput,
    TransitoCtbResult,
)
from direitos_br.params import load_params
from direitos_br.rules.abono_salarial import evaluate_abono_salarial
from direitos_br.rules.acredita import evaluate_acredita
from direitos_br.rules.bolsa_familia import (
    bolsa_familia_to_program_result,
    evaluate_bolsa_familia,
)
from direitos_br.rules.bpc_loas import evaluate_bpc_loas
from direitos_br.rules.common import (
    household_cadunico_income,
    per_capita_display,
    quantize_brl,
)
from direitos_br.rules.contratos_imobiliarios import (
    evaluate_distrato_imovel,
    evaluate_inquilinato,
)
from direitos_br.rules.direitos_extras import (
    evaluate_carteira_pessoa_idoso,
    evaluate_farmacia_popular,
    evaluate_id_jovem,
    evaluate_isencao_concursos_enem,
)
from direitos_br.rules.direitos_pcd import (
    evaluate_isencao_veiculo_pcd,
    evaluate_passe_livre_pcd,
)
from direitos_br.rules.educacao_superior import (
    evaluate_pe_de_meia_licenciaturas,
    evaluate_prouni_fies,
)
from direitos_br.rules.ferias_decimo_terceiro import (
    evaluate_decimo_terceiro,
    evaluate_ferias,
)
from direitos_br.rules.fgts_saque_aniversario import evaluate_fgts_saque_aniversario
from direitos_br.rules.gas_do_povo import evaluate_gas_do_povo
from direitos_br.rules.inss_aposentadoria import evaluate_inss_retirement
from direitos_br.rules.inss_beneficios import (
    evaluate_incapacidade_temporaria,
    evaluate_pensao_morte,
    evaluate_salario_maternidade,
)
from direitos_br.rules.irpf_clt import evaluate_salario_liquido
from direitos_br.rules.mcmv import evaluate_mcmv
from direitos_br.rules.mei_clt_pj import evaluate_comparador_clt_pj, evaluate_mei
from direitos_br.rules.mobilidade_cidadania import (
    evaluate_onibus_antt,
    evaluate_prioridades_meia_entrada,
    evaluate_transito_ctb,
)
from direitos_br.rules.move_brasil import evaluate_move_brasil
from direitos_br.rules.paa import evaluate_paa
from direitos_br.rules.pe_de_meia import evaluate_pe_de_meia
from direitos_br.rules.programas_regionais import evaluate_cnh_social, evaluate_seguro_defeso
from direitos_br.rules.pronaf import evaluate_pronaf
from direitos_br.rules.reforma_casa_brasil import evaluate_reforma_casa_brasil
from direitos_br.rules.rescisao_clt import evaluate_rescisao_clt
from direitos_br.rules.seguro_desemprego import evaluate_seguro_desemprego
from direitos_br.rules.tarifas_sociais import (
    evaluate_tarifa_social_agua,
    evaluate_tarifa_social_energia,
)
from direitos_br.rules.trabalho_complementar import (
    evaluate_adicionais_clt,
    evaluate_empregado_domestico,
)


def run_tarifas_e_gas(
    profile: HouseholdProfile,
    reference_date: date | None = None,
) -> TarifasEGasResult:
    """Avalia Tarifa Social de Energia/Desconto Social, Água e Programa Gás do Povo."""
    params = load_params(reference_date)
    return TarifasEGasResult(
        versao_parametros=params.meta.version,
        energia=evaluate_tarifa_social_energia(profile, params),
        agua=evaluate_tarifa_social_agua(profile, params),
        gas_do_povo=evaluate_gas_do_povo(profile, params),
    )


def run_educacao_e_extras(
    profile: HouseholdProfile,
    reference_date: date | None = None,
) -> EducacaoEExtrasResult:
    """Avalia Pé-de-Meia, Farmácia Popular, ID Jovem, Carteira do Idoso e Isenção ENEM."""
    params = load_params(reference_date)
    return EducacaoEExtrasResult(
        versao_parametros=params.meta.version,
        pe_de_meia=evaluate_pe_de_meia(profile, params),
        farmacia_popular=evaluate_farmacia_popular(profile, params),
        id_jovem=evaluate_id_jovem(profile, params),
        carteira_pessoa_idoso=evaluate_carteira_pessoa_idoso(profile, params),
        isencao_concursos_enem=evaluate_isencao_concursos_enem(profile, params),
    )


def run_seguro_desemprego(
    profile: SeguroDesempregoInput,
    reference_date: date | None = None,
) -> SeguroDesempregoResult:
    """Avalia elegibilidade e parcelas do Seguro-Desemprego."""
    return evaluate_seguro_desemprego(profile, load_params(reference_date))


def run_abono_salarial(
    profile: AbonoSalarialInput,
    reference_date: date | None = None,
) -> AbonoSalarialResult:
    """Avalia elegibilidade e valor do Abono Salarial PIS/PASEP."""
    return evaluate_abono_salarial(profile, load_params(reference_date))


def run_inss_retirement(
    profile: InssProfile,
    reference_date: date | None = None,
) -> InssSimulationResult:
    """Simula regras de transição e gerais de aposentadoria no INSS (RGPS)."""
    return evaluate_inss_retirement(profile, load_params(reference_date))


def run_pronaf(
    profile: PronafProfile,
    reference_date: date | None = None,
) -> PronafResult:
    """Avalia enquadramento e linhas do PRONAF / Plano Safra da Agricultura Familiar."""
    return evaluate_pronaf(profile, load_params(reference_date))


def run_mcmv(
    profile: McmvInput,
    reference_date: date | None = None,
) -> McmvResult:
    """Avalia enquadramento, subsídio, juros e parcelas do Minha Casa, Minha Vida."""
    return evaluate_mcmv(profile, load_params(reference_date))


def run_salario_liquido(
    inp: SalarioLiquidoInput,
    reference_date: date | None = None,
) -> SalarioLiquidoResult:
    """Calcula INSS progressivo, IRRF com redução da Lei nº 15.270/2025 e salário líquido CLT."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_salario_liquido(inp, load_params(ref_date), reference_date=ref_date)


def run_rescisao_clt(
    inp: RescisaoCltInput,
    reference_date: date | None = None,
) -> RescisaoCltResult:
    """Calcula verbas rescisórias CLT, projeção do aviso prévio, tributos, multa e saque FGTS."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_rescisao_clt(inp, load_params(ref_date), reference_date=ref_date)


def run_ferias(
    inp: FeriasInput,
    reference_date: date | None = None,
) -> FeriasResult:
    """Calcula recibo de férias CLT, abono pecuniário isento, 1ª parcela do 13º, INSS e IRRF."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_ferias(inp, load_params(ref_date), reference_date=ref_date)


def run_decimo_terceiro(
    inp: DecimoTerceiroInput,
    reference_date: date | None = None,
) -> DecimoTerceiroResult:
    """Calcula 1ª e 2ª parcelas do 13º salário com tributação exclusiva e Lei 15.270/2025."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_decimo_terceiro(inp, load_params(ref_date), reference_date=ref_date)


def run_mei(
    inp: MeiInput,
    reference_date: date | None = None,
) -> MeiResult:
    """Calcula DAS-MEI, limite proporcional, tolerância de 20% e parcela isenta IRPF."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_mei(inp, load_params(ref_date), reference_date=ref_date)


def run_comparador_clt_pj(
    inp: ComparadorCltPjInput,
    reference_date: date | None = None,
) -> ComparadorCltPjResult:
    """Compara remuneração líquida anual/mensal CLT (c/ férias, 13º e FGTS) vs. PJ."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_comparador_clt_pj(inp, load_params(ref_date), reference_date=ref_date)


def run_incapacidade_temporaria(
    inp: IncapacidadeTemporariaInput,
    reference_date: date | None = None,
) -> IncapacidadeTemporariaResult:
    """Calcula Auxílio por Incapacidade Temporária (antigo auxílio-doença RGPS)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_incapacidade_temporaria(inp, load_params(ref_date), reference_date=ref_date)


def run_salario_maternidade(
    inp: SalarioMaternidadeInput,
    reference_date: date | None = None,
) -> SalarioMaternidadeResult:
    """Calcula Salário-Maternidade (CLT, MEI/CI pós-ADI 2.110 e segurada especial)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_salario_maternidade(inp, load_params(ref_date), reference_date=ref_date)


def run_pensao_morte(
    inp: PensaoMorteInput,
    reference_date: date | None = None,
) -> PensaoMorteResult:
    """Calcula Pensão por Morte do RGPS (cotas EC 103/2019 e tabela etária Portaria 424/2020)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_pensao_morte(inp, load_params(ref_date), reference_date=ref_date)


def run_prouni_fies(
    inp: ProuniFiesInput,
    reference_date: date | None = None,
) -> ProuniFiesResult:
    """Avalia elegibilidade para ProUni (100%/50%) e FIES / FIES Social."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_prouni_fies(inp, load_params(ref_date), reference_date=ref_date)


def run_pe_de_meia_licenciaturas(
    inp: PeDeMeiaLicenciaturasInput,
    reference_date: date | None = None,
) -> PeDeMeiaLicenciaturasResult:
    """Simula elegibilidade e valores acumulados do Pé-de-Meia Licenciaturas (CAPES/MEC)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_pe_de_meia_licenciaturas(inp, load_params(ref_date), reference_date=ref_date)


def run_paa(
    inp: PaaInput,
    reference_date: date | None = None,
) -> PaaResult:
    """Avalia elegibilidade, limites anuais e prioridades no PAA (Decreto nº 11.802/2023)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_paa(inp, load_params(ref_date), reference_date=ref_date)


def run_acredita(
    inp: AcreditaInput,
    reference_date: date | None = None,
) -> AcreditaResult:
    """Roteia entre Acredita no Primeiro Passo (CadÚnico) e ProCred 360 (MEI/ME)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_acredita(inp, load_params(ref_date), reference_date=ref_date)


def run_move_brasil(
    inp: MoveBrasilInput,
    reference_date: date | None = None,
) -> MoveBrasilResult:
    """Avalia elegibilidade, condições e checklist documental do Move Brasil."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_move_brasil(inp, load_params(ref_date), reference_date=ref_date)


def run_reforma_casa_brasil(
    inp: ReformaCasaBrasilInput,
    reference_date: date | None = None,
) -> ReformaCasaBrasilResult:
    """Simula enquadramento, juros, parcelas Price/SAC e regras do Reforma Casa Brasil."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_reforma_casa_brasil(inp, load_params(ref_date), reference_date=ref_date)


def run_fgts_saque_aniversario(
    inp: FgtsSaqueAniversarioInput,
    reference_date: date | None = None,
) -> FgtsSaqueAniversarioResult:
    """Calcula cota do FGTS Saque-Aniversário, impacto na rescisão e retorno de 25 meses."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_fgts_saque_aniversario(inp, load_params(ref_date), reference_date=ref_date)


def run_passe_livre_pcd(
    inp: PasseLivrePcdInput,
    reference_date: date | None = None,
) -> PasseLivrePcdResult:
    """Executa avaliação determinística do Passe Livre Interestadual Digital PcD."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_passe_livre_pcd(inp, load_params(ref_date), reference_date=ref_date)


def run_isencao_veiculo_pcd(
    inp: IsencaoVeiculoPcdInput,
    reference_date: date | None = None,
) -> IsencaoVeiculoPcdResult:
    """Executa simulação federal de isenção tributária PcD (IPI / LC 214 + IOF) e alerta UF."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_isencao_veiculo_pcd(inp, load_params(ref_date), reference_date=ref_date)


def run_cnh_social(
    inp: CnhSocialInput,
    reference_date: date | None = None,
) -> CnhSocialResult:
    """Executa avaliação federal preliminar da CNH Social (Lei nº 15.153/2025)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_cnh_social(inp, load_params(ref_date), reference_date=ref_date)


def run_seguro_defeso(
    inp: SeguroDefesoInput,
    reference_date: date | None = None,
) -> SeguroDefesoResult:
    """Executa avaliação federal do Seguro-Defeso ao pescador artesanal (MTE)."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    return evaluate_seguro_defeso(inp, load_params(ref_date), reference_date=ref_date)


def run_inquilinato(
    inp: InquilinatoInput,
    reference_date: date | None = None,
) -> InquilinatoResult:
    """Executa avaliacao deterministica pela Lei do Inquilinato (Lei no 8.245/1991)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_inquilinato(inp, load_params(ref_date), reference_date=ref_date)


def run_distrato_imovel(
    inp: DistratoImovelInput,
    reference_date: date | None = None,
) -> DistratoImovelResult:
    """Executa simulacao deterministica de Distrato Imobiliario (Lei no 13.786/2018)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_distrato_imovel(inp, load_params(ref_date), reference_date=ref_date)


def run_empregado_domestico(
    inp: EmpregadoDomesticoInput,
    reference_date: date | None = None,
) -> EmpregadoDomesticoResult:
    """Calcula Guia DAE eSocial e custo real do empregado domestico (LC no 150/2015)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_empregado_domestico(inp, load_params(ref_date), reference_date=ref_date)


def run_adicionais_clt(
    inp: AdicionaisCltInput,
    reference_date: date | None = None,
) -> AdicionaisCltResult:
    """Calcula horas extras, noturno, insalubridade/periculosidade, DSR e estabilidades CLT."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_adicionais_clt(inp, load_params(ref_date), reference_date=ref_date)


def run_onibus_antt(
    inp: OnibusAnttInput,
    reference_date: date | None = None,
) -> OnibusAnttResult:
    """Avalia gratuidade/desconto, cancelamento, atraso e bagagem ANTT (Res. 6.033/2023)."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_onibus_antt(inp, load_params(ref_date), reference_date=ref_date)


def run_transito_ctb(
    inp: TransitoCtbInput,
    reference_date: date | None = None,
) -> TransitoCtbResult:
    """Avalia multa, desconto 20%/40% SNE, teto CNH 20/30/40, art. 267 e decadencia CTB."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_transito_ctb(inp, load_params(ref_date), reference_date=ref_date)


def run_prioridades_meia_entrada(
    inp: PrioridadesMeiaEntradaInput,
    reference_date: date | None = None,
) -> PrioridadesMeiaEntradaResult:
    """Avalia atendimento prioritario, superprioridade 80+, meia-entrada e tramitacao."""
    ref_date = reference_date if reference_date is not None else date.today()
    return evaluate_prioridades_meia_entrada(inp, load_params(ref_date), reference_date=ref_date)


def run_checkup(
    profile: HouseholdProfile,
    reference_date: date | None = None,
) -> CheckupReport:
    """Executa o check-up completo determinístico nos 11 programas sociais federais."""
    ref_date = reference_date if reference_date is not None else date.today()
    params = load_params(ref_date)

    total_membros = len(profile.membros)
    renda_familiar = quantize_brl(household_cadunico_income(profile, params))
    renda_pc = per_capita_display(renda_familiar, total_membros)

    bf_result = evaluate_bolsa_familia(profile, params)
    bpc_result = evaluate_bpc_loas(profile, params)

    programas: list[ProgramResult] = [
        bolsa_familia_to_program_result(bf_result),
        bpc_result.bpc_programa,
        bpc_result.auxilio_inclusao_programa,
        evaluate_tarifa_social_energia(profile, params),
        evaluate_tarifa_social_agua(profile, params),
        evaluate_gas_do_povo(profile, params),
        evaluate_pe_de_meia(profile, params),
        evaluate_farmacia_popular(profile, params),
        evaluate_id_jovem(profile, params),
        evaluate_carteira_pessoa_idoso(profile, params),
        evaluate_isencao_concursos_enem(profile, params),
    ]

    total_elegiveis = sum(1 for p in programas if p.status == EligibilityStatus.ELIGIBLE)
    total_pendentes = sum(
        1 for p in programas if p.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    )
    total_judiciais = sum(
        1 for p in programas if p.status == EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL
    )
    total_recebidos = sum(1 for p in programas if p.status == EligibilityStatus.ALREADY_RECEIVING)

    active_cash_statuses = {
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
        EligibilityStatus.ALREADY_RECEIVING,
    }
    bpc_ja_ativo = bpc_result.bpc_programa.status == EligibilityStatus.ALREADY_RECEIVING
    total_mensal = quantize_brl(
        sum(
            (
                p.valor_mensal_estimado
                for p in programas
                if p.status in active_cash_statuses
                and p.valor_mensal_estimado is not None
                and not (bpc_ja_ativo and p.programa_id == "auxilio_inclusao")
            ),
            start=Decimal("0.00"),
        )
    )
    total_anual = quantize_brl(
        sum(
            (
                p.valor_anual_estimado
                for p in programas
                if p.status in active_cash_statuses
                and p.valor_anual_estimado is not None
                and not (bpc_ja_ativo and p.programa_id == "auxilio_inclusao")
            ),
            start=Decimal("0.00"),
        )
    )

    return CheckupReport(
        versao_parametros=params.meta.version,
        data_referencia=ref_date,
        salario_minimo=params.salario_minimo.valor,
        total_membros=total_membros,
        renda_familiar_cadunico=renda_familiar,
        renda_per_capita_cadunico=renda_pc,
        programas=programas,
        total_elegiveis=total_elegiveis,
        total_pendentes_cadunico=total_pendentes,
        total_via_judicial=total_judiciais,
        total_ja_recebidos=total_recebidos,
        total_mensal_estimado=total_mensal,
        total_anual_estimado=total_anual,
        aviso_legal=AVISO_LEGAL,
    )
