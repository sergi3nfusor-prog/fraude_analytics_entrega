from pathlib import Path

from flask import Flask, redirect, url_for, render_template, request
from flask_login import LoginManager, current_user, login_required
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()


def formato(valor):
    return f"{valor or 0:,.2f}".translate(str.maketrans(",.", ".,"))


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    try:
        saltos = int(str(app.config["TRUSTED_PROXIES"]))
        if saltos < 0:
            raise ValueError
    except ValueError as exc:
        raise RuntimeError("TRUSTED_PROXIES debe ser un entero mayor o igual a cero.") from exc
    if saltos:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=saltos, x_proto=1, x_host=0, x_port=0, x_prefix=0)
    if not (app.config.get("SECRET_KEY") or "").strip():
        raise RuntimeError("Configura SECRET_KEY en .env.")
    if app.config["PRODUCCION"] and not (app.config.get("ADMIN_PASSWORD") or "").strip():
        raise RuntimeError("Configura ADMIN_PASSWORD en producción.")
    app.config.setdefault("CSV_UPLOAD_FOLDER", str(Path(app.instance_path) / "uploads_tmp"))
    if Path(app.config["CSV_UPLOAD_FOLDER"]).is_dir():
        from .data.uploads import carpeta
        with app.app_context():
            carpeta()
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicia sesión para continuar."
    @app.before_request
    def exigir_sesion():
        if request.endpoint and request.endpoint not in {"auth.login", "static"}:
            if not current_user.is_authenticated:
                return login_manager.unauthorized()

    csrf.init_app(app)

    from .auth.routes import auth_bp
    from .cli import create_admin, create_user
    from .data.commands import importar_cli, score_all
    from .dashboard.routes import dashboard_bp
    from .data.routes import data_bp
    from .models import Usuario
    from .prediccion.routes import pred_bp

    @login_manager.user_loader
    def cargar_usuario(identificador):
        usuario = db.session.get(Usuario, int(identificador))
        return usuario if usuario and usuario.is_active else None

    app.register_blueprint(auth_bp)
    from .prediccion.simulacion import sim
    app.register_blueprint(sim)
    app.register_blueprint(pred_bp)
    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")
    app.register_blueprint(data_bp, url_prefix="/data")
    app.cli.add_command(create_admin)
    app.cli.add_command(create_user)
    app.cli.add_command(importar_cli)
    app.cli.add_command(score_all)
    app.add_template_filter(formato, "money")
    app.add_template_filter(lambda valor: formato(valor) + " %", "pct")

    @app.get("/")
    @login_required
    def inicio():
        return redirect(url_for("dashboard.reporte"))

    @app.errorhandler(CSRFError)
    def csrf_invalido(error):
        return render_template("mensaje.html", titulo="Formulario vencido o inválido",
                               detalle="Recarga la página y vuelve a enviarlo."), 400

    @app.errorhandler(403)
    def acceso_denegado(error):
        return render_template("mensaje.html", titulo="Acceso denegado",
                               detalle="Tu rol no tiene permiso para acceder a esta página."), 403

    @app.errorhandler(410)
    def vista_vencida(error):
        return render_template("mensaje.html", titulo="Vista previa finalizada",
                               detalle="Vuelve a seleccionar el CSV para iniciar otra carga."), 410

    @app.errorhandler(413)
    def archivo_grande(error):
        return render_template("mensaje.html", titulo="Archivo demasiado grande",
                               detalle="El límite de carga es de 16 MB."), 413

    return app
