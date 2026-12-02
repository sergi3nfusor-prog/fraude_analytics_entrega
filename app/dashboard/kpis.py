def entero(n):
    return f"{n:,}".replace(",", ".")


def porcentaje(n):
    return f"{n:.2f}".replace(".", ",") + " %"


def tarjeta(titulo, valor, detalle, icono, tono):
    return dict(title=titulo, value=valor, detail=detalle, icon=icono, tone=tono)


def reporte_kpis(cifras, umbral):
    total, alertas, etiquetadas, fraudes, detectados, falsas = cifras
    tasa = porcentaje(100 * alertas / total) if total else "—"
    recall = porcentaje(100 * detectados / fraudes) if fraudes else "—"
    return [
        tarjeta("Transacciones evaluadas", entero(total), "En la selección", "fa-list", "cafe"),
        tarjeta("Alertas emitidas", entero(alertas), f"{tasa} · Umbral {umbral:.2f}".replace(".", ","),
                "fa-bell", "dorado"),
        tarjeta("Etiquetas sintéticas detectadas / total de etiquetas positivas", f"{entero(detectados)} / {entero(fraudes)}" if etiquetadas else "—",
                f"Recall {recall}" if etiquetadas else "Sin etiquetas de referencia", "fa-check", "oliva"),
        tarjeta("Alertas con etiqueta negativa", entero(falsas) if etiquetadas else "—",
                "Con etiqueta conocida" if etiquetadas else "Sin etiquetas de referencia", "fa-flag", "arcilla"),
    ]


def alertas_kpis(estados):
    titulos = {"pendiente":"Pendientes", "en_revision":"En revisión", "confirmada":"Alertas confirmadas en revisión manual", "descartada":"Descartadas"}
    return [tarjeta(titulos[k], entero(n), "Alertas", i, tono)
            for (k,n), i, tono in zip(estados.items(), ("fa-clock","fa-search","fa-check","fa-minus"),
                                      ("dorado","cafe","oliva","arcilla"))]
