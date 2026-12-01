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


@sim.post("/evento")
@login_required
def evaluar():
    fila = request.get_json(silent=True)
    if not isinstance(fila, dict) or any(not isinstance(v, str) for v in fila.values()):
        return jsonify(error="Evento inválido."), 400
    try:
        limpio = clean_dataframe(pd.DataFrame([{k: fila[k] for k in COLUMNAS if k in fila}]))
        if not limpio.rechazadas.empty:
            raise ValueError(limpio.rechazadas.iloc[0].motivo_rechazo)
        puntaje = score_dataframe(limpio.limpias).iloc[0]
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    t = limpio.limpias.iloc[0]
    return jsonify(id=t.transaction_id, usuario=t.user_id, fecha=t.timestamp.isoformat(),
                   monto=float(t.transaction_amount), tipo=t.transaction_type,
                   score=float(puntaje.probabilidad_fraude), alerta=bool(puntaje.alerta_fraude))
