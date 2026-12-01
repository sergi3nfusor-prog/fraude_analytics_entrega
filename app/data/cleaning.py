"""Limpieza compartida. No importa modelos ni abre conexiones a la base."""
import csv
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

from . import schema as s
from .export_csv import escribir_csv


@dataclass
class CleanResult:
    limpias: pd.DataFrame
    rechazadas: pd.DataFrame
    omitidas: pd.DataFrame
    bitacora: list
    avisos: dict
    filas_corregidas: int
    columnas_sobrantes: tuple
    originales_limpias: pd.DataFrame | None = None

    @property
    def filas_leidas(self):
        return len(self.limpias) + len(self.rechazadas) + len(self.omitidas)

    def guardar_rechazadas(self, destino):
        escribir_csv(self.rechazadas, destino)


def _huella(df):
    valores = pd.util.hash_pandas_object(df, index=True).values.tobytes()
    return hashlib.sha256(repr(tuple(df.columns)).encode() + valores).hexdigest()


def es_limpio(df):
    return df.attrs.get("limpieza_fraude") is True and df.attrs.get("_huella") == _huella(df)


def texto(valor):
    if pd.isna(valor):
        return ""
    return str(valor).strip().strip("\ufeff").strip()


def cabeceras(columnas):
    nombres = [texto(col) for col in columnas]
    if "" in nombres or len(nombres) != len(set(nombres)):
        raise ValueError("Hay cabeceras vacías o repetidas.")
    faltan = [col for col in s.REQUIRED_COLUMNS if col not in nombres]
    if faltan:
        raise ValueError("Faltan columnas obligatorias: " + ", ".join(faltan))
    return nombres


class Indice:
    """Una huella por ID permite detectar conflictos incluso en el último bloque."""

    def __init__(self):
        self.huellas = {}
        self.conflictos = set()
        self.vistos = set()

    def registrar(self, fila):
        clave = texto(fila["Transaction_ID"])
        if clave:
            valores = [texto(fila.get(col)) for col in s.COLUMNS]
            huella = hashlib.sha256(json.dumps(valores, ensure_ascii=False).encode()).digest()
            if self.huellas.setdefault(clave, huella) != huella:
                self.conflictos.add(clave)


def numero(col, valor, motivos):
    try:
        num = Decimal(valor.replace(",", "."))
        if not num.is_finite() or not math.isfinite(float(num)):
            raise ValueError
    except (InvalidOperation, ValueError, OverflowError):
        motivos.append(f"{col}: valor no numérico o no finito")
        return None
    if col in s.NONNEGATIVE and num < 0:
        motivos.append(f"{col}: valor negativo")
    if col in s.BINARY and num not in (0, 1):
        motivos.append(f"{col}: se requiere 0 o 1")
    if col in s.INTEGER and num != num.to_integral_value():
        motivos.append(f"{col}: se requiere un entero")
    if col == "Risk_Score" and not 0 <= num <= 1:
        motivos.append(f"{col}: fuera de [0, 1]")
    if col in s.INTEGER and num == num.to_integral_value():
        return int(num)
    return num


def convertir(fila, imputar):
    datos, errores, cambios = {}, [], set()
    imputada = False
    id_invalido = False
    for col in s.COLUMNS:
        original = fila.get(col)
        valor = texto(original)
        if isinstance(original, str) and valor != original:
            cambios.add("Espacios o BOM retirados")
        if not valor and imputar and col in s.IMPUTATION:
            valor = str(s.IMPUTATION[col])
            imputada = True

        if not valor:
            if col in s.REQUIRED_COLUMNS:
                errores.append(f"{col}: valor vacío")
            convertido = None
        elif col in s.ID_COLUMNS:
            convertido = valor
            if len(valor) > s.ID_MAX_LENGTH or not all(
                    c.isalpha() or c.isdecimal() or c in "_.-" for c in valor):
                errores.append(f"{col}: ID inválido (máximo 64 letras, dígitos, _, - o .)")
                id_invalido = True
        elif col in s.NUMERIC:
            convertido = numero(col, valor, errores)
            if "," in valor:
                cambios.add("Coma decimal normalizada")
        elif col == "Timestamp":
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", valor):
                    raise ValueError
                convertido = datetime.fromisoformat(valor)
            except ValueError:
                errores.append("Timestamp: fecha inválida")
                convertido = None
        else:
            convertido = valor
        datos[col] = convertido
    return datos, errores, cambios, imputada, id_invalido


def completar(datos, imputada):
    fecha = datos["Timestamp"]
    fin = int(fecha.weekday() >= 5)
    particion = "entrenamiento" if fecha < s.TEST_START else "prueba"
    avisos = []
    if not s.TRAIN_START <= fecha < s.NEW_START:
        particion = "nueva"
        avisos.append("Fecha fuera del periodo de entrenamiento y prueba")
    if datos["Is_Weekend"] is not None and datos["Is_Weekend"] != fin:
        avisos.append("Fin de semana distinto del calendario")
    if datos["Transaction_Amount"] == 0:
        avisos.append("Importe en cero")
    if datos["Account_Balance"] is not None and datos["Transaction_Amount"] > datos["Account_Balance"]:
        avisos.append("Importe mayor al saldo")
    if any(datos[col] not in categorias for col, categorias in s.CATEGORIES.items()):
        avisos.append("Categoría no vista")
    for col, (q1, q3) in s.QUARTILES.items():
        margen = 1.5 * (q3 - q1)
        if not q1 - margen <= float(datos[col]) <= q3 + margen:
            avisos.append("Valor atípico (1,5 × IQR)")
            break
    limpia = {s.TO_DB[col]: valor for col, valor in datos.items()}
    limpia.update(mes=fecha.month, hora=fecha.hour, dia_semana=fecha.weekday(),
                  fin_semana_calculado=fin, particion=particion, imputada=imputada,
                  avisos=" | ".join(avisos))
    return limpia, avisos


