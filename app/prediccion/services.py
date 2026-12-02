from datetime import datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
from sqlalchemy import func, select

from .. import db
from ..data import schema as s
from ..data.cleaning import clean_dataframe, iter_clean_csv
from ..data.export_csv import escribir_csv
from ..ml.loader import cargar
from ..ml.scoring import score_dataframe
from ..models import Transaccion as T

ETIQUETAS = {
    "Transaction_Amount":"Importe", "Transaction_Type":"Tipo de transacción",
    "Device_Type":"Dispositivo", "Location":"Ubicación", "Merchant_Category":"Categoría del comercio",
    "IP_Address_Flag":"Indicador de IP (0 o 1)", "Failed_Transaction_Count_7d":"Fallos en 7 días",
    "Card_Type":"Tipo de tarjeta", "Card_Age":"Antigüedad de la tarjeta",
    "Transaction_Distance":"Distancia de la transacción", "Authentication_Method":"Autenticación",
}
RESULTADOS = ["probabilidad_fraude", "alerta_fraude", "recomendacion"]


def iniciales(categorias):
    datos = dict(s.IMPUTATION)
    total = db.session.scalar(select(func.count()).select_from(T))
    for nombre in s.BASE_FEATURES:
        col = getattr(T,s.TO_DB[nombre])
        if nombre in s.CATEGORIES:
            opciones = categorias.get(nombre, ())
            moda = db.session.scalar(select(col).where(col.in_(opciones)).group_by(col)
                                     .order_by(func.count().desc(), col).limit(1))
            if opciones:
                datos[nombre] = moda or (datos[nombre] if datos[nombre] in opciones else opciones[0])
        elif total:
            centro = db.session.scalars(select(col).order_by(col).offset((total-1)//2)
                                        .limit(1 if total%2 else 2)).all()
            datos[nombre] = float(sum(centro)/len(centro))
    fecha = db.session.scalar(select(func.max(T.timestamp))) or datetime.now()
    datos["Timestamp"] = fecha.strftime("%Y-%m-%dT%H:%M:%S")
    return datos


def recientes():
    return db.session.scalars(select(T).order_by(T.timestamp.desc(), T.id.desc()).limit(15)).all()


def individual(valores):
    ident = "TEMP_" + uuid4().hex
    fila = {n:valores.get(n, "") for n in s.BASE_FEATURES}
    fecha = valores.get("Timestamp","").replace("T"," ")
    fila["Timestamp"] = fecha + ":00" if len(fecha) == 16 else fecha
    fila["Transaction_ID"] = ident
    limpio = clean_dataframe(pd.DataFrame([fila]))
    if not limpio.rechazadas.empty:
        raise ValueError(limpio.rechazadas.iloc[0].motivo_rechazo)
    resultado = score_dataframe(limpio.limpias).iloc[0].to_dict()
    return dict(resultado, transaction_id=ident)


def nombres_originales(columnas):
    # Si el CSV ya contiene resultados anteriores, conservarlos con un nombre único.
    ocupados = set(columnas) | set(RESULTADOS)
    renombrar = {}
    for col in columnas:
        if col in RESULTADOS:
            nuevo = col + "_original"
            while nuevo in ocupados:
                nuevo += "_original"
            renombrar[col] = nuevo
            ocupados.add(nuevo)
    return renombrar


def lote(archivo):
    modelo = cargar()
    memoria = BytesIO()
    buenas = malas = omitidas = 0
    with TemporaryDirectory() as carpeta:
        raiz = Path(carpeta)
        entrada = raiz / "entrada.csv"
        archivo.save(entrada)
        pred = raiz / "predicciones.csv"
        rechazo = raiz / "predicciones_rechazadas.csv"
        with pred.open("w", encoding="utf-8-sig", newline="") as salida, rechazo.open(
                "w", encoding="utf-8-sig", newline="") as cuarentena:
            for i,b in enumerate(iter_clean_csv(entrada, conservar_originales=True)):
                puntajes = score_dataframe(b.limpias, modelo=modelo)
                puntajes["recomendacion"] = puntajes.alerta_fraude.map({1: "Alerta del modelo — requiere revisión", 0: "Sin alerta del modelo"})
                originales = b.originales_limpias.rename(columns=nombres_originales(b.originales_limpias.columns))
                escribir_csv(originales.join(puntajes[RESULTADOS]), salida, cabecera=i==0)
                escribir_csv(b.rechazadas, cuarentena, cabecera=i==0)
                buenas += len(originales)
                malas += len(b.rechazadas)
                omitidas += len(b.omitidas)
        with ZipFile(memoria, "w", ZIP_DEFLATED) as zip_out:
            for ruta in (pred,rechazo):
                zip_out.write(ruta,ruta.name)
    memoria.seek(0)
    return memoria, buenas, malas, omitidas
