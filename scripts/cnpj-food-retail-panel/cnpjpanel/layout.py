"""Receita Federal CNPJ open-data layout and study constants.

Column order follows the Estabelecimentos layout in Receita Federal's
"Metadados CNPJ" dictionary (https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf):
semicolon-separated, every field in double quotes, Latin-1 text, no header row.
"""
from pathlib import Path
import csv
import os

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"

# Public share that holds every monthly release (folders named YYYY-MM).
SHARE_HOST = os.environ.get("RFB_SHARE_HOST", "https://arquivos.receitafederal.gov.br")
SHARE_TOKEN = os.environ.get("RFB_SHARE_TOKEN", "YggdBLfdninEJX9")
WEBDAV_ROOT = f"{SHARE_HOST}/public.php/dav/files/{SHARE_TOKEN}"

ESTABELECIMENTOS_COLUMNS = [
    "cnpj_basico",            # 1  first 8 digits (the firm)
    "cnpj_ordem",             # 2  4 digits (the establishment)
    "cnpj_dv",                # 3  2 check digits
    "matriz_filial",          # 4  1 = head office, 2 = branch
    "nome_fantasia",          # 5  trading name
    "situacao_cadastral",     # 6  01 nula, 02 ativa, 03 suspensa, 04 inapta, 08 baixada
    "data_situacao",          # 7  YYYYMMDD
    "motivo_situacao",        # 8
    "cidade_exterior",        # 9
    "pais",                   # 10
    "data_inicio_atividade",  # 11 YYYYMMDD
    "cnae_principal",         # 12
    "cnae_secundaria",        # 13 comma-separated
    "tipo_logradouro",        # 14
    "logradouro",             # 15
    "numero",                 # 16
    "complemento",            # 17
    "bairro",                 # 18
    "cep",                    # 19
    "uf",                     # 20
    "municipio_rfb",          # 21 Receita (SIAFI/TOM) municipality code
    "ddd1", "telefone1", "ddd2", "telefone2", "ddd_fax", "fax",  # 22-27
    "email",                  # 28
    "situacao_especial",      # 29
    "data_situacao_especial", # 30
]

# Columns kept by the extract step (contact details are dropped).
KEEP_COLUMNS = [
    "cnpj", "matriz_filial", "nome_fantasia", "situacao_cadastral", "data_situacao",
    "motivo_situacao", "data_inicio_atividade", "cnae_principal", "cnae_secundaria",
    "tipo_logradouro", "logradouro", "numero", "complemento", "bairro", "cep", "uf",
    "municipio_rfb", "situacao_especial", "data_situacao_especial",
]

STATUS_LABELS = {"01": "Nula", "02": "Ativa", "03": "Suspensa", "04": "Inapta", "08": "Baixada"}


def food_cnaes():
    """{cnae: retail_format} for the study's primary activities."""
    with open(CONFIG / "food_retail_cnaes.csv", encoding="utf-8") as f:
        return {r["cnae"]: r["retail_format"] for r in csv.DictReader(f)}


def municipality_crosswalk():
    """{rfb_code: (ibge_code, municipality, uf)}; RFB codes are the SIAFI codes, zero-padded to 4."""
    with open(CONFIG / "municipios_ibge_rfb.csv", encoding="utf-8") as f:
        return {r["rfb_code"]: (r["ibge_code"], r["municipality"], r["uf"]) for r in csv.DictReader(f)}
