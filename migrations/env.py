from logging.config import fileConfig

from alembic import context
from flask import current_app

config = context.config
fileConfig(config.config_file_name, disable_existing_loggers=False)
extension = current_app.extensions["migrate"]
motor = extension.db.engine
metadatos = extension.db.metadata

if context.is_offline_mode():
    context.configure(url=motor.url, target_metadata=metadatos, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=metadatos, **extension.configure_args)
        with context.begin_transaction():
            context.run_migrations()
