import csv
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import sklearn
from flask import current_app
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.preprocessing import OneHotEncoder

from ..data import schema

ARCHIVO = "modelo_deteccion_fraude.joblib"
RESUMEN = "powerbi_resumen_modelo.csv"


class ModeloNoDisponible(ValueError):
    pass


@dataclass(frozen=True)
class Modelo:
    pipeline: object
    umbral: float
    resumen: dict
    aviso: str


@lru_cache(maxsize=2)
def _pipeline(ruta, version):
    if sklearn.__version__ != "1.6.1":
        raise ModeloNoDisponible("El modelo requiere scikit-learn 1.6.1. "
                                 f"Versión instalada: {sklearn.__version__}.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", InconsistentVersionWarning)
            pipeline = joblib.load(ruta)
        if (set(getattr(pipeline, "feature_names_in_", ())) != set(schema.PIPELINE_COLUMNS)
                or list(getattr(pipeline, "classes_", ())) != [0, 1]):
            raise ModeloNoDisponible("El esquema o las clases del modelo son incompatibles.")
        return pipeline
    except ModeloNoDisponible:
        raise
    except InconsistentVersionWarning as exc:
        raise ModeloNoDisponible("Versión de entrenamiento incompatible. El modelo requiere scikit-learn 1.6.1.") from exc
    except (ImportError, AttributeError) as exc:
        raise ModeloNoDisponible("El modelo referencia una clase o dependencia incompatible. "
                                 "Comprueba el entorno de scikit-learn 1.6.1.") from exc
    except (PermissionError, FileNotFoundError):
        raise
    except Exception as exc:
        raise ModeloNoDisponible("Archivo de modelo dañado o formato joblib inválido. "
                                 "Copia el modelo original en la carpeta configurada.") from exc


def cargar():
    carpeta = Path(current_app.config["MODEL_FILES"])
    ruta = carpeta / ARCHIVO
    try:
        pipeline = _pipeline(ruta, ruta.stat().st_mtime_ns)
    except FileNotFoundError as exc:
        raise ModeloNoDisponible(f"Falta {ARCHIVO}. Copia el archivo en {carpeta}.") from exc
    except PermissionError as exc:
        raise ModeloNoDisponible(f"Sin permiso para leer {ruta}.") from exc
    umbral, resumen, aviso = configuracion_umbral()
    return Modelo(pipeline, umbral, resumen, aviso)


def configuracion_umbral():
    carpeta = Path(current_app.config["MODEL_FILES"])
    try:
        with (carpeta / RESUMEN).open(encoding="utf-8-sig", newline="") as archivo:
            resumen = next(csv.DictReader(archivo))
        umbral = float(resumen["umbral_f1"])
        if not 0.2 <= umbral <= 0.5:
            raise ValueError
        return umbral, resumen, ""
    except (OSError, UnicodeError, StopIteration, KeyError, ValueError, csv.Error):
        return 0.41, {}, f"Revisa {RESUMEN} en {carpeta}. Se usa el umbral 0,41."


def feature_names():
    return list(cargar().pipeline.feature_names_in_)


def known_categories():
    pre = cargar().pipeline.named_steps["preprocesador"]
    for _, transformador, columnas in pre.transformers_:
        pasos = getattr(transformador, "steps", [("", transformador)])
        for _, paso in pasos:
            if isinstance(paso, OneHotEncoder):
                return dict(zip(columnas, map(list, paso.categories_)))
    return {}


def model_info():
    modelo = cargar()
    return dict(algoritmo=type(modelo.pipeline[-1]).__name__, variables=len(modelo.pipeline.feature_names_in_),
                umbral=modelo.umbral, escenario=modelo.resumen.get("escenario"))
