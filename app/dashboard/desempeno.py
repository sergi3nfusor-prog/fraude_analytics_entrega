"""Evaluación de las puntuaciones guardadas en la partición seleccionada."""
import csv
from pathlib import Path

import numpy as np
from flask import current_app
from sklearn.metrics import (average_precision_score, confusion_matrix, precision_recall_curve,
                             roc_auc_score, roc_curve)
from sqlalchemy import select

from .. import db
from ..ml.loader import ModeloNoDisponible, cargar, configuracion_umbral
from ..models import Transaccion as T
from .kpis import entero, tarjeta
from .queries import grafico, tabla

LIMITACIONES = ("Los datos son sintéticos y la etiqueta coincide con una regla sobre dos variables "
    "(fallos de 7 días ≥ 4 o Risk_Score > 0,85). El modelo no usa Risk_Score; sin ella, solo cerca "
    "del 62 % del fraude deja rastro en las variables usadas, por lo que el recall máximo esperable "
    "es cercano a 0,62. El modelo puede rendir mejor en entrenamiento que en prueba (use el selector "
    "de partición). Los resultados no se pueden extrapolar a entidades reales.")

COMPARACION = "powerbi_comparacion_modelos.csv"
COLUMNAS = ("Modelo", "Average Precision OOF", "AP Promedio Folds", "AP Desviación Estándar",
            "ROC-AUC OOF", "Desviación AP", "Mejor AP CV", "Mejores hiperparámetros")


def comparacion():
    ruta = Path(current_app.config["MODEL_FILES"]) / COMPARACION
    filas = []
    try:
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            lector = csv.DictReader(archivo)
            if not set(COLUMNAS).issubset(lector.fieldnames or []):
                raise ValueError
            for fila in lector:
                for col in COLUMNAS[1:-1]:
                    fila[col] = f"{float(fila[col]):.4f}".replace(".", ",")
                filas.append({c: fila[c] for c in COLUMNAS})
        aviso = ""
    except (OSError, ValueError, TypeError, csv.Error):
        aviso = f"Revisa {COMPARACION} en {ruta.parent}."
        filas = []
    return tabla([(c,c) for c in COLUMNAS], filas), aviso


def importancia():
    try:
        pipeline = cargar().pipeline
        nombres = pipeline.named_steps["preprocesador"].get_feature_names_out()
        estimador = pipeline[-1]
        if hasattr(estimador, "feature_importances_"):
            pesos = estimador.feature_importances_
        else:
            pesos = np.abs(estimador.coef_).reshape(-1)
        orden = np.argsort(-pesos, kind="stable")[:10]
        graf = grafico("Variables más importantes", "bar",
                       [(nombres[i].split("__", 1)[-1], float(pesos[i])) for i in orden])
        graf["horizontal"] = True
        return graf
    except (ModeloNoDisponible, AttributeError, KeyError, TypeError, ValueError, IndexError):
        return grafico("Importancia de variables no disponible", "bar", [])


def curva(titulo, x, y, eje_x, eje_y):
    # La vista usa hasta 350 puntos; las métricas se calculan con la serie completa.
    indices = np.linspace(0, len(x)-1, min(350, len(x)), dtype=int)
    return dict(title=titulo, type="line", labels=[float(x[i]) for i in indices],
                data=[float(y[i]) for i in indices], eje_x=eje_x, eje_y=eje_y)


def evaluar(particion):
    q = select(T.fraud_label, T.probabilidad_fraude, T.alerta_fraude).where(T.fraud_label.is_not(None))
    if particion not in {"all", "todas"}:
        q = q.where(T.particion == particion)
    filas = db.session.execute(q).all()
    valores = [None] * 5
    roc = grafico("Curva ROC — sin etiqueta", "line", [])
    pr = grafico("Curva precision–recall — sin etiqueta", "line", [])
    matriz = grafico("Matriz de confusión — sin etiqueta", "bar", [])
    if filas:
        y, p, a = map(np.array, zip(*filas))
        p = p.astype(float)
        vn, fp, fn, vp = map(int, confusion_matrix(y, a, labels=[0,1]).ravel())
        valores[:3] = [vp/(vp+fp) if vp+fp else None, vp/(vp+fn) if vp+fn else None,
                       2*vp/(2*vp+fp+fn) if 2*vp+fp+fn else None]
        matriz = grafico("Matriz de confusión", "bar", zip(("VN","FP","FN","VP"), (vn,fp,fn,vp)))
        roc = grafico("Curva ROC — se requieren ambas clases", "line", [])
        pr = grafico("Curva precision–recall — sin positivos", "line", [])
        if vp+fn:
            valores[4] = average_precision_score(y,p)
            precision, recall, _ = precision_recall_curve(y,p)
            pr = curva("Curva precision–recall", recall[::-1], precision[::-1], "Recall", "Precision")
        if vp+fn and vn+fp:
            valores[3] = roc_auc_score(y,p)
            x, z, _ = roc_curve(y,p)
            roc = curva("Curva ROC", x,z, "Tasa de falsos positivos", "Tasa de verdaderos positivos")
    detalle = f"{entero(len(filas))} con etiqueta" if filas else "Sin etiqueta"
    kpis = [tarjeta(n, "—" if v is None else f"{v:.4f}".replace(".", ","), detalle, "", tono)
            for n,v,tono in zip(("Precision","Recall","F1","ROC-AUC","Average Precision"), valores,
                                ("cafe","oliva","dorado","arcilla","oliva"))]
    umbral, resumen, _ = configuracion_umbral()
    kpis.append(tarjeta("Modelo final", resumen.get("modelo_final", "—"),
                        f"Escenario {resumen.get('escenario', '—')} · umbral {umbral:.2f}".replace(".", ","),
                        "", "cafe"))
    return dict(kpis=kpis, charts=[roc,pr,importancia(),matriz], table=comparacion()[0])


def avisos():
    avisos = [configuracion_umbral()[2], comparacion()[1]]
    try:
        cargar()
    except ModeloNoDisponible as exc:
        avisos.append(str(exc))
    return " ".join(filter(None, avisos))
