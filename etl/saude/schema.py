"""Schema SQLite e constantes oficiais para o snapshot `saude` (ANVISA + CNES)."""

from __future__ import annotations

import sqlite3
import unicodedata

SCHEMA_VERSION = 1

ANVISA_DEFAULT_URL = "https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv"
CNES_DEFAULT_URL = (
    "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/cnes_estabelecimentos_csv.zip"
)
CNES_UBS_FALLBACK_URL = (
    "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/Unidades_Basicas_Saude-UBS_csv.zip"
)

IBGE_UF_BY_PREFIX: dict[str, str] = {
    "11": "RO",
    "12": "AC",
    "13": "AM",
    "14": "RR",
    "15": "PA",
    "16": "AP",
    "17": "TO",
    "21": "MA",
    "22": "PI",
    "23": "CE",
    "24": "RN",
    "25": "PB",
    "26": "PE",
    "27": "AL",
    "28": "SE",
    "29": "BA",
    "31": "MG",
    "32": "ES",
    "33": "RJ",
    "35": "SP",
    "41": "PR",
    "42": "SC",
    "43": "RS",
    "50": "MS",
    "51": "MT",
    "52": "GO",
    "53": "DF",
}

VALID_UFS: frozenset[str] = frozenset(IBGE_UF_BY_PREFIX.values())

# Códigos RNDS/DATASUS (BRTipoEstabelecimentoSaude) relevantes ao acesso do cidadão no SUS
CNES_TARGET_TYPES: dict[str, tuple[str, str]] = {
    "01": ("ubs", "Posto de Saúde"),
    "02": ("ubs", "Centro de Saúde / Unidade Básica (UBS)"),
    "04": ("policlinica", "Policlínica"),
    "05": ("hospital", "Hospital Geral"),
    "07": ("hospital", "Hospital Especializado"),
    "15": ("unidade_mista", "Unidade Mista"),
    "20": ("pronto_socorro", "Pronto Socorro Geral"),
    "21": ("pronto_socorro", "Pronto Socorro Especializado"),
    "43": ("farmacia_sus", "Farmácia SUS"),
    "70": ("caps", "Centro de Atenção Psicossocial (CAPS)"),
    "72": ("ubs", "Unidade de Atenção à Saúde Indígena"),
    "73": ("upa", "Pronto Atendimento / UPA"),
}


def normalize_text(value: str) -> str:
    """Normaliza texto removendo acentos, excesso de espaços e padronizando caixa alta."""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_only.upper().split())


def init_saude_schema(conn: sqlite3.Connection) -> None:
    """Inicializa tabelas e índices do catálogo offline ANVISA + CNES."""
    conn.executescript(
        """
        DROP TABLE IF EXISTS meta;
        DROP TABLE IF EXISTS anvisa_medicamentos;
        DROP TABLE IF EXISTS cnes_estabelecimentos;

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE anvisa_medicamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_produto TEXT NOT NULL,
            nome_produto_norm TEXT NOT NULL,
            principio_ativo TEXT NOT NULL,
            principio_ativo_norm TEXT NOT NULL,
            categoria_regulatoria TEXT NOT NULL,
            categoria_norm TEXT NOT NULL,
            numero_registro TEXT NOT NULL,
            situacao_registro TEXT NOT NULL,
            classe_terapeutica TEXT NOT NULL,
            empresa_detentora TEXT NOT NULL,
            data_vencimento TEXT NOT NULL
        );

        CREATE INDEX idx_anvisa_principio_norm
            ON anvisa_medicamentos(principio_ativo_norm);
        CREATE INDEX idx_anvisa_nome_norm
            ON anvisa_medicamentos(nome_produto_norm);
        CREATE INDEX idx_anvisa_categoria_norm
            ON anvisa_medicamentos(categoria_norm);
        CREATE INDEX idx_anvisa_registro
            ON anvisa_medicamentos(numero_registro);

        CREATE TABLE cnes_estabelecimentos (
            co_cnes TEXT PRIMARY KEY,
            nome_fantasia TEXT NOT NULL,
            nome_norm TEXT NOT NULL,
            tp_unidade TEXT NOT NULL,
            categoria TEXT NOT NULL,
            descricao_tipo TEXT NOT NULL,
            uf TEXT NOT NULL,
            codigo_ibge TEXT NOT NULL,
            municipio TEXT NOT NULL,
            bairro TEXT NOT NULL,
            logradouro TEXT NOT NULL,
            numero TEXT NOT NULL,
            cep_unidade TEXT NOT NULL,
            telefone_unidade TEXT NOT NULL,
            atende_sus INTEGER NOT NULL,
            latitude REAL,
            longitude REAL
        );

        CREATE INDEX idx_cnes_uf_categoria
            ON cnes_estabelecimentos(uf, categoria);
        CREATE INDEX idx_cnes_ibge_categoria
            ON cnes_estabelecimentos(codigo_ibge, categoria);
        CREATE INDEX idx_cnes_lat_lon
            ON cnes_estabelecimentos(latitude, longitude);
        """
    )
    conn.commit()


__all__ = [
    "ANVISA_DEFAULT_URL",
    "CNES_DEFAULT_URL",
    "CNES_TARGET_TYPES",
    "CNES_UBS_FALLBACK_URL",
    "IBGE_UF_BY_PREFIX",
    "SCHEMA_VERSION",
    "VALID_UFS",
    "init_saude_schema",
    "normalize_text",
]
