from io import BytesIO

import pandas as pd
from sqlalchemy import func, select

from app import db
from app.data.cleaning import clean_dataframe
from app.ml.scoring import score_dataframe
from app.models import Transaccion
from test_acceso import app, cliente, crear, entrar, token
from test_carga import ejemplo
from test_limpieza import fila

BASE = "/prediccion/en-vivo"


def test_simulacion(app, cliente, ejemplo):
    assert cliente.get(BASE).status_code == 302
    entrar(cliente, crear(app, "analista"))
    headers = {"X-CSRFToken": token(cliente.get(BASE))}
    def cargar(df):
        return cliente.post(BASE + "/archivo", headers=headers, data={"archivo": (
            BytesIO(df.to_csv(index=False).encode()), "prueba.csv")})

    a = fila("A", Timestamp="2024-01-01 00:00:00")
    b = fila("B", Timestamp="2023-12-31 23:59:59")
    c = fila("C", Card_Age="-1")
    df = pd.DataFrame([a, b, b, c])
    result = cargar(df).json
    assert result["rechazadas"] == result["omitidas"] == 1
    eventos = [dict(zip(result["columnas"], row)) for row in result["filas"]]
    assert [e["Transaction_ID"] for e in eventos] == ["B", "A"]
    assert "Fraud_Label" not in eventos[0]
    evento = eventos[0]
    def puntuar():
        return cliente.post(BASE + "/evento", headers=headers, json=evento).json
    with app.app_context():
        esperado = score_dataframe(clean_dataframe(pd.DataFrame([b])).limpias).iloc[0]
    respuesta = puntuar()
    assert respuesta["score"] == esperado.probabilidad_fraude
    assert respuesta == puntuar()
    lote = cliente.post(BASE + "/eventos", headers=headers, json=eventos)
    assert lote.status_code == 200
    assert lote.json == [cliente.post(BASE + "/evento", headers=headers, json=e).json for e in eventos]
    for invalido in ([], [evento]*1001, [evento, evento], [{}], [None]):
        assert cliente.post(BASE + "/eventos", headers=headers, json=invalido).status_code == 400
    assert not cargar(df.iloc[:0]).json["filas"]
    assert cargar(df.drop(columns="Timestamp")).status_code == 400
    assert cliente.post(BASE + "/evento", json=evento).status_code == 400
    assert cliente.post(BASE + "/evento", headers=headers, json={}).status_code == 400
    with app.app_context():
        assert db.session.scalar(select(func.count()).select_from(Transaccion)) == 0
