"""Regras determinísticas puras do domínio `financeiro`."""

from direitos_br.domains.financeiro.rules.bcb_rdr import (
    AVISO_NAO_COMERCIAL_BCB_RDR,
    evaluate_consultar_instituicao_bcb_rdr,
)
from direitos_br.domains.financeiro.rules.juros_bancarios import evaluate_juros_bancarios
from direitos_br.domains.financeiro.rules.negativacao import evaluate_negativacao_spc_serasa
from direitos_br.domains.financeiro.rules.pix_med import evaluate_pix_med_banco
from direitos_br.domains.financeiro.rules.rotativo_consignado import (
    evaluate_rotativo_consignado,
)
from direitos_br.domains.financeiro.rules.superendividamento import evaluate_superendividamento

__all__ = [
    "AVISO_NAO_COMERCIAL_BCB_RDR",
    "evaluate_consultar_instituicao_bcb_rdr",
    "evaluate_juros_bancarios",
    "evaluate_negativacao_spc_serasa",
    "evaluate_pix_med_banco",
    "evaluate_rotativo_consignado",
    "evaluate_superendividamento",
]
