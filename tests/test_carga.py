import io
import json
import os
from pathlib import Path

import joblib
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sqlalchemy import func, select

from app import db
from app.data import schema
from app.data.cleaning import clean_dataframe
from app.data.services import import_transactions_csv, repuntuar
from app.ml.loader import ARCHIVO, cargar
from app.ml.scoring import risk_level, score_dataframe
from app.models import BitacoraAcceso, CargaDatos, Transaccion
from test_acceso import app, cliente, crear, entrar, token
from test_limpieza import fila


@pytest.fixture
def ejemplo(app, tmp_path):
    # Pipeline sintético exclusivamente para pruebas del flujo.
    columnas = list(schema.PIPELINE_COLUMNS)
    x = pd.DataFrame([{**schema.IMPUTATION, "Mes": 9, "Hora": 0, "Dia_semana": 4,
                       "Fin_de_semana": 0, "Card_Age": n} for n in [2,3,100,150]])[columnas]
    pre = ColumnTransformer([("categorias", OneHotEncoder(handle_unknown="ignore"),
                              list(schema.CATEGORIES))], remainder="passthrough")
    pipeline = Pipeline([("preprocesador", pre), ("modelo", RandomForestClassifier(
        n_estimators=3, random_state=7))]).fit(x, [0,0,1,1])
    joblib.dump(pipeline, tmp_path / ARCHIVO)
    app.config.update(MODEL_FILES=str(tmp_path), CSV_UPLOAD_FOLDER=str(tmp_path / "temporales"))
    return tmp_path


def test_candado_y_cortes(app, ejemplo):
    crudo = pd.DataFrame([fila()])
    limpio = clean_dataframe(crudo).limpias
    with app.app_context():
        with pytest.raises(ValueError, match="limpias"):
            score_dataframe(crudo)
        assert len(score_dataframe(limpio)) == 1
        limpio.loc[0, "card_age"] = -1
        with pytest.raises(ValueError, match="limpias"):
            score_dataframe(limpio)
        assert cargar().aviso and cargar().umbral == 0.41
    assert [risk_level(p) for p in [0.19,0.20,0.41,0.50]] == ["Bajo","Medio","Alto","Muy Alto"]


def test_recarga_modelo_y_umbral(app, ejemplo):
    with app.app_context():
        inicial = cargar()
        assert cargar().pipeline is inicial.pipeline
        (ejemplo / "powerbi_resumen_modelo.csv").write_text("umbral_f1,extra\n0.42,otro\n")
        assert cargar().umbral == 0.42
        ruta = ejemplo / ARCHIVO
        ns = ruta.stat().st_mtime_ns + 2_000_000_000
        os.utime(ruta, ns=(ns, ns))
        assert cargar().pipeline is not inicial.pipeline


def subir(cliente, filas):
    return cliente.post("/data/importar", data={"csrf_token": token(cliente.get("/data/importar")),
        "archivo": (io.BytesIO(pd.DataFrame(filas).to_csv(index=False).encode()), "mixto.csv")})


def test_web_mixta(app, cliente, ejemplo):
    entrar(cliente, crear(app, "admin"))
    respuesta = subir(cliente, [fila(), fila("B", Card_Age=-1)])
    assert respuesta.status_code == 302
    url = respuesta.location
    vista = cliente.get(url)
    assert "más del 30 %" in vista.get_data(as_text=True)
    descarga = cliente.get(url + "/rechazadas")
    assert "Card_Age: valor negativo" in descarga.get_data(as_text=True)
    descarga.close()
    with app.app_context():
        assert db.session.scalar(select(func.count()).select_from(Transaccion)) == 0
    assert cliente.post(url + "/confirmar").status_code == 400
    assert cliente.post(url + "/confirmar", data={"csrf_token": token(vista)}).status_code == 302
    assert cliente.get(url).status_code == 410
    with app.app_context():
        fila_bd = db.session.scalars(select(Transaccion)).one()
        lote = db.session.scalars(select(CargaDatos)).one()
        assert fila_bd.transaction_id == "A" and fila_bd.fraud_label is None
        assert fila_bd.lote_id == lote.id and lote.filas_insertadas == lote.filas_rechazadas == 1
        assert list(db.session.scalars(select(BitacoraAcceso.accion).order_by(BitacoraAcceso.id)))[-2:] == [
            "import_preview", "import_csv"]
        assert repuntuar() == 1


def test_cuarentena_cancelacion_y_vencimiento(app, cliente, ejemplo):
    entrar(cliente, crear(app, "admin"))
    url = subir(cliente, [fila(Card_Age=-1)]).location
    csrf = token(cliente.get(url))
    assert cliente.post(url + "/confirmar", data={"csrf_token": csrf}).status_code == 400
    assert cliente.post(url + "/cancelar", data={"csrf_token": csrf}).status_code == 302
    assert cliente.get(url).status_code == 410
    url = subir(cliente, [fila()]).location
    ruta = Path(app.config["CSV_UPLOAD_FOLDER"]) / url.split("/")[-1]
    meta = json.loads((ruta / "vista.json").read_text())
    meta["vence"] = 0
    (ruta / "vista.json").write_text(json.dumps(meta))
    assert cliente.get(url).status_code == 410
    assert not ruta.exists()
    with app.app_context():
        assert not db.session.scalars(select(CargaDatos)).all()


def test_cli_reintento_y_recalculo(app, ejemplo, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ruta = tmp_path / "entrada.csv"
    pd.DataFrame([fila(), fila("B", Device_Type=""), fila("C", Card_Age=-1)]).to_csv(ruta, index=False)
    runner = app.test_cli_runner()
    args = ["import-csv", "--path", str(ruta), "--imputar"]
    assert runner.invoke(args=args, input="n\n").exit_code == 0
    for cantidad in [2, 0]:
        r = runner.invoke(args=[*args, "--yes"])
        assert r.exit_code == 0 and f"Insertadas: {cantidad}" in r.output, r.output
    assert (tmp_path / "rechazadas.csv").is_file()
    assert "Transacciones puntuadas: 2" in runner.invoke(args=["score-all"]).output


def test_falta_o_incompatibilidad(app, cliente, tmp_path):
    entrar(cliente, crear(app, "admin"))
    app.config.update(MODEL_FILES=str(tmp_path))
    assert f"Falta {ARCHIVO}" in cliente.get("/data/importar").get_data(as_text=True)
    (tmp_path / ARCHIVO).write_bytes(b"archivo de prueba incompatible")
    assert "Archivo de modelo dañado" in cliente.get("/data/importar").get_data(as_text=True)


def test_rollback_de_carga(app, ejemplo, tmp_path, monkeypatch):
    from app.data import services
    ruta = tmp_path / "mixto.csv"
    pd.DataFrame([fila()]).to_csv(ruta, index=False)
    def fallar(*args, **kwargs):
        raise ValueError("Fallo simulado")
    monkeypatch.setattr(services, "score_dataframe", fallar)
    with app.app_context():
        with pytest.raises(ValueError, match="simulado"):
            import_transactions_csv(ruta, tmp_path / "rechazadas.csv")
        assert not db.session.scalars(select(CargaDatos)).all()
