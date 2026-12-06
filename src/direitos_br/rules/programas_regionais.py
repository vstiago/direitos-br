"""Regras determinísticas para Programas Federais com Execução Estadual/Regional."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import (
    CnhSocialInput,
    CnhSocialResult,
    EligibilityStatus,
    SeguroDefesoInput,
    SeguroDefesoResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl, within_per_capita_limit


def _resolve_ref_date(raw_date: date | None, override: date | None) -> date:
    if override is not None:
        return override
    if raw_date is not None:
        return raw_date
    return date.today()


def evaluate_cnh_social(
    inp: CnhSocialInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> CnhSocialResult:
    """Avalia critério federal preliminar da CNH Social sem sobreprometer edital estadual."""
    ref_date = _resolve_ref_date(inp.reference_date, reference_date)
    cs = params.cnh_social
    sm = params.salario_minimo.valor

    limite_per_capita = quantize_brl(sm * cs.renda_per_capita_max_sm)
    limite_familiar_total = quantize_brl(sm * cs.renda_familiar_total_max_sm)
    renda_per_capita = quantize_brl(inp.renda_familiar_bruta_mensal / Decimal(inp.membros_familia))

    atende_per_capita = within_per_capita_limit(
        inp.renda_familiar_bruta_mensal,
        inp.membros_familia,
        limite_per_capita,
    )
    atende_familiar_total = inp.renda_familiar_bruta_mensal <= limite_familiar_total
    atende_renda = atende_per_capita or atende_familiar_total

    toxicologico_obrigatorio = (
        cs.exige_toxicologico_primeira_cnh_ab
        and inp.modalidade_pretendida == "primeira_habilitacao_a_b"
    )

    aviso_estadual = (
        "Critério federal atendido como piso nacional; contudo, a seleção de vagas, prazos e "
        "critérios complementares de prioridade dependem de edital aberto pelo Detran de "
        "cada UF (custeio com receitas de multas de trânsito - CTB art. 320)."
    )

    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    proximos_passos: list[str] = []
    audit_trail: list[str] = [
        f"Versão {params.meta.version}: piso CadÚnico até {format_brl(limite_per_capita)} "
        f"per capita ou {format_brl(limite_familiar_total)} totais.",
        f"Renda informada: {format_brl(inp.renda_familiar_bruta_mensal)} para "
        f"{inp.membros_familia} integrante(s) -> {format_brl(renda_per_capita)} per capita.",
    ]

    if inp.idade < cs.idade_minima_anos:
        motivos.append(
            f"Idade ({inp.idade} anos) inferior à mínima legal de {cs.idade_minima_anos} anos "
            "(CTB art. 140)."
        )
    if cs.exige_alfabetizacao and not inp.sabe_ler_e_escrever:
        motivos.append("CTB art. 140 exige saber ler e escrever para obter habilitação.")
    if not atende_renda:
        motivos.append(
            f"Renda familiar ({format_brl(inp.renda_familiar_bruta_mensal)}; per capita "
            f"{format_brl(renda_per_capita)}) supera os limites federais do CadÚnico "
            f"({format_brl(limite_per_capita)} per capita ou "
            f"{format_brl(limite_familiar_total)} totais)."
        )
    if toxicologico_obrigatorio and not inp.apto_exame_toxicologico:
        motivos.append(
            "Exame toxicológico com resultado negativo é obrigatório para 1ª habilitação nas "
            "categorias A ou B (CTB art. 148-A, § 10, incluído pela Lei nº 15.153/2025)."
        )

    if motivos:
        status = EligibilityStatus.INELIGIBLE
        elegivel_federal = False
        proximos_passos.append(
            "Regularizar os requisitos do CTB ou verificar outras modalidades após atingir o "
            "enquadramento legal."
        )
    else:
        elegivel_federal = True
        if cs.exige_cadunico_ativo and not inp.cadunico_ativo:
            pendencias.append("Manter ou ativar inscrição no CadÚnico junto ao CRAS.")
        if not inp.possui_cpf_regular:
            pendencias.append("Regularizar a situação cadastral do CPF na Receita Federal.")
        if cs.execucao_estadual_depende_edital_detran and not inp.edital_detran_uf_aberto:
            pendencias.append(
                "Aguardar publicação/abertura do edital estadual da CNH Social no Detran da "
                "sua UF para inscrição oficial."
            )

        if cs.exige_cadunico_ativo and not inp.cadunico_ativo:
            status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        elif pendencias:
            status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        else:
            status = EligibilityStatus.ELIGIBLE

        if toxicologico_obrigatorio:
            alerts.append(
                "Para 1ª CNH categorias A ou B, a Lei nº 15.153/2025 passou a exigir exame "
                "toxicológico (CTB art. 148-A, § 10)."
            )
        alerts.append(f"Fonte legal de financiamento: {cs.fonte_custeio}.")
        proximos_passos.append(
            "Acompanhar o portal oficial do Detran do seu estado e verificar se o edital local "
            "prevê critérios extras de desempate."
        )

    return CnhSocialResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        status=status,
        elegivel_criterio_federal_base=elegivel_federal,
        depende_edital_detran_uf=cs.execucao_estadual_depende_edital_detran,
        edital_detran_uf_aberto=inp.edital_detran_uf_aberto,
        renda_familiar_bruta_mensal=quantize_brl(inp.renda_familiar_bruta_mensal),
        membros_familia=inp.membros_familia,
        renda_per_capita_estimada=renda_per_capita,
        limite_per_capita_cadunico=limite_per_capita,
        limite_familiar_total_cadunico=limite_familiar_total,
        exame_toxicologico_obrigatorio=toxicologico_obrigatorio,
        fonte_custeio_federal=cs.fonte_custeio,
        aviso_execucao_estadual=aviso_estadual,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=cs.legal_basis,
    )


def evaluate_seguro_defeso(
    inp: SeguroDefesoInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> SeguroDefesoResult:
    """Avalia critérios federais do Seguro-Defeso com ressalva de calendário regional."""
    ref_date = _resolve_ref_date(inp.reference_date, reference_date)
    sd = params.seguro_defeso
    sm = params.salario_minimo.valor

    valor_parcela = quantize_brl(sm * sd.valor_parcela_sm)
    parcelas_estimadas = min(inp.meses_duracao_defeso_estimada, sd.max_parcelas_anuais)
    valor_total_estimado = quantize_brl(valor_parcela * Decimal(parcelas_estimadas))

    if inp.dias_relativos_ao_inicio_defeso is None:
        dentro_janela = True
    else:
        dentro_janela = (
            -sd.prazo_pedido_dias_antes_inicio
            <= inp.dias_relativos_ao_inicio_defeso
            <= sd.prazo_pedido_dias_apos_inicio
        )

    aviso_calendario = (
        "Os períodos exatos de defeso ou piracema dependem de portaria específica para a "
        "espécie, estado (UF) e bacia hidrográfica. Confirme a vigência local antes de "
        "protocolar o requerimento."
    )

    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    proximos_passos: list[str] = []
    audit_trail: list[str] = [
        f"Versão {params.meta.version}: parcela = {format_brl(valor_parcela)} "
        f"(1 SM), máximo anual de {sd.max_parcelas_anuais} parcelas (Lei nº 15.399/2026).",
        f"Gestão operacional federal atribuída ao {sd.orgao_gestor} (Lei nº 15.265/2025).",
    ]

    if not inp.pescador_artesanal_exclusivo:
        motivos.append(
            "O Seguro-Defeso exige dedicação exclusiva à pesca artesanal, sem vínculo "
            "empregatício contínuo."
        )
    if inp.possui_outra_fonte_renda:
        motivos.append(
            "Benefício vedado a quem possui outra fonte de renda diversa da pesca artesanal."
        )
    if inp.recebe_outro_beneficio_continuado and not inp.beneficio_cumulavel_pensao_ou_acidente:
        motivos.append(
            "Não cumulável com outro benefício previdenciário ou assistencial continuado, "
            "exceto pensão por morte ou auxílio-acidente."
        )
    if inp.rgp_ativo_homologado_meses < sd.meses_minimos_rgp_homologado:
        motivos.append(
            f"RGP ativo e homologado há {inp.rgp_ativo_homologado_meses} mês(es), abaixo do "
            f"mínimo legal de {sd.meses_minimos_rgp_homologado} meses."
        )
    if inp.meses_comprovacao_venda_ou_gps_12m < sd.meses_comprovacao_venda_ou_gps_min:
        motivos.append(
            f"Comprovação de venda de pescado ou GPS em "
            f"{inp.meses_comprovacao_venda_ou_gps_12m} mês(es), abaixo do mínimo de "
            f"{sd.meses_comprovacao_venda_ou_gps_min} meses nos últimos "
            f"{sd.janela_apuracao_meses} meses."
        )
    if not inp.municipio_coberto_pelo_defeso:
        motivos.append(
            "O município de residência/atuação precisa constar da portaria de defeso da "
            "respectiva área pesqueira."
        )
    if not dentro_janela:
        motivos.append(
            f"Requerimento fora da janela legal: de {sd.prazo_pedido_dias_antes_inicio} dias "
            f"antes até {sd.prazo_pedido_dias_apos_inicio} dias após o início do defeso."
        )

    if motivos:
        status = EligibilityStatus.INELIGIBLE
        elegivel_federal = False
        parcelas_estimadas = 0
        valor_total_estimado = Decimal("0.00")
        proximos_passos.append(
            "Regularizar o RGP, os recolhimentos previdenciários (GPS/venda de pescado) ou "
            "verificar a janela oficial do defeso."
        )
    else:
        elegivel_federal = True
        if sd.exige_cadunico_ativo_sem_teto_renda and not inp.cadunico_ativo:
            pendencias.append(
                "Ativar inscrição no CadÚnico no CRAS (exigida pela Lei nº 15.399/2026, sem "
                "teto de renda para pescador artesanal)."
            )
        if sd.exige_biometria and not inp.biometria_regular:
            pendencias.append("Regularizar validação biométrica para desbloqueio do benefício.")
        if sd.exige_reap and not inp.reap_regular:
            pendencias.append(
                "Entregar ou regularizar o Relatório de Exercício da Atividade Pesqueira (REAP)."
            )
        if not inp.calendario_defeso_uf_confirmado:
            pendencias.append(
                "Confirmar a portaria vigente de defeso/piracema na sua UF, espécie e bacia "
                "hidrográfica."
            )

        if sd.exige_cadunico_ativo_sem_teto_renda and not inp.cadunico_ativo:
            status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        elif pendencias:
            status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        else:
            status = EligibilityStatus.ELIGIBLE

        if inp.meses_duracao_defeso_estimada > sd.max_parcelas_anuais:
            alerts.append(
                f"Duração informada de {inp.meses_duracao_defeso_estimada} meses supera o teto "
                f"anual de {sd.max_parcelas_anuais} parcelas instituído pela Lei nº 15.399/2026."
            )
        alerts.append(
            f"Conforme Lei nº 15.265/2025 (art. 37), a operacionalização do Seguro-Defeso "
            f"compete ao {sd.orgao_gestor}."
        )
        alerts.append(
            "A exigência de CadÚnico pela Lei nº 15.399/2026 é cadastral e não impõe limite "
            "máximo de renda familiar."
        )
        proximos_passos.append(
            f"Solicitar via {sd.orgao_gestor} entre {sd.prazo_pedido_dias_antes_inicio} dias "
            f"antes e {sd.prazo_pedido_dias_apos_inicio} dias após o início do defeso local."
        )

    return SeguroDefesoResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        status=status,
        elegivel_criterio_federal_base=elegivel_federal,
        calendario_defeso_uf_confirmado=inp.calendario_defeso_uf_confirmado,
        valor_parcela_mensal=valor_parcela,
        parcelas_estimadas=parcelas_estimadas,
        max_parcelas_anuais=sd.max_parcelas_anuais,
        valor_total_estimado=valor_total_estimado,
        dentro_janela_requerimento=dentro_janela,
        orgao_gestor=sd.orgao_gestor,
        aviso_calendario_regional=aviso_calendario,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=sd.legal_basis,
    )
