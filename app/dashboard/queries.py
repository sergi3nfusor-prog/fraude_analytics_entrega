"""Consultas compartidas por los paneles. La partición inicial es prueba."""
from sqlalchemy import case, extract, func, select

from .. import db
from ..models import CargaDatos, EstadoAlerta as E, Transaccion as T

NIVELES = ("Bajo", "Medio", "Alto", "Muy Alto")
ESTADOS = {"pendiente": "Pendiente", "en_revision": "En revisión",
           "confirmada": "Alerta confirmada en revisión manual", "descartada": "Descartada"}
ESTADO = func.coalesce(E.estado, "pendiente")
DIMENSIONES = {"particion": T.particion, "mes": T.mes, "transaction_type": T.transaction_type,
               "device_type": T.device_type, "nivel_riesgo": T.nivel_riesgo, "estado": ESTADO}
COMUNES = ("particion", "mes", "transaction_type", "device_type")


def consulta(panel, args, *columnas):
    q = select(*columnas).select_from(T)
    extra = "nivel_riesgo"
    if panel == "alertas":
        q = q.outerjoin(E, E.transaccion_id == T.id).where(T.alerta_fraude == 1)
        extra = "estado"
    for clave in (*COMUNES, extra):
        valor = args.get(clave, "prueba" if clave == "particion" else "")
        if valor in ("", "all") or (clave == "particion" and valor == "todas"):
            continue
        if clave == "mes":
            try:
                valor = int(valor)
            except ValueError:
                valor = -1
        q = q.where(DIMENSIONES[clave] == valor)
    return q


def opciones(cache):
    # El último lote cambia con el commit de importación, también en otros procesos.
    version = db.session.scalar(select(func.max(CargaDatos.id)))
    previo = cache.get("entrada")
    if previo and previo[0] == version:
        return previo[1]
    datos = {k: list(db.session.scalars(select(col).distinct().order_by(col)))
             for k, col in DIMENSIONES.items() if k in ("mes", "transaction_type", "device_type")}
    datos.update(particion=["prueba", "entrenamiento", "nueva", "todas"],
                 nivel_riesgo=list(NIVELES), estado=list(ESTADOS))
    cache["entrada"] = (version, datos)
    return datos


def grafico(titulo, tipo, pares):
    pares = list(pares)
    return dict(title=titulo, type=tipo, labels=[str(k) for k, _ in pares], data=[v for _, v in pares])


def mensual(panel, args, tipo):
    anio, mes = extract("year", T.timestamp), extract("month", T.timestamp)
    q = consulta(panel, args, anio, mes, func.sum(T.alerta_fraude), func.count())
    filas = db.session.execute(q.group_by(anio, mes).order_by(anio, mes)).all()
    resultado = grafico("Alertas por mes", tipo,
                        ((f"{int(a):04d}-{int(m):02d}", int(n)) for a, m, n, _ in filas))
    if panel == "reporte":
        resultado.update(title="Alertas por mes y tasa de alertas",
                         tasas=[round(100 * n / total, 2) for _, _, n, total in filas],
                         evaluadas=[total for _, _, _, total in filas])
    return resultado


def alertas_por_dispositivo(filas):
    # La tabla ya contiene el desglose filtrado por tipo, dispositivo y riesgo.
    conteos = {}
    dispositivos = set()
    for fila in filas:
        dispositivo = fila["dispositivo"]
        dispositivos.add(dispositivo)
        grupo = conteos.setdefault(fila["tipo"], {})
        grupo[dispositivo] = grupo.get(dispositivo, 0) + fila["alertas"]
    totales = sorted(((tipo, sum(grupo.values())) for tipo, grupo in conteos.items()),
                     key=lambda par: (-par[1], par[0]))
    resultado = grafico("Alertas por tipo de transacción y dispositivo", "bar", totales)
    resultado["series"] = [
        dict(label=d, data=[conteos[tipo].get(d, 0) for tipo, _ in totales])
        for d in sorted(dispositivos)
    ]
    return resultado


def agrupado(panel, args, col, titulo, tipo="bar"):
    q = consulta(panel, args, col, func.sum(T.alerta_fraude)).group_by(col).order_by(col)
    return grafico(titulo, tipo, db.session.execute(q))


def distribucion(panel, args, col, valores):
    q = consulta(panel, args, col, func.count()).group_by(col)
    conteo = dict(db.session.execute(q).all())
    return {k: conteo.get(k, 0) for k in valores}


def tasa_fallos(args):
    col = T.failed_transaction_count_7d
    q = consulta("reporte", args, col, func.avg(T.fraud_label * 1.0)).where(
        T.fraud_label.is_not(None)).group_by(col).order_by(col)
    pares = [(k, round(float(v) * 100, 2)) for k, v in db.session.execute(q)]
    titulo = "Porcentaje de etiquetas positivas por fallos en 7 días" if pares else "Sin etiquetas de referencia"
    return grafico(titulo, "bar", pares)


def tabla(campos, filas):
    return dict(columns=[dict(data=k, title=t) for k, t in campos], rows=filas)


def resumen(args):
    campos = [("tipo", "Tipo"), ("dispositivo", "Dispositivo"), ("nivel", "Nivel de riesgo"),
              ("total", "Transacciones"), ("alertas", "Alertas"), ("fraudes", "Etiquetas positivas"),
              ("tasa", "% de alertas")]
    dims = (T.transaction_type, T.device_type, T.nivel_riesgo)
    q = consulta("reporte", args, *dims, func.count(), func.sum(T.alerta_fraude),
                 func.sum(T.fraud_label)).group_by(*dims).order_by(*dims)
    filas = [dict(tipo=t, dispositivo=d, nivel=n, total=c, alertas=a, fraudes=f,
                  tasa=round(100*a/c, 2)) for t,d,n,c,a,f in db.session.execute(q)]
    return tabla(campos, filas)


def cola(args):
    campos = [("transaction_id", "ID"), ("user_id", "Usuario"), ("monto", "Monto"), ("tipo", "Tipo"),
              ("dispositivo", "Dispositivo"), ("fallos", "Fallos en 7 días"), ("puntaje", "Puntaje (%)"),
              ("estado", "Estado"), ("accion", "Acción")]
    q = consulta("alertas", args, T.id, T.transaction_id, T.user_id, T.transaction_amount,
                 T.transaction_type, T.device_type, T.failed_transaction_count_7d, T.probabilidad_fraude,
                 ESTADO, E.nota).order_by(T.probabilidad_fraude.desc(), T.transaction_id)
    filas = [dict(id=i, transaction_id=tx, user_id=u, monto=float(m), tipo=t, dispositivo=d,
                  fallos=f, puntaje=float(p)*100, estado=ESTADOS[e], estado_codigo=e,
                  nota=nota or "", accion="Revisar") for i,tx,u,m,t,d,f,p,e,nota in db.session.execute(q)]
    return tabla(campos, filas)


def cifras(args):
    detectados = case(((T.alerta_fraude == 1) & (T.fraud_label == 1), 1), else_=0)
    falsas = case(((T.alerta_fraude == 1) & (T.fraud_label == 0), 1), else_=0)
    q = consulta("reporte", args, func.count(), func.sum(T.alerta_fraude), func.count(T.fraud_label),
                 func.sum(T.fraud_label), func.sum(detectados), func.sum(falsas))
    return tuple(int(x or 0) for x in db.session.execute(q).one())
