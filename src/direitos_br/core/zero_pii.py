"""Política estrutural zero-PII compartilhada entre todos os domínios."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "cpf",
        "nis",
        "nome",
        "nome_completo",
        "name",
        "full_name",
        "primeiro_nome",
        "sobrenome",
        "endereco",
        "address",
        "logradouro",
        "rg",
        "telefone",
        "celular",
        "phone",
        "email",
        "cep",
        "data_nascimento",
        "birth_date",
        "cns",
        "pis",
        "pasep",
        "nit",
        "titulo_eleitor",
        "ctps",
        "mae",
        "nome_mae",
        "pai",
        "nome_pai",
        "cartao_sus",
        "numero_carteirinha",
        "carteirinha",
        "codigo_reserva",
        "localizador",
        "localizador_pnr",
        "pnr",
        "numero_bilhete",
        "unidade_consumidora",
        "numero_uc",
        "codigo_cliente",
        "numero_contrato",
        "numero_protocolo",
        "prontuario",
        "numero_cns",
        "numero_lme",
        "numero_receita",
        "cid",
        "cid10",
        "cid11",
        "placa",
        "chassi",
        "renavam",
        "numero_cnh",
        "crm",
        "numero_processo",
        "passaporte",
        "chave_pix",
        "pix",
        "conta_bancaria",
        "numero_conta",
        "agencia",
        "numero_cartao",
        "cartao_credito",
        "cvv",
        "codigo_barras",
        "linha_digitavel",
        "e2e_id",
        "id_transacao",
        "numero_bo",
        "boletim_ocorrencia",
        "senha",
        "token",
        "numero_recibo_irpf",
        "recibo_irpf",
        "titulo_eleitoral",
        "numero_vara",
        "oab",
        "numero_oab",
        "numero_autos",
        "processo_judicial",
        "certidao_nascimento",
        "certidao_casamento",
        "nome_alimentando",
        "nome_alimentante",
        "nome_filho",
        "nome_ex_conjuge",
        "laudo_numero",
        "chave_nfe",
        "numero_nfe",
        "matricula_imovel",
        "inscricao_imobiliaria",
        "iptu_numero",
        "nome_locador",
        "nome_locatario",
        "nome_fiador",
        "creci",
        "numero_creci",
        "esocial_codigo",
        "codigo_acesso_esocial",
        "numero_dae",
        "nis_empregado",
        "cnh",
        "registro_cnh",
        "ait",
        "auto_infracao",
        "numero_ait",
        "bilhete_onibus",
        "localizador_onibus",
        "numero_cie",
        "numero_ciptea",
        "comprovante_doacao_numero",
    }
)


class StrictZeroPIIModel(BaseModel):
    """Base estrita que proíbe campos extras e rejeita explicitamente chaves de PII."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_pii_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for raw_key in data:
                normalized = str(raw_key).strip().lower()
                if normalized in FORBIDDEN_PII_KEYS:
                    raise ValueError(
                        f"Campo de dado pessoal (PII) rejeitado pela política zero-PII: "
                        f"'{raw_key}'. Nunca informe CPF, NIS, nome ou endereço."
                    )
        return data


__all__ = [
    "FORBIDDEN_PII_KEYS",
    "StrictZeroPIIModel",
]
