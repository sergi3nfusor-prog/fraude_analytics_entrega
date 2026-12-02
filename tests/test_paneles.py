import csv
from io import StringIO

import pandas as pd
from sqlalchemy import select

from app import db
from app.data.services import import_transactions_csv
from app.models import BitacoraAcceso, Transaccion
from test_acceso import app, cliente, crear, entrar, token
from test_carga import ejemplo
from test_limpieza import fila


def test_paneles_y_revision(app, cliente, ejemplo, tmp_path):
    for ruta in ("/dashboard/alertas", "/dashboard/api/filtros", "/dashboard/api/alertas",
                 "/dashboard/api/reporte", "/dashboard/alertas/exportar.csv"):
        assert cliente.get(ruta).status_code == 302
    entrar(cliente, crear(app, "analista"))
    assert cliente.get("/dashboard/api/filtros").json["mes"] == []
    path = tmp_path / "datos.csv"
    pd.DataFrame([fila("A", Fraud_Label=1), fila("B", Fraud_Label=0),
                  fila("C", Timestamp="2024-01-01 10:00:00")]).to_csv(path, index=False)
    with app.app_context():
        import_transactions_csv(path, tmp_path / "rechazadas.csv")
        a,b,c = db.session.scalars(select(Transaccion).order_by(Transaccion.transaction_id)).all()
        for tx in (a,b,c):
            tx.alerta_fraude = 1
        a.probabilidad_fraude, b.probabilidad_fraude = 0.87, 0.66
        db.session.commit()
        clave = a.id
    assert cliente.get("/dashboard/api/filtros").json["mes"] == [1,9]
    for panel in ("reporte", "alertas"):
        assert cliente.get("/dashboard/" + panel).status_code == 200
        datos = cliente.get("/dashboard/api/" + panel).json
        assert set(datos) == {"kpis","charts","table"}
        assert len(datos["kpis"]) == len(datos["charts"]) == 4
    resumen = cliente.get("/dashboard/api/reporte?estado=confirmada").json
    assert [k["value"] for k in resumen["kpis"]] == ["2","2","1 / 1","1"]
    mensual, _, _, apilado = resumen["charts"]
    assert mensual["evaluadas"] == [2] and mensual["tasas"] == [100]
    assert apilado["data"] == [2] and apilado["series"][0]["data"] == [2]
    with app.app_context():
        tx = db.session.get(Transaccion, clave)
        tx.alerta_fraude = 0
        db.session.commit()
    mixto = cliente.get("/dashboard/api/reporte?mes=9").json["charts"]
    assert mixto[0]["data"] == [1] and mixto[0]["tasas"] == [50]
    assert sum(s["data"][0] for s in mixto[3]["series"]) == 1
    with app.app_context():
        db.session.get(Transaccion, clave).alerta_fraude = 1
        db.session.commit()
    nueva = cliente.get("/dashboard/api/reporte?particion=nueva").json
    assert nueva["kpis"][2]["detail"] == "Sin etiquetas de referencia" and not nueva["charts"][2]["data"]
    assert cliente.get("/dashboard/api/reporte?particion=todas").json["kpis"][0]["value"] == "3"
    assert cliente.get("/dashboard/api/reporte?mes=4").json["kpis"][0]["value"] == "0"
    datos = cliente.get("/dashboard/api/alertas").json
    assert [r["transaction_id"] for r in datos["table"]["rows"]] == ["A","B"]
    assert datos["kpis"][0]["value"] == "2"
    cambio = {"transaccion_id":clave, "estado":"en_revision", "nota":"Verificar el importe"}
    ruta = "/dashboard/alertas/estado"
    assert cliente.post(ruta,json=cambio).status_code == 400
    csrf = {"X-CSRFToken":token(cliente.get("/dashboard/alertas"))}
    assert cliente.post(ruta,json={**cambio,"estado":"otro"},headers=csrf).status_code == 400
    assert cliente.post(ruta,json={**cambio,"nota":"x"*301},headers=csrf).status_code == 400
    assert cliente.post(ruta,json=cambio,headers=csrf).status_code == 200
    datos = cliente.get("/dashboard/api/alertas?estado=en_revision").json
    assert len(datos["table"]["rows"]) == 1 and datos["table"]["rows"][0]["nota"] == cambio["nota"]
    r = cliente.get("/dashboard/alertas/exportar.csv?estado=en_revision")
    filas = list(csv.DictReader(StringIO(r.get_data(as_text=True).lstrip("\ufeff"))))
    assert len(filas) == 1 and filas[0]["Nota"] == cambio["nota"]
    with app.app_context():
        assert db.session.scalar(select(BitacoraAcceso).where(BitacoraAcceso.accion=="alert_status"))
