"""Motor declarativo de questionários zero-PII (Telegram + WhatsApp) do direitos-br."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

SITE_BASE_URL = "https://vstiago.github.io/direitos-br"
MAX_BOT_MESSAGE_CHARS = 980


@dataclass(frozen=True)
class BotButton:
    """Botão interativo com rótulo limitado a 20 caracteres (compatível WhatsApp + Telegram)."""

    id: str
    label: str

    def __post_init__(self) -> None:
        if not self.label or len(self.label) > 20:
            raise ValueError(
                f"BotButton.label deve ter entre 1 e 20 caracteres (recebido {len(self.label)})."
            )
        if len(self.id.encode("utf-8")) > 64:
            raise ValueError(
                f"BotButton.id excede 64 bytes UTF-8 para callback Telegram: {self.id!r}"
            )


@dataclass(frozen=True)
class BotReply:
    """Resposta agnóstica de canal emitida pelo ChatEngine."""

    text: str
    buttons: tuple[BotButton, ...] = ()


@dataclass(frozen=True)
class QuestionSpec:
    """Definição declarativa de uma pergunta em um fluxo conversacional."""

    key: str
    prompt: str
    kind: Literal["choice", "decimal", "int", "yes_no", "text"]
    options: tuple[tuple[str, str], ...] = ()
    min_int: int = 0
    max_int: int = 1_000_000
    min_decimal: Decimal | None = None
    max_decimal: Decimal | None = None
    condition: Callable[[dict[str, Any]], bool] | None = None
    text_validator: Callable[[str], bool] | None = None
    validation_hint: str | None = None


@dataclass(frozen=True)
class FlowSpec:
    """Fluxo conversacional declarativo ligado a um avaliador determinístico do backend."""

    flow_id: str
    category_id: str
    button_label: str
    title: str
    web_slug: str
    commands: tuple[str, ...]
    questions: tuple[QuestionSpec, ...]
    evaluate: Callable[[dict[str, Any], date | None], str]


@dataclass(frozen=True)
class CategorySpec:
    """Categoria do menu principal com até 9 itens (+ Botão Menu = <= 10)."""

    category_id: str
    button_label: str
    title: str
    description: str
    items: tuple[tuple[str, str], ...]


def parse_br_decimal(raw: str) -> Decimal | None:
    """Interpreta número decimal brasileiro (ex.: 'R$ 2.800,50' ou '20 mil')."""
    text = raw.strip().lower()
    text = re.sub(r"^r\$\s*", "", text).strip()
    if not text:
        return None
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    mult = Decimal("1")
    if text.endswith("mil"):
        text = text[:-3].strip()
        mult = Decimal("1000")
    try:
        val = Decimal(text) * mult
    except InvalidOperation:
        return None
    if not val.is_finite() or val < Decimal("0"):
        return None
    return val


def parse_nonneg_int(raw: str, *, max_val: int, min_val: int = 0) -> int | None:
    """Extrai inteiro não negativo dentro dos limites [min_val, max_val]."""
    cleaned = re.sub(r"\D", "", raw.strip())
    if not cleaned:
        return None
    try:
        val = int(cleaned)
    except ValueError:
        return None
    if min_val <= val <= max_val:
        return val
    return None


def parse_yes_no(raw: str) -> bool | None:
    """Interpreta resposta booleana em português/inglês."""
    norm = raw.strip().lower()
    if norm in {"sim", "s", "yes", "1", "claro", "possuo", "tenho", "ok"}:
        return True
    if norm in {"nao", "não", "n", "no", "0", "nenhum", "nenhuma"}:
        return False
    return None


def fmt_brl_value(val: Any) -> str:
    """Formata Decimal ou string numérica em padrão R$ BR (ex.: R$ 1.234,56)."""
    try:
        dec = val if isinstance(val, Decimal) else Decimal(str(val))
    except (InvalidOperation, ValueError):
        return f"R$ {val}"
    formatted = f"{dec:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def next_applicable_step(
    flow: FlowSpec,
    answers: dict[str, Any],
    start_idx: int,
) -> int | None:
    """Retorna o índice da próxima pergunta aplicável a partir de start_idx."""
    for idx in range(start_idx, len(flow.questions)):
        q = flow.questions[idx]
        if q.condition is None or q.condition(answers):
            return idx
    return None


def count_applicable_steps(
    flow: FlowSpec, answers: dict[str, Any], current_idx: int
) -> tuple[int, int]:
    """Calcula (número_atual, total_perguntas_aplicáveis) para exibição X/Y."""
    applicable = [
        idx for idx, q in enumerate(flow.questions) if q.condition is None or q.condition(answers)
    ]
    total = max(len(applicable), 1)
    pos = applicable.index(current_idx) + 1 if current_idx in applicable else 1
    return pos, total


def render_question(flow: FlowSpec, answers: dict[str, Any], step_idx: int) -> BotReply:
    """Monta a mensagem e os botões (<= 10, label <= 20 chars) para a pergunta step_idx."""
    q = flow.questions[step_idx]
    cur_num, total_num = count_applicable_steps(flow, answers, step_idx)
    lines = [f"*{flow.title}* — Pergunta {cur_num}/{total_num}", q.prompt]

    buttons: list[BotButton] = []
    if q.kind == "yes_no":
        buttons.append(BotButton(f"q:{step_idx}:sim", "Sim"))
        buttons.append(BotButton(f"q:{step_idx}:nao", "Não"))
    else:
        for opt_val, opt_label in q.options[:9]:
            buttons.append(BotButton(f"q:{step_idx}:{opt_val}", opt_label))

    buttons.append(BotButton("menu", "Cancelar"))
    return BotReply(text="\n".join(lines), buttons=tuple(buttons[:10]))


def parse_question_answer(
    q: QuestionSpec,
    msg: str,
    action: str,
    step_idx: int,
) -> tuple[bool, Any]:
    """Valida callback `q:<idx>:<val>` ou texto livre contra o QuestionSpec."""
    raw = ""
    expected_prefix = f"q:{step_idx}:"
    if action.startswith(expected_prefix):
        raw = action[len(expected_prefix) :]
    elif action:
        return False, None
    else:
        raw = msg.strip()

    if not raw:
        return False, None

    if q.kind == "yes_no":
        parsed_bool = parse_yes_no(raw)
        return (parsed_bool is not None), parsed_bool

    if q.kind == "decimal":
        parsed_dec = parse_br_decimal(raw)
        if parsed_dec is None:
            return False, None
        if q.min_decimal is not None and parsed_dec < q.min_decimal:
            return False, None
        if q.max_decimal is not None and parsed_dec > q.max_decimal:
            return False, None
        return True, parsed_dec

    if q.kind == "int":
        parsed_int = parse_nonneg_int(raw, min_val=q.min_int, max_val=q.max_int)
        return (parsed_int is not None), parsed_int

    if q.kind == "text":
        if re.search(r"[\x00-\x1f\x7f]", raw):
            return False, None
        cleaned = raw.strip()
        if not (2 <= len(cleaned) <= 120):
            return False, None
        if q.text_validator is not None and not q.text_validator(cleaned):
            return False, None
        return True, cleaned

    # q.kind == "choice"
    raw_low = raw.lower()
    for opt_val, _opt_label in q.options:
        if raw == opt_val or raw_low == opt_val.lower():
            return True, opt_val

    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(q.options):
            return True, q.options[idx][0]

    for opt_val, opt_label in q.options:
        if raw_low == opt_label.strip().lower():
            return True, opt_val

    return False, None


def format_bot_result(
    title: str,
    resumo: str,
    lines: list[str],
    *,
    web_slug: str,
    alert: str | None = None,
    step: str | None = None,
    citation: str | None = None,
) -> str:
    """Formata resumo conciso garantindo link oficial intacto e total <= MAX_BOT_MESSAGE_CHARS."""
    footer = f"\n\n🌐 Detalhes/PDF: {SITE_BASE_URL}/{web_slug}/"
    budget = MAX_BOT_MESSAGE_CHARS - len(footer)

    head = f"*{title}*\n{resumo.strip()}"
    optional_tail: list[str] = []
    if alert:
        optional_tail.append(f"⚠️ {alert.strip()}")
    if step:
        optional_tail.append(f"➡️ {step.strip()}")
    if citation:
        optional_tail.append(f"📚 {citation.strip()}")

    body_lines = list(lines)

    def _assemble(cur_head: str, cur_lines: list[str], cur_tail: list[str]) -> str:
        parts = [cur_head]
        if cur_lines:
            parts.append("\n".join(cur_lines))
        if cur_tail:
            parts.append("\n".join(cur_tail))
        return "\n\n".join(parts)

    candidate = _assemble(head, body_lines, optional_tail)
    while len(candidate) > budget and optional_tail:
        optional_tail.pop()
        candidate = _assemble(head, body_lines, optional_tail)

    while len(candidate) > budget and body_lines:
        body_lines.pop()
        candidate = _assemble(head, body_lines, optional_tail)

    if len(candidate) > budget:
        candidate = candidate[: max(budget - 3, 20)].rstrip() + "..."

    return candidate + footer
