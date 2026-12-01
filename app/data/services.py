from pathlib import Path

import pandas as pd
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from .. import db
from ..ml.loader import cargar
from ..ml.scoring import score_dataframe
from ..models import BitacoraAcceso, CargaDatos, Transaccion
from . import schema
from .cleaning import clean_dataframe
from .preview import revisar


def existentes():
    return set(db.session.scalars(select(Transaccion.transaction_id)))


def vista_previa(path, rechazadas, imputar=False):
    return revisar(path, rechazadas, imputar, ids_existentes=existentes())


def import_transactions_csv(path, rechazadas, *, imputar=False, usuario_id=None, nombre=None, ip=None):
    modelo = cargar()
    lote = CargaDatos(archivo=nombre or Path(path).name, usuario_id=usuario_id, imputar=imputar)
    insertadas = alertas = 0

    def insertar(limpias):
        nonlocal insertadas, alertas
        resultados = score_dataframe(limpias, modelo=modelo)
        filas = limpias.join(resultados).astype(object)
        filas = filas.where(filas.notna(), None).to_dict("records")
        for fila in filas:
            fila["lote_id"] = lote.id
        for i in range(0, len(filas), 500):
            db.session.execute(insert(Transaccion), filas[i:i + 500])
        insertadas += len(filas)
        alertas += int(resultados.alerta_fraude.sum())

    try:
        db.session.add(lote)
        db.session.flush()
        resumen = revisar(path, rechazadas, imputar, ids_existentes=existentes(), procesar=insertar)
        if not resumen["leidas"] or resumen["leidas"] == resumen["rechazadas"]:
            raise ValueError("No hay filas admisibles para confirmar.")
        for campo in ("leidas", "limpias", "corregidas", "rechazadas", "omitidas"):
            setattr(lote, "filas_" + campo, resumen[campo])
        lote.filas_insertadas = insertadas
        lote.alertas = alertas
        lote.bitacora_limpieza = resumen["bitacora"]
        db.session.add(BitacoraAcceso(accion="import_csv", usuario_id=usuario_id, ip=ip,
                                     detalle=f"Lote {lote.id}: {insertadas} insertadas"))
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ValueError("Conflicto al guardar. Revisa los datos y repite la vista previa.") from exc
    except Exception:
        db.session.rollback()
        raise
    return {**resumen, "insertadas": insertadas, "alertas": alertas}


def repuntuar():
    modelo = cargar()
    ultimo = total = 0
    try:
        while True:
            filas = db.session.scalars(select(Transaccion).where(Transaccion.id > ultimo)
                                       .order_by(Transaccion.id).limit(500)).all()
            if not filas:
                break
            originales = [{col: getattr(f, schema.TO_DB[col]) for col in schema.COLUMNS} for f in filas]
            bloque = clean_dataframe(pd.DataFrame(originales))
            if len(bloque.limpias) != len(filas):
                raise ValueError("La base contiene filas que requieren revisión. Se canceló el recálculo.")
            resultados = score_dataframe(bloque.limpias, modelo=modelo).to_dict("records")
            for fila, resultado in zip(filas, resultados):
                resultado["id"] = fila.id
            db.session.execute(update(Transaccion), resultados)
            ultimo = filas[-1].id
            total += len(filas)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return total
