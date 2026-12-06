"""Regras determinísticas de planos de saúde privados (ANS RN 566/2022, RN 623/2024 e ADI 7265)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import quantize_brl
from direitos_br.domains.consumidor.models import (
    AnsPlanoSaudeInput,
    AnsPlanoSaudeResult,
    ConsumidorStatus,
)
from direitos_br.domains.consumidor.params import AnsParams, ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_ANS = "https://www.gov.br/ans/pt-br/canais_atendimento/canais-de-atendimento-ao-consumidor-1"
_URL_LEI_9656 = "https://www.planalto.gov.br/ccivil_03/leis/l9656.htm"
_URL_STF_ADI7265 = (
    "https://noticias.stf.jus.br/postsnoticias/"
    "stf-fixa-criterios-para-que-planos-de-saude-cubram-tratamentos-fora-da-lista-da-ans/"
)


def _max_wait_days(categoria: str, ans: AnsParams) -> int:
    mapping = {
        "urgencia_emergencia": ans.urgencia_emergencia_dias_uteis,
        "laboratorio_analises_clinicas": ans.laboratorio_analises_clinicas_dias_uteis,
        "consulta_basica": ans.consulta_basica_dias_uteis,
        "consulta_odontologica": ans.consulta_odontologica_dias_uteis,
        "terapias_multidisciplinares": ans.terapias_multidisciplinares_dias_uteis,
        "exames_diagnostico_terapia_ambulatorial": (
            ans.exames_diagnostico_terapia_ambulatorial_dias_uteis
        ),
        "hospital_dia": ans.hospital_dia_dias_uteis,
        "consulta_especialidade": ans.consulta_especialidade_dias_uteis,
        "procedimento_alta_complexidade": ans.procedimento_alta_complexidade_dias_uteis,
        "internacao_eletiva": ans.internacao_eletiva_dias_uteis,
    }
    return mapping[categoria]


def _rn623_response_days(categoria: str, ans: AnsParams) -> int:
    if categoria == "urgencia_emergencia":
        return ans.rn623_resposta_urgencia_dias_uteis
    if categoria in {"procedimento_alta_complexidade", "internacao_eletiva"}:
        return ans.rn623_resposta_alta_complexidade_internacao_dias_uteis
    return ans.rn623_resposta_assistencial_geral_dias_uteis


def _ans_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Operadora do Plano de Saúde (SAC / Digital)",
            acao=(
                "Exigir número de protocolo no primeiro contato e resposta formal por escrito "
                "com indicação contratual/DUT em caso de negativa (RN 623/2024)."
            ),
            documentos_sugeridos=[
                "Pedido/relatório médico detalhado",
                "Número de protocolo e prints do atendimento",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="ANS - Disque ANS (0800 701 9656) / NIP",
            acao=(
                "Registrar Notificação de Intermediação Preliminar (NIP) na ANS informando o "
                "protocolo da operadora (ou falta de rede dentro do prazo máximo)."
            ),
            documentos_sugeridos=["Protocolo da operadora", "Guia/pedido médico"],
            url_oficial=_URL_ANS,
        ),
        ActionStep(
            ordem=3,
            canal="Procon / Defensoria Pública / Juizado Especial Cível",
            acao=(
                "Em urgência, negativa abusiva ou extrapolação de prazo, requerer tutela de "
                "urgência judicial ou reembolso integral (30 dias)."
            ),
            documentos_sugeridos=[
                "Negativa por escrito (ou protocolo sem resposta)",
                "Relatório clínico fundamentado",
            ],
        ),
    ]


def evaluate_ans_plano_saude(
    inp: AnsPlanoSaudeInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
) -> AnsPlanoSaudeResult:
    """Avalia prazos RN 566/2022, resposta RN 623/2024 e cobertura extra-rol (STF ADI 7.265)."""
    ans = params.ans
    max_wait = _max_wait_days(inp.categoria_atendimento, ans)
    rn623_resp = _rn623_response_days(inp.categoria_atendimento, ans)
    wait_exceeded = (
        inp.dias_uteis_espera > max_wait
        if max_wait > 0
        else (inp.categoria_atendimento == "urgencia_emergencia" and inp.dias_uteis_espera > 0)
    )
    resp_exceeded = (
        inp.dias_uteis_sem_resposta_operadora > rn623_resp
        if rn623_resp > 0
        else (
            inp.categoria_atendimento == "urgencia_emergencia"
            and inp.dias_uteis_sem_resposta_operadora > 0
        )
    )

    adi_checks = [
        (
            inp.prescricao_profissional_habilitado,
            "Prescrição por médico ou odontólogo habilitado",
        ),
        (
            inp.sem_negativa_expressa_ou_par_ans,
            "Inexistência de negativa expressa da ANS ou PAR pendente",
        ),
        (
            inp.sem_alternativa_adequada_no_rol,
            "Ausência de alternativa terapêutica adequada no Rol da ANS",
        ),
        (
            inp.evidencia_cientifica_alto_nivel,
            "Eficácia e segurança apoiadas em evidência científica de alto nível",
        ),
        (
            inp.registro_anvisa,
            "Registro válido do medicamento/tecnologia na ANVISA",
        ),
    ]
    criterios_atendidos = sum(1 for ok, _ in adi_checks if ok)
    criterios_pendentes = [label for ok, label in adi_checks if not ok]

    direitos: list[str] = []
    ressalvas: list[str] = []
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao=f"Prazo máximo de garantia de atendimento ({inp.categoria_atendimento})",
            prazo_quantidade=max_wait,
            unidade="dias_uteis",
            base_legal="RN ANS nº 566/2022",
        ),
        StatutoryDeadline(
            descricao="Prazo máximo para resposta conclusiva da operadora (RN 623/2024)",
            prazo_quantidade=rn623_resp,
            unidade="dias_uteis",
            base_legal="RN ANS nº 623/2024",
        ),
    ]
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Resoluções Normativas ANS nº 566/2022 e nº 623/2024",
            dispositivo="Prazos máximos de atendimento (dias úteis) e justificativa de negativa",
            url_oficial=_URL_ANS,
            resumo=(
                "Define 0d (urgência), 3d (lab), 7d (consulta básica/odonto), 10d (terapias/"
                "exames/hospital-dia), 14d (especialidades), 21d (alta complexidade/internação) "
                "e resposta em até 5 ou 10 dias úteis."
            ),
        ),
        LegalCitation(
            norma="Lei nº 9.656/1998 e Lei nº 14.454/2022",
            dispositivo="Arts. 10, §§ 12 e 13, 12 e 35-C",
            url_oficial=_URL_LEI_9656,
            resumo="Cobertura assistencial obrigatória, urgência/emergência (24h) e rol mitigado.",
        ),
    ]
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    if not inp.plano_segmentacao_compativel:
        ressalvas.append(
            "Segmentação contratada incompatível (ex.: plano exclusivamente ambulatorial sem "
            "cobertura para internação eletiva) afasta a obrigatoriedade contratual, salvo "
            "atendimento de emergência nas primeiras 12h."
        )
        resumo = "Segmentação do plano incompatível com a categoria assistencial informada."
    elif inp.categoria_atendimento != "urgencia_emergencia" and not inp.carencia_cumprida:
        ressalvas.append(
            "Carência contratual ainda não cumprida para atendimento eletivo (em urgência e "
            "emergência a carência máxima legal é de 24 horas após contratação)."
        )
        resumo = "Carência contratual pendente para procedimento eletivo."
    elif inp.tipo_demanda == "prazo_atendimento":
        if wait_exceeded:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            prazos.append(
                StatutoryDeadline(
                    descricao="Prazo máximo para reembolso integral em indisponibilidade de rede",
                    prazo_quantidade=ans.reembolso_indisponibilidade_dias_corridos,
                    unidade="dias_corridos",
                    base_legal="RN ANS nº 566/2022",
                )
            )
            direitos.extend(
                [
                    f"Prazo máximo da RN 566/2022 ({max_wait} dias úteis) excedido "
                    f"({inp.dias_uteis_espera} dias úteis).",
                    "Operadora deve garantir atendimento em prestador não credenciado ou "
                    f"reembolsar integralmente (inclusive transporte) em até "
                    f"{ans.reembolso_indisponibilidade_dias_corridos} dias.",
                    "Em município sem prestador da rede, cabe atendimento em município limítrofe "
                    "da área geográfica sem custo extra.",
                ]
            )
            resumo = (
                f"Prazo máximo ANS ({max_wait} dias úteis) excedido: direito à garantia "
                "imediata ou reembolso integral em 30 dias."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(f"Operadora dentro do limite da RN 566/2022 ({max_wait} dias úteis).")
            resumo = (
                f"Espera atual ({inp.dias_uteis_espera} dias úteis) dentro do teto de "
                f"{max_wait} dias úteis."
            )

    elif inp.tipo_demanda == "negativa_cobertura_rol":
        if inp.prescricao_profissional_habilitado:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    "Cobertura obrigatória pelo Rol da ANS (Lei nº 9.656/1998).",
                    "Operadora deve entregar negativa por escrito apontando cláusula contratual "
                    "ou DUT (RN 623/2024) e responder à NIP na ANS.",
                ]
            )
            if resp_exceeded:
                direitos.append(
                    f"Resposta conclusiva extrapolou o limite de {rn623_resp} dias úteis (RN 623)."
                )
            resumo = (
                "Negativa de cobertura de item previsto no Rol ANS: direito à autorização e "
                "tutela via NIP ANS ou JEC/Justiça."
            )
        else:
            status = ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
            ressalvas.append("É indispensável prescrição de médico ou cirurgião-dentista.")
            resumo = "Exige prescrição de profissional habilitado para exigir cobertura."

    elif inp.tipo_demanda == "negativa_fora_do_rol":
        citacoes.append(
            LegalCitation(
                norma="STF - Plenário",
                dispositivo="ADI 7.265 (julgada em 18/09/2025)",
                url_oficial=_URL_STF_ADI7265,
                resumo=(
                    "Fixou 5 requisitos cumulativos e necessidade de pedido prévio à operadora "
                    "para cobertura extra-rol nos termos da Lei nº 14.454/2022."
                ),
            )
        )
        if criterios_atendidos == 5 and inp.houve_pedido_previo_operadora:
            status = ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
            direitos.extend(
                [
                    "Preenchidos todos os 5 requisitos cumulativos da ADI 7.265/STF para cobertura "
                    "extra-rol (Lei nº 14.454/2022).",
                    "Possibilidade de contestação via NIP ANS e ação judicial com consulta ao "
                    "NATJUS (a prescrição isolada não basta sem evidência científica).",
                ]
            )
            ressalvas.append(
                "Decisão judicial exige análise do ato de não incorporação e consulta ao NATJUS "
                "ou apoio técnico equivalente (STF ADI 7.265)."
            )
            resumo = (
                "Cobertura fora do Rol potencialmente devida (5/5 critérios da ADI 7.265/STF "
                "preenchidos; sujeita a análise técnica/NATJUS)."
            )
        elif criterios_atendidos == 5 and not inp.houve_pedido_previo_operadora:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                "Os 5 requisitos materiais estão presentes, mas a ADI 7.265 exige pedido "
                "administrativo prévio à operadora antes do ajuizamento."
            )
            resumo = "Formalize primeiro o pedido prévio à operadora (exigência da ADI 7.265/STF)."
        else:
            status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL
            ressalvas.append(
                "Pela ADI 7.265/STF (18/09/2025), os 5 requisitos da cobertura extra-rol são "
                f"cumulativos; faltam {len(criterios_pendentes)} requisito(s)."
            )
            resumo = (
                f"Fora do Rol sem preencher todos os critérios cumulativos da ADI 7.265/STF "
                f"({criterios_atendidos}/5 atendidos)."
            )

    else:
        if resp_exceeded or wait_exceeded:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    f"Descumprimento dos prazos ANS (RN 623 resposta em {rn623_resp}d úteis; "
                    f"RN 566 atendimento em {max_wait}d úteis).",
                    "Registre NIP na ANS (canal prioritário de intermediação preliminar).",
                ]
            )
            ressalvas.append(
                "Para demandas estritamente não assistenciais, o prazo geral da RN 623 é de "
                f"{ans.rn623_resposta_nao_assistencial_dias_uteis} dias úteis; reembolso por "
                f"falta de rede vence em {ans.reembolso_indisponibilidade_dias_corridos}d corridos."
            )
            resumo = (
                f"Atraso configurado na operadora (resposta RN 623: {rn623_resp}d úteis; "
                f"atendimento RN 566: {max_wait}d úteis)."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                f"Prazos regulamentares da operadora em curso ({rn623_resp}d úteis para resposta "
                f"e {max_wait}d úteis para atendimento)."
            )
            resumo = "Demanda dentro dos prazos regulamentares da RN 623/2024 e RN 566/2022."

    jec_ref = (
        quantize_brl(inp.valor_procedimento_ou_reembolso)
        if inp.valor_procedimento_ou_reembolso > Decimal("0.00")
        else None
    )

    return AnsPlanoSaudeResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_demanda=inp.tipo_demanda,
        prazo_maximo_atendimento_dias_uteis=max_wait,
        prazo_resposta_rn623_dias_uteis=rn623_resp,
        prazo_atendimento_excedido=wait_exceeded,
        prazo_resposta_excedido=resp_exceeded,
        criterios_adi7265_atendidos=criterios_atendidos,
        criterios_adi7265_pendentes=criterios_pendentes,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_ans_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = ["evaluate_ans_plano_saude"]
