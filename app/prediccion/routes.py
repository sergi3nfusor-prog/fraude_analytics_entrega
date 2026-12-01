import csv

from flask import Blueprint, render_template, request, send_file
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from .. import db
from ..auth.routes import log_access
from ..data.schema import BASE_FEATURES, CATEGORIES
from ..ml.loader import ModeloNoDisponible, cargar, known_categories
from . import services

pred_bp = Blueprint("prediccion", __name__)


def pantalla(valores=None, resultado=None, error="", estado=200):
    disponible = True
    try:
        aviso = cargar().aviso
        categorias = known_categories()
    except ModeloNoDisponible as exc:
        aviso, categorias, disponible = str(exc), CATEGORIES, False
    return render_template("prediccion.html", dashboard="prediccion", campos=BASE_FEATURES,
                           etiquetas=services.ETIQUETAS, categorias=categorias, modelo_disponible=disponible,
                           aviso=aviso, error=error, resultado=resultado, recientes=services.recientes(),
                           valores=services.iniciales(categorias) if valores is None else valores), estado


@pred_bp.route("/prediccion", methods=["GET","POST"])
@login_required
def individual():
    if request.method == "GET":
        return pantalla()
    try:
        resultado = services.individual(request.form)
    except ValueError as exc:
        return pantalla(request.form, error=str(exc), estado=400)
    log_access("predict", resultado["transaction_id"], current_user)
    db.session.commit()
    return pantalla(request.form, resultado)


@pred_bp.post("/prediccion/lote")
@login_required
def lote():
    archivo = request.files.get("archivo")
    if not archivo or not secure_filename(archivo.filename or "").lower().endswith(".csv"):
        return pantalla(error="Selecciona un archivo CSV.", estado=400)
    try:
        zip_out, buenas, malas, omitidas = services.lote(archivo)
    except (ValueError, csv.Error) as exc:
        return pantalla(error=str(exc), estado=400)
    log_access("predict_batch", f"Evaluadas {buenas}, rechazadas {malas}, omitidas {omitidas}", current_user)
    db.session.commit()
    return send_file(zip_out, mimetype="application/zip", as_attachment=True,
                     download_name="predicciones_lote.zip", max_age=0)
