import csv
import json
import shutil
import time

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename

from .. import db
from ..auth.routes import log_access, role_required
from ..ml.loader import ModeloNoDisponible, cargar
from .services import import_transactions_csv, vista_previa
from .uploads import VIDA, VERSION_VISTA, nuevo, recuperar, reservar

data_bp = Blueprint("data", __name__)


def pantalla(meta=None, token=None):
    disponible = True
    try:
        aviso = cargar().aviso
    except ModeloNoDisponible as exc:
        disponible, aviso = False, str(exc)
    return render_template("import_csv.html", meta=meta, token=token,
                           disponible=disponible, aviso_modelo=aviso)


@data_bp.route("/importar", methods=["GET", "POST"])
@role_required("admin")
def importar():
    if request.method == "GET":
        return pantalla()
    archivo = request.files.get("archivo")
    nombre = secure_filename(archivo.filename or "") if archivo else ""
    if not nombre.lower().endswith(".csv"):
        flash("Selecciona un archivo CSV.", "warning")
        return pantalla(), 400
    ruta = nuevo()
    try:
        archivo.save(ruta / "entrada.csv")
        imputar = request.form.get("imputar") == "1"
        resumen = vista_previa(ruta / "entrada.csv", ruta / "rechazadas.csv", imputar)
        motivos = sorted((r for r in resumen["bitacora"] if r["decision"] == "Cuarentena"),
                         key=lambda r: -r["filas_afectadas"])[:5]
        meta = dict(version=VERSION_VISTA, usuario=current_user.id, nombre=nombre, imputar=imputar, resumen=resumen,
                    motivos=motivos, vence=time.time() + VIDA)
        (ruta / "vista.json").write_text(json.dumps(meta), encoding="utf-8")
        log_access("import_preview", nombre, current_user)
        db.session.commit()
    except (ValueError, OSError, csv.Error) as exc:
        shutil.rmtree(ruta, ignore_errors=True)
        flash(str(exc), "warning")
        return pantalla(), 400
    except Exception:
        shutil.rmtree(ruta, ignore_errors=True)
        raise
    return redirect(url_for("data.vista", token=ruta.name))


@data_bp.get("/importar/<token>")
@role_required("admin")
def vista(token):
    _, meta = recuperar(token, current_user.id)
    return pantalla(meta, token)


@data_bp.get("/importar/<token>/rechazadas")
@role_required("admin")
def rechazadas(token):
    ruta, _ = recuperar(token, current_user.id)
    return send_file(ruta / "rechazadas.csv", as_attachment=True, download_name="rechazadas.csv",
                     max_age=0)


@data_bp.post("/importar/<token>/<accion>")
@role_required("admin")
def resolver(token, accion):
    if accion not in {"cancelar", "confirmar"}:
        abort(404)
    ruta, meta = recuperar(token, current_user.id)
    ocupada = reservar(ruta)
    if accion == "confirmar":
        try:
            resultado = import_transactions_csv(ocupada / "entrada.csv", ocupada / "rechazadas.csv",
                imputar=meta["imputar"], usuario_id=current_user.id, nombre=meta["nombre"],
                ip=request.remote_addr)
        except (ValueError, OSError, csv.Error) as exc:
            ocupada.rename(ruta)
            flash(str(exc), "warning")
            return pantalla(meta, token), 400
        except Exception:
            ocupada.rename(ruta)
            raise
        flash(f"Carga confirmada. Insertadas: {resultado['insertadas']}. "
              f"Omitidas: {resultado['omitidas']}. Alertas: {resultado['alertas']}.", "success")
    else:
        flash("Carga cancelada.", "success")
    shutil.rmtree(ocupada)
    return redirect(url_for("data.importar"))
