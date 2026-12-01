import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from . import db
from .models import Usuario


def guardar_usuario(username, email, nombre, rol):
    if not username.strip() or not email.strip() or not nombre.strip():
        raise click.ClickException("Completa usuario, correo y nombre.")
    if len(username) > 80 or len(email) > 254 or len(nombre) > 150:
        raise click.ClickException("Usuario, correo o nombre demasiado largo.")
    usuario = db.session.scalar(select(Usuario).where(Usuario.username == username.strip()))
    if usuario and (rol != "admin" or usuario.rol != "admin"):
        raise click.ClickException("El nombre de usuario ya está registrado.")
    clave = click.prompt("Contraseña (mínimo 8 caracteres)", hide_input=True,
                         confirmation_prompt="Repite la contraseña")
    if len(clave) < 8:
        raise click.ClickException("La contraseña requiere al menos 8 caracteres.")
    if usuario is None:
        usuario = Usuario(username=username.strip(), rol=rol)
        db.session.add(usuario)
    usuario.nombre_completo = nombre.strip()
    usuario.email = email.strip()
    usuario.estado = "activo"
    usuario.password_hash = generate_password_hash(clave)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise click.ClickException("El usuario o correo ya está registrado.") from None
    click.echo("Cuenta guardada.")


@click.command("create-admin")
@with_appcontext
def create_admin():
    guardar_usuario(current_app.config["ADMIN_USERNAME"], current_app.config["ADMIN_EMAIL"],
                    "Administrador", "admin")


@click.command("create-user")
@click.option("--username", prompt="Usuario")
@click.option("--email", prompt="Correo")
@click.option("--nombre", prompt="Nombre completo")
@with_appcontext
def create_user(username, email, nombre):
    guardar_usuario(username, email, nombre, "analista")
