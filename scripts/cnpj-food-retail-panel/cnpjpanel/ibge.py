"""Refresh municipality names in the IBGE-RFB crosswalk from IBGE's localities API.

The bundled config/municipios_ibge_rfb.csv maps Receita (SIAFI/TOM) codes to IBGE codes. Codes are stable;
names occasionally change spelling. `python run.py crosswalk` overwrites names with IBGE's current ones and
reports municipalities IBGE lists that the crosswalk lacks (those need an RFB code added by hand).
"""
from __future__ import annotations

import csv
import logging

import requests

from .layout import CONFIG

log = logging.getLogger(__name__)
API = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"


def _uf(m: dict) -> str | None:
    try:
        return m["microrregiao"]["mesorregiao"]["UF"]["sigla"]
    except (KeyError, TypeError):
        try:
            return m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]
        except (KeyError, TypeError):
            return None


def refresh_names() -> None:
    r = requests.get(API, timeout=60)
    r.raise_for_status()
    ibge = {str(m["id"]): (m["nome"], _uf(m)) for m in r.json()}
    path = CONFIG / "municipios_ibge_rfb.csv"
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    changed = 0
    for row in rows:
        if row["ibge_code"] in ibge:
            name, uf = ibge[row["ibge_code"]]
            if name != row["municipality"]:
                log.info("%s: %s -> %s", row["ibge_code"], row["municipality"], name)
                row["municipality"] = name
                changed += 1
            if uf and uf != row["uf"]:
                log.warning("%s: state %s in crosswalk, %s at IBGE", row["ibge_code"], row["uf"], uf)
    missing = sorted(set(ibge) - {r["ibge_code"] for r in rows})
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ibge_code", "municipality", "uf", "rfb_code"])
        w.writeheader()
        w.writerows(rows)
    log.info("%s names updated; %s IBGE municipalities: %s; not in crosswalk: %s",
             changed, len(ibge), len(rows), missing or "none")
