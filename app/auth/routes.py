from datetime import timedelta
from functools import wraps
from urllib.parse import unquote, urlsplit

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, select
from werkzeug.security import check_password_hash

from .. import db
from ..forms import LoginForm
from ..models import BitacoraAcceso, Usuario, ahora_utc

auth_bp = Blueprint("auth", __name__)


def log_access(action, detail, user=None):
    db.session.add(BitacoraAcceso(
        accion=action, detalle=detail[:255], ip=request.remote_addr,
        usuario_id=user.id if user else None,
    ))


def role_required(role):
    def decorar(vista):
        @wraps(vista)
        @login_required
        def protegida(*args, **kwargs):
            if not current_user.has_role(role):
                abort(403)
            return vista(*args, **kwargs)
        return protegida
    return decorar


def destino_interno(destino):
    ruta = unquote(destino)
    if (not ruta.startswith("/") or ruta.startswith("//") or "\\" in ruta
            or any(ord(c) < 32 or ord(c) == 127 for c in ruta)):
        return None
    return destino if not urlsplit(ruta).netloc else None


def intentos_recientes(ip):
    # Una fila estable coordina los procesos durante el conteo y registro en PostgreSQL.
    db.session.execute(select(Usuario.id).order_by(Usuario.id).limit(1).with_for_update()).first()
    consulta = select(func.count()).select_from(BitacoraAcceso).where(
        BitacoraAcceso.ip == ip, BitacoraAcceso.accion == "login_failed",
        BitacoraAcceso.fecha_hora > ahora_utc() - timedelta(minutes=5),
    )
    return db.session.scalar(consulta)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.reporte"))
    form = LoginForm()
    if request.method == "POST":
        fallos = intentos_recientes(request.remote_addr)
        if fallos < 5:
            usuario = None
            if form.validate_on_submit():
                usuario = db.session.scalar(select(Usuario).where(
                    Usuario.username == form.username.data.strip()))
            if usuario and usuario.is_active and check_password_hash(usuario.password_hash, form.password.data):
                login_user(usuario, remember=form.recordar.data)
                usuario.ultimo_acceso = ahora_utc()
                log_access("login", "Inicio de sesión", usuario)
                db.session.commit()
                flash("Sesión iniciada.", "success")
                return redirect(destino_interno(request.args.get("next", "")) or url_for("dashboard.reporte"))
            log_access("login_failed", "Intento de acceso fallido", usuario)
            db.session.commit()
            fallos += 1
        if fallos >= 5:
            flash("Demasiados intentos. Vuelve a intentarlo en cinco minutos.", "warning")
            return render_template("login.html", form=form), 429
        flash("Credenciales inválidas o usuario inactivo", "warning")
    return render_template("login.html", form=form)


@auth_bp.post("/logout")
@login_required
def logout():
    log_access("logout", "Cierre de sesión", current_user)
    db.session.commit()
    logout_user()
    flash("Sesión cerrada.", "success")
    return redirect(url_for("auth.login"))
