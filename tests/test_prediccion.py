from io import BytesIO
from zipfile import ZipFile

import pandas as pd
from sqlalchemy import event, func, select

from app import db
from app.data.schema import IMPUTATION
from app.models import BitacoraAcceso, CargaDatos, Transaccion
from test_acceso import app, cliente, crear, entrar, token
from test_carga import ejemplo
from test_limpieza import fila


def test_prediccion_sin_escrituras_de_negocio(app, cliente, ejemplo):
    for url in ("/dashboard/modelo", "/dashboard/api/modelo", "/prediccion"):
        assert cliente.get(url).status_code == 302
    entrar(cliente, crear(app,"analista"))
    csrf = token(cliente.get("/prediccion"))
    datos = {**IMPUTATION, "Timestamp":"2023-09-01T12:00", "csrf_token":csrf}
    assert cliente.post("/prediccion",data={}).status_code == 400
    consultas = []
    def registrar(conn, cursor, statement, parameters, context, executemany):
        consultas.append(statement.lower())
    with app.app_context():
        motor = db.engine
    event.listen(motor, "before_cursor_execute", registrar)
    try:
        r = cliente.post("/prediccion",data=datos)
        assert r.status_code == 200 and b"TEMP_" in r.data
        # La única lectura de transacciones en el POST es la tabla de las últimas 15.
        lecturas = [q for q in consultas if "from transacciones" in q]
        assert len(lecturas) == 1 and "order by transacciones.timestamp desc" in lecturas[0]
        r = cliente.post("/prediccion",data={**datos,"Card_Age":-1})
        assert r.status_code == 400 and b"Card_Age: valor negativo" in r.data
    finally:
        event.remove(motor, "before_cursor_execute", registrar)

    df = pd.DataFrame([fila("A", Transaction_Amount=" 10,25 ", extra="original"),
                       fila("B", Card_Age=-1, extra="mal")])
    post = cliente.post("/prediccion/lote",data={"csrf_token":csrf,"archivo":(
        BytesIO(df.to_csv(index=False).encode()),"mixto.csv")})
    assert post.status_code == 200
    with ZipFile(BytesIO(post.data)) as archivo:
        assert set(archivo.namelist()) == {"predicciones.csv","predicciones_rechazadas.csv"}
        buenas = pd.read_csv(archivo.open("predicciones.csv"))
        malas = pd.read_csv(archivo.open("predicciones_rechazadas.csv"))
    assert buenas.Transaction_ID.tolist() == ["A"] and buenas.extra.tolist() == ["original"]
    assert buenas.Transaction_Amount.iloc[0] == " 10,25 "
    assert buenas.probabilidad_fraude.between(0,1).all()
    assert list(buenas.columns[-3:]) == ["probabilidad_fraude","alerta_fraude","recomendacion"]
    assert malas.Transaction_ID.tolist() == ["B"] and "Card_Age" in malas.motivo_rechazo.iloc[0]
    with app.app_context():
        for entidad in (Transaccion, CargaDatos):
            assert db.session.scalar(select(func.count()).select_from(entidad)) == 0
        acciones = list(db.session.scalars(select(BitacoraAcceso.accion)))
        assert acciones.count("predict") == acciones.count("predict_batch") == 1
    incompleto = cliente.post("/prediccion/lote",data={"csrf_token":csrf,"archivo":(
        BytesIO(b"Transaction_ID\nTX1\n"),"faltan.csv")})
    assert incompleto.status_code == 400 and b"Timestamp" in incompleto.data


def test_sin_etiqueta_y_sin_archivos(app, cliente, tmp_path):
    app.config["MODEL_FILES"] = str(tmp_path)
    entrar(cliente, crear(app,"analista"))
    for url in ("/prediccion", "/dashboard/modelo"):
        vista = cliente.get(url)
        assert vista.status_code == 200 and b"modelo_deteccion_fraude.joblib" in vista.data
    modelo = cliente.get("/dashboard/api/modelo?particion=nueva").json
    assert len(modelo["charts"]) == 4 and not modelo["table"]["rows"]
    assert all(k["detail"]=="Sin etiqueta" for k in modelo["kpis"][:5])
