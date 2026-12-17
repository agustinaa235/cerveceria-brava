"""Proceso completo: crudo -> limpio -> enriquecido -> CSV. Uso: python -m brava.pipeline"""
from __future__ import annotations

import pandas as pd
from dotenv import load_dotenv

from brava import constants as c
from brava.cleaning import cargar_crudo, limpiar
from brava.enrich import enriquecer
from brava.validation import ESQUEMA_ENRIQUECIDO, validar


def correr() -> pd.DataFrame:
    load_dotenv(c.RAIZ / ".env")
    final = (
        cargar_crudo()
        .pipe(limpiar)
        .pipe(validar)
        .pipe(enriquecer)
        .pipe(validar, ESQUEMA_ENRIQUECIDO)
    )
    c.CSV_FINAL.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(c.CSV_FINAL, index=False, encoding="utf-8-sig")
    return final


if __name__ == "__main__":
    print(f"{len(correr())} filas guardadas en {c.CSV_FINAL}")
