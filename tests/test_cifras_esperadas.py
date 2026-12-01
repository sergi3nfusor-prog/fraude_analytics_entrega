"""Contrato real de limpieza. FRAUDE_CSV indica el archivo externo de transacciones."""
import os
from collections import Counter
from pathlib import Path

import pytest

from app.data.cleaning import iter_clean_csv


def test_cifras_csv_real():
    ruta = Path(os.environ.get("FRAUDE_CSV", "synthetic_fraud_dataset.csv"))
    if not ruta.is_file():
        pytest.skip("CSV sintético real no disponible")
    avisos, particiones, totales, positivos = Counter(), Counter(), Counter(), Counter()
    leidas = limpias = rechazadas = omitidas = positivos_prueba = 0
    for bloque in iter_clean_csv(ruta):
        assert bloque.filas_corregidas == 0
        df = bloque.limpias
        leidas += bloque.filas_leidas
        limpias += len(df)
        rechazadas += len(bloque.rechazadas)
        omitidas += len(bloque.omitidas)
        avisos.update(bloque.avisos)
        particiones.update(df.particion)
        positivos_prueba += int(df.loc[df.particion == "prueba", "fraud_label"].sum())
        totales.update(df.failed_transaction_count_7d)
        positivos.update(df.loc[df.fraud_label == 1, "failed_transaction_count_7d"])
    assert (leidas, limpias, rechazadas, omitidas) == (50000, 50000, 0, 0)
    assert avisos["Fin de semana distinto del calendario"] == 20755
    assert avisos["Importe en cero"] == 2
    assert avisos["Importe mayor al saldo"] == 1
    assert particiones == {"entrenamiento": 33375, "prueba": 16625}
    assert positivos_prueba == 5315
    assert [round(100 * positivos[i] / totales[i], 1) for i in range(5)] == [15.4,15.4,14.5,15.7,100.0]
