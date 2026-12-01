from datetime import datetime, timezone

from flask_login import UserMixin

from . import db


def ahora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"
    __table_args__ = (
        db.CheckConstraint("rol IN ('admin','analista')", name="ck_usuario_rol"),
        db.CheckConstraint("estado IN ('activo','inactivo')", name="ck_usuario_estado"),
    )
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    nombre_completo = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(16), nullable=False)
    estado = db.Column(db.String(16), nullable=False, default="activo")
    fecha_creacion = db.Column(db.DateTime, nullable=False, default=ahora_utc)
    ultimo_acceso = db.Column(db.DateTime)

    @property
    def is_active(self):
        return self.estado == "activo"

    def has_role(self, role):
        return self.rol == role


class BitacoraAcceso(db.Model):
    __tablename__ = "bitacora_acceso"
    __table_args__ = (db.Index("ix_bitacora_intentos", "ip", "accion", "fecha_hora"),)
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.ForeignKey("usuarios.id"))
    fecha_hora = db.Column(db.DateTime, nullable=False, default=ahora_utc)
    ip = db.Column(db.String(45))
    accion = db.Column(db.String(32), nullable=False)
    detalle = db.Column(db.String(255))


class CargaDatos(db.Model):
    __tablename__ = "cargas_datos"
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.ForeignKey("usuarios.id"))
    fecha_hora = db.Column(db.DateTime, nullable=False, default=ahora_utc)
    archivo = db.Column(db.String(255), nullable=False)
    imputar = db.Column(db.Boolean, nullable=False, default=False)
    filas_leidas = db.Column(db.Integer, nullable=False, default=0)
    filas_limpias = db.Column(db.Integer, nullable=False, default=0)
    filas_corregidas = db.Column(db.Integer, nullable=False, default=0)
    filas_rechazadas = db.Column(db.Integer, nullable=False, default=0)
    filas_omitidas = db.Column(db.Integer, nullable=False, default=0)
    filas_insertadas = db.Column(db.Integer, nullable=False, default=0)
    alertas = db.Column(db.Integer, nullable=False, default=0)
    bitacora_limpieza = db.Column(db.JSON, nullable=False, default=list)


class Transaccion(db.Model):
    __tablename__ = "transacciones"
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.String(128), unique=True, nullable=False)
    user_id = db.Column(db.String(128))
    transaction_amount = db.Column(db.Numeric(20, 6), nullable=False)
    transaction_type = db.Column(db.String(128), nullable=False, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    account_balance = db.Column(db.Numeric(20, 6))
    device_type = db.Column(db.String(128), nullable=False, index=True)
    location = db.Column(db.String(128), nullable=False)
    merchant_category = db.Column(db.String(128), nullable=False)
    ip_address_flag = db.Column(db.SmallInteger, nullable=False)
    previous_fraudulent_activity = db.Column(db.SmallInteger)
    daily_transaction_count = db.Column(db.Integer)
    avg_transaction_amount_7d = db.Column(db.Numeric(20, 6))
    failed_transaction_count_7d = db.Column(db.Integer, nullable=False)
    card_type = db.Column(db.String(128), nullable=False)
    card_age = db.Column(db.Integer, nullable=False)
    transaction_distance = db.Column(db.Float, nullable=False)
    authentication_method = db.Column(db.String(128), nullable=False)
    risk_score = db.Column(db.Numeric(18, 16))
    is_weekend = db.Column(db.SmallInteger)
    fraud_label = db.Column(db.SmallInteger)
    mes = db.Column(db.SmallInteger, nullable=False, index=True)
    hora = db.Column(db.SmallInteger, nullable=False)
    dia_semana = db.Column(db.SmallInteger, nullable=False)
    fin_semana_calculado = db.Column(db.SmallInteger, nullable=False)
    particion = db.Column(db.String(20), nullable=False, index=True)
    imputada = db.Column(db.Boolean, nullable=False, default=False)
    avisos = db.Column(db.Text)
    probabilidad_fraude = db.Column(db.Numeric(18, 16), nullable=False)
    alerta_fraude = db.Column(db.SmallInteger, nullable=False, index=True)
    nivel_riesgo = db.Column(db.String(16), nullable=False, index=True)
    recomendacion = db.Column(db.String(60), nullable=False)
    lote_id = db.Column(db.ForeignKey("cargas_datos.id"), nullable=False)


class EstadoAlerta(db.Model):
    __tablename__ = "estados_alerta"
    __table_args__ = (
        db.CheckConstraint("estado IN ('pendiente','en_revision','confirmada','descartada')",
                           name="ck_alerta_estado"),
    )
    id = db.Column(db.Integer, primary_key=True)
    transaccion_id = db.Column(db.ForeignKey("transacciones.id"), nullable=False, unique=True)
    estado = db.Column(db.String(20), nullable=False, default="pendiente", index=True)
    nota = db.Column(db.String(300))
    usuario_id = db.Column(db.ForeignKey("usuarios.id"), nullable=False)
    actualizado = db.Column(db.DateTime, nullable=False, default=ahora_utc, onupdate=ahora_utc)
