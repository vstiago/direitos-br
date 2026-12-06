"""Regras determinísticas e checklist do Programa Move Brasil (MDIC / BNDES)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, MoveBrasilInput, MoveBrasilResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl

ZERO = Decimal("0.00")

AVISO_ANALISE_BANCARIA = (
    "A aprovação da elegibilidade no Programa Move Brasil (resposta em até 10 dias úteis via "
    "gov.br) não garante a aprovação do financiamento. A concessão do crédito, exigência de "
    "entrada e valor final dependem da análise cadastral e de risco da instituição financeira "
    "parceira."
)

COMPATIBLE_PROFILES: dict[str, frozenset[str]] = {
    "caminhoes_onibus": frozenset(
        {"caminhoneiro_autonomo", "cooperativado_carga", "empresa_transporte"}
    ),
    "aplicativos_taxistas": frozenset({"motorista_aplicativo", "taxista", "cooperativa_taxi"}),
    "entregadores_motoapps": frozenset({"entregador_aplicativo", "entregador_clt"}),
}

SEMINOVOS_APPS_TETO = Decimal("150000.00")


def evaluate_move_brasil(
    inp: MoveBrasilInput,
    params: StatutoryParams,
    *,
    reference_date: date | None = None,
) -> MoveBrasilResult:
    """Avalia enquadramento, condições de crédito e checklist documental no Move Brasil."""
    ref_date = (
        reference_date
        if reference_date is not None
        else (inp.reference_date if inp.reference_date is not None else date.today())
    )
    mb = params.move_brasil
    motivos: list[str] = []
    pendencias: list[str] = []
    alerts: list[str] = []
    checklist: list[str] = []
    proximos_passos: list[str] = []

    if inp.perfil not in COMPATIBLE_PROFILES[inp.modalidade]:
        motivos.append(
            f"O perfil '{inp.perfil}' não pertence à modalidade '{inp.modalidade}'. "
            "Ajuste a modalidade ou o perfil profissional para avaliar o enquadramento correto."
        )
        return MoveBrasilResult(
            parameter_version=params.meta.version,
            provisional=params.meta.provisional,
            reference_date=ref_date,
            modalidade=inp.modalidade,
            perfil=inp.perfil,
            status=EligibilityStatus.INELIGIBLE,
            elegivel_habilitacao=False,
            teto_financiamento_referencia=None,
            prazo_max_meses=0,
            carencia_max_meses=0,
            taxa_juros_max_aa_pct=ZERO,
            taxa_juros_max_am_pct=None,
            garantia_fundo_nome="N/A",
            garantia_cobertura_op_pct=None,
            prazo_resposta_govbr_dias_uteis=mb.prazo_resposta_elegibilidade_dias_uteis,
            checklist_documentos=[],
            motivos_inelegibilidade=motivos,
            pendencias=[],
            aviso_analise_bancaria=AVISO_ANALISE_BANCARIA,
            alerts=[],
            proximos_passos=[
                "Selecionar a modalidade compatível com a sua categoria profissional."
            ],
            audit_trail=[f"Incompatibilidade modalidade={inp.modalidade} perfil={inp.perfil}."],
            legal_basis=mb.legal_basis,
        )

    if inp.modalidade == "caminhoes_onibus":
        teto_ref: Decimal | None = mb.caminhoes_teto_beneficiario
        prazo_max = mb.caminhoes_prazo_max_meses_autonomo
        carencia_max = mb.caminhoes_carencia_max_meses_autonomo
        taxa_aa = mb.caminhoes_taxa_ref_aa_pct
        taxa_am: Decimal | None = None
        fundo_nome = "FGI (Fundo Garantidor para Investimentos)"
        cobertura_pct: Decimal | None = None

        checklist = [
            "Documento de identificação e CPF (ou contrato social/balanço/DRE para PJ)",
            "RNTRC ativo e regular na ANTT",
            "CNH compatível com o veículo (categorias C, D ou E)",
            "Orçamento/proposta formal de veículo ou implemento nacional com Código CFI BNDES",
            "Comprovante de renda/faturamento (IR, extratos, CIOT ou contratos de frete)",
            "Consulta prévia ao CADIN e certidões negativas (tributárias e FGTS se PJ)",
        ]

        if not inp.rntrc_ou_licenca_regular:
            pendencias.append("Regularize o RNTRC ativo na ANTT antes de protocolar no banco.")
        if not inp.cnh_compativel:
            motivos.append("CNH compatível (categoria C, D ou E) é exigida para operação.")
        if not inp.veiculo_nacional_ou_lista_mdic:
            motivos.append(
                "O veículo, chassi, ônibus ou implemento precisa atender à fabricação nacional / "
                "código CFI credenciado pelo BNDES."
            )
        if not inp.veiculo_novo and inp.perfil == "empresa_transporte":
            motivos.append(
                "Empresas transportadoras (PJ) só podem adquirir caminhões, ônibus ou "
                "implementos novos; seminovos aplicam-se a autônomos e cooperativados."
            )
        if inp.valor_veiculo > mb.caminhoes_teto_beneficiario:
            motivos.append(
                f"Valor solicitado ({format_brl(inp.valor_veiculo)}) excede o teto por "
                f"beneficiário de {format_brl(mb.caminhoes_teto_beneficiario)}."
            )

        alerts.append(
            f"Dotação anunciada em 2026: R$ {mb.caminhoes_orcamento_total_bi} bi para caminhões, "
            f"ônibus e implementos, com R$ {mb.caminhoes_reserva_autonomos_bi} bi reservados a "
            "autônomos; verifique disponibilidade de limite na janela do agente BNDES."
        )

    elif inp.modalidade == "aplicativos_taxistas":
        teto_ref = mb.aplicativos_teto_veiculo
        prazo_max = mb.aplicativos_prazo_max_meses
        carencia_max = mb.aplicativos_carencia_max_meses
        taxa_aa = (
            mb.aplicativos_taxa_max_aa_mulher_pct
            if inp.mulher_condutora
            else mb.aplicativos_taxa_max_aa_geral_pct
        )
        taxa_am = (
            mb.aplicativos_taxa_max_am_mulher_pct
            if inp.mulher_condutora
            else mb.aplicativos_taxa_max_am_geral_pct
        )
        fundo_nome = "PEAC-FGI (BNDES)"
        cobertura_pct = mb.aplicativos_garantia_fgi_op_pct

        if inp.perfil == "motorista_aplicativo":
            checklist = [
                "Conta gov.br ativa para solicitação digital de elegibilidade",
                "CNH definitiva com observação Exerce Atividade Remunerada (EAR)",
                f"Vínculo ativo >= {mb.aplicativos_min_meses_atividade} meses e >= "
                f"{mb.aplicativos_min_corridas} corridas na mesma plataforma credenciada",
                "Escolha de veículo constante na lista oficial habilitada pelo MDIC",
            ]
            if not inp.plataforma_credenciada_mdic:
                pendencias.append(
                    "A plataforma de aplicativo deve estar credenciada e integrada ao MDIC para "
                    "validar corridas e tempo de cadastro."
                )
            if inp.meses_atividade_mesma_plataforma_ou_empresa < mb.aplicativos_min_meses_atividade:
                motivos.append(
                    f"Tempo mínimo exigido na mesma plataforma na data de referência "
                    f"({ref_date.isoformat()}): {mb.aplicativos_min_meses_atividade} meses "
                    f"(informado: {inp.meses_atividade_mesma_plataforma_ou_empresa})."
                )
            if inp.corridas_ou_entregas_periodo < mb.aplicativos_min_corridas:
                motivos.append(
                    f"Mínimo de {mb.aplicativos_min_corridas} corridas na mesma plataforma "
                    f"(informado: {inp.corridas_ou_entregas_periodo})."
                )
        else:  # taxista / cooperativa_taxi
            checklist = [
                "Conta gov.br ativa e CPF/CNPJ regularizado na Receita Federal",
                "Registro e alvará/licença de táxi ativos",
                "Comprovação de pedido de isenção de IPI da categoria nos últimos 2 anos",
                "Cooperativas: limite de 1 veículo por cooperado participante",
            ]
            if not inp.rntrc_ou_licenca_regular:
                pendencias.append(
                    "Taxistas e cooperativas devem manter licença/alvará ativo e regularidade "
                    "cadastral/fiscal na Receita Federal."
                )

        if not inp.conta_gov_br_ativa:
            pendencias.append(
                "Crie ou ative sua conta gov.br para protocolar a verificação de elegibilidade."
            )
        if not inp.cnh_compativel:
            motivos.append("CNH compatível (com EAR para app/táxi) é obrigatória.")
        if not inp.veiculo_nacional_ou_lista_mdic:
            motivos.append("O modelo precisa constar na relação oficial habilitada pelo MDIC.")
        if not inp.propulsao_sustentavel_ou_elegivel:
            motivos.append(
                "O veículo deve atender aos critérios de propulsão elegível (elétrico, híbrido, "
                "flex ou etanol)."
            )
        if not inp.veiculo_novo:
            if inp.valor_veiculo > SEMINOVOS_APPS_TETO:
                motivos.append(
                    f"Veículos seminovos (fabricação >= 2024, elétricos/híbridos flex) observam "
                    f"teto específico de {format_brl(SEMINOVOS_APPS_TETO)}."
                )
            else:
                pendencias.append(
                    "Seminovos no Move Aplicativos exigem fabricação a partir de 2024 (elétrico "
                    "ou híbrido flex) e oferta ativa pelo agente financeiro."
                )
        elif inp.valor_veiculo > mb.aplicativos_teto_veiculo:
            motivos.append(
                f"Valor do veículo ({format_brl(inp.valor_veiculo)}) supera o teto da modalidade "
                f"({format_brl(mb.aplicativos_teto_veiculo)})."
            )

        if inp.mulher_condutora:
            alerts.append(
                f"Condutoras mulheres contam com taxa máxima reduzida ({taxa_aa}% a.a. / "
                f"{taxa_am}% a.m.) e inclusão financiada de até "
                f"{mb.aplicativos_itens_seguranca_max_pct}% para seguro e itens de segurança."
            )
        alerts.append(
            "É vedada a cobrança de tarifa de cadastro (Resolução CMN), e cada beneficiário "
            "pode financiar apenas 1 veículo."
        )

    else:  # entregadores_motoapps
        teto_ref = None
        prazo_max = mb.entregadores_prazo_max_meses
        carencia_max = mb.entregadores_carencia_max_meses
        taxa_aa = (
            mb.aplicativos_taxa_max_aa_mulher_pct
            if inp.mulher_condutora
            else mb.aplicativos_taxa_max_aa_geral_pct
        )
        taxa_am = (
            mb.aplicativos_taxa_max_am_mulher_pct
            if inp.mulher_condutora
            else mb.aplicativos_taxa_max_am_geral_pct
        )
        fundo_nome = "FGO (Fundo Garantidor de Operações)"
        cobertura_pct = mb.entregadores_garantia_fgo_op_pct

        checklist = [
            "Conta gov.br ativa",
            "Moto/motoneta/ciclomotor flex <= 165cc nacional, elétrica <= 7.500W ou bike "
            "elétrica <= 1.000W da lista oficial MDIC (0 km)",
        ]
        if inp.bicicleta_eletrica_ate_1000w:
            checklist.append(
                "Bicicleta/autopropelido elétrico até 1.000W (dispensada CNH categoria A)"
            )
        else:
            checklist.append("CNH categoria A ativa (para motocicletas, motonetas e ciclomotores)")

        if inp.perfil == "entregador_aplicativo":
            checklist.append(
                f"Cadastro ativo >= {mb.entregadores_min_meses_atividade} meses e >= "
                f"{mb.entregadores_min_entregas} entregas na mesma plataforma credenciada"
            )
            if not inp.plataforma_credenciada_mdic:
                pendencias.append(
                    "Plataforma de entregas deve estar credenciada ao MDIC para envio automático."
                )
            if (
                inp.meses_atividade_mesma_plataforma_ou_empresa
                < mb.entregadores_min_meses_atividade
            ):
                motivos.append(
                    f"Tempo mínimo exigido na mesma plataforma na data de referência "
                    f"({ref_date.isoformat()}): {mb.entregadores_min_meses_atividade} meses."
                )
            if inp.corridas_ou_entregas_periodo < mb.entregadores_min_entregas:
                motivos.append(
                    f"Mínimo de {mb.entregadores_min_entregas} entregas na mesma plataforma "
                    f"(informado: {inp.corridas_ou_entregas_periodo})."
                )
        else:  # entregador_clt
            checklist.append(
                f"Carteira assinada (CLT) há >= {mb.entregadores_min_meses_clt} meses na mesma "
                "empresa (ciclista, motofretista ou mototaxista)"
            )
            if inp.meses_atividade_mesma_plataforma_ou_empresa < mb.entregadores_min_meses_clt:
                motivos.append(
                    f"Vínculo CLT exige ao menos {mb.entregadores_min_meses_clt} meses na "
                    "mesma empresa."
                )

        if not inp.conta_gov_br_ativa:
            pendencias.append("Ative uma conta gov.br para solicitar a elegibilidade digital.")
        if not inp.bicicleta_eletrica_ate_1000w and not inp.cnh_compativel:
            motivos.append("CNH categoria A é obrigatória para financiar motocicleta/motoneta.")
        if not inp.veiculo_novo:
            motivos.append(
                "Na modalidade Entregadores/Motoapps, somente veículos de duas rodas novos (0 km) "
                "podem ser financiados."
            )
        if not inp.veiculo_nacional_ou_lista_mdic or not inp.propulsao_sustentavel_ou_elegivel:
            motivos.append(
                f"O veículo precisa estar na lista MDIC com produção/projeto nacional (flex até "
                f"{mb.entregadores_moto_flex_max_cc}cc, elétrico até "
                f"{mb.entregadores_moto_eletrica_max_w}W ou bike elétrica até "
                f"{mb.entregadores_bike_eletrica_max_w}W)."
            )

        alerts.append(
            f"Entregadores contam com garantia FGO de até {cobertura_pct}% da operação "
            "(limitada a 50% da carteira do banco) e possibilidade de até 100% do bem sem "
            "tarifa de cadastro, sujeito à análise bancária."
        )

    alerts.append(AVISO_ANALISE_BANCARIA)

    if motivos:
        status = EligibilityStatus.INELIGIBLE
        elegivel_hab = False
        proximos_passos = [
            "Sanar os requisitos impeditivos indicados antes de iniciar o pedido no gov.br."
        ]
    elif pendencias:
        status = EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
        elegivel_hab = False
        proximos_passos = [
            "Concluir as pendências cadastrais/documentais listadas antes da validação no gov.br."
        ]
    else:
        status = EligibilityStatus.ELIGIBLE
        elegivel_hab = True
        proximos_passos = [
            "Solicitar confirmação de elegibilidade pela conta gov.br (resposta oficial em até "
            f"{mb.prazo_resposta_elegibilidade_dias_uteis} dias úteis).",
            "Comparar Custo Efetivo Total (CET), seguros e eventual entrada em pelo menos dois "
            "bancos credenciados antes de assinar.",
        ]

    return MoveBrasilResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        modalidade=inp.modalidade,
        perfil=inp.perfil,
        status=status,
        elegivel_habilitacao=elegivel_hab,
        teto_financiamento_referencia=teto_ref,
        prazo_max_meses=prazo_max,
        carencia_max_meses=carencia_max,
        taxa_juros_max_aa_pct=taxa_aa,
        taxa_juros_max_am_pct=taxa_am,
        garantia_fundo_nome=fundo_nome,
        garantia_cobertura_op_pct=cobertura_pct,
        prazo_resposta_govbr_dias_uteis=mb.prazo_resposta_elegibilidade_dias_uteis,
        checklist_documentos=checklist,
        motivos_inelegibilidade=motivos,
        pendencias=pendencias,
        aviso_analise_bancaria=AVISO_ANALISE_BANCARIA,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=[
            f"Modalidade={inp.modalidade}, perfil={inp.perfil}, mulher={inp.mulher_condutora}, "
            f"meses={inp.meses_atividade_mesma_plataforma_ou_empresa}, "
            f"viagens={inp.corridas_ou_entregas_periodo}, valor={format_brl(inp.valor_veiculo)}, "
            f"teto={format_brl(teto_ref) if teto_ref is not None else 'lista_MDIC'}, "
            f"prazo_max={prazo_max}m, taxa_aa={taxa_aa}%."
        ],
        legal_basis=mb.legal_basis,
    )
