import csv
from itertools import islice
from pathlib import Path

import click
from flask.cli import with_appcontext

from .services import import_transactions_csv, repuntuar, vista_previa
from ..ml.loader import cargar


@click.command("import-csv")
@click.option("--path", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--imputar", is_flag=True)
@click.option("--yes", is_flag=True, help="Confirmar sin pregunta interactiva.")
@with_appcontext
def importar_cli(path, imputar, yes):
    destino = Path("rechazadas.csv")
    try:
        resumen = vista_previa(path, destino, imputar)
        click.echo(" · ".join(f"{k}: {resumen[k]}" for k in
                              ("leidas", "limpias", "corregidas", "rechazadas", "omitidas", "imputadas")))
        with destino.open(encoding="utf-8-sig", newline="") as archivo:
            for fila in islice(csv.DictReader(archivo), 10):
                click.echo(fila["motivo_rechazo"])
        if not resumen["leidas"] or resumen["rechazadas"] == resumen["leidas"]:
            raise ValueError("No hay filas admisibles para confirmar.")
        if (resumen["rechazadas"] + resumen["imputadas"]) / resumen["leidas"] > 0.30:
            click.echo("Atención: más del 30 % de las filas fueron rechazadas o imputadas.")
        click.echo("El modelo se entrenó con un conjunto de referencia; otros datos pueden no ser comparables.")
        modelo = cargar()
        if modelo.aviso:
            click.echo(modelo.aviso)
        if not yes and not click.confirm("¿Confirmar la carga?"):
            return
        final = import_transactions_csv(path, destino, imputar=imputar)
        click.echo(f"Insertadas: {final['insertadas']} · Alertas: {final['alertas']}")
    except (ValueError, OSError, csv.Error) as exc:
        raise click.ClickException(str(exc)) from exc


@click.command("score-all")
@with_appcontext
def score_all():
    try:
        click.echo(f"Transacciones puntuadas: {repuntuar()}")
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
