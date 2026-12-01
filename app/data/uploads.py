"""Archivos privados de vista previa, con vencimiento a la hora."""
import json
import re
import shutil
import threading
import time
from pathlib import Path
from uuid import uuid4

from flask import abort, current_app

VIDA = 3600
VERSION_VISTA = 2
BLOQUEO = threading.Lock()
CARPETAS_VIGILADAS = set()


def limpiar_vencidos(raiz):
    for ruta in raiz.iterdir():
        if not re.fullmatch(r"(?:ocupado-)?[0-9a-f]{32}", ruta.name) or not ruta.is_dir():
            continue
        try:
            if time.time() - ruta.stat().st_mtime >= VIDA:
                shutil.rmtree(ruta)
        except (FileNotFoundError, PermissionError):
            continue


def vigilar(raiz):
    while raiz.is_dir():
        time.sleep(30)
        if raiz.is_dir():
            limpiar_vencidos(raiz)
    with BLOQUEO:
        CARPETAS_VIGILADAS.discard(raiz)


def carpeta():
    raiz = Path(current_app.config["CSV_UPLOAD_FOLDER"])
    raiz.mkdir(parents=True, exist_ok=True)
    limpiar_vencidos(raiz)
    with BLOQUEO:
        if raiz not in CARPETAS_VIGILADAS:
            CARPETAS_VIGILADAS.add(raiz)
            threading.Thread(target=vigilar, args=(raiz,), daemon=True).start()
    return raiz


def nuevo():
    ruta = carpeta() / uuid4().hex
    ruta.mkdir(mode=0o700)
    return ruta


def recuperar(token, usuario):
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        abort(404)
    ruta = carpeta() / token
    try:
        meta = json.loads((ruta / "vista.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        abort(410)
    if meta["usuario"] != usuario:
        abort(404)
    if meta.get("version") != VERSION_VISTA or time.time() >= meta["vence"]:
        shutil.rmtree(ruta, ignore_errors=True)
        abort(410)
    return ruta, meta


def reservar(ruta):
    ocupada = ruta.with_name("ocupado-" + ruta.name)
    try:
        ruta.rename(ocupada)
    except OSError:
        abort(409)
    return ocupada
