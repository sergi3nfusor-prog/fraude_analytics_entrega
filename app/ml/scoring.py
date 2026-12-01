import pandas as pd

from ..data import schema
from ..data.cleaning import es_limpio
from .loader import cargar

BAJO = 0.20
MUY_ALTO = 0.50
# «Bajo» puede quedar vacío por los pesos de clase balanceados. El notebook usa
# pd.cut cerrado a la derecha; la diferencia solo afecta a valores exactos de corte.


def risk_level(p, umbral=0.41):
    if p < BAJO:
        return "Bajo"
    if p < umbral:
        return "Medio"
    if p < MUY_ALTO:
        return "Alto"
    return "Muy Alto"


def recommendation(alert):
    return "Bloquear y revisar" if alert else "Aprobar"


def score_dataframe(limpias, *, modelo=None):
    if not es_limpio(limpias):
        raise ValueError("Se requiere un bloque de filas limpias sin modificaciones.")
    modelo = modelo or cargar()
    nombres = list(modelo.pipeline.feature_names_in_)
    x = limpias[[schema.TO_DB[n] for n in nombres]].copy()
    x.columns = nombres
    for nombre in nombres:
        if nombre not in schema.CATEGORIES:
            x[nombre] = pd.to_numeric(x[nombre])
    valores = modelo.pipeline.predict_proba(x)[:, 1] if len(x) else []
    salida = pd.DataFrame({"probabilidad_fraude": valores}, index=x.index)
    salida["alerta_fraude"] = (salida.probabilidad_fraude >= modelo.umbral).astype(int)
    salida["nivel_riesgo"] = [risk_level(p, modelo.umbral) for p in valores]
    salida["recomendacion"] = salida.alerta_fraude.map(recommendation)
    return salida
