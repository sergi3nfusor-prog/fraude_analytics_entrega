import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from flask_migrate import upgrade
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             f1_score, precision_score, recall_score, roc_auc_score)
from sqlalchemy import select

from app import create_app, db
from app.config import Config
from app.data.services import import_transactions_csv
from app.ml.loader import ARCHIVO, cargar, feature_names, known_categories, model_info
from app.models import Transaccion


@pytest.fixture(scope="module")
def probabilidades_reales(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("modelo_real")
    csv = Path(os.getenv("FRAUDE_CSV", "synthetic_fraud_dataset.csv"))
    carpeta = Path(os.getenv("MODEL_FILES", Config.MODEL_FILES))
    if not csv.is_file() or not (carpeta / ARCHIVO).is_file():
        pytest.skip("Se necesita el CSV real y su modelo.")
    class Real(Config):
        TESTING = True
        PRODUCCION = False
        SECRET_KEY = "solo-pruebas"
        MODEL_FILES = carpeta
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    with create_app(Real).app_context():
        upgrade()
        r = import_transactions_csv(csv, tmp_path / "rechazadas.csv")
        assert (r["insertadas"], r["corregidas"], r["rechazadas"]) == (50000, 0, 0)
        assert model_info()["algoritmo"] == "RandomForestClassifier"
        assert len(feature_names()) == 15 and "POS" in known_categories()["Transaction_Type"]
        modelo = cargar()
        assert modelo.umbral == 0.41
        pre = modelo.pipeline.named_steps["preprocesador"]
        nombres = [n.split("__")[-1] for n in pre.get_feature_names_out()]
        importancia = pd.Series(modelo.pipeline[-1].feature_importances_, index=nombres)
        assert importancia["Failed_Transaction_Count_7d"] == pytest.approx(0.834, abs=0.001)
        for n in ["Transaction_Amount", "Transaction_Distance"]:
            assert importancia[n] == pytest.approx(0.025, abs=0.001)
        q = select(Transaccion.transaction_id, Transaccion.fraud_label, Transaccion.probabilidad_fraude,
                   Transaccion.alerta_fraude, Transaccion.nivel_riesgo).where(Transaccion.particion == "prueba")
        datos = pd.read_sql(q, db.session.connection()).set_index("transaction_id")
        p, y, alerta = datos.probabilidad_fraude, datos.fraud_label, datos.alerta_fraude
        assert len(p) == 16625 and alerta.sum() == 3300 and y.sum() == 5315
        assert confusion_matrix(y, alerta).tolist() == [[11309, 1], [2016, 3299]]
        assert datos.nivel_riesgo.value_counts().to_dict() == {"Medio":13325, "Muy Alto":3299, "Alto":1}
        metricas = [accuracy_score(y, alerta), precision_score(y, alerta), recall_score(y, alerta),
                    f1_score(y, alerta), roc_auc_score(y, p), average_precision_score(y, p)]
        assert [round(v, 4) for v in metricas] == [0.8787, 0.9997, 0.6207, 0.7659, 0.8132, 0.8091]
        from flask import current_app
        from test_acceso import crear, entrar
        app = current_app._get_current_object()
        cliente = app.test_client()
        entrar(cliente, crear(app, "analista"))
        reporte = cliente.get("/dashboard/api/reporte?particion=prueba").get_json()
        assert [k["value"] for k in reporte["kpis"]] == ["16.625", "3.300", "3.299 / 5.315", "1"]
        assert "19,85 %" in reporte["kpis"][1]["detail"] and "62,07 %" in reporte["kpis"][2]["detail"]
        niveles = reporte["charts"][1]
        assert dict(zip(niveles["labels"], niveles["data"])) == {"Bajo":0,"Medio":13325,"Alto":1,"Muy Alto":3299}
        alertas = cliente.get("/dashboard/api/alertas?particion=prueba").get_json()
        assert len(alertas["table"]["rows"]) == 3300
        panel = cliente.get("/dashboard/api/modelo?particion=prueba").json
        assert [k["value"] for k in panel["kpis"][:5]] == ["0,9997","0,6207","0,7659","0,8132","0,8091"]
        assert panel["charts"][3]["data"] == [11309,1,2016,3299]
        top = panel["charts"][2]
        assert top["labels"][0]=="Failed_Transaction_Count_7d"
        assert top["data"][0] == pytest.approx(0.834, abs=0.001)
        from app.data.schema import IMPUTATION
        from test_acceso import token
        import re
        csrf = token(cliente.get("/prediccion"))
        print("Importancia principal:",top["data"][0])
        for fallos in (4,0):
            respuesta = cliente.post("/prediccion", data={**IMPUTATION, "Timestamp":"2023-09-01T12:00",
                "Failed_Transaction_Count_7d":fallos, "csrf_token":csrf})
            html = respuesta.get_data(as_text=True)
            assert respuesta.status_code==200 and re.search(r"TEMP_[0-9a-f]{32}",html)
            puntaje = float(re.search(r'id="puntaje" data-valor="([^"]+)"', html)[1])
            assert (puntaje >= 0.41) == (fallos == 4)
            print(f"{fallos} fallos: {puntaje:.8f}")
        from io import BytesIO
        from zipfile import ZipFile
        from sqlalchemy import func
        from app.models import CargaDatos
        muestra = pd.read_csv(csv, nrows=100)
        validas = muestra[muestra.Transaction_ID.isin(p.index)].head(2)
        invalida = validas.iloc[[0]].assign(Transaction_ID="LOTE_INVALIDA", Card_Age=-1)
        entrada = pd.concat([validas, invalida]).to_csv(index=False).encode()
        descarga = cliente.post("/prediccion/lote", data={"csrf_token":csrf,
                              "archivo":(BytesIO(entrada),"lote.csv")})
        assert descarga.status_code == 200
        with ZipFile(BytesIO(descarga.data)) as z:
            pred = pd.read_csv(z.open("predicciones.csv")).set_index("Transaction_ID")
            malas = pd.read_csv(z.open("predicciones_rechazadas.csv"))
        assert len(pred)==2 and pred.index.tolist()==validas.Transaction_ID.tolist()
        np.testing.assert_allclose(pred.probabilidad_fraude, p.loc[pred.index], atol=1e-12, rtol=0)
        assert malas.Transaction_ID.tolist()==["LOTE_INVALIDA"] and "Card_Age" in malas.motivo_rechazo[0]
        assert db.session.scalar(select(func.count()).select_from(Transaccion))==50000
        assert db.session.scalar(select(func.count()).select_from(CargaDatos))==1
        return p


def test_carga_y_metricas_reales(probabilidades_reales):
    assert len(probabilidades_reales) == 16625


def test_probabilidades_contra_referencia(probabilidades_reales):
    referencia = Path(os.getenv("FRAUDE_REFERENCIA", "powerbi_resultados_transacciones.csv"))
    if not referencia.is_file():
        pytest.skip("Falta el CSV de probabilidades de referencia.")
    p = probabilidades_reales
    ref = pd.read_csv(referencia, float_precision="round_trip").set_index("Transaction_ID")
    assert p.index.is_unique and ref.index.is_unique and set(ref.index) == set(p.index)
    esperado = ref.loc[p.index, "probabilidad_fraude"]
    np.testing.assert_allclose(p, esperado, rtol=0, atol=1e-12)
    print(f"Comparadas {len(p)} transacciones. Diferencia absoluta máxima: {abs(p-esperado).max():.3g}")
