"""Regras determinísticas de Gratuidade de Justiça, Defensoria (DPU/DPE) e Juizados."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_JUSTICA,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.justica.models import (
    GratuidadeAcessoInput,
    GratuidadeAcessoResult,
    JusticaStatus,
)
from direitos_br.domains.justica.params import JusticaParams

_URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm"
_URL_JEC = "https://www.planalto.gov.br/ccivil_03/leis/l9099.htm"
_URL_JEF = "https://www.planalto.gov.br/ccivil_03/leis/leis_2001/l10259.htm"
_URL_JEFP = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l12153.htm"
_URL_DPU = "https://www.gov.br/dpu/pt-br/acesso-a-informacao/atendimento"


def evaluate_gratuidade_acesso(
    inp: GratuidadeAcessoInput,
    params: JusticaParams,
) -> GratuidadeAcessoResult:
    """Avalia gratuidade de justiça (CPC), elegibilidade à DPU/DPE e juizado competente."""
    g = params.gratuidade_acesso
    renda_bruta = quantize_brl(inp.renda_familiar_mensal)
    deducoes = quantize_brl(inp.gastos_saude_ou_extraordinarios_mensais)
    renda_aferida = max(Decimal("0.00"), quantize_brl(renda_bruta - deducoes))
    renda_per_capita = quantize_brl(renda_aferida / Decimal(inp.membros_familia))

    valor = quantize_brl(inp.valor_causa)
    teto_jec_sem_adv = quantize_brl(g.salario_minimo * Decimal(g.jec_sem_advogado_sm))
    teto_jec_com_adv = quantize_brl(g.salario_minimo * Decimal(g.jec_com_advogado_sm))
    teto_jef = quantize_brl(g.salario_minimo * Decimal(g.jef_teto_sm))
    teto_clt_rgps = quantize_brl((g.teto_rgps * g.clt_gratuidade_teto_rgps_pct) / Decimal("100"))

    direitos: list[str] = []
    ressalvas: list[str] = []
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao="Suspensão condicional de honorários/custas na gratuidade judicial",
            prazo_quantidade=g.cpc_suspensao_sucumbencia_anos,
            unidade="anos",
            base_legal="CPC (Lei nº 13.105/2015), art. 98, § 3º",
        )
    ]

    # 1. Roteamento Defensoria / Gratuidade
    defensoria: Literal["DPU", "DPE", "sindicato_oab_ou_npjs"]
    presuncao_def = False
    clt_obj = False

    if inp.tipo_causa in {"federal_inss_caixa_rfb", "saude_sus_federal"}:
        defensoria = "DPU"
        is_saude = inp.tipo_causa == "saude_sus_federal"
        lim_fam_sm = g.dpu_saude_renda_familiar_max_sm if is_saude else g.dpu_renda_familiar_max_sm
        lim_pc_sm = (
            g.dpu_saude_renda_per_capita_max_sm if is_saude else g.dpu_renda_per_capita_max_sm
        )
        teto_fam = quantize_brl(g.salario_minimo * lim_fam_sm)
        teto_pc = quantize_brl(g.salario_minimo * lim_pc_sm)
        presuncao_def = (
            renda_aferida <= teto_fam
            or renda_per_capita <= teto_pc
            or inp.recebe_bolsa_familia_ou_bpc
            or inp.idoso_renda_ate_1sm
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo para juntar documentação complementar se DPU arquivar pedido",
                    prazo_quantidade=g.dpu_prazo_doc_complementar_dias,
                    unidade="dias_corridos",
                    base_legal="Resolução CSDPU nº 240/2025, art. 10, § 1º",
                ),
                StatutoryDeadline(
                    descricao="Prazo para recurso contra indeferimento de atendimento na DPU",
                    prazo_quantidade=g.dpu_prazo_recurso_indeferimento_dias,
                    unidade="dias_corridos",
                    base_legal="Resolução CSDPU nº 240/2025, art. 12",
                ),
            ]
        )
        if presuncao_def:
            direitos.append(
                f"Presunção objetiva de hipossuficiência na DPU atendida (Res. CSDPU nº 240/2025: "
                f"teto {lim_fam_sm} SM = {format_brl(teto_fam)} ou per capita <= {lim_pc_sm} SM = "
                f"{format_brl(teto_pc)}, sem necessidade de motivação adicional)."
            )
        else:
            ressalvas.append(
                f"Renda aferida ({format_brl(renda_aferida)} / per capita "
                f"{format_brl(renda_per_capita)}) supera a presunção objetiva da DPU "
                f"({format_brl(teto_fam)} / per capita {format_brl(teto_pc)}); o defensor ainda "
                "pode deferir por vulnerabilidade social, gastos extraordinários ou saúde "
                "(arts. 2º § 5º e 7º)."
            )
    elif inp.tipo_causa == "trabalhista_clt":
        defensoria = "sindicato_oab_ou_npjs"
        clt_obj = renda_aferida <= teto_clt_rgps
        presuncao_def = clt_obj or inp.recebe_bolsa_familia_ou_bpc or inp.idoso_renda_ate_1sm
        ressalvas.append(
            "A DPU/DPE não atua ordinariamente como advogada em reclamações trabalhistas "
            "privadas: busque sindicato da categoria, Núcleo de Prática Jurídica (NPJ) de "
            "universidade ou advogado particular, ou utilize jus postulandi na Vara do Trabalho."
        )
        if clt_obj:
            direitos.append(
                f"Gratuidade objetiva na Justiça do Trabalho: renda <= 40% do teto RGPS "
                f"({format_brl(teto_clt_rgps)}, CLT art. 790, § 3º)."
            )
        else:
            ressalvas.append(
                f"Acima de 40% do teto RGPS ({format_brl(teto_clt_rgps)}), a CLT art. 790, § 4º "
                "exige comprovação de insuficiência de recursos para isenção de custas."
            )
    else:
        defensoria = "DPE"
        teto_dpe_ref = quantize_brl(g.salario_minimo * g.dpe_referencia_renda_familiar_sm)
        teto_dpu_pc = quantize_brl(g.salario_minimo * g.dpu_renda_per_capita_max_sm)
        presuncao_def = (
            renda_aferida <= teto_dpe_ref
            or renda_per_capita <= teto_dpu_pc
            or inp.recebe_bolsa_familia_ou_bpc
            or inp.idoso_renda_ate_1sm
        )
        direitos.append(
            f"Referencial nacional comum das Defensorias Estaduais (DPE): renda familiar de até "
            f"3 SM ({format_brl(teto_dpe_ref)}) após deduções com saúde/extraordinários."
        )
        ressalvas.append(
            "Os limites de renda da Defensoria Pública Estadual (DPE) variam por resolução de "
            "cada Estado/DF (geralmente entre 2 e 3 SM ou isenção do IR); confirme na DPE local."
        )

    # 2. Roteamento Judicial
    cabe_sem_adv = False
    if inp.tipo_causa == "familia_pensao_guarda":
        teto_juizado = Decimal("0.00")
        orgao = (
            "Vara de Família / CEJUSC (JEC é vedado para ações de família — Lei 9.099 art. 3º § 2º)"
        )
        direitos.append(
            "Ações de alimentos têm rito especial (Lei nº 5.478/1968) e atendimento prioritário "
            "em Varas de Família e Núcleos de Família da DPE/NPJ."
        )
    elif inp.tipo_causa == "federal_inss_caixa_rfb":
        teto_juizado = teto_jef
        if valor <= teto_jef and not inp.demanda_pericia_complexa:
            orgao = f"Juizado Especial Federal (JEF <= 60 SM = {format_brl(teto_jef)})"
            cabe_sem_adv = True
            direitos.append(
                "No JEF (<= 60 SM) não há custas judiciais em 1ª instância nem necessidade "
                "obrigatória de advogado para ingressar (Lei nº 10.259/2001)."
            )
        else:
            orgao = "Vara Federal Comum (valor acima de 60 SM ou necessidade de perícia complexa)"
    elif inp.tipo_causa == "saude_sus_federal":
        teto_juizado = teto_jef
        if valor <= teto_jef:
            orgao = (
                f"Juizado Especial Federal (JEF — tutela de urgência saúde <= "
                f"{format_brl(teto_jef)})"
            )
            cabe_sem_adv = True
        else:
            orgao = "Vara Federal Comum (saúde > 60 SM / alto custo — STF Tema 1.234)"
        ressalvas.append(
            "Para medicamentos acima de 210 SM ou não incorporados com impacto elevado, observe "
            "os critérios de competência federal do STF (Temas 6, 500 e 1.234 / SV 60 e 61)."
        )
    elif inp.tipo_causa in {"saude_sus_estadual_municipal", "fazenda_estadual_municipal"}:
        teto_juizado = teto_jef
        if valor <= teto_jef:
            orgao = f"Juizado Especial da Fazenda Pública (JEFP <= 60 SM = {format_brl(teto_jef)})"
            cabe_sem_adv = True
            direitos.append(
                "No JEFP (<= 60 SM) há isenção de custas em 1ª instância e trâmite célere contra "
                "Estados e Municípios (Lei nº 12.153/2009)."
            )
        else:
            orgao = "Vara da Fazenda Pública Estadual/Municipal (causa acima de 60 SM)"
    elif inp.tipo_causa == "trabalhista_clt":
        teto_juizado = teto_clt_rgps
        orgao = "Vara do Trabalho (Justiça do Trabalho; rito sumaríssimo até 40 SM)"
        cabe_sem_adv = True
    else:
        teto_juizado = teto_jec_com_adv
        if inp.demanda_pericia_complexa:
            orgao = "Vara Cível Comum (necessidade de perícia técnica complexa afasta o JEC)"
            ressalvas.append(
                "No rito cível comum é obrigatória representação por advogado ou Defensor Público."
            )
        elif valor <= teto_jec_sem_adv:
            orgao = (
                f"Juizado Especial Cível (JEC até 20 SM = {format_brl(teto_jec_sem_adv)} — "
                "sem advogado em 1ª instância)"
            )
            cabe_sem_adv = True
        elif valor <= teto_jec_com_adv:
            orgao = (
                f"Juizado Especial Cível (JEC 20-40 SM = {format_brl(teto_jec_com_adv)} — "
                "advogado/DPE obrigatório)"
            )
        else:
            orgao = (
                "Vara Cível Comum (valor acima de 40 SM; é possível renunciar ao excedente para "
                "usar o JEC)"
            )

    # 3. Gratuidade Judicial CPC arts. 98-99 (pessoa natural tem presunção relativa)
    direitos.append(
        "Gratuidade de Justiça no processo (CPC art. 99, § 3º): a declaração de hipossuficiência "
        "da pessoa natural goza de presunção relativa de veracidade; o indeferimento exige "
        "intimação prévia (art. 99, § 2º) e suspende sucumbência por 5 anos (art. 98, § 3º)."
    )

    if presuncao_def or cabe_sem_adv:
        status = (
            JusticaStatus.DIREITO_CONFIGURADO
            if presuncao_def
            else JusticaStatus.ELEGIVEL_COM_RESSALVAS
        )
    else:
        status = JusticaStatus.ATENCAO_PROCEDIMENTO

    citacoes = [
        LegalCitation(
            norma="CPC (Lei nº 13.105/2015)",
            dispositivo="Arts. 98 a 102",
            url_oficial=_URL_CPC,
            resumo=(
                "Isenta taxas, custas, perícias e depósitos recursais com presunção relativa da "
                "declaração da pessoa natural e condição suspensiva de 5 anos."
            ),
        ),
        LegalCitation(
            norma="Resolução CSDPU nº 240/2025 & Leis nº 9.099/95, 10.259/01 e 12.153/09",
            dispositivo="Critérios DPU (2 SM / 5 SM saúde) e Juizados (20/40/60 SM)",
            url_oficial=_URL_DPU if defensoria == "DPU" else _URL_JEC,
            resumo=(
                "Define atendimento gratuito na DPU e alçadas de JEC (<= 20/40 SM), JEF (<= 60 SM) "
                "e JEFP (<= 60 SM)."
            ),
        ),
    ]
    if inp.tipo_causa in {"federal_inss_caixa_rfb", "saude_sus_federal"}:
        citacoes[1] = LegalCitation(
            norma="Lei nº 10.259/2001 (JEF) e Resolução CSDPU nº 240/2025",
            dispositivo="Alçada 60 SM e critérios DPU 2 SM / 0,5 SM per capita (5 SM saúde)",
            url_oficial=_URL_JEF,
            resumo="Fixa competência absoluta do JEF até 60 SM e presunção objetiva da DPU.",
        )
    elif inp.tipo_causa in {"saude_sus_estadual_municipal", "fazenda_estadual_municipal"}:
        citacoes[1] = LegalCitation(
            norma="Lei nº 12.153/2009 (JEFP)",
            dispositivo="Art. 2º (alçada até 60 SM)",
            url_oficial=_URL_JEFP,
            resumo=(
                "Competência do Juizado da Fazenda Pública contra Estados e Municípios até 60 SM."
            ),
        )

    canal_def = defensoria if defensoria != "sindicato_oab_ou_npjs" else "Sindicato / NPJ / JT"
    passos = [
        ActionStep(
            ordem=1,
            canal=f"Atendimento prévio ({canal_def})",
            acao=(
                "Reunir comprovantes de renda/despesas médicas (ou declaração do CadÚnico/BF/BPC) "
                "e protocolar pedido no órgão indicado."
            ),
            documentos_sugeridos=[
                "Comprovante de renda ou extrato CadÚnico/INSS",
                "Recibos de gastos com saúde/extraordinários e documentos do conflito",
            ],
            url_oficial=_URL_DPU if defensoria == "DPU" else _URL_CPC,
        ),
        ActionStep(
            ordem=2,
            canal=orgao,
            acao=(
                "Incluir requerimento expresso de Gratuidade de Justiça (CPC art. 98/99) na "
                "petição inicial ou atermação do Juizado Especial."
            ),
            documentos_sugeridos=["Declaração de hipossuficiência", "Provas e valores cobrados"],
        ),
    ]

    pres_txt = (
        "presunção objetiva atendida" if presuncao_def else "avaliar vulnerabilidade/documentos"
    )
    resumo = (
        f"Via judicial indicada: {orgao}. Assistência gratuita: {defensoria} "
        f"({pres_txt}; renda aferida {format_brl(renda_aferida)}, per capita "
        f"{format_brl(renda_per_capita)}). Gratuidade judicial do CPC (arts. 98-99) aplicável "
        "mediante declaração."
    )

    return GratuidadeAcessoResult(
        versao_parametros=params.meta.version,
        status=status,
        defensoria_competente=defensoria,
        presuncao_defensoria_atendida=presuncao_def,
        gratuidade_judicial_cpc_aplicavel=True,
        clt_gratuidade_objetiva_40_rgps=clt_obj,
        suspensao_sucumbencia_anos=g.cpc_suspensao_sucumbencia_anos,
        orgao_judicial_indicado=orgao,
        cabe_sem_advogado_1a_instancia=cabe_sem_adv,
        renda_familiar_aferida=renda_aferida,
        renda_per_capita_aferida=renda_per_capita,
        teto_juizado_aplicavel=teto_juizado,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=passos,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_JUSTICA,
    )


__all__ = ["evaluate_gratuidade_acesso"]
