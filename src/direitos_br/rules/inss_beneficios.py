"""Regras determinísticas de Benefícios do INSS (Incapacidade, Maternidade e Pensão por Morte)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import (
    IncapacidadeTemporariaInput,
    IncapacidadeTemporariaResult,
    PensaoMorteInput,
    PensaoMorteResult,
    SalarioMaternidadeInput,
    SalarioMaternidadeResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")
CEM = Decimal("100")


def evaluate_incapacidade_temporaria(
    inp: IncapacidadeTemporariaInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> IncapacidadeTemporariaResult:
    """Calcula Auxílio por Incapacidade Temporária (antigo auxílio-doença, Lei 8.213/1991)."""
    ref_date = reference_date if reference_date is not None else date.today()
    inss_cfg = params.inss_aposentadoria
    ben_cfg = params.inss_beneficios
    piso = inss_cfg.piso
    teto = inss_cfg.teto
    alerts: list[str] = []
    motivos: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam "
            "decreto e portaria oficiais de 2027."
        )

    carencia_exigida = (
        0 if inp.acidente_ou_doenca_grave_isenta_carencia else ben_cfg.incapacidade_carencia_meses
    )
    if not inp.mantem_qualidade_segurado:
        motivos.append("Ausência de qualidade de segurado na Data de Início da Incapacidade (DII).")
    if inp.contribuicoes_carencia_meses < carencia_exigida:
        motivos.append(
            f"Carência insuficiente: {inp.contribuicoes_carencia_meses} de "
            f"{carencia_exigida} contribuições mensais exigidas."
        )
    elegivel = len(motivos) == 0

    media_raw = quantize_brl(inp.media_salarios_contribuicao)
    sb_base = min(media_raw, teto)
    if media_raw > teto:
        alerts.append(
            f"Média salarial ({format_brl(media_raw)}) limitada ao teto do RGPS "
            f"({format_brl(teto)})."
        )

    rmi_91 = quantize_brl(sb_base * ben_cfg.incapacidade_percentual)
    rmi_pos_teto12 = rmi_91
    limitado_12 = False
    if inp.media_ultimos_12_salarios is not None:
        lim12 = min(quantize_brl(inp.media_ultimos_12_salarios), teto)
        if lim12 < rmi_91:
            rmi_pos_teto12 = lim12
            limitado_12 = True
            alerts.append(
                f"Trava do art. 29 par. 10 da Lei nº 8.213/1991: benefício limitado à média dos "
                f"12 últimos salários ({format_brl(lim12)})."
            )

    rmi_calculada = min(teto, max(piso, rmi_pos_teto12))
    if elegivel:
        rmi_mensal = rmi_calculada
        if inp.categoria_segurado == "empregado_clt":
            dias_emp = min(inp.dias_afastamento, ben_cfg.incapacidade_dias_empregador_clt)
            dias_inss = max(0, inp.dias_afastamento - ben_cfg.incapacidade_dias_empregador_clt)
            if dias_inss == 0:
                alerts.append(
                    f"Afastamento de {inp.dias_afastamento} dia(s) integralmente coberto pela "
                    f"empresa (primeiros {ben_cfg.incapacidade_dias_empregador_clt} dias CLT)."
                )
        else:
            dias_emp = 0
            dias_inss = inp.dias_afastamento
        valor_inss = quantize_brl((rmi_mensal * Decimal(dias_inss)) / Decimal("30"))
    else:
        rmi_mensal = ZERO
        dias_emp = 0
        dias_inss = 0
        valor_inss = ZERO

    audit_trail = [
        f"Categoria {inp.categoria_segurado} | Carência: {inp.contribuicoes_carencia_meses}m "
        f"(exigida: {carencia_exigida}m; isento={inp.acidente_ou_doenca_grave_isenta_carencia}).",
        f"Salário de benefício base (limitado ao teto {format_brl(teto)}): {format_brl(sb_base)} "
        f"-> 91%: {format_brl(rmi_91)} | RMI apurada (piso/teto): {format_brl(rmi_mensal)}.",
        f"Afastamento ({inp.dias_afastamento}d): {dias_emp}d empresa / {dias_inss}d INSS -> "
        f"Estimativa INSS no período: {format_brl(valor_inss)}.",
    ]

    return IncapacidadeTemporariaResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        elegivel=elegivel,
        isento_carencia=inp.acidente_ou_doenca_grave_isenta_carencia,
        carencia_exigida_meses=carencia_exigida,
        salario_beneficio_base=sb_base,
        rmi_91_porcento=rmi_91,
        limitado_media_ultimos_12=limitado_12,
        rmi_mensal=rmi_mensal,
        dias_afastamento=inp.dias_afastamento,
        dias_pagos_empregador=dias_emp,
        dias_pagos_inss=dias_inss,
        valor_estimado_inss_periodo=valor_inss,
        motivos_inelegibilidade=motivos,
        alerts=alerts,
        legal_basis=[ben_cfg.legal_basis],
        audit_trail=audit_trail,
    )


def evaluate_salario_maternidade(
    inp: SalarioMaternidadeInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> SalarioMaternidadeResult:
    """Calcula Salário-Maternidade conforme Lei 8.213/1991, ADI 2.110/STF e IN 188/2025."""
    ref_date = reference_date if reference_date is not None else date.today()
    inss_cfg = params.inss_aposentadoria
    ben_cfg = params.inss_beneficios
    piso = inss_cfg.piso
    teto = inss_cfg.teto
    alerts: list[str] = []
    motivos: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam "
            "decreto e portaria oficiais de 2027."
        )

    if inp.categoria_segurada in {"empregada_clt", "domestica", "avulsa"}:
        carencia_exigida = 0
    elif inp.categoria_segurada == "segurada_especial":
        carencia_exigida = 10
    else:
        carencia_exigida = ben_cfg.maternidade_carencia_pos_adi2110_meses
        alerts.append(
            "Após a ADI nº 2.110/STF e a IN PRES/INSS nº 188/2025, basta 1 contribuição válida "
            "(com qualidade de segurada) para contribuinte individual, MEI e facultativa."
        )

    if not inp.mantem_qualidade_segurada:
        motivos.append("Segurada sem manutenção da qualidade de segurada na data do fato gerador.")
    if inp.contribuicoes_meses < carencia_exigida:
        motivos.append(
            f"Carência insuficiente: {inp.contribuicoes_meses} de "
            f"{carencia_exigida} contribuições/meses exigidos."
        )
    elegivel = len(motivos) == 0

    if inp.evento == "aborto_nao_criminoso":
        duracao_dias = ben_cfg.maternidade_dias_aborto_nao_criminoso
    elif (
        inp.empresa_cidada
        and inp.categoria_segurada == "empregada_clt"
        and inp.evento in {"parto", "adocao_guarda"}
    ):
        duracao_dias = ben_cfg.maternidade_dias_empresa_cidada
        alerts.append(
            "Programa Empresa Cidadã (Lei nº 11.770/2008): prorrogação de 60 dias pagos "
            "pela empresa sobre a licença de 120 dias."
        )
    else:
        duracao_dias = ben_cfg.maternidade_dias_padrao

    responsavel: Literal["empregador_com_compensacao_inss", "inss_direto"] = (
        "empregador_com_compensacao_inss"
        if inp.categoria_segurada == "empregada_clt" and inp.evento != "adocao_guarda"
        else "inss_direto"
    )

    if elegivel:
        rem = quantize_brl(inp.remuneracao_ou_media_mensal)
        if inp.categoria_segurada == "segurada_especial":
            rmi = piso
        elif inp.categoria_segurada in {"empregada_clt", "avulsa"}:
            rmi = max(piso, rem)
            if rem > teto:
                alerts.append(
                    "Para segurada empregada/avulsa, o Salário-Maternidade acompanha a "
                    f"remuneração integral sem trava do teto RGPS ({format_brl(teto)}), "
                    "observado apenas o teto constitucional do art. 248 da CF."
                )
        else:
            rmi = min(teto, max(piso, rem))
        valor_total = quantize_brl((rmi * Decimal(duracao_dias)) / Decimal("30"))
    else:
        rmi = ZERO
        valor_total = ZERO

    audit_trail = [
        f"Categoria {inp.categoria_segurada} | Evento {inp.evento} | Carência: "
        f"{inp.contribuicoes_meses}m (exigida: {carencia_exigida}m) -> Elegível: {elegivel}.",
        f"Duração: {duracao_dias} dias | Responsável pelo pagamento: {responsavel}.",
        f"RMI mensal: {format_brl(rmi)} -> Total estimado no período: {format_brl(valor_total)}.",
    ]

    return SalarioMaternidadeResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        elegivel=elegivel,
        categoria_segurada=inp.categoria_segurada,
        evento=inp.evento,
        carencia_exigida_meses=carencia_exigida,
        duracao_dias=duracao_dias,
        rmi_mensal=rmi,
        valor_total_estimado=valor_total,
        responsavel_pagamento=responsavel,
        motivos_inelegibilidade=motivos,
        alerts=alerts,
        legal_basis=[ben_cfg.legal_basis],
        audit_trail=audit_trail,
    )


def evaluate_pensao_morte(
    inp: PensaoMorteInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> PensaoMorteResult:
    """Calcula Pensão por Morte do RGPS conforme EC 103/2019 (cotas) e Portaria ME 424/2020."""
    ref_date = reference_date if reference_date is not None else date.today()
    inss_cfg = params.inss_aposentadoria
    ben_cfg = params.inss_beneficios
    piso = inss_cfg.piso
    teto = inss_cfg.teto
    alerts: list[str] = []
    motivos: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam "
            "decreto e portaria oficiais de 2027."
        )

    if not inp.mantem_qualidade_segurado_no_obito:
        motivos.append("Instituidor sem qualidade de segurado na data do óbito.")
    elegivel = len(motivos) == 0

    base_raw = quantize_brl(inp.valor_aposentadoria_ou_base_instituidor)
    base_calculo = min(teto, max(piso, base_raw))
    if base_raw > teto:
        alerts.append(
            f"Base do instituidor ({format_brl(base_raw)}) limitada ao teto do RGPS "
            f"({format_brl(teto)})."
        )

    if inp.existe_dependente_invalido_ou_pcd_grave:
        cota_ratio = Decimal("1.00")
    else:
        cota_ratio = min(
            Decimal("1.00"),
            ben_cfg.pensao_cota_familiar
            + ben_cfg.pensao_cota_por_dependente * Decimal(inp.numero_dependentes),
        )
    cota_pct = quantize_brl(cota_ratio * CEM)
    valor_bruto_cotas = quantize_brl(base_calculo * cota_ratio)

    if elegivel:
        if inp.unica_fonte_renda_formal:
            valor_total = max(piso, valor_bruto_cotas)
        else:
            valor_total = valor_bruto_cotas
            if valor_bruto_cotas < piso:
                alerts.append(
                    f"Benefício calculado abaixo de 1 SM ({format_brl(piso)}) por haver outra "
                    "fonte formal de renda/benefício (EC nº 103/2019, art. 23 par. 2º)."
                )
        valor_dep = quantize_brl(valor_total / Decimal(inp.numero_dependentes))
        if not inp.existe_dependente_invalido_ou_pcd_grave:
            alerts.append(
                "Cotas individuais de 10% cessam quando o dependente perde essa condição e não "
                "revertem aos demais (EC nº 103/2019, art. 23 par. 1º)."
            )
    else:
        valor_total = ZERO
        valor_dep = ZERO

    duracao_tipo: Literal[
        "nao_aplicavel", "temporaria_4_meses", "temporaria", "vitalicia", "idade_nao_informada"
    ]
    duracao_meses: int | None = None
    if not inp.inclui_conjuge_ou_companheiro:
        duracao_tipo = "nao_aplicavel"
        duracao_desc = (
            "Cônjuge/companheiro não incluído; filhos/equiparados recebem até 21 anos "
            "(ou sem limite etário se inválido/PcD grave)."
        )
    elif not elegivel:
        duracao_tipo = "nao_aplicavel"
        duracao_desc = "Benefício inelegível por perda da qualidade de segurado."
    elif not inp.obito_acidente_ou_doenca_trabalho and (
        inp.contribuicoes_instituidor_meses < ben_cfg.pensao_min_contribuicoes_duracao_longa
        or inp.meses_casamento_ou_uniao < ben_cfg.pensao_min_meses_uniao_duracao_longa
    ):
        duracao_tipo = "temporaria_4_meses"
        duracao_meses = ben_cfg.pensao_duracao_curta_meses
        duracao_desc = (
            f"{duracao_meses} meses (exige >= {ben_cfg.pensao_min_contribuicoes_duracao_longa} "
            f"contribuições e >= {ben_cfg.pensao_min_meses_uniao_duracao_longa} meses de união "
            "para tabela etária; exceto acidente)."
        )
    elif inp.idade_conjuge_no_obito is None:
        duracao_tipo = "idade_nao_informada"
        duracao_desc = (
            "Informe idade_conjuge_no_obito para aplicar a tabela da Portaria ME nº 424/2020."
        )
    else:
        idade = inp.idade_conjuge_no_obito
        if idade >= ben_cfg.pensao_idade_vitalicia_min:
            duracao_tipo = "vitalicia"
            duracao_desc = (
                f"Vitalícia (cônjuge com {idade} anos na data do óbito, "
                f">= {ben_cfg.pensao_idade_vitalicia_min} anos)."
            )
        else:
            duracao_tipo = "temporaria"
            if idade <= ben_cfg.pensao_idade_3_anos_max:
                duracao_meses = 36
                anos_label = 3
            elif idade <= ben_cfg.pensao_idade_6_anos_max:
                duracao_meses = 72
                anos_label = 6
            elif idade <= ben_cfg.pensao_idade_10_anos_max:
                duracao_meses = 120
                anos_label = 10
            elif idade <= ben_cfg.pensao_idade_15_anos_max:
                duracao_meses = 180
                anos_label = 15
            else:
                duracao_meses = 240
                anos_label = 20
            duracao_desc = (
                f"{anos_label} anos ({duracao_meses} meses) pela tabela etária da "
                f"Portaria ME nº 424/2020 ({idade} anos no óbito)."
            )

    audit_trail = [
        f"Base do instituidor (piso {format_brl(piso)} / teto {format_brl(teto)}): "
        f"{format_brl(base_calculo)} | Dependentes: {inp.numero_dependentes} "
        f"(inválido/PcD: {inp.existe_dependente_invalido_ou_pcd_grave}).",
        f"Cota aplicada: {cota_pct}% -> Valor bruto das cotas: {format_brl(valor_bruto_cotas)} | "
        f"Total mensal: {format_brl(valor_total)} ({format_brl(valor_dep)}/dependente).",
        f"Duração cônjuge ({duracao_tipo}): {duracao_desc}",
    ]

    return PensaoMorteResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        elegivel=elegivel,
        base_calculo=base_calculo,
        numero_dependentes=inp.numero_dependentes,
        cota_percentual=cota_pct,
        valor_bruto_cotas=valor_bruto_cotas,
        valor_mensal_total=valor_total,
        valor_por_dependente=valor_dep,
        duracao_conjuge_tipo=duracao_tipo,
        duracao_conjuge_meses=duracao_meses,
        duracao_conjuge_descricao=duracao_desc,
        motivos_inelegibilidade=motivos,
        alerts=alerts,
        legal_basis=[ben_cfg.legal_basis],
        audit_trail=audit_trail,
    )
