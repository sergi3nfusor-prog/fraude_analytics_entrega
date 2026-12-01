import csv

import pandas as pd
import pytest

from app.data import schema as s
from app.data.cleaning import clean_dataframe, iter_clean_csv
from app.data.preview import revisar


def fila(id="A", **cambios):
    return {**s.IMPUTATION, "Transaction_ID": id, "Timestamp": "2023-09-01 15:10:00",
            **cambios}


def archivo(tmp_path, filas):
    ruta = tmp_path / "entrada.csv"
    pd.DataFrame(filas).to_csv(ruta, index=False, encoding="utf-8-sig")
    return ruta


def test_mixto_sin_etiqueta(tmp_path):
    ruta = archivo(tmp_path, [fila(Transaction_Type=" POS ", Transaction_Amount="4,25"),
                              fila("B", Timestamp="2023-02-30 00:00:00", Card_Age="-1.5"),
                              fila("C", IP_Address_Flag="2", Transaction_Amount="inf"),
                              fila("D", Transaction_Type="pos", Timestamp="2024-01-01 00:00:00")])
    original = ruta.read_bytes()
    salida = tmp_path / "rechazadas.csv"
    resumen = revisar(ruta, salida, chunksize=1)
    assert (resumen["leidas"], resumen["limpias"], resumen["rechazadas"]) == (4, 2, 2)
    assert resumen["avisos"]["Categoría no vista"] == 1
    assert resumen["particiones"] == {"prueba": 1, "nueva": 1}
    with salida.open(encoding="utf-8-sig", newline="") as f:
        malas = list(csv.DictReader(f))
    assert [r["Transaction_ID"] for r in malas] == ["B", "C"]
    assert all(x in malas[0]["motivo_rechazo"] for x in ("fecha inválida", "negativo", "entero"))
    assert "IP_Address_Flag" in malas[1]["motivo_rechazo"] and "no finito" in malas[1]["motivo_rechazo"]
    buenas = pd.concat([b.limpias for b in iter_clean_csv(ruta) if len(b.limpias)])
    assert buenas["fraud_label"].isna().all()
    assert buenas["transaction_type"].tolist() == ["POS", "pos"]
    assert float(buenas.iloc[0]["transaction_amount"]) == 4.25
    assert buenas.iloc[0][["mes","hora","dia_semana","fin_semana_calculado"]].tolist() == [9,15,4,0]
    assert ruta.read_bytes() == original


def test_conflicto_global_y_omitidas(tmp_path):
    filas = [fila("A"), fila("B"), fila("A"), fila("C"), fila("B"), fila("A", Card_Age=9)]
    bloques = list(iter_clean_csv(archivo(tmp_path, filas), chunksize=2, ids_existentes={"C"}))
    assert [id_tx for b in bloques for id_tx in b.limpias.transaction_id] == ["B"]
    assert pd.concat([b.rechazadas for b in bloques]).Transaction_ID.tolist() == ["A"] * 3
    assert pd.concat([b.omitidas for b in bloques]).motivo_omision.tolist() == ["Ya cargada", "Duplicado exacto"]


@pytest.mark.parametrize("imputar", [True, False])
def test_imputacion(imputar):
    df = pd.DataFrame([fila(Device_Type=" ", Card_Age=None), fila("B", Transaction_Distance="error"),
                       fila("C", Timestamp=""), fila("", Card_Age=None)])
    resultado = clean_dataframe(df, imputar)
    assert len(resultado.limpias) == int(imputar)
    if imputar:
        limpia = resultado.limpias.iloc[0]
        assert limpia.imputada and limpia.device_type == "Mobile" and limpia.card_age == 120
    assert "Transaction_ID: valor vacío" in resultado.rechazadas.iloc[-1].motivo_rechazo


def test_esquema_y_avisos():
    df = pd.DataFrame([fila(Is_Weekend="1", Account_Balance="-1", Transaction_Amount=0, extra="x")])
    df = df.rename(columns={"Transaction_ID": "\ufeffTransaction_ID "})
    res = clean_dataframe(df[df.columns[::-1]])
    assert res.columnas_sobrantes == ("extra",)
    assert set(res.avisos) == {"Importe en cero", "Importe mayor al saldo", "Fin de semana distinto del calendario"}
    assert "extra" not in res.limpias and res.limpias.attrs["limpieza_fraude"]
    with pytest.raises(ValueError, match="Transaction_ID.*Timestamp"):
        clean_dataframe(df.drop(columns=["Timestamp", "\ufeffTransaction_ID "]))


@pytest.mark.parametrize("cambios", [{"Risk_Score": 1.1}, {"Fraud_Label": -1},
                                    {"Failed_Transaction_Count_7d": "1,25"}, {"Transaction_Distance": -1},
                                    {"Transaction_Amount": -2}, {"IP_Address_Flag": "NaN"}])
def test_cuarentena(cambios):
    res = clean_dataframe(pd.DataFrame([fila(**cambios)]), imputar=True)
    assert len(res.rechazadas) == 1 and res.limpias.empty
    assert next(iter(cambios)) in res.rechazadas.iloc[0].motivo_rechazo


def test_iqr_y_cortes():
    res = clean_dataframe(pd.DataFrame([fila(Timestamp="2023-08-31 23:59:59", Transaction_Amount=99999),
                                       fila("B", Timestamp="2023-12-31 23:59:59")]))
    assert res.avisos == {"Valor atípico (1,5 × IQR)": 1}
    assert res.limpias.particion.tolist() == ["entrenamiento", "prueba"]


def test_estructura_csv(tmp_path):
    ruta = archivo(tmp_path, [fila()])
    with ruta.open("a") as f:
        f.write("fila,truncada\n")
    destino = tmp_path / "rechazadas.csv"
    with pytest.raises(ValueError, match="Cantidad de campos"):
        revisar(ruta, destino)
    assert not destino.exists()
    with pytest.raises(ValueError, match="distinta"):
        revisar(ruta, ruta)


def test_limite_tamano(tmp_path):
    ruta = tmp_path / "grande.csv"
    with ruta.open("wb") as f:
        f.truncate(s.MAX_BYTES + 1)
    with pytest.raises(ValueError, match="16 MB"):
        list(iter_clean_csv(ruta))

def test_correcciones_reales_csv(tmp_path):
    filas = [fila("A"), fila("B"), fila("C")]
    salida = tmp_path / "rechazadas.csv"
    assert revisar(archivo(tmp_path, filas), salida)["corregidas"] == 0
    filas[0].update(Device_Type=" Mobile ", Transaction_Amount=" 12,50 ")
    filas[1].update(Location="\ufeffTokyo")
    assert revisar(archivo(tmp_path, filas), salida)["corregidas"] == 2
