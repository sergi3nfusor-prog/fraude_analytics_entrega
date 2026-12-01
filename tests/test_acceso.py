import re
from datetime import timedelta
from urllib.parse import urlsplit

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect, select
from werkzeug.security import check_password_hash

from app import create_app, db
from app.config import Config
from app.models import BitacoraAcceso, Usuario, ahora_utc


class Prueba(Config):
    TESTING = True
    SECRET_KEY = "solo-para-pruebas"
    PRODUCCION = False
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    ADMIN_USERNAME = "admin"
    ADMIN_EMAIL = "admin@example.invalid"


@pytest.fixture
def app():
    aplicacion = create_app(Prueba)
    with aplicacion.app_context():
        upgrade()
    return aplicacion


@pytest.fixture
def cliente(app):
    return app.test_client()


def crear(app, rol):
    comando = ["create-admin"] if rol == "admin" else [
        "create-user", "--username", rol, "--email", "analista@example.invalid", "--nombre", "Analista"]
    resultado = app.test_cli_runner().invoke(args=comando, input="prueba123\nprueba123\n")
    assert resultado.exit_code == 0, resultado.output
    return rol


def token(respuesta):
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', respuesta.get_data(as_text=True))[1]


def entrar(cliente, usuario, clave="prueba123", **parametros):
    return cliente.post("/login", query_string=parametros, data={
        "username": usuario, "password": clave, "csrf_token": token(cliente.get("/login"))})


@pytest.mark.parametrize("ruta", ["/", "/dashboard/reporte", "/data/importar"])
def test_sin_sesion(cliente, ruta):
    respuesta = cliente.get(ruta)
    assert respuesta.status_code == 302
    assert urlsplit(respuesta.location).path == "/login"


@pytest.mark.parametrize("rol,esperado", [("admin", 200), ("analista", 403)])
def test_roles_y_bitacora(app, cliente, rol, esperado):
    assert entrar(cliente, crear(app, rol)).location == "/dashboard/reporte"
    reporte = cliente.get("/dashboard/reporte")
    assert reporte.status_code == 200
    assert ("Importar CSV" in reporte.get_data(as_text=True)) == (rol == "admin")
    assert cliente.get("/data/importar").status_code == esperado
    assert cliente.post("/logout").status_code == 400
    assert cliente.post("/logout", data={"csrf_token": token(reporte)}).status_code == 302
    assert cliente.get("/dashboard/reporte").status_code == 302
    with app.app_context():
        usuario = db.session.scalar(select(Usuario))
        assert usuario.ultimo_acceso and check_password_hash(usuario.password_hash, "prueba123")
        eventos = list(db.session.scalars(select(BitacoraAcceso).order_by(BitacoraAcceso.id)))
        assert [e.accion for e in eventos] == ["login", "logout"]
        assert all(e.usuario_id == usuario.id for e in eventos)


def test_csrf_login(cliente):
    assert cliente.post("/login", data={"username": "admin", "password": "x"}).status_code == 400


def test_logout_sin_sesion(cliente):
    respuesta = cliente.post("/logout")
    assert respuesta.status_code == 302 and urlsplit(respuesta.location).path == "/login"


def test_limite_persistente_y_expiracion(app, cliente):
    crear(app, "admin")
    for _ in range(4):
        respuesta = entrar(cliente, "admin", "incorrecta")
        assert respuesta.status_code == 200
        assert "Credenciales inválidas o usuario inactivo" in respuesta.get_data(as_text=True)
    assert entrar(cliente, "admin", "incorrecta").status_code == 429
    assert entrar(app.test_client(), "admin").status_code == 429
    with app.app_context():
        fallos = list(db.session.scalars(select(BitacoraAcceso)))
        assert len(fallos) == 5
        for evento in fallos:
            evento.fecha_hora = ahora_utc() - timedelta(minutes=6)
        db.session.commit()
    assert entrar(cliente, "admin").status_code == 302


@pytest.mark.parametrize("destino", ["https://externo.invalid", "//externo.invalid", "/%5cexterno.invalid",
                                    "/data/importar"])
def test_destino(app, cliente, destino):
    crear(app, "admin")
    esperado = destino if destino == "/data/importar" else "/dashboard/reporte"
    assert entrar(cliente, "admin", next=destino).location == esperado


def test_inactivo(app, cliente):
    crear(app, "admin")
    with app.app_context():
        db.session.scalar(select(Usuario)).estado = "inactivo"
        db.session.commit()
    assert "Credenciales inválidas o usuario inactivo" in entrar(cliente, "admin").get_data(as_text=True)
    assert cliente.get("/data/importar").status_code == 302


@pytest.mark.parametrize("ausente", ["SECRET_KEY", "ADMIN_PASSWORD"])
def test_secretos_produccion(ausente):
    class Produccion(Prueba):
        PRODUCCION = True
        ADMIN_PASSWORD = "solo-prueba"
    setattr(Produccion, ausente, "")
    with pytest.raises(RuntimeError, match=ausente):
        create_app(Produccion)


def test_migracion_reversible(app):
    tablas = {"usuarios", "bitacora_acceso", "cargas_datos", "transacciones", "estados_alerta"}
    with app.app_context():
        assert tablas <= set(inspect(db.engine).get_table_names())
        downgrade(revision="base")
        assert not tablas.intersection(inspect(db.engine).get_table_names())
        upgrade()
        assert tablas <= set(inspect(db.engine).get_table_names())


def test_clave_corta(app):
    resultado = app.test_cli_runner().invoke(args=["create-admin"], input="corta\ncorta\n")
    assert resultado.exit_code != 0
    with app.app_context():
        assert db.session.scalar(select(Usuario)) is None


def test_admin_de_arranque(app, cliente):
    comando = ["create-admin", "--if-missing"]
    app.config["ADMIN_PASSWORD"] = "corta"
    runner = app.test_cli_runner()
    assert runner.invoke(args=comando).exit_code != 0
    app.config["ADMIN_PASSWORD"] = "clave-demo-123"
    assert runner.invoke(args=comando).exit_code == 0
    app.config["ADMIN_PASSWORD"] = "otra-clave-456"
    assert runner.invoke(args=comando).exit_code == 0
    assert entrar(cliente, "admin", "clave-demo-123").status_code == 302
    assert cliente.get("/dashboard/reporte").status_code == 200
