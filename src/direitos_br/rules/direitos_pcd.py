"""Regras determinísticas para Direitos PcD (Passe Livre Digital e Isenção de Veículo)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import (
    EligibilityStatus,
    IsencaoVeiculoPcdInput,
    IsencaoVeiculoPcdResult,
    PasseLivrePcdInput,
    PasseLivrePcdResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl, within_per_capita_limit

ZERO = Decimal("0.00")


def _resolve_ref_date(raw_date: date | None, override: date | None) -> date:
    if override is not None:
        return override
    if raw_date is not None:
        return raw_date
    return date.today()


def evaluate_passe_livre_pcd(
    inp: PasseLivrePcdInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> PasseLivrePcdResult:
    """Avalia elegibilidade ao Passe Livre Interestadual Digital PcD."""
    ref_date = _resolve_ref_date(inp.reference_date, reference_date)
    pl = params.passe_livre_pcd
    sm = params.salario_minimo.valor
    limite_per_capita = quantize_brl(sm * pl.renda_per_capita_max_sm)
    renda_per_capita = quantize_brl(inp.renda_familiar_bruta_mensal / Decimal(inp.membros_familia))
    atende_renda = within_per_capita_limit(
        inp.renda_familiar_bruta_mensal,
        inp.membros_familia,
        limite_per_capita,
    )
    comprovacao_renda_ok = inp.cadunico_ativo or inp.consta_api_renda_inss_ate_1sm

    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    proximos_passos: list[str] = []
    audit_trail: list[str] = [
        f"Versão {params.meta.version}: SM = {format_brl(sm)}; teto per capita = "
        f"{format_brl(limite_per_capita)}.",
        f"Renda familiar {format_brl(inp.renda_familiar_bruta_mensal)} para "
        f"{inp.membros_familia} integrante(s) -> {format_brl(renda_per_capita)} per capita.",
    ]

    if not inp.possui_deficiencia_pcd:
        motivos.append("Benefício exclusivo para pessoas com deficiência (Lei nº 8.899/1994).")
    if not atende_renda:
        motivos.append(
            f"Renda familiar per capita estimada ({format_brl(renda_per_capita)}) "
            f"supera o limite de 1 SM ({format_brl(limite_per_capita)})."
        )

    if (
        inp.precisa_acompanhante
        and inp.acompanhantes_cadastrados > pl.max_acompanhantes_cadastrados
    ):
        alerts.append(
            f"O cadastro digital permite até {pl.max_acompanhantes_cadastrados} acompanhantes "
            f"pré-cadastrados, viajando no máximo {pl.max_acompanhantes_por_viagem} por trecho."
        )

    acompanhante_ok = inp.precisa_acompanhante and inp.atestado_acompanhante_medico_cfm

    if motivos:
        status = EligibilityStatus.INELIGIBLE
        elegivel = False
        proximos_passos.append(
            "Verificar outros benefícios assistenciais ou previdenciários se houver queda "
            "futura na renda familiar per capita."
        )
    elif inp.ja_possui_passe_livre_ativo:
        status = EligibilityStatus.ALREADY_RECEIVING
        elegivel = True
        alerts.append(
            f"Reservar bilhete gratuito no modal {inp.modal_viagem} com antecedência mínima de "
            f"{pl.antecedencia_minima_reserva_horas} horas (mínimo de "
            f"{pl.vagas_gratuitas_min_por_veiculo} vagas por veículo/embarcação)."
        )
        if inp.precisa_acompanhante and not inp.atestado_acompanhante_medico_cfm:
            pendencias.append(
                "Necessidade de acompanhante requer atestado emitido por médico no CFM "
                "com autenticação gov.br."
            )
        proximos_passos.append(
            f"Acessar o portal digital {pl.portal_url} com login gov.br para emissão de "
            "voucher interestadual."
        )
    else:
        if not comprovacao_renda_ok:
            pendencias.append(
                "Ativar/atualizar o CadÚnico no CRAS ou confirmar os dados de renda via "
                "API do INSS no pedido digital."
            )
        if not inp.registro_referencia_pcd:
            pendencias.append(
                "Obter o Registro de Referência PcD ou inserir avaliação biopsicossocial/"
                "laudo médico no gov.br."
            )
        if inp.precisa_acompanhante and not inp.atestado_acompanhante_medico_cfm:
            pendencias.append(
                "Providenciar atestado médico no CFM (login gov.br) comprovando necessidade "
                "de acompanhante em viagem."
            )

        if not comprovacao_renda_ok:
            status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        elif pendencias:
            status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        else:
            status = EligibilityStatus.ELIGIBLE

        elegivel = True
        alerts.append(
            f"Prazo estimado de análise digital pelas Portarias Interministeriais nº 2 e "
            f"nº 3/2026: até {pl.prazo_analise_dias} dias."
        )
        alerts.append(
            f"Direito mínimo de {pl.vagas_gratuitas_min_por_veiculo} assentos gratuitos por "
            f"veículo/viagem ({inp.modal_viagem}), com reserva até "
            f"{pl.antecedencia_minima_reserva_horas}h antes da partida."
        )
        proximos_passos.append(
            f"Protocolar solicitação em {pl.portal_url} com conta gov.br (nível prata ou ouro "
            "recomendado para integração automática)."
        )

    return PasseLivrePcdResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        status=status,
        elegivel_beneficio=elegivel,
        renda_familiar_bruta_mensal=quantize_brl(inp.renda_familiar_bruta_mensal),
        membros_familia=inp.membros_familia,
        renda_per_capita_estimada=renda_per_capita,
        limite_renda_per_capita=limite_per_capita,
        comprovacao_renda_via_cadunico_ou_inss=comprovacao_renda_ok,
        modal_viagem=inp.modal_viagem,
        vagas_gratuitas_min_por_veiculo=pl.vagas_gratuitas_min_por_veiculo,
        antecedencia_minima_reserva_horas=pl.antecedencia_minima_reserva_horas,
        acompanhante_direito_habilitado=acompanhante_ok,
        max_acompanhantes_cadastrados=pl.max_acompanhantes_cadastrados,
        max_acompanhantes_por_viagem=pl.max_acompanhantes_por_viagem,
        prazo_analise_dias=pl.prazo_analise_dias,
        portal_solicitacao=pl.portal_url,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=pl.legal_basis,
    )


def evaluate_isencao_veiculo_pcd(
    inp: IsencaoVeiculoPcdInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> IsencaoVeiculoPcdResult:
    """Avalia isenção federal (IPI / LC 214 + IOF) e separa referência estadual de ICMS/IPVA."""
    ref_date = _resolve_ref_date(inp.reference_date, reference_date)
    iv = params.isencao_veiculo_pcd

    preco_publico = quantize_brl(inp.preco_publico_veiculo)
    custo_adaptacao = quantize_brl(inp.custo_adaptacao_veicular)
    preco_considerado = max(ZERO, quantize_brl(preco_publico - custo_adaptacao))
    intervalo_meses = iv.intervalo_aquisicao_anos * 12

    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    proximos_passos: list[str] = []
    audit_trail: list[str] = [
        f"Regime federal vigente ({params.meta.version}): {iv.regime_federal}.",
        f"Preço público {format_brl(preco_publico)} - adaptação "
        f"{format_brl(custo_adaptacao)} = {format_brl(preco_considerado)} "
        f"(teto {format_brl(iv.teto_preco_veiculo)}).",
    ]

    if not inp.fabricacao_nacional and iv.exige_fabricacao_nacional:
        motivos.append(
            "A isenção federal de veículo PcD exige fabricação nacional (ou origem "
            "equiparada por acordo internacional reconhecido pela Receita Federal)."
        )
    if inp.numero_portas < iv.min_portas_veiculo:
        motivos.append(
            f"O automóvel precisa ter no mínimo {iv.min_portas_veiculo} portas, "
            "incluindo o acesso ao porta-malas."
        )
    if preco_considerado > iv.teto_preco_veiculo:
        motivos.append(
            f"Valor considerado do veículo ({format_brl(preco_considerado)}) supera o "
            f"teto legal federal de {format_brl(iv.teto_preco_veiculo)}."
        )
    if (
        inp.meses_desde_ultima_aquisicao_com_isencao is not None
        and inp.meses_desde_ultima_aquisicao_com_isencao < intervalo_meses
        and not inp.teve_perda_total_ou_furto_veiculo_anterior
    ):
        motivos.append(
            f"Carência de {iv.intervalo_aquisicao_anos} anos ({intervalo_meses} meses) desde "
            "a última aquisição com isenção não cumprida, salvo perda total/furto/roubo."
        )

    reforma = iv.regime_federal == "reforma_tributaria_lc214"
    tributo_principal = (
        "CBS e IBS (alíquota zero até R$ 100 mil) + Imposto Seletivo (zero até R$ 200 mil)"
        if reforma
        else "IPI (isenção integral até R$ 200 mil - Lei nº 8.989/1995)"
    )

    if motivos:
        status = EligibilityStatus.INELIGIBLE
        elegivel_federal = False
        parcela_isenta = ZERO
        parcela_excedente = ZERO
        elegivel_is = False
        elegivel_iof = False
        proximos_passos.append(
            "Ajustar modelo para veículo nacional >= 4 portas dentro do teto de "
            f"{format_brl(iv.teto_preco_veiculo)} ou aguardar o prazo de "
            f"{iv.intervalo_aquisicao_anos} anos."
        )
    else:
        elegivel_federal = True
        if not inp.possui_laudo_medico_pcd:
            status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
            pendencias.append(
                "Providenciar laudo médico PcD conforme padrão da Receita Federal (SISEN) "
                "para protocolo do pedido."
            )
        else:
            status = EligibilityStatus.ELIGIBLE

        parcela_isenta = min(preco_considerado, iv.limite_parcela_beneficio_federal)
        if reforma and preco_considerado > iv.limite_parcela_beneficio_federal:
            parcela_excedente = quantize_brl(
                preco_considerado - iv.limite_parcela_beneficio_federal
            )
            alerts.append(
                f"Na LC nº 214/2025 (redação LC nº 227/2026), a alíquota zero de CBS/IBS "
                f"incide até {format_brl(iv.limite_parcela_beneficio_federal)}; a parcela "
                f"excedente de {format_brl(parcela_excedente)} é tributada normalmente, "
                f"mantendo Imposto Seletivo zerado até {format_brl(iv.teto_imposto_seletivo)}."
            )
        else:
            parcela_excedente = ZERO

        elegivel_is = reforma and preco_considerado <= iv.teto_imposto_seletivo

        elegivel_iof = (
            inp.financiamento_bancario
            and inp.tipo_deficiencia == "fisica"
            and inp.potencia_cv <= iv.iof_potencia_max_cv
            and not inp.ja_utilizou_isencao_iof
        )
        if inp.financiamento_bancario and not elegivel_iof:
            if inp.tipo_deficiencia != "fisica":
                alerts.append(
                    "Isenção de IOF (Lei nº 8.383/1991, art. 72, IV) aplica-se apenas a "
                    "deficiência física; não abrange esta categoria."
                )
            elif inp.potencia_cv > iv.iof_potencia_max_cv:
                alerts.append(
                    f"Isenção de IOF não aplicada: potência de {inp.potencia_cv} cv excede o "
                    f"teto legal de {iv.iof_potencia_max_cv} cv."
                )
            elif inp.ja_utilizou_isencao_iof:
                alerts.append(
                    "Isenção de IOF não aplicada: benefício federal concedido apenas 1 vez na vida."
                )

        if inp.grau_leve_ou_tea_nivel_1 and iv.inclui_deficiencia_leve_e_tea_nivel_1:
            alerts.append(
                "Deficiência de grau leve e TEA nível 1 contemplados na isenção federal "
                "conforme julgamento do STF nas ADIs nº 7.779 e nº 7.790."
            )
        if not iv.exige_adaptacao_veicular:
            alerts.append(
                "Não se exige adaptação veicular ou restrição na CNH para fruição da isenção "
                "federal (LC nº 227/2026 e jurisprudência do STJ)."
            )
        alerts.append(
            f"Carta de autorização federal tem validade de "
            f"{iv.validade_carta_autorizacao_dias} dias após emissão no SISEN."
        )
        proximos_passos.append(
            "Protocolar requerimento no sistema SISEN da Receita Federal com conta gov.br "
            "antes do faturamento do veículo na concessionária."
        )

    if preco_considerado <= iv.icms_ref_teto_isencao_total:
        icms_ref = "isencao_total_ate_70k"
    elif preco_considerado <= iv.icms_ref_teto_isencao_parcial:
        icms_ref = "isencao_parcial_ate_70k"
    else:
        icms_ref = "fora_do_teto_nacional"

    aviso_uf = (
        f"ICMS (Convênio ICMS nº 38/2012 prorrogado pelo nº 133/2026 até "
        f"{iv.icms_convenio_vigente_ate}: referência nacional até "
        f"{format_brl(iv.icms_ref_teto_isencao_total)} integral e "
        f"{format_brl(iv.icms_ref_teto_isencao_parcial)} parcial) e IPVA dependem da "
        "legislação de cada estado (UF). Verifique as regras da SEFAZ e DETRAN locais."
    )
    if inp.tipo_deficiencia in {"auditiva", "visual_monocular"}:
        aviso_uf += (
            f" Atenção: a inclusão de '{inp.tipo_deficiencia}' no ICMS e IPVA varia "
            "significativamente entre UFs."
        )

    return IsencaoVeiculoPcdResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        regime_federal=iv.regime_federal,
        status=status,
        elegivel_tributo_federal=elegivel_federal,
        tributo_federal_principal=tributo_principal,
        preco_publico_veiculo=preco_publico,
        custo_adaptacao_veicular=custo_adaptacao,
        preco_veiculo_considerado=preco_considerado,
        teto_preco_veiculo=iv.teto_preco_veiculo,
        limite_parcela_beneficio_federal=iv.limite_parcela_beneficio_federal,
        parcela_base_beneficio_federal_isenta=parcela_isenta,
        parcela_excedente_tributada_cbs_ibs=parcela_excedente,
        elegivel_isencao_imposto_seletivo=elegivel_is,
        elegivel_isencao_iof=elegivel_iof,
        validade_carta_autorizacao_dias=iv.validade_carta_autorizacao_dias,
        intervalo_aquisicao_anos=iv.intervalo_aquisicao_anos,
        icms_referencia_enquadramento=icms_ref,
        icms_ref_teto_isencao_total=iv.icms_ref_teto_isencao_total,
        icms_ref_teto_isencao_parcial=iv.icms_ref_teto_isencao_parcial,
        icms_convenio_vigente_ate=iv.icms_convenio_vigente_ate,
        aviso_estadual_icms_ipva=aviso_uf,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=iv.legal_basis,
    )
