import csv
from io import StringIO

from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import db
from ..data.export_csv import celda_segura
from ..auth.routes import log_access
from ..ml.loader import configuracion_umbral
from ..models import EstadoAlerta, Transaccion
from . import queries as q
from . import desempeno
from .kpis import alertas_kpis, reporte_kpis

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/reporte")
@login_required
def reporte():
    return render_template("dashboard1.html", dashboard="reporte", titulo="Reporte general",
                           aviso_modelo=configuracion_umbral()[2])


@dashboard_bp.get("/alertas")
@login_required
def alertas():
    return render_template("dashboard2.html", dashboard="alertas", titulo="Alertas")


@dashboard_bp.get("/api/filtros")
@login_required
def filtros():
    return jsonify(q.opciones(current_app.extensions.setdefault("filtros_dashboard", {})))


@dashboard_bp.get("/modelo")
@login_required
def modelo():
    return render_template("dashboard3.html", dashboard="modelo", titulo="Desempeño del modelo",
                           limitaciones=desempeno.LIMITACIONES, aviso_modelo=desempeno.avisos())


@dashboard_bp.get("/api/modelo")
@login_required
def api_modelo():
    return jsonify(desempeno.evaluar(request.args.get("particion") or "prueba"))


@dashboard_bp.get("/api/reporte")
@login_required
def api_reporte():
    args = request.args
    tabla = q.resumen(args)
    niveles = q.distribucion("reporte", args, q.T.nivel_riesgo, q.NIVELES)
    return jsonify(kpis=reporte_kpis(q.cifras(args), configuracion_umbral()[0]),
                   charts=[q.mensual("reporte", args, "bar"),
                           q.grafico("Transacciones por nivel de riesgo", "doughnut", niveles.items()),
                           q.tasa_fallos(args), q.alertas_por_dispositivo(tabla["rows"])],
                   table=tabla)


@dashboard_bp.get("/api/alertas")
@login_required
def api_alertas():
    args = request.args
    estados = q.distribucion("alertas", args, q.ESTADO, q.ESTADOS)
    return jsonify(kpis=alertas_kpis(estados),
                   charts=[q.grafico("Alertas por estado", "doughnut",
                                     ((q.ESTADOS[k], n) for k,n in estados.items())),
                           q.mensual("alertas", args, "line"),
                           q.agrupado("alertas", args, q.T.transaction_type, "Alertas por tipo de transacción"),
                           q.agrupado("alertas", args, q.T.device_type, "Alertas por dispositivo")],
                   table=q.cola(args))


@dashboard_bp.get("/<panel>/exportar.csv")
@login_required
def exportar(panel):
    if panel not in {"reporte", "alertas", "modelo"}:
        abort(404)
    if panel == "modelo":
        tabla = desempeno.comparacion()[0]
    else:
        tabla = q.cola(request.args) if panel == "alertas" else q.resumen(request.args)
    columnas = [c for c in tabla["columns"] if c["data"] != "accion"]
    if panel == "alertas":
        columnas.append(dict(data="nota", title="Nota"))
    salida = StringIO()
    csv_out = csv.writer(salida)
    csv_out.writerow([celda_segura(c["title"]) for c in columnas])
    for fila in tabla["rows"]:
        valores = [fila[c["data"]] for c in columnas]
        csv_out.writerow([celda_segura(v) for v in valores])
    return Response("\ufeff" + salida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={panel}.csv"})


@dashboard_bp.post("/alertas/estado")
@login_required
def cambiar_estado():
    datos = request.get_json(silent=True) if request.is_json else request.form
    if not datos or not hasattr(datos, "get"):
        return jsonify(error="Se requiere una alerta."), 400
    estado, nota = datos.get("estado"), datos.get("nota", "")
    if not isinstance(estado, str) or estado not in q.ESTADOS or not isinstance(nota, str) or len(nota) > 300:
        return jsonify(error="Revisa el estado y la nota (máximo 300 caracteres)."), 400
    try:
        ident = int(str(datos.get("transaccion_id")))
    except (ValueError, TypeError):
        return jsonify(error="Identificador inválido."), 400
    tx = db.session.scalar(select(Transaccion).where(Transaccion.id == ident,
                           Transaccion.alerta_fraude == 1).with_for_update())
    if tx is None:
        abort(404)
    registro = db.session.scalar(select(EstadoAlerta).where(EstadoAlerta.transaccion_id == ident))
    if registro is None:
        registro = EstadoAlerta(transaccion_id=ident)
        db.session.add(registro)
    registro.estado, registro.nota, registro.usuario_id = estado, nota.strip(), current_user.id
    log_access("alert_status", f"{tx.transaction_id}: {estado}", current_user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="La alerta cambió. Actualiza e inténtalo de nuevo."), 409
    return jsonify(estado=estado)