def con_motivo(filas, columnas, columna_motivo):
    # Conservar también las columnas extra del archivo en la descarga de cuarentena.
    originales = list(columnas)
    ocupados = set(originales) | {columna_motivo}
    if columna_motivo in originales:
        alternativo = columna_motivo + "_original"
        while alternativo in ocupados:
            alternativo += "_original"
        originales[originales.index(columna_motivo)] = alternativo
    return pd.DataFrame(filas, columns=[*originales, columna_motivo])


def limpiar_bloque(df, indice, existentes, imputar, conservar_originales=False):
    limpias, rechazadas, omitidas = [], [], []
    originales = []
    registro, conteo_avisos = Counter(), Counter()
    corregidas = 0
    extras = tuple(col for col in df.columns if col not in s.COLUMNS)
    if extras:
        registro["Ignorar", "Columnas sobrantes: " + ", ".join(extras)] = len(df)
    for fila in df.to_dict("records"):
        clave = texto(fila["Transaction_ID"])
        datos, motivos, cambios, imputada, id_invalido = convertir(fila, imputar)
        omision = None
        if clave in indice.conflictos:
            motivos.append("Transaction_ID: contenido en conflicto")
        elif not id_invalido and clave and clave in existentes:
            omision = "Ya cargada"
        elif not id_invalido and clave and clave in indice.vistos:
            omision = "Duplicado exacto"
        indice.vistos.add(clave)
        if omision:
            omitidas.append([*fila.values(), omision])
            registro["Omitir", omision] += 1
        elif motivos:
            rechazadas.append([*fila.values(), " | ".join(motivos)])
            for motivo in motivos:
                registro["Cuarentena", motivo] += 1
        else:
            limpia, avisos = completar(datos, imputada)
            limpias.append(limpia)
            if conservar_originales:
                originales.append(fila)
            if imputada:
                registro["Imputar", "Vacíos imputados"] += 1
            corregidas += bool(cambios)
            for cambio in cambios:
                registro["Corregir", cambio] += 1
            conteo_avisos.update(avisos)
            for aviso in avisos:
                registro["Avisar", aviso] += 1
    columnas = [*s.TO_DB.values(), "particion", "imputada", "avisos"]
    df_limpias = pd.DataFrame(limpias, columns=columnas)
    df_limpias.attrs["limpieza_fraude"] = True
    df_limpias.attrs["_huella"] = _huella(df_limpias)
    bitacora = [dict(regla=regla, filas_afectadas=n, decision=decision)
                for (decision, regla), n in sorted(registro.items())]
    return CleanResult(df_limpias, con_motivo(rechazadas, df.columns, "motivo_rechazo"),
                       con_motivo(omitidas, df.columns, "motivo_omision"),
                       bitacora, dict(conteo_avisos), corregidas, extras,
                       pd.DataFrame(originales, columns=df.columns) if conservar_originales else None)


def clean_dataframe(df, imputar=False, *, ids_existentes=()):
    normalizado = df.set_axis(cabeceras(df.columns), axis=1)
    indice = Indice()
    for fila in normalizado.to_dict("records"):
        indice.registrar(fila)
    return limpiar_bloque(normalizado, indice, set(ids_existentes), imputar)


def iter_clean_csv(path, imputar=False, *, chunksize=2000, ids_existentes=(), conservar_originales=False):
    """Dos pasadas por el mismo archivo. Entrega resultados por bloque sin insertar filas."""
    ruta = Path(path)
    if ruta.suffix.lower() != ".csv":
        raise ValueError("Se requiere un archivo .csv.")
    if ruta.stat().st_size > s.MAX_BYTES:
        raise ValueError("El CSV supera el límite de 16 MB.")
    if chunksize < 1:
        raise ValueError("El tamaño del bloque debe ser positivo.")
    indice = Indice()
    existentes = set(ids_existentes)
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.reader(archivo, strict=True)
        columnas = cabeceras(next(lector, []))
        for valores in lector:
            if not valores:
                continue
            if len(valores) != len(columnas):
                raise ValueError(f"Cantidad de campos incorrecta en línea {lector.line_num}.")
            indice.registrar(dict(zip(columnas, valores)))
        archivo.seek(0)
        with pd.read_csv(archivo, names=columnas, header=0, dtype=str, na_filter=False,
                         engine="python", chunksize=chunksize) as bloques:
            for bloque in bloques:
                yield limpiar_bloque(bloque, indice, existentes, imputar, conservar_originales)
