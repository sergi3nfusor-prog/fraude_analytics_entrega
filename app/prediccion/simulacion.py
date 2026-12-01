"""Preparación del archivo y evaluación individual durante la reproducción."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from ..data.cleaning import clean_dataframe, iter_clean_csv
from ..data.schema import REQUIRED_COLUMNS
from ..ml.loader import cargar
from ..ml.scoring import score_dataframe

sim = Blueprint("sim", __name__, url_prefix="/prediccion/en-vivo")
COLUMNAS = [*REQUIRED_COLUMNS, "User_ID"]


@sim.get("")
@login_required
def pantalla():
    return render_template("simulacion.html", dashboard="prediccion", modo="vivo")


@sim.post("/archivo")
@login_required
def preparar():
    archivo = request.files.get("archivo")
    if not archivo or not (archivo.filename or "").lower().endswith(".csv"):
        return jsonify(error="Selecciona un archivo CSV."), 400
    filas = []
    rechazadas = omitidas = 0
    try:
        cargar()
        with TemporaryDirectory() as temporal:
            entrada = Path(temporal) / "entrada.csv"
            archivo.save(entrada)
            for bloque in iter_clean_csv(entrada, conservar_originales=True):
                originales = bloque.originales_limpias.reindex(columns=COLUMNAS, fill_value="")
                filas.extend(originales.values.tolist())
                rechazadas += len(bloque.rechazadas)
                omitidas += len(bloque.omitidas)
    except (ValueError, csv.Error) as exc:
        return jsonify(error=str(exc)), 400
    # La fecha ISO del limpiador conserva el orden cronológico al ordenar texto.
    idx_fecha = COLUMNAS.index("Timestamp")
    for fila in filas:
        fila[idx_fecha] = fila[idx_fecha].strip().strip("\ufeff").strip()
    filas.sort(key=lambda fila: fila[idx_fecha])
    return jsonify(columnas=COLUMNAS, filas=filas, rechazadas=rechazadas, omitidas=omitidas)


def puntuar(filas):
    if not all(isinstance(fila, dict) and all(isinstance(v, str) for v in fila.values())
               for fila in filas):
        raise ValueError("Evento inválido.")
    df = pd.DataFrame([{k: fila[k] for k in COLUMNAS if k in fila} for fila in filas])
    limpio = clean_dataframe(df)
    if not limpio.rechazadas.empty:
        raise ValueError(limpio.rechazadas.iloc[0].motivo_rechazo)
    if len(limpio.limpias) != len(filas):
        raise ValueError("El bloque contiene transacciones duplicadas.")
    resultado = limpio.limpias.join(score_dataframe(limpio.limpias))
    return [dict(id=t.transaction_id, usuario=t.user_id, fecha=t.timestamp.isoformat(),
                 monto=float(t.transaction_amount), tipo=t.transaction_type,
                 score=float(t.probabilidad_fraude), alerta=bool(t.alerta_fraude))
            for t in resultado.itertuples()]


@sim.post("/evento")
@login_required
def evaluar():
    try:
        return jsonify(puntuar([request.get_json(silent=True)])[0])
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@sim.post("/eventos")
@login_required
def evaluar_bloque():
    filas = request.get_json(silent=True)
    if not isinstance(filas, list) or not 1 <= len(filas) <= 1000:
        return jsonify(error="Envía entre 1 y 1.000 eventos."), 400
    try:
        return jsonify(puntuar(filas))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
