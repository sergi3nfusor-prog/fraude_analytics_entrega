"""Vista previa local de Fase 2: python -m app.data.preview --help."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

from .cleaning import iter_clean_csv
from .export_csv import escribir_csv


def revisar(path, destino, imputar=False, chunksize=2000, *, ids_existentes=(), procesar=None):
    if Path(path).resolve() == Path(destino).resolve():
        raise ValueError("Elige una salida distinta del archivo original.")
    totales = dict(leidas=0, limpias=0, corregidas=0, rechazadas=0, omitidas=0, imputadas=0)
    avisos, particiones, reglas = Counter(), Counter(), Counter()
    extras = ()
    temporal = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8-sig", newline="", delete=False,
                                dir=Path(destino).parent) as salida:
            temporal = Path(salida.name)
            for i, bloque in enumerate(iter_clean_csv(path, imputar, chunksize=chunksize,
                                                     ids_existentes=ids_existentes)):
                escribir_csv(bloque.rechazadas, salida, cabecera=i == 0)
                totales["leidas"] += bloque.filas_leidas
                totales["limpias"] += len(bloque.limpias)
                totales["corregidas"] += bloque.filas_corregidas
                totales["rechazadas"] += len(bloque.rechazadas)
                totales["omitidas"] += len(bloque.omitidas)
                totales["imputadas"] += int(bloque.limpias["imputada"].sum())
                avisos.update(bloque.avisos)
                particiones.update(bloque.limpias["particion"])
                extras = bloque.columnas_sobrantes
                if procesar and not bloque.limpias.empty:
                    procesar(bloque.limpias)
                for linea in bloque.bitacora:
                    reglas[linea["decision"], linea["regla"]] += linea["filas_afectadas"]
        temporal.replace(destino)
    finally:
        if temporal:
            temporal.unlink(missing_ok=True)
    return {**totales, "avisos": dict(avisos), "particiones": dict(particiones),
            "columnas_sobrantes": list(extras),
            "bitacora": [dict(decision=d, regla=r, filas_afectadas=n)
                         for (d, r), n in sorted(reglas.items())]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Revisar un CSV sin insertar ni puntuar.")
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--rechazadas", type=Path, default=Path("rechazadas.csv"))
    parser.add_argument("--imputar", action="store_true")
    args = parser.parse_args()
    try:
        resumen = revisar(args.archivo, args.rechazadas, args.imputar)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"No se pudo revisar el CSV: {error}\n")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
