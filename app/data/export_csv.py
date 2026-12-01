"""Protección de las celdas de texto al escribir archivos para hojas de cálculo."""
import re

PREFIJO_FORMULA = re.compile(r"^[\s\ufeff]*[=+@-]")


def celda_segura(valor):
    if isinstance(valor, str) and PREFIJO_FORMULA.match(valor):
        return "'" + valor
    return valor


def escribir_csv(df, destino, *, cabecera=True):
    seguro = df.map(celda_segura).rename(columns=celda_segura)
    seguro.to_csv(destino, header=cabecera, index=False, encoding="utf-8-sig")
