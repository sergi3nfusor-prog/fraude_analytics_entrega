import csv
import io
import warnings
from zipfile import ZipFile

import pandas as pd
import pytest
from flask_migrate import downgrade, upgrade
from sklearn.exceptions import InconsistentVersionWarning
from sqlalchemy import select

from app import create_app, db
from app.data import schema
from app.data.cleaning import clean_dataframe
from app.data.services import import_transactions_csv
from app.ml import loader
from app.models import BitacoraAcceso, Transaccion
from test_acceso import Prueba, app, cliente, crear, entrar, token
from test_carga import ejemplo
from test_limpieza import fila


@pytest.mark.parametrize("saltos,esperada", [(0,"127.0.0.1"), (1,"192.0.2.20"), (2,"192.0.2.10")])
def test_ip_auditada_y_limite(saltos, esperada):
    class Config(Prueba):
        TRUSTED_PROXIES = saltos
    aplicacion = create_app(Config)
    with aplicacion.app_context():
        upgrade()
    cliente = aplicacion.test_client()
    headers = {"X-Forwarded-For":"192.0.2.10, 192.0.2.20"}
    csrf = token(cliente.get("/login"))
    for i in range(5):
        r = cliente.post("/login", data={"username":"inexistente","password":"prueba","csrf_token":csrf},
                         headers=headers)
        assert r.status_code == (429 if i == 4 else 200)
    with aplicacion.app_context():
        assert list(db.session.scalars(select(BitacoraAcceso.ip))) == [esperada] * 5


@pytest.mark.parametrize("valor", ["-1","uno","1.5"])
def test_proxy_config_invalida(valor):
    class Config(Prueba):
        TRUSTED_PROXIES = valor
    with pytest.raises(RuntimeError, match="TRUSTED_PROXIES"):
        create_app(Config)


@pytest.mark.parametrize("campo", ["Transaction_ID","User_ID"])
@pytest.mark.parametrize("valor", ["a/b","x y","a"*65,"@dato"])
def test_id_invalido_aun_si_duplicado(campo,valor):
    registro = fila("TX")
    registro[campo] = valor
    r = clean_dataframe(pd.DataFrame([registro,registro]), ids_existentes={registro["Transaction_ID"]})
    assert len(r.rechazadas) == 2 and r.omitidas.empty
    assert all(campo in motivo for motivo in r.rechazadas.motivo_rechazo)


def test_ids_validos_y_particiones():
    fechas = ["2022-12-31 23:59:59","2023-01-01 00:00:00","2023-08-31 23:59:59",
              "2023-09-01 00:00:00","2023-12-31 23:59:59","2024-01-01 00:00:00"]
    registros = [fila("Ñ.-_" + "a"*59+str(i), Timestamp=f, User_ID=None if i==0 else "U.-_1")
                 for i,f in enumerate(fechas)]
    r = clean_dataframe(pd.DataFrame(registros))
    assert r.rechazadas.empty and r.limpias.particion.tolist() == [
        "nueva","entrenamiento","entrenamiento","prueba","prueba","nueva"]
    assert r.avisos["Fecha fuera del periodo de entrenamiento y prueba"] == 2


def test_migracion_de_particion(app, ejemplo, tmp_path):
    entrada = tmp_path/"historial.csv"
    pd.DataFrame([fila("A",Timestamp="2022-08-01 00:00:00")]).to_csv(entrada,index=False)
    with app.app_context():
        import_transactions_csv(entrada,tmp_path/"rechazadas.csv")
        downgrade(revision="0001")
        assert db.session.scalar(select(Transaccion.particion)) == "entrenamiento"
        upgrade()
        assert db.session.scalar(select(Transaccion.particion)) == "nueva"


def leer(datos):
    return list(csv.reader(io.StringIO(datos.decode("utf-8-sig"))))


def enviar(cliente, ruta, csrf, datos):
    return cliente.post(ruta,data={"csrf_token":csrf,"archivo":(io.BytesIO(datos),"prueba.csv")})


def test_exportaciones_csv_y_cuarentena(app, cliente, ejemplo):
    entrar(cliente,crear(app,"admin"))
    csrf = token(cliente.get("/prediccion"))
    columnas = ["=uno","+dos","-tres","@cuatro"]
    valores = ["=1","+texto","-dato"," \t@etiqueta"]
    extras = dict(zip(columnas,valores))
    datos = pd.DataFrame([fila("-valida",**extras),fila("ID no válido",**extras)]).to_csv(index=False).encode()
    vista = enviar(cliente,"/data/importar",csrf,datos)
    assert vista.status_code == 302
    descarga = cliente.get(vista.location+"/rechazadas")
    rechazadas = leer(descarga.data)
    descarga.close()
    lote = enviar(cliente,"/prediccion/lote",csrf,datos)
    assert lote.status_code == 200
    with ZipFile(io.BytesIO(lote.data)) as z:
        archivos = [leer(z.read(n)) for n in ["predicciones.csv","predicciones_rechazadas.csv"]]
    for encabezado, fila_salida in [rechazadas,*archivos]:
        for col, valor in zip(columnas,valores):
            assert fila_salida[encabezado.index("'"+col)] == "'"+valor
    assert archivos[0][1][archivos[0][0].index("Transaction_ID")] == "'-valida"
    assert archivos[1] == rechazadas


def test_lote_solo_cabecera(app, cliente, ejemplo):
    entrar(cliente,crear(app,"analista"))
    cols = list(schema.REQUIRED_COLUMNS)
    respuesta = enviar(cliente,"/prediccion/lote",token(cliente.get("/prediccion")),
                       (",".join(cols)+"\n").encode())
    assert respuesta.status_code == 200
    with ZipFile(io.BytesIO(respuesta.data)) as z:
        assert leer(z.read("predicciones.csv")) == [cols+["probabilidad_fraude","alerta_fraude","recomendacion"]]
        assert leer(z.read("predicciones_rechazadas.csv")) == [cols+["motivo_rechazo"]]
    with app.app_context():
        assert db.session.scalars(select(Transaccion)).first() is None


def test_version_distinta_y_aviso_entrenamiento(app,ejemplo,monkeypatch):
    with app.app_context():
        monkeypatch.setattr(loader.sklearn, "__version__", "otra")
        with pytest.raises(loader.ModeloNoDisponible, match="Versión instalada"):
            loader.cargar()
        monkeypatch.setattr(loader.sklearn, "__version__", "1.6.1")
        def aviso(_):
            warnings.warn(InconsistentVersionWarning(estimator_name="Ejemplo", current_sklearn_version="1.6.1",
                                                      original_sklearn_version="1.5.0"))
        monkeypatch.setattr(loader.joblib, "load", aviso)
        with pytest.raises(loader.ModeloNoDisponible, match="Versión de entrenamiento incompatible"):
            loader.cargar()
