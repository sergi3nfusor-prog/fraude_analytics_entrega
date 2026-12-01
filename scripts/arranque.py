"""Preparación compartida por los iniciadores PowerShell y Bash."""
import argparse
import getpass
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def paso(numero, mensaje):
    print(f"[{numero}/8] {mensaje}", flush=True)


def comando(*args):
    subprocess.run([str(x) for x in args], check=True)


def preparar_insumos():
    for nombre, carpeta in [("modelo_deteccion_fraude.joblib","model_files"),
                            ("powerbi_resumen_modelo.csv","model_files"),
                            ("powerbi_comparacion_modelos.csv","model_files"),
                            ("synthetic_fraud_dataset.csv","datos")]:
        destino = ROOT / carpeta / nombre
        if not destino.is_file():
            fuente = ROOT / "insumos" / nombre
            if not fuente.is_file():
                raise ValueError(f"Falta {fuente}. Extrae el paquete completo o copia el insumo.")
            destino.parent.mkdir(exist_ok=True)
            shutil.copyfile(fuente, destino)
    os.environ.update(MODEL_FILES=str(ROOT / "model_files"),
                      FRAUDE_CSV=str(ROOT / "datos/synthetic_fraud_dataset.csv"),
                      FRAUDE_REFERENCIA=str(ROOT / "insumos/powerbi_resultados_transacciones.csv"))


def configurar_postgres():
    from dotenv import dotenv_values
    from sqlalchemy.engine import URL
    config = dict(dotenv_values(".env.postgres.example"))
    if Path(".env.postgres").is_file():
        config.update(dotenv_values(".env.postgres"))
    config.update({k:os.environ[k] for k in config if k in os.environ})
    config["POSTGRES_PASSWORD"] = config.get("POSTGRES_PASSWORD") or getpass.getpass(
        "Contraseña del contenedor PostgreSQL (usa la misma al reiniciar): ")
    if not config["POSTGRES_PASSWORD"]:
        raise ValueError("La contraseña de PostgreSQL es obligatoria.")
    subprocess.run(["docker","compose","up","-d","--wait","--wait-timeout","120","db"],
                   env={**os.environ, **config}, check=True)
    url = URL.create("postgresql+psycopg2", config["POSTGRES_USER"], config["POSTGRES_PASSWORD"],
                     "127.0.0.1", int(config["POSTGRES_PORT"]), config["POSTGRES_DB"])
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)


def abrir(url):
    for _ in range(120):
        try:
            with urlopen(url+"/login", timeout=1) as respuesta:
                if respuesta.status == 200:
                    if not webbrowser.open(url):
                        print(f"Abre {url} en tu navegador.", flush=True)
                    return
        except OSError:
            time.sleep(0.5)


def ejecutar(args):
    os.chdir(ROOT)
    if sys.version_info[:2] not in {(3,12),(3,13)}:
        raise ValueError("Se requiere Python 3.12 o 3.13.")
    if Path(sys.prefix).resolve() != VENV:
        paso(1, f"Python {sys.version.split()[0]}. Preparando el entorno virtual.")
        if not PY.exists():
            comando(sys.executable, "-m", "venv", VENV)
        return subprocess.call([str(PY), str(Path(__file__).resolve()), *sys.argv[1:]])
    paso(2, "Instalando dependencias del proyecto y de pruebas.")
    comando(PY, "-m", "pip", "install", "-r", "requirements-dev.txt")
    paso(3, "Preparando configuración local.")
    if not Path(".env").exists():
        plantilla = Path(".env.example").read_text(encoding="utf-8")
        with open(".env","x",encoding="utf-8") as salida:
            salida.write(plantilla.replace("SECRET_KEY=\n","SECRET_KEY="+secrets.token_hex(32)+"\n",1))
    if args.solo_pruebas:
        print("Modo solo pruebas: se omiten la base de trabajo, las cuentas y el servidor.")
    else:
        if args.postgres:
            configurar_postgres()
        else:
            os.environ["DATABASE_URL"] = "sqlite:///fraude.db"
        paso(4, "Aplicando migraciones.")
        comando(PY, "-m", "flask", "--app", "run", "db", "upgrade")
        sys.path.insert(0,str(ROOT))
        from app import create_app, db
        from app.models import Usuario, Transaccion
        from sqlalchemy import select
        with create_app().app_context():
            sin_usuarios = db.session.scalar(select(Usuario.id).limit(1)) is None
            sin_datos = db.session.scalar(select(Transaccion.id).limit(1)) is None
        paso(5, "Comprobando cuentas.")
        if sin_usuarios:
            print("Crea la cuenta administradora. Introduce y confirma la contraseña en consola.",flush=True)
            comando(PY,"-m","flask","--app","run","create-admin")
    paso(6, "Preparando el modelo y los datos sintéticos.")
    preparar_insumos()
    if not args.solo_pruebas and sin_datos:
        cargar = args.postgres or input("La primera carga puede tardar unos minutos. ¿Cargar el CSV? [S/n] ").strip().lower() in {"","s","si","sí"}
        if cargar:
            inicio = time.monotonic()
            comando(PY,"-m","flask","--app","run","import-csv","--path",os.environ["FRAUDE_CSV"],"--yes")
            print(f"Primera carga: {time.monotonic()-inicio:.1f} s.",flush=True)
    paso(7, "Pruebas omitidas por parámetro." if args.saltar_pruebas else "Ejecutando pytest -q -rs.")
    if not args.saltar_pruebas:
        comando(PY,"-m","pytest","-q","-rs")
    if args.solo_pruebas:
        return 0
    url = f"http://127.0.0.1:{args.puerto}"
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1",args.puerto))
        except OSError as exc:
            raise ValueError(f"Puerto {args.puerto} ocupado. Elige otro con -Puerto o --puerto.") from exc
    paso(8, f"Iniciando {url}. Pulsa Ctrl+C para detener.")
    threading.Thread(target=abrir,args=(url,),daemon=True).start()
    os.environ["FRAUDE_PUERTO"] = str(args.puerto)
    comando(PY,"run.py")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Iniciar Fraude Analytics")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--solo-pruebas",action="store_true")
    modo.add_argument("--saltar-pruebas",action="store_true")
    parser.add_argument("--postgres",action="store_true")
    parser.add_argument("--puerto",type=int,default=5000)
    args = parser.parse_args()
    if not 1 <= args.puerto <= 65535:
        parser.error("El puerto debe estar entre 1 y 65535.")
    try:
        sys.exit(ejecutar(args))
    except KeyboardInterrupt:
        print("Inicio detenido.")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Falló el paso anterior (código {exc.returncode}). Revisa su salida.")
    except (ValueError,OSError,EOFError) as exc:
        sys.exit(f"No se pudo iniciar: {exc}")
