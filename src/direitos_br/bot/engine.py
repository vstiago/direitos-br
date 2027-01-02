"""Motor conversacional determinístico e estritamente zero-PII (sessões voláteis em RAM)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from direitos_br.bot.flows_domains import DOMAIN_FLOWS
from direitos_br.bot.flows_social_trabalho import SOCIAL_TRABALHO_FLOWS
from direitos_br.bot.wizard import (
    BotButton as BotButton,
)
from direitos_br.bot.wizard import (
    BotReply as BotReply,
)
from direitos_br.bot.wizard import (
    CategorySpec,
    FlowSpec,
    QuestionSpec,
    next_applicable_step,
    parse_br_decimal,
    parse_nonneg_int,
    parse_question_answer,
    parse_yes_no,
    render_question,
)
from direitos_br.engine import (
    run_abono_salarial,
    run_checkup,
    run_inss_retirement,
    run_mcmv,
    run_pronaf,
    run_rescisao_clt,
    run_salario_liquido,
    run_seguro_desemprego,
)
from direitos_br.models import (
    AbonoSalarialInput,
    EligibilityStatus,
    HouseholdProfile,
    InssProfile,
    McmvInput,
    PersonProfile,
    PronafProfile,
    RescisaoCltInput,
    SalarioLiquidoInput,
    SeguroDesempregoInput,
)
from direitos_br.rules.common import format_brl

_FORMATTED_CPF_RE = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
_ELEVEN_DIGITS_RE = re.compile(r"(?<!\d)\d{11}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PII_PHRASE_RE = re.compile(
    r"(?i)\b(?:"
    r"(?:meu\s+(?:cpf|nis|nome|endere[cç]o|rg)|"
    r"minha\s+cnh|me\s+chamo|moro\s+na\s+rua|conta\s+banc[aá]ria)\b|"
    r"(?:cpf|nis|pis|pasep|nit|rg|cep|cnh|chave\s+pix|ag[êe]ncia|placa|ait|ciptea|cns)\s*[:=]"
    r")"
)

_PRIVACY_FOOTER = (
    "\n\n🔒 Zero-PII: nunca envie CPF, NIS, nome ou endereço. Esta sessão expira em 15 min na RAM."
)


@dataclass
class _SessionState:
    flow: str = "menu"
    step: int = 0
    answers: dict[str, Any] = field(default_factory=dict)
    updated_at: float = 0.0


def contains_possible_pii(text: str) -> str | None:
    """Detecta padrões prováveis de CPF, NIS/PIS/telefone (11 dígitos), e-mail ou frases PII."""
    cleaned = text.strip()
    if not cleaned:
        return None
    if _FORMATTED_CPF_RE.search(cleaned):
        return "Possível CPF formatado detectado."
    if _ELEVEN_DIGITS_RE.search(cleaned):
        return "Sequência de 11 dígitos detectada (possível CPF/NIS/PIS/telefone)."
    if _EMAIL_RE.search(cleaned):
        return "Possível endereço de e-mail detectado."
    if _PII_PHRASE_RE.search(cleaned):
        return (
            "Possível menção a dado pessoal identificador (CPF, NIS, nome, CNH, Pix ou endereço)."
        )
    return None


_parse_br_decimal = parse_br_decimal
_parse_nonneg_int = parse_nonneg_int
_parse_yes_no = parse_yes_no

_LEGACY_FLOWS: frozenset[str] = frozenset(
    {"familia", "irrf", "rescisao", "mcmv", "seguro", "abono", "inss", "pronaf"}
)
_LEGACY_SHORTCUTS: dict[str, str] = {
    "/familia": "familia",
    "/irrf": "irrf",
    "/salario": "irrf",
    "/rescisao": "rescisao",
    "/mcmv": "mcmv",
    "/seguro": "seguro",
    "/abono": "abono",
    "/inss": "inss",
    "/pronaf": "pronaf",
}

DECLARATIVE_FLOWS: dict[str, FlowSpec] = {
    flow.flow_id: flow for flow in (*SOCIAL_TRABALHO_FLOWS, *DOMAIN_FLOWS)
}

COMMAND_TO_FLOW: dict[str, str] = {
    **_LEGACY_SHORTCUTS,
    **{cmd: flow.flow_id for flow in DECLARATIVE_FLOWS.values() for cmd in flow.commands},
}

CATEGORIES: dict[str, CategorySpec] = {
    "familia": CategorySpec(
        category_id="familia",
        button_label="Família e Casa",
        title="Família, Moradia e Imóveis",
        description=(
            "11 Programas Sociais, transição de emprego, MCMV, Reforma, Inquilinato e Distrato."
        ),
        items=(
            ("flow:familia", "Família (11 prog.)"),
            ("flow:emprego", "Emprego x Bolsa Fam."),
            ("flow:mcmv", "Minha Casa (MCMV)"),
            ("flow:reforma", "Reforma Casa Brasil"),
            ("flow:inquilinato", "Aluguel / Inquilino"),
            ("flow:distrato", "Distrato de Imóvel"),
        ),
    ),
    "trabalho": CategorySpec(
        category_id="trabalho",
        button_label="Trabalho e CLT",
        title="Trabalho, Salário e CLT",
        description=(
            "Salário Líquido/IRPF, Rescisão, Férias, 13º, Seguro, Abono, FGTS, DAE e Adicionais."
        ),
        items=(
            ("flow:irrf", "Salário & IRPF"),
            ("flow:rescisao", "Rescisão CLT"),
            ("flow:ferias", "Férias CLT"),
            ("flow:decimo", "13º Salário"),
            ("flow:seguro", "Seguro-Desemprego"),
            ("flow:abono", "Abono PIS/PASEP"),
            ("flow:fgts", "Saque FGTS"),
            ("flow:domestico", "Doméstico (DAE)"),
            ("flow:adicionais", "Adicionais / HE CLT"),
        ),
    ),
    "inss_renda": CategorySpec(
        category_id="inss_renda",
        button_label="INSS, MEI e Campo",
        title="INSS, MEI, Crédito e Agricultura",
        description=(
            "Aposentadoria/Auxílios INSS, MEI, CLT x PJ, Acredita, Move Brasil, PRONAF e PAA."
        ),
        items=(
            ("flow:inss", "INSS Aposentadoria"),
            ("sub:inss_benef", "Auxílios & Pensão"),
            ("flow:mei", "MEI (DAS e Limite)"),
            ("flow:clt_pj", "Comparar CLT x PJ"),
            ("flow:acredita", "Programa Acredita"),
            ("flow:move_brasil", "Move Brasil Crédito"),
            ("flow:pronaf", "PRONAF Rural"),
            ("flow:paa", "PAA (CAF Governo)"),
        ),
    ),
    "educ_cid": CategorySpec(
        category_id="educ_cid",
        button_label="Educação, PcD & CNH",
        title="Educação, PcD, Prioridades & Regionais",
        description=(
            "ProUni/FIES, Pé-de-Meia Licenciaturas, Passe Livre/Veículo PcD, "
            "Prioridades, CNH e Defeso."
        ),
        items=(
            ("flow:prouni_fies", "ProUni e FIES"),
            ("flow:licenciaturas", "Pé-de-Meia Lic."),
            ("flow:passe_livre", "Passe Livre PcD"),
            ("flow:veiculo_pcd", "Veículo PcD (IPI)"),
            ("flow:prioridades", "Prioridades & Meia"),
            ("flow:cnh_social", "CNH Social"),
            ("flow:seguro_defeso", "Seguro-Defeso"),
        ),
    ),
    "consumidor": CategorySpec(
        category_id="consumidor",
        button_label="Consumidor & Viagem",
        title="Consumidor, Trânsito & Viagens",
        description=(
            "Multas/CNH (CTB), Ônibus ANTT, CDC, Aéreo ANAC, Energia ANEEL, Anatel e Plano ANS."
        ),
        items=(
            ("flow:transito_ctb", "Multas & CNH (CTB)"),
            ("flow:onibus_antt", "Ônibus (ANTT)"),
            ("flow:cdc", "CDC (Compras)"),
            ("flow:anac", "Voo / Bagagem ANAC"),
            ("flow:aneel", "Energia (ANEEL)"),
            ("flow:anatel", "Internet (Anatel)"),
            ("flow:ans", "Plano Saúde (ANS)"),
        ),
    ),
    "saude": CategorySpec(
        category_id="saude",
        button_label="Saúde e SUS",
        title="Saúde e Medicamentos no SUS",
        description=(
            "Farmácia Popular (41 itens), RENAME (onde retirar) e "
            "Falta de Medicamento (Temas 6/1234)."
        ),
        items=(
            ("flow:farmacia", "Farmácia Popular"),
            ("flow:rename", "Remédios no SUS"),
            ("flow:falta_sus", "Falta de Remédio SUS"),
        ),
    ),
    "financeiro": CategorySpec(
        category_id="financeiro",
        button_label="Bancos, Pix & Dívida",
        title="Bancos, Pix MED, Dívidas & Nome Sujo",
        description=(
            "Pix MED 2.0, Juros BCB (Tema 27), Ranking BCB RDR, Rotativo, Dívidas e SPC/Serasa."
        ),
        items=(
            ("flow:pix_med", "Pix MED & Fraudes"),
            ("flow:juros_bancarios", "Juros BCB (Tema 27)"),
            ("flow:bcb_rdr", "Ranking Bancos BCB"),
            ("flow:rotativo", "Rotativo & Consig."),
            ("flow:superendiv", "Superendividamento"),
            ("flow:negativacao", "Negativação SPC"),
        ),
    ),
    "trib_just": CategorySpec(
        category_id="trib_just",
        button_label="Impostos & Justiça",
        title="Impostos, Gratuidade & Pensão",
        description=(
            "IR Doença Grave (7.713), IRPF Anual, Cashback LC 214, Defensoria/JEC e Pensão."
        ),
        items=(
            ("flow:ir_doenca", "IR Doença Grave"),
            ("flow:irpf_anual", "IRPF Anual"),
            ("flow:cashback", "Cashback Reforma"),
            ("flow:gratuidade", "Gratuidade / DPU"),
            ("flow:pensao", "Pensão Alimentícia"),
        ),
    ),
}

SUBMENU_INSS_BENEF: tuple[BotButton, ...] = (
    BotButton("flow:incapacidade", "Auxílio-Doença INSS"),
    BotButton("flow:maternidade", "Salário-Maternidade"),
    BotButton("flow:pensao_morte", "Pensão p/ Morte INSS"),
    BotButton("cat:inss_renda", "Voltar"),
)


def _menu_buttons() -> tuple[BotButton, ...]:
    return tuple(
        BotButton(f"cat:{cat.category_id}", cat.button_label) for cat in CATEGORIES.values()
    )


def _nav_buttons(restart_flow: str) -> tuple[BotButton, ...]:
    return (
        BotButton(f"flow:{restart_flow}", "Nova simulação"),
        BotButton("menu", "Menu Principal"),
    )


def _validation_hint_for_question(q: QuestionSpec) -> str:
    if q.kind == "yes_no":
        return "Responda *Sim* ou *Não* (ou toque em um botão)."
    if q.kind == "choice":
        return "Escolha uma das opções acima (toque no botão ou digite o número)."
    if q.kind == "int":
        return f"Informe um número inteiro entre {q.min_int} e {q.max_int}."
    if q.kind == "text":
        if q.validation_hint:
            return q.validation_hint
        return (
            "Envie um texto válido entre 2 e 120 caracteres "
            "(sem dados pessoais ou caracteres de controle)."
        )
    if q.min_decimal is not None and q.max_decimal is not None:
        return (
            f"Informe um valor válido entre {q.min_decimal} e {q.max_decimal} "
            "(ex.: `1500` ou `1500,50`)."
        )
    if q.min_decimal is not None:
        return f"Informe um valor numérico >= {q.min_decimal} (ex.: `2500` ou `2500,50`)."
    return "Informe um valor numérico válido (ex.: `2500` ou `2500,50`)."


class ChatEngine:
    """Máquina de estados conversacional zero-PII com chaves HMAC efêmeras e TTL."""

    def __init__(
        self,
        *,
        ttl_seconds: float = 900.0,
        max_sessions: int = 5000,
        hmac_key: bytes | None = None,
        clock: Callable[[], float] | None = None,
        reference_date_provider: Callable[[], date | None] | None = None,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_sessions = max_sessions
        self._hmac_key = hmac_key if hmac_key is not None else secrets.token_bytes(32)
        self._clock = clock if clock is not None else time.monotonic
        self._ref_date_provider = (
            reference_date_provider if reference_date_provider is not None else lambda: None
        )
        self._sessions: dict[str, _SessionState] = {}

    def session_key(self, channel: str, raw_user_id: str) -> str:
        """Deriva chave opaca HMAC-SHA256 com segredo efêmero em memória (sem PII)."""
        payload = f"{channel}:{raw_user_id}".encode()
        return hmac.new(self._hmac_key, payload, hashlib.sha256).hexdigest()

    def _prune_expired(self, now: float) -> None:
        expired = [
            k for k, st in self._sessions.items() if (now - st.updated_at) > self._ttl_seconds
        ]
        for key in expired:
            del self._sessions[key]

    def _get_or_create_session(self, key: str, now: float) -> _SessionState:
        self._prune_expired(now)
        existing = self._sessions.get(key)
        if existing is not None:
            existing.updated_at = now
            return existing
        if len(self._sessions) >= self._max_sessions:
            oldest_key = min(self._sessions, key=lambda k: self._sessions[k].updated_at)
            del self._sessions[oldest_key]
        state = _SessionState(flow="menu", step=0, answers={}, updated_at=now)
        self._sessions[key] = state
        return state

    @property
    def active_session_count(self) -> int:
        self._prune_expired(self._clock())
        return len(self._sessions)

    def handle_event(
        self,
        *,
        channel: str,
        raw_user_id: str,
        text: str = "",
        callback_data: str | None = None,
    ) -> BotReply:
        """Processa uma mensagem de texto ou clique de botão sem registrar nem reter PII."""
        now = self._clock()
        key = self.session_key(channel, raw_user_id)
        state = self._get_or_create_session(key, now)

        action = (callback_data or "").strip()
        msg = text.strip()
        cmd = msg.lower()

        if not action and msg:
            pii_reason = contains_possible_pii(msg)
            if pii_reason is not None:
                return BotReply(
                    text=(
                        f"⚠️ {pii_reason}\n"
                        "Por segurança e privacidade (política zero-PII), sua mensagem foi "
                        "descartada imediatamente e não ficou salva.\n\n"
                        "Envie apenas números anônimos (ex.: renda mensal, valor do imóvel, idade) "
                        "ou toque no Menu abaixo."
                    ),
                    buttons=(BotButton("menu", "Menu Principal"),),
                )

        if action == "menu" or cmd in {
            "/start",
            "/menu",
            "menu",
            "oi",
            "olá",
            "ola",
            "ajuda",
            "/help",
            "reiniciar",
            "voltar",
            "cancelar",
            "/cancel",
        }:
            state.flow = "menu"
            state.step = 0
            state.answers.clear()
            return self._render_menu()

        if cmd in {"/privacidade", "privacidade", "/sobre"}:
            return BotReply(
                text=(
                    "🛡️ Política Zero-PII do direitos-br:\n"
                    "• Não pedimos nem armazenamos CPF, NIS, nome, telefone ou endereço.\n"
                    "• O chat vira um hash HMAC aleatório que se apaga ao reiniciar.\n"
                    "• A sessão em RAM expira automaticamente após 15 minutos."
                ),
                buttons=_menu_buttons(),
            )

        if action.startswith("cat:"):
            state.flow = "menu"
            state.step = 0
            state.answers.clear()
            return self._render_category(action.split(":", 1)[1])

        if action == "sub:inss_benef":
            state.flow = "menu"
            state.step = 0
            state.answers.clear()
            return self._render_inss_benef_submenu()

        cmd_norm = cmd.split()[0].split("@", 1)[0] if cmd else ""
        chosen_flow: str | None = None
        if action.startswith("flow:"):
            chosen_flow = action.split(":", 1)[1]
        elif cmd_norm in COMMAND_TO_FLOW:
            chosen_flow = COMMAND_TO_FLOW[cmd_norm]

        if chosen_flow in _LEGACY_FLOWS:
            return self._start_flow(state, chosen_flow)
        if chosen_flow in DECLARATIVE_FLOWS:
            return self._start_declarative_flow(state, DECLARATIVE_FLOWS[chosen_flow])

        if state.flow == "familia":
            return self._step_familia(state, msg, action)
        if state.flow == "irrf":
            return self._step_irrf(state, msg, action)
        if state.flow == "rescisao":
            return self._step_rescisao(state, msg, action)
        if state.flow == "mcmv":
            return self._step_mcmv(state, msg, action)
        if state.flow == "seguro":
            return self._step_seguro(state, msg, action)
        if state.flow == "abono":
            return self._step_abono(state, msg, action)
        if state.flow == "inss":
            return self._step_inss(state, msg, action)
        if state.flow == "pronaf":
            return self._step_pronaf(state, msg, action)
        if state.flow in DECLARATIVE_FLOWS:
            return self._step_declarative_flow(
                state,
                DECLARATIVE_FLOWS[state.flow],
                msg,
                action,
            )

        return self._render_menu()

    def _render_menu(self) -> BotReply:
        return BotReply(
            text=(
                "🇧🇷 *direitos-br* — Simulador Público Determinístico (2026/2027)\n"
                "Escolha a categoria desejada (51 simuladores em 8 grupos):" + _PRIVACY_FOOTER
            ),
            buttons=_menu_buttons(),
        )

    def _render_category(self, category_id: str) -> BotReply:
        cat = CATEGORIES.get(category_id)
        if cat is None:
            return self._render_menu()
        buttons = [BotButton(item_id, item_label) for item_id, item_label in cat.items[:9]]
        buttons.append(BotButton("menu", "Menu Principal"))
        return BotReply(
            text=f"*{cat.title}*\n{cat.description}\n\nEscolha o simulador:",
            buttons=tuple(buttons[:10]),
        )

    def _render_inss_benef_submenu(self) -> BotReply:
        return BotReply(
            text=(
                "*Auxílios & Pensão INSS*\n"
                "Auxílio-Doença/Incapacidade, Salário-Maternidade e Pensão por Morte.\n\n"
                "Escolha o simulador:"
            ),
            buttons=SUBMENU_INSS_BENEF,
        )

    def _start_declarative_flow(self, state: _SessionState, flow: FlowSpec) -> BotReply:
        state.flow = flow.flow_id
        state.answers.clear()
        first_step = next_applicable_step(flow, state.answers, 0)
        if first_step is None:
            return self._finish_declarative_flow(state, flow)
        state.step = first_step
        return render_question(flow, state.answers, first_step)

    def _step_declarative_flow(
        self,
        state: _SessionState,
        flow: FlowSpec,
        msg: str,
        action: str,
    ) -> BotReply:
        step_idx = state.step
        if not (0 <= step_idx < len(flow.questions)):
            state.flow = "menu"
            state.step = 0
            state.answers.clear()
            return self._render_menu()

        q = flow.questions[step_idx]
        ok, value = parse_question_answer(q, msg, action, step_idx)
        if not ok:
            retry = render_question(flow, state.answers, step_idx)
            hint = _validation_hint_for_question(q)
            return BotReply(
                text=f"❌ {hint}\n\n{retry.text}",
                buttons=retry.buttons,
            )

        state.answers[q.key] = value
        next_step = next_applicable_step(flow, state.answers, step_idx + 1)
        if next_step is not None:
            state.step = next_step
            return render_question(flow, state.answers, next_step)

        return self._finish_declarative_flow(state, flow)

    def _finish_declarative_flow(self, state: _SessionState, flow: FlowSpec) -> BotReply:
        ref_date = self._ref_date_provider()
        try:
            result_text = flow.evaluate(dict(state.answers), ref_date)
        finally:
            state.flow = "menu"
            state.step = 0
            state.answers.clear()

        return BotReply(
            text=result_text,
            buttons=(
                BotButton(f"flow:{flow.flow_id}", "Nova simulação"),
                BotButton(f"cat:{flow.category_id}", "Voltar categoria"),
                BotButton("menu", "Menu Principal"),
            ),
        )

    def _start_flow(self, state: _SessionState, flow: str) -> BotReply:
        state.flow = flow
        state.step = 1
        state.answers.clear()

        if flow == "familia":
            return BotReply(
                text=(
                    "🏠 *Check-up Familiar (11 Programas)* — Pergunta 1/5\n"
                    "Quantas pessoas moram na casa (1 a 15)?\n"
                    "Você pode digitar o número ou escolher abaixo:"
                ),
                buttons=(
                    BotButton("fam_p:1", "1 pessoa"),
                    BotButton("fam_p:2", "2 pessoas"),
                    BotButton("fam_p:3", "3 pessoas"),
                    BotButton("fam_p:4", "4 pessoas"),
                    BotButton("menu", "Cancelar"),
                ),
            )
        if flow == "irrf":
            return BotReply(
                text=(
                    "💵 *Salário Líquido CLT & IRPF 2026* — Pergunta 1/4\n"
                    "Qual é o salário bruto mensal em R$? (ex.: `5000`)"
                ),
                buttons=(BotButton("menu", "Cancelar"),),
            )
        if flow == "rescisao":
            return BotReply(
                text=(
                    "📋 *Simulador de Rescisão CLT* — Pergunta 1/4\n"
                    "Qual é o salário bruto mensal em R$? (ex.: `6000`)"
                ),
                buttons=(BotButton("menu", "Cancelar"),),
            )
        if flow == "mcmv":
            return BotReply(
                text=(
                    "🏡 *Minha Casa, Minha Vida (2026/2027)* — Pergunta 1/6\n"
                    "O imóvel fica em área urbana ou rural?"
                ),
                buttons=(
                    BotButton("mcmv_area:urbana", "Urbana"),
                    BotButton("mcmv_area:rural", "Rural"),
                    BotButton("menu", "Cancelar"),
                ),
            )
        if flow == "seguro":
            return BotReply(
                text=(
                    "💼 *Seguro-Desemprego* — Pergunta 1/4\n"
                    "A dispensa foi *sem justa causa* (ou rescisão indireta)?"
                ),
                buttons=(
                    BotButton("seg_sjc:sim", "Sim"),
                    BotButton("seg_sjc:nao", "Não"),
                    BotButton("menu", "Cancelar"),
                ),
            )
        if flow == "abono":
            return BotReply(
                text=(
                    "💰 *Abono Salarial PIS/PASEP* — Pergunta 1/4\n"
                    "Há quantos anos completos possui inscrição no PIS/PASEP? (ex.: `6`)"
                ),
                buttons=(
                    BotButton("abono_anos:5", "5+ anos"),
                    BotButton("abono_anos:3", "Menos de 5 anos"),
                    BotButton("menu", "Cancelar"),
                ),
            )
        if flow == "inss":
            return BotReply(
                text=(
                    "⏳ *INSS (Regras de Transição EC 103)* — Pergunta 1/5\n"
                    "Qual o sexo registral informado no INSS?"
                ),
                buttons=(
                    BotButton("inss_sexo:F", "Feminino"),
                    BotButton("inss_sexo:M", "Masculino"),
                    BotButton("menu", "Cancelar"),
                ),
            )
        return BotReply(
            text=(
                "🌾 *PRONAF Rural (Plano Safra 2026/27)* — Pergunta 1/4\n"
                "Qual foi a Renda Bruta Anual Familiar (RBAF) nos últimos 12 meses em R$? "
                "(ex.: `45000`)"
            ),
            buttons=(BotButton("menu", "Cancelar"),),
        )

    def _step_familia(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            n = (
                int(action.split(":", 1)[1])
                if action.startswith("fam_p:")
                else _parse_nonneg_int(msg, max_val=15)
            )
            if n is None or n < 1:
                return BotReply(text="Informe um número de moradores entre 1 e 15 (ex.: `3`).")
            state.answers["num_pessoas"] = n
            state.step = 2
            return BotReply(
                text=(
                    "Pergunta 2/5: Qual a soma da renda bruta mensal de *todos* na casa (em R$), "
                    "sem contar Bolsa Família ou BPC? (digite `0` se não houver renda)"
                ),
                buttons=(
                    BotButton("fam_r:0", "R$ 0 (sem renda)"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if state.step == 2:
            renda = Decimal("0.00") if action == "fam_r:0" else _parse_br_decimal(msg)
            if renda is None:
                return BotReply(
                    text=(
                        "Valor inválido. Digite apenas a renda mensal em reais (ex.: `800` ou `0`)."
                    )
                )
            state.answers["renda_total"] = renda
            state.step = 3
            return BotReply(
                text="Pergunta 3/5: Quantas crianças com *menos de 7 anos* moram na casa?",
                buttons=(
                    BotButton("fam_c:0", "Nenhuma (0)"),
                    BotButton("fam_c:1", "1 criança"),
                    BotButton("fam_c:2", "2 crianças"),
                    BotButton("fam_c:3", "3+ crianças"),
                ),
            )

        if state.step == 3:
            c = (
                int(action.split(":", 1)[1])
                if action.startswith("fam_c:")
                else _parse_nonneg_int(msg, max_val=15)
            )
            if c is None:
                return BotReply(text="Informe um número inteiro de crianças (ex.: `0` ou `1`).")
            state.answers["criancas_lt7"] = c
            state.step = 4
            return BotReply(
                text=(
                    "Pergunta 4/5: Há idoso (65+ anos), PcD ou estudante de Ensino Médio público "
                    "na casa?"
                ),
                buttons=(
                    BotButton("fam_grp:nenhum", "Nenhum"),
                    BotButton("fam_grp:idoso", "Idoso 65+"),
                    BotButton("fam_grp:pcd", "PcD"),
                    BotButton("fam_grp:estudante", "Estudante EM"),
                ),
            )

        if state.step == 4:
            grp_map = {
                "fam_grp:nenhum": "nenhum",
                "fam_grp:idoso": "idoso",
                "fam_grp:pcd": "pcd",
                "fam_grp:estudante": "estudante",
            }
            grp = grp_map.get(action)
            if grp is None:
                low = msg.lower()
                if "idos" in low:
                    grp = "idoso"
                elif "pcd" in low or "defic" in low:
                    grp = "pcd"
                elif "estud" in low or "escola" in low or "médio" in low or "medio" in low:
                    grp = "estudante"
                elif _parse_yes_no(low) is False:
                    grp = "nenhum"
            if grp is None:
                return BotReply(
                    text="Escolha uma das opções: Nenhum, Idoso 65+, PcD ou Estudante EM.",
                    buttons=(
                        BotButton("fam_grp:nenhum", "Nenhum"),
                        BotButton("fam_grp:idoso", "Idoso 65+"),
                        BotButton("fam_grp:pcd", "PcD"),
                        BotButton("fam_grp:estudante", "Estudante EM"),
                    ),
                )
            state.answers["grupo"] = grp
            state.step = 5
            return BotReply(
                text=(
                    "Pergunta 5/5: A família possui CadÚnico inscrito e atualizado há menos de "
                    "24 meses?"
                ),
                buttons=(
                    BotButton("fam_cad:sim", "Sim, atualizado"),
                    BotButton("fam_cad:nao", "Não / Desatualizado"),
                ),
            )

        cad_ok = (
            True
            if action == "fam_cad:sim"
            else (False if action == "fam_cad:nao" else _parse_yes_no(msg))
        )
        if cad_ok is None:
            return BotReply(
                text="Responda Sim ou Não sobre o CadÚnico atualizado.",
                buttons=(
                    BotButton("fam_cad:sim", "Sim, atualizado"),
                    BotButton("fam_cad:nao", "Não / Desatualizado"),
                ),
            )

        criancas = int(state.answers["criancas_lt7"])
        num_pessoas = max(int(state.answers["num_pessoas"]), criancas + 1)
        renda_total: Decimal = state.answers["renda_total"]
        grp = str(state.answers["grupo"])

        membros: list[PersonProfile] = [
            PersonProfile(
                idade=67 if grp == "idoso" else 34,
                renda_mensal=renda_total,
                pcd=(grp == "pcd"),
            )
        ]
        for _ in range(criancas):
            membros.append(PersonProfile(idade=4))
        if grp == "estudante":
            membros.append(
                PersonProfile(
                    idade=17,
                    estudante_ensino_medio_publico=True,
                    modalidade_ensino_medio="regular",
                    ano_ensino_medio=3,
                )
            )
        while len(membros) < num_pessoas:
            membros.append(PersonProfile(idade=28))

        profile = HouseholdProfile(
            membros=membros,
            cadunico_inscrito=cad_ok,
            cadunico_meses_desde_atualizacao=6 if cad_ok else 30,
        )
        report = run_checkup(profile, reference_date=self._ref_date_provider())

        active = [
            p
            for p in report.programas
            if p.status
            in {
                EligibilityStatus.ELIGIBLE,
                EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
                EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL,
                EligibilityStatus.ALREADY_RECEIVING,
            }
        ]
        lines = [
            f"📋 *Resultado Familiar* ({report.versao_parametros})",
            (
                f"Renda per capita: {format_brl(report.renda_per_capita_cadunico)} | "
                f"Pessoas: {report.total_membros}"
            ),
            (
                f"Potencial mensal estimado: *{format_brl(report.total_mensal_estimado)}* "
                f"({format_brl(report.total_anual_estimado)}/ano)"
            ),
            "",
        ]
        status_pt = {
            EligibilityStatus.ELIGIBLE: "Elegível",
            EligibilityStatus.ALREADY_RECEIVING: "Já recebe",
            EligibilityStatus.ELIGIBLE_PENDING_CADUNICO: "Pendente CadÚnico",
            EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION: "Pendente doc.",
            EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL: "Potencial via judicial",
            EligibilityStatus.INELIGIBLE: "Não elegível",
        }
        if active:
            lines.append("✅ *Programas identificados:*")
            for p in active[:8]:
                val_txt = (
                    f" — {format_brl(p.valor_mensal_estimado)}/mês"
                    if p.valor_mensal_estimado and p.valor_mensal_estimado > Decimal("0.00")
                    else ""
                )
                lines.append(f"• {p.nome} [{status_pt.get(p.status, p.status.value)}]{val_txt}")
        else:
            lines.append(
                "Nenhum programa com benefício financeiro ativo foi identificado para este perfil."
            )

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("familia"))

    def _step_mcmv(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            area_map = {"mcmv_area:urbana": "urbana", "mcmv_area:rural": "rural"}
            area = area_map.get(action)
            if area is None:
                low = msg.lower()
                if "urb" in low:
                    area = "urbana"
                elif "rur" in low:
                    area = "rural"
            if area is None:
                return BotReply(
                    text="Escolha a modalidade: Urbana ou Rural.",
                    buttons=(
                        BotButton("mcmv_area:urbana", "Urbana"),
                        BotButton("mcmv_area:rural", "Rural"),
                    ),
                )
            state.answers["area"] = area
            state.step = 2
            return BotReply(
                text="Pergunta 2/6: Em qual região do Brasil fica o imóvel?",
                buttons=(
                    BotButton("mcmv_reg:norte", "Norte"),
                    BotButton("mcmv_reg:nordeste", "Nordeste"),
                    BotButton("mcmv_reg:centro_oeste", "Centro-Oeste"),
                    BotButton("mcmv_reg:sudeste", "Sudeste"),
                    BotButton("mcmv_reg:sul", "Sul"),
                ),
            )

        if state.step == 2:
            reg_map = {
                "mcmv_reg:norte": "norte",
                "mcmv_reg:nordeste": "nordeste",
                "mcmv_reg:centro_oeste": "centro_oeste",
                "mcmv_reg:sudeste": "sudeste",
                "mcmv_reg:sul": "sul",
            }
            reg = reg_map.get(action)
            if reg is None:
                low = msg.lower().replace("-", " ")
                if low.strip() == "norte":
                    reg = "norte"
                elif "nordeste" in low:
                    reg = "nordeste"
                elif "centro" in low:
                    reg = "centro_oeste"
                elif "sudeste" in low:
                    reg = "sudeste"
                elif low.strip() == "sul":
                    reg = "sul"
            if reg is None:
                return BotReply(
                    text="Selecione uma região válida:",
                    buttons=(
                        BotButton("mcmv_reg:norte", "Norte"),
                        BotButton("mcmv_reg:nordeste", "Nordeste"),
                        BotButton("mcmv_reg:centro_oeste", "Centro-Oeste"),
                        BotButton("mcmv_reg:sudeste", "Sudeste"),
                        BotButton("mcmv_reg:sul", "Sul"),
                    ),
                )
            state.answers["regiao"] = reg
            state.step = 3
            periodo = "mensal" if state.answers["area"] == "urbana" else "anual"
            ex = "2800" if state.answers["area"] == "urbana" else "45000"
            return BotReply(
                text=(
                    f"Pergunta 3/6: Qual a renda familiar bruta *{periodo}* (R$), "
                    f"sem contar Bolsa Família ou BPC? (ex.: `{ex}`)"
                )
            )

        if state.step == 3:
            renda = _parse_br_decimal(msg)
            if renda is None:
                return BotReply(
                    text="Valor inválido. Digite apenas o número da renda (ex.: `2800`)."
                )
            state.answers["renda"] = renda
            state.step = 4
            return BotReply(
                text="Pergunta 4/6: Recebe Bolsa Família/BPC ou tem 36+ meses de FGTS?",
                buttons=(
                    BotButton("mcmv_flag:nenhum", "Nenhum"),
                    BotButton("mcmv_flag:bf_bpc", "Bolsa Fam./BPC"),
                    BotButton("mcmv_flag:cotista", "Cotista FGTS 36m+"),
                    BotButton("mcmv_flag:ambos", "Ambos"),
                ),
            )

        if state.step == 4:
            flag = action.split(":", 1)[1] if action.startswith("mcmv_flag:") else None
            if flag is None:
                low = msg.lower()
                if "ambos" in low:
                    flag = "ambos"
                elif "bolsa" in low or "bpc" in low:
                    flag = "bf_bpc"
                elif "fgts" in low or "cotista" in low:
                    flag = "cotista"
                elif _parse_yes_no(low) is False:
                    flag = "nenhum"
            if flag not in {"nenhum", "bf_bpc", "cotista", "ambos"}:
                return BotReply(
                    text="Escolha uma das opções abaixo:",
                    buttons=(
                        BotButton("mcmv_flag:nenhum", "Nenhum"),
                        BotButton("mcmv_flag:bf_bpc", "Bolsa Fam./BPC"),
                        BotButton("mcmv_flag:cotista", "Cotista FGTS 36m+"),
                        BotButton("mcmv_flag:ambos", "Ambos"),
                    ),
                )
            state.answers["bf_bpc"] = flag in {"bf_bpc", "ambos"}
            state.answers["cotista"] = flag in {"cotista", "ambos"}
            state.step = 5
            return BotReply(
                text="Pergunta 5/6: Qual o valor aproximado do imóvel em R$? (ex.: `220000`)",
                buttons=(
                    BotButton("mcmv_imv:180000", "R$ 180 mil"),
                    BotButton("mcmv_imv:220000", "R$ 220 mil"),
                    BotButton("mcmv_imv:320000", "R$ 320 mil"),
                ),
            )

        if state.step == 5:
            imovel = (
                Decimal(action.split(":", 1)[1])
                if action.startswith("mcmv_imv:")
                else _parse_br_decimal(msg)
            )
            if imovel is None or imovel <= Decimal("0"):
                return BotReply(text="Informe um valor positivo para o imóvel (ex.: `220000`).")
            state.answers["valor_imovel"] = imovel
            state.step = 6
            return BotReply(
                text="Pergunta 6/6: Quanto possui de *entrada + FGTS* em R$? (`0` se nada)",
                buttons=(
                    BotButton("mcmv_ent:0", "R$ 0"),
                    BotButton("mcmv_ent:20000", "R$ 20 mil"),
                    BotButton("mcmv_ent:40000", "R$ 40 mil"),
                ),
            )

        entrada = (
            Decimal(action.split(":", 1)[1])
            if action.startswith("mcmv_ent:")
            else _parse_br_decimal(msg)
        )
        if entrada is None:
            return BotReply(text="Informe um valor válido de entrada (ex.: `20000` ou `0`).")

        selected_area: Literal["urbana", "rural"] = state.answers["area"]
        selected_regiao: Literal["norte", "nordeste", "centro_oeste", "sudeste", "sul"] = (
            state.answers["regiao"]
        )
        renda_val: Decimal = state.answers["renda"]

        inp = McmvInput(
            area=selected_area,
            regiao=selected_regiao,
            renda_familiar_bruta_mensal=(
                renda_val if selected_area == "urbana" else Decimal("0.00")
            ),
            renda_familiar_bruta_anual=renda_val if selected_area == "rural" else None,
            possui_bolsa_familia_ou_bpc=bool(state.answers["bf_bpc"]),
            cotista_fgts_36_meses=bool(state.answers["cotista"]),
            valor_imovel=state.answers["valor_imovel"],
            valor_entrada_e_fgts=entrada,
            prazo_meses=360,
        )
        res = run_mcmv(inp, reference_date=self._ref_date_provider())

        lines = [
            f"🏡 *Simulação MCMV* ({res.versao_parametros})",
            f"Status: *{res.faixa_descricao}*",
        ]
        if res.subsidio_maximo_regiao > Decimal("0.00"):
            lines.append(f"Subsídio teto região: até *{format_brl(res.subsidio_maximo_regiao)}*")
        if res.taxa_juros_anual_min is not None:
            juros_txt = (
                f"{res.taxa_juros_anual_min}% a.a."
                if res.taxa_juros_anual_min == res.taxa_juros_anual_max
                else (
                    f"{res.taxa_juros_anual_min}%-{res.taxa_juros_anual_max}% a.a. "
                    f"(sim. {res.taxa_juros_anual_simulacao}%)"
                )
            )
            lines.append(f"Taxa nominal FGTS: {juros_txt}")
        if res.parcela_price is not None and res.primeira_parcela_sac is not None:
            lines.append(
                f"Parcela Price (360x): *{format_brl(res.parcela_price)}/mês* | "
                f"1ª SAC: {format_brl(res.primeira_parcela_sac)}/mês"
            )
            lines.append(
                f"Limite recomendado (30% renda): {format_brl(res.parcela_maxima_renda_30)}/mês"
            )
        lines.append(res.resumo)
        for alerta in res.alertas[:2]:
            lines.append(f"⚠️ {alerta}")

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("mcmv"))

    def _step_seguro(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            sjc = (
                True
                if action == "seg_sjc:sim"
                else (False if action == "seg_sjc:nao" else _parse_yes_no(msg))
            )
            if sjc is None:
                return BotReply(
                    text="Informe Sim ou Não: a dispensa foi sem justa causa?",
                    buttons=(BotButton("seg_sjc:sim", "Sim"), BotButton("seg_sjc:nao", "Não")),
                )
            if not sjc:
                state.flow = "menu"
                state.step = 0
                state.answers.clear()
                return BotReply(
                    text=(
                        "❌ *Seguro-Desemprego*: pedido por demissão ou justa causa não gera "
                        "direito ao Seguro-Desemprego."
                    ),
                    buttons=_nav_buttons("seguro"),
                )
            state.step = 2
            return BotReply(
                text="Pergunta 2/4: Qual solicitação do Seguro-Desemprego é esta?",
                buttons=(
                    BotButton("seg_sol:1", "1ª solicitação"),
                    BotButton("seg_sol:2", "2ª solicitação"),
                    BotButton("seg_sol:3", "3ª ou mais"),
                ),
            )

        if state.step == 2:
            sol = (
                int(action.split(":", 1)[1])
                if action.startswith("seg_sol:")
                else _parse_nonneg_int(msg, max_val=10)
            )
            if sol is None or sol < 1:
                return BotReply(text="Escolha 1ª, 2ª ou 3ª+ solicitação.")
            sol_lit: Literal[1, 2, 3] = 1 if sol == 1 else (2 if sol == 2 else 3)
            state.answers["solicitacao"] = sol_lit
            state.step = 3
            return BotReply(
                text=(
                    "Pergunta 3/4: Quantos meses trabalhou com carteira assinada na janela legal "
                    "(18m/12m/36m)?"
                ),
            )

        if state.step == 3:
            meses = _parse_nonneg_int(msg, max_val=120)
            if meses is None:
                return BotReply(text="Digite um número inteiro de meses (ex.: `14`).")
            state.answers["meses"] = meses
            state.step = 4
            return BotReply(
                text=(
                    "Pergunta 4/4: Qual a média dos últimos 3 salários brutos em R$? (ex.: `2500`)"
                )
            )

        salario = _parse_br_decimal(msg)
        if salario is None:
            return BotReply(text="Informe um valor salarial válido (ex.: `2500`).")

        res = run_seguro_desemprego(
            SeguroDesempregoInput(
                dispensa_sem_justa_causa=True,
                media_ultimos_3_salarios=salario,
                meses_trabalhados_janela=int(state.answers["meses"]),
                numero_solicitacao=state.answers["solicitacao"],
            ),
            reference_date=self._ref_date_provider(),
        )
        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(
            text=(
                f"💼 *Seguro-Desemprego* ({res.versao_parametros})\n"
                f"Parcelas: {res.quantidade_parcelas}x de *{format_brl(res.valor_parcela)}* "
                f"(Total: {format_brl(res.valor_total_estimado)})\n"
                f"{res.resumo}"
            ),
            buttons=_nav_buttons("seguro"),
        )

    def _step_abono(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            anos = (
                int(action.split(":", 1)[1])
                if action.startswith("abono_anos:")
                else _parse_nonneg_int(msg, max_val=80)
            )
            if anos is None:
                return BotReply(text="Digite a quantidade inteira de anos no PIS/PASEP (ex.: `6`).")
            state.answers["anos"] = anos
            state.step = 2
            return BotReply(text="Pergunta 2/4: Quantos meses trabalhou no ano-base (0 a 12)?")

        if state.step == 2:
            meses = _parse_nonneg_int(msg, max_val=12)
            if meses is None:
                return BotReply(text="Digite um número de 0 a 12 meses.")
            state.answers["meses"] = meses
            state.step = 3
            return BotReply(
                text=(
                    "Pergunta 3/4: Qual foi a remuneração média mensal no ano-base em R$? "
                    "(ex.: `2200`)"
                )
            )

        if state.step == 3:
            media = _parse_br_decimal(msg)
            if media is None:
                return BotReply(text="Digite um valor válido (ex.: `2200`).")
            state.answers["media"] = media
            state.step = 4
            return BotReply(
                text="Pergunta 4/4: O empregador é Pessoa Jurídica com RAIS/eSocial enviada?",
                buttons=(
                    BotButton("abono_pj:sim", "Sim"),
                    BotButton("abono_pj:nao", "Não (Doméstico/PF)"),
                    BotButton("abono_pj:pend", "Não sei RAIS"),
                ),
            )

        if action == "abono_pj:sim" or _parse_yes_no(msg) is True:
            pj, rais = True, True
        elif action == "abono_pj:pend":
            pj, rais = True, False
        elif action == "abono_pj:nao" or _parse_yes_no(msg) is False:
            pj, rais = False, True
        else:
            return BotReply(
                text="Escolha uma das opções sobre empregador PJ / RAIS:",
                buttons=(
                    BotButton("abono_pj:sim", "Sim"),
                    BotButton("abono_pj:nao", "Não (Doméstico/PF)"),
                    BotButton("abono_pj:pend", "Não sei RAIS"),
                ),
            )

        res = run_abono_salarial(
            AbonoSalarialInput(
                anos_cadastro_pis_pasep=int(state.answers["anos"]),
                meses_trabalhados_ano_base=int(state.answers["meses"]),
                remuneracao_media_mensal_ano_base=state.answers["media"],
                empregador_pessoa_juridica_contribuinte=pj,
                informado_rais_esocial=rais,
            ),
            reference_date=self._ref_date_provider(),
        )
        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(
            text=(
                f"💰 *Abono Salarial PIS/PASEP* ({res.versao_parametros})\n"
                f"Valor estimado: *{format_brl(res.valor_abono)}*\n"
                f"{res.resumo}"
            ),
            buttons=_nav_buttons("abono"),
        )

    def _step_inss(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            sexo: Literal["F", "M"] | None = None
            if action == "inss_sexo:F":
                sexo = "F"
            elif action == "inss_sexo:M":
                sexo = "M"
            else:
                low = msg.lower()
                if low in {"f", "fem", "feminino", "mulher"}:
                    sexo = "F"
                elif low in {"m", "masc", "masculino", "homem"}:
                    sexo = "M"
            if sexo is None:
                return BotReply(
                    text="Escolha Feminino ou Masculino:",
                    buttons=(
                        BotButton("inss_sexo:F", "Feminino"),
                        BotButton("inss_sexo:M", "Masculino"),
                    ),
                )
            state.answers["sexo"] = sexo
            state.step = 2
            return BotReply(text="Pergunta 2/5: Qual a idade atual em anos completos? (ex.: `60`)")

        if state.step == 2:
            idade = _parse_nonneg_int(msg, max_val=120)
            if idade is None:
                return BotReply(text="Informe a idade em anos inteiros (ex.: `60`).")
            state.answers["idade"] = idade
            state.step = 3
            return BotReply(
                text=(
                    "Pergunta 3/5: Quantos anos de contribuição acumulados no total? "
                    "(ex.: `31` ou `31.5`)"
                )
            )

        if state.step == 3:
            tc = _parse_br_decimal(msg)
            if tc is None or tc > Decimal("80"):
                return BotReply(
                    text="Informe o tempo de contribuição entre 0 e 80 anos (ex.: `30`)."
                )
            state.answers["tc"] = tc
            state.step = 4
            return BotReply(
                text="Pergunta 4/5: Já contribuía para o INSS antes da Reforma (13/11/2019)?",
                buttons=(
                    BotButton("inss_pre:sim", "Sim (antes 2019)"),
                    BotButton("inss_pre:nao", "Não (pós-2019)"),
                ),
            )

        if state.step == 4:
            pre = (
                True
                if action == "inss_pre:sim"
                else (False if action == "inss_pre:nao" else _parse_yes_no(msg))
            )
            if pre is None:
                return BotReply(
                    text="Responda Sim ou Não sobre filiação antes de 13/11/2019.",
                    buttons=(
                        BotButton("inss_pre:sim", "Sim (antes 2019)"),
                        BotButton("inss_pre:nao", "Não (pós-2019)"),
                    ),
                )
            state.answers["pre"] = pre
            state.step = 5
            return BotReply(
                text=(
                    "Pergunta 5/5: Média aproximada de salários desde jul/1994 (R$)? "
                    "(ou toque em Pular)"
                ),
                buttons=(BotButton("inss_med:pular", "Não sei / Pular"),),
            )

        if action == "inss_med:pular" or msg.lower() in {"pular", "nao sei", "não sei"}:
            media: Decimal | None = None
        else:
            media = _parse_br_decimal(msg)
            if media is None:
                return BotReply(
                    text="Digite um valor em reais ou toque em Pular.",
                    buttons=(BotButton("inss_med:pular", "Não sei / Pular"),),
                )

        tc_val: Decimal = state.answers["tc"]
        res = run_inss_retirement(
            InssProfile(
                sexo=state.answers["sexo"],
                idade_anos=int(state.answers["idade"]),
                tempo_contribuicao_anos=tc_val,
                carencia_meses=int(tc_val * 12),
                filiado_antes_reforma_2019=bool(state.answers["pre"]),
                media_salarial_desde_1994=media,
            ),
            reference_date=self._ref_date_provider(),
        )
        elegiveis = [r for r in res.regras if r.elegivel]
        lines = [
            f"⏳ *Simulação INSS* ({res.versao_parametros})",
            (
                f"Pontuação: *{res.pontos_atuais}* pts | Idade: {res.idade_anos_decimal}a | "
                f"Contrib.: {res.tempo_contribuicao_anos}a"
            ),
            res.resumo,
        ]
        if elegiveis:
            for r in elegiveis[:4]:
                rmi = f" ({format_brl(r.rmi_estimada)})" if r.rmi_estimada else ""
                lines.append(f"✅ {r.nome}{rmi}")

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("inss"))

    def _step_pronaf(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            rbaf = _parse_br_decimal(msg)
            if rbaf is None:
                return BotReply(text="Informe um valor anual válido em R$ (ex.: `45000`).")
            state.answers["rbaf"] = rbaf
            state.step = 2
            return BotReply(
                text="Pergunta 2/4: Área do imóvel em *módulos fiscais* (máx. `4.0`; ex.: `1.5`):"
            )

        if state.step == 2:
            modulos = _parse_br_decimal(msg)
            if modulos is None or modulos > Decimal("1000"):
                return BotReply(text="Informe um valor válido de módulos fiscais (ex.: `1.5`).")
            state.answers["modulos"] = modulos
            state.step = 3
            return BotReply(
                text=(
                    "Pergunta 3/4: Possui CAF ativo e ao menos 50% da renda vem da atividade rural?"
                ),
                buttons=(
                    BotButton("pr_caf:sim", "Sim, ambos"),
                    BotButton("pr_caf:semcaf", "Sem CAF ainda"),
                    BotButton("pr_caf:nao", "Não cumpre"),
                ),
            )

        if state.step == 3:
            caf_choice = action.split(":", 1)[1] if action.startswith("pr_caf:") else None
            if caf_choice is None:
                if _parse_yes_no(msg) is True:
                    caf_choice = "sim"
                elif _parse_yes_no(msg) is False:
                    caf_choice = "nao"
            if caf_choice not in {"sim", "semcaf", "nao"}:
                return BotReply(
                    text="Escolha uma das opções sobre CAF e renda rural:",
                    buttons=(
                        BotButton("pr_caf:sim", "Sim, ambos"),
                        BotButton("pr_caf:semcaf", "Sem CAF ainda"),
                        BotButton("pr_caf:nao", "Não cumpre"),
                    ),
                )
            state.answers["caf"] = caf_choice != "semcaf"
            state.answers["perc_rural"] = (
                Decimal("80.0") if caf_choice != "nao" else Decimal("30.0")
            )
            state.step = 4
            return BotReply(
                text="Pergunta 4/4: Qual perfil representa melhor o financiamento pretendido?",
                buttons=(
                    BotButton("pr_perf:alim", "Alimentos/Orgân."),
                    BotButton("pr_perf:mulher", "Agricultora"),
                    BotButton("pr_perf:jovem", "Jovem 16-29a"),
                    BotButton("pr_perf:geral", "Geral"),
                ),
            )

        if action.startswith("pr_perf:"):
            perf = action.split(":", 1)[1]
        else:
            low = msg.lower()
            if "alim" in low or "org" in low or "cesta" in low:
                perf = "alim"
            elif "mulh" in low or "agricultora" in low:
                perf = "mulher"
            elif "jovem" in low:
                perf = "jovem"
            else:
                perf = "geral"

        res = run_pronaf(
            PronafProfile(
                possui_caf_ativo=bool(state.answers["caf"]),
                renda_bruta_anual_familiar=state.answers["rbaf"],
                area_modulos_fiscais=state.answers["modulos"],
                percentual_renda_rural=state.answers["perc_rural"],
                producao_alimentos_cesta_basica_ou_organicos=(perf == "alim"),
                proponente_mulher=(perf == "mulher"),
                proponente_idade=24 if perf == "jovem" else 35,
            ),
            reference_date=self._ref_date_provider(),
        )
        lines = [
            f"🌾 *PRONAF Rural* ({res.versao_parametros})",
            res.resumo,
        ]
        for linha in res.linhas_elegiveis[:4]:
            lines.append(f"• {linha.nome}: {linha.taxa_juros_anual}% a.a.")

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("pronaf"))

    def _step_irrf(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            bruto = _parse_br_decimal(msg)
            if bruto is None or bruto <= Decimal("0"):
                return BotReply(
                    text="Informe um salário bruto mensal maior que zero em R$ (ex.: `5000`).",
                    buttons=(BotButton("menu", "Cancelar"),),
                )
            state.answers["bruto"] = bruto
            state.step = 2
            return BotReply(
                text="Pergunta 2/4: Quantos dependentes legais para IRRF? (ex.: `0`)",
                buttons=(
                    BotButton("irrf_dep:0", "Nenhum (0)"),
                    BotButton("irrf_dep:1", "1 dependente"),
                    BotButton("irrf_dep:2", "2 dependentes"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if state.step == 2:
            deps = (
                int(action.split(":", 1)[1])
                if action.startswith("irrf_dep:")
                else _parse_nonneg_int(msg, max_val=30)
            )
            if deps is None:
                return BotReply(
                    text="Informe a quantidade de dependentes entre 0 e 30 (ex.: `1`).",
                    buttons=(
                        BotButton("irrf_dep:0", "Nenhum (0)"),
                        BotButton("irrf_dep:1", "1 dependente"),
                        BotButton("irrf_dep:2", "2 dependentes"),
                    ),
                )
            state.answers["dependentes"] = deps
            state.step = 3
            return BotReply(
                text="Pergunta 3/4: Paga pensão alimentícia dedutível (R$/mês)?",
                buttons=(
                    BotButton("irrf_pensao:0", "Nenhuma (R$ 0)"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if state.step == 3:
            if action == "irrf_pensao:0":
                pensao = Decimal("0.00")
            else:
                parsed_pensao = _parse_br_decimal(msg)
                if parsed_pensao is None:
                    return BotReply(
                        text="Informe o valor mensal da pensão em R$ ou toque abaixo.",
                        buttons=(BotButton("irrf_pensao:0", "Nenhuma (R$ 0)"),),
                    )
                pensao = parsed_pensao
            state.answers["pensao"] = pensao
            state.step = 4
            return BotReply(
                text="Pergunta 4/4: Outros descontos mensais em folha (VT, saúde, etc.) em R$?",
                buttons=(
                    BotButton("irrf_desc:0", "Nenhum (R$ 0)"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if action == "irrf_desc:0":
            outros_descontos = Decimal("0.00")
        else:
            parsed_desc = _parse_br_decimal(msg)
            if parsed_desc is None:
                return BotReply(
                    text="Informe os outros descontos em R$ ou toque abaixo.",
                    buttons=(BotButton("irrf_desc:0", "Nenhum (R$ 0)"),),
                )
            outros_descontos = parsed_desc

        res = run_salario_liquido(
            SalarioLiquidoInput(
                salario_bruto=state.answers["bruto"],
                numero_dependentes=int(state.answers["dependentes"]),
                pensao_alimenticia=state.answers["pensao"],
                outros_descontos_folha=outros_descontos,
            ),
            reference_date=self._ref_date_provider(),
        )

        lines = [
            f"💵 *Salário Líquido CLT & IRPF* ({res.parameter_version})",
            f"Salário bruto: {format_brl(res.salario_bruto)}",
            f"INSS progressivo: -{format_brl(res.inss_descontado)}",
        ]
        if res.reducao_lei_15270_aplicada > Decimal("0"):
            lines.append(
                f"IRRF devido ({res.metodo_deducao}): -{format_brl(res.irrf_devido)} "
                f"(Redução Lei 15.270/2025: -{format_brl(res.reducao_lei_15270_aplicada)})"
            )
        else:
            lines.append(f"IRRF devido ({res.metodo_deducao}): -{format_brl(res.irrf_devido)}")
        if res.outros_descontos > Decimal("0"):
            lines.append(f"Outros descontos: -{format_brl(res.outros_descontos)}")
        lines.extend(
            [
                f"✅ *Salário Líquido: {format_brl(res.salario_liquido)}*",
                f"FGTS patronal (8%): {format_brl(res.fgts_deposito_empregador)}",
            ]
        )

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("irrf"))

    def _step_rescisao(self, state: _SessionState, msg: str, action: str) -> BotReply:
        if state.step == 1:
            bruto = _parse_br_decimal(msg)
            if bruto is None or bruto <= Decimal("0"):
                return BotReply(
                    text="Informe o salário bruto mensal em R$ maior que zero (ex.: `6000`).",
                    buttons=(BotButton("menu", "Cancelar"),),
                )
            state.answers["bruto"] = bruto
            state.step = 2
            return BotReply(
                text="Pergunta 2/4: Qual é a modalidade do desligamento CLT?",
                buttons=(
                    BotButton("resc_tipo:sem_justa", "Sem justa causa"),
                    BotButton("resc_tipo:acordo", "Acordo (art 484A)"),
                    BotButton("resc_tipo:pedido", "Pedido demissão"),
                    BotButton("resc_tipo:justa", "Justa causa"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if state.step == 2:
            tipo_map = {
                "resc_tipo:sem_justa": "sem_justa_causa",
                "resc_tipo:acordo": "acordo_mutuo",
                "resc_tipo:pedido": "pedido_demissao",
                "resc_tipo:justa": "justa_causa",
            }
            tipo = tipo_map.get(action)
            if tipo is None:
                norm = msg.lower()
                if "acordo" in norm:
                    tipo = "acordo_mutuo"
                elif "pedido" in norm:
                    tipo = "pedido_demissao"
                elif "justa" in norm and "sem" not in norm:
                    tipo = "justa_causa"
                elif "sem" in norm or "dispensa" in norm:
                    tipo = "sem_justa_causa"
            if tipo is None:
                return BotReply(
                    text="Selecione uma modalidade de desligamento CLT abaixo:",
                    buttons=(
                        BotButton("resc_tipo:sem_justa", "Sem justa causa"),
                        BotButton("resc_tipo:acordo", "Acordo (art 484A)"),
                        BotButton("resc_tipo:pedido", "Pedido demissão"),
                        BotButton("resc_tipo:justa", "Justa causa"),
                    ),
                )
            state.answers["tipo"] = tipo
            state.step = 3
            return BotReply(
                text="Pergunta 3/4: Quantos anos completos você trabalha(ou) na empresa? (0 a 60)",
                buttons=(
                    BotButton("resc_anos:0", "Menos de 1 ano"),
                    BotButton("resc_anos:2", "2 anos"),
                    BotButton("resc_anos:5", "5 anos"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if state.step == 3:
            anos = (
                int(action.split(":", 1)[1])
                if action.startswith("resc_anos:")
                else _parse_nonneg_int(msg, max_val=60)
            )
            if anos is None:
                return BotReply(
                    text="Informe a quantidade de anos completos entre 0 e 60 (ex.: `3`).",
                    buttons=(
                        BotButton("resc_anos:0", "Menos de 1 ano"),
                        BotButton("resc_anos:2", "2 anos"),
                        BotButton("resc_anos:5", "5 anos"),
                    ),
                )
            state.answers["anos"] = anos
            state.step = 4
            return BotReply(
                text="Pergunta 4/4: Qual o saldo acumulado atual do FGTS em R$?",
                buttons=(
                    BotButton("resc_fgts:0", "Não sei / R$ 0"),
                    BotButton("menu", "Cancelar"),
                ),
            )

        if action == "resc_fgts:0":
            saldo_fgts = Decimal("0.00")
        else:
            parsed_fgts = _parse_br_decimal(msg)
            if parsed_fgts is None:
                return BotReply(
                    text="Informe o saldo acumulado do FGTS em R$ ou toque abaixo.",
                    buttons=(BotButton("resc_fgts:0", "Não sei / R$ 0"),),
                )
            saldo_fgts = parsed_fgts

        tipo_rescisao: Literal[
            "sem_justa_causa",
            "pedido_demissao",
            "justa_causa",
            "acordo_mutuo",
            "termino_contrato_prazo",
        ] = state.answers["tipo"]
        aviso_previo: Literal["indenizado", "dispensado"] = (
            "indenizado" if tipo_rescisao in {"sem_justa_causa", "acordo_mutuo"} else "dispensado"
        )
        res = run_rescisao_clt(
            RescisaoCltInput(
                salario_bruto=state.answers["bruto"],
                tipo_rescisao=tipo_rescisao,
                aviso_previo=aviso_previo,
                anos_completos_empresa=int(state.answers["anos"]),
                saldo_fgts=saldo_fgts,
            ),
            reference_date=self._ref_date_provider(),
        )

        lines = [
            f"📋 *Rescisão CLT* ({res.parameter_version} | {res.tipo_rescisao})",
            (
                f"Proventos TRCT (15d saldo, 6/12 avos base + {res.avos_projecao_aviso} "
                f"avo aviso): {format_brl(res.total_proventos_trct)}"
            ),
            f"Descontos INSS/IRRF separados: -{format_brl(res.total_descontos_trct)}",
            f"✅ *Líquido TRCT: {format_brl(res.liquido_rescisao_trct)}*",
            (
                f"Multa FGTS ({res.fgts_multa_aliquota_percentual}%): "
                f"{format_brl(res.fgts_multa_rescisoria)} | "
                f"Saque FGTS est.: {format_brl(res.fgts_total_estimado_saque)}"
            ),
            f"💰 *Total estimado c/ FGTS: {format_brl(res.total_geral_com_fgts)}*",
            (
                f"Seguro-Desemprego: "
                f"{'Elegível em tese' if res.direito_seguro_desemprego else 'Não aplicável'}"
            ),
        ]

        state.flow = "menu"
        state.step = 0
        state.answers.clear()
        return BotReply(text="\n".join(lines), buttons=_nav_buttons("rescisao"))
