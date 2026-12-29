"""Regras determinísticas puras do domínio `consumidor`."""

from direitos_br.domains.consumidor.rules.anac import evaluate_anac_voo
from direitos_br.domains.consumidor.rules.anatel import evaluate_anatel_telecom
from direitos_br.domains.consumidor.rules.aneel import (
    calculate_prodist_compensation,
    evaluate_aneel_energia,
    evaluate_aneel_tarifa_branca,
)
from direitos_br.domains.consumidor.rules.ans import evaluate_ans_plano_saude
from direitos_br.domains.consumidor.rules.cdc import evaluate_cdc
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

__all__ = [
    "calculate_prodist_compensation",
    "evaluate_anac_voo",
    "evaluate_anatel_telecom",
    "evaluate_aneel_energia",
    "evaluate_aneel_tarifa_branca",
    "evaluate_ans_plano_saude",
    "evaluate_cdc",
    "evaluate_jec_routing",
]
