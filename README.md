# Fraude Analytics

Prototipo analítico para clasificación y visualización del riesgo. Usa Flask, PostgreSQL o SQLite, migraciones Alembic y un pipeline de scikit-learn entrenado con transacciones sintéticas. El [manual de uso](MANUAL_USO.md) explica la importación, las alertas y los dos flujos de predicción.

## Instalar en Windows

Se usó **CPython 3.13.0 de 64 bits**. Abre PowerShell en la carpeta extraída `fraude_analytics`. Para una instalación nueva:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python -c "from pathlib import Path; import secrets; p=Path('.env'); p.write_text(p.read_text().replace('SECRET_KEY=', 'SECRET_KEY='+secrets.token_hex(32), 1))"
```

La configuración local usa `sqlite:///fraude.db` dentro de `instance/`. Para PostgreSQL, crea una base y un usuario con permisos sobre su esquema y establece en `.env` la variable `DATABASE_URL=postgresql+psycopg2://USUARIO:CLAVE@localhost:5432/BASE`. Codifica los caracteres reservados de la contraseña para una URL. Configura `ADMIN_USERNAME` y `ADMIN_EMAIL` antes de crear el administrador.

### Incorporar los archivos académicos

```powershell
Expand-Archive "$HOME\Downloads\paquete_fraude_analytics.zip" -DestinationPath ..\insumos_fraude -Force
$paquete = (Resolve-Path ..\insumos_fraude\paquete_fraude_analytics).Path
Copy-Item "$paquete\model_files\modelo_deteccion_fraude.joblib" .\model_files\
$env:FRAUDE_CSV = "$paquete\datos\synthetic_fraud_dataset.csv"
$env:FRAUDE_REFERENCIA = "$paquete\referencia\powerbi_resultados_transacciones.csv"
```

Los dos CSV de resumen y comparación ya están en `model_files/`. Puedes configurar una carpeta alternativa con `MODEL_FILES`. Carga únicamente el joblib del paquete académico o un artefacto propio de procedencia verificada. La deserialización de joblib requiere confiar en su origen. El entorno del modelo usa **scikit-learn==1.6.1**.

### Migrar, crear cuentas y arrancar

```powershell
.\.venv\Scripts\python -m flask --app run db upgrade
.\.venv\Scripts\python -m flask --app run create-admin
.\.venv\Scripts\python -m flask --app run create-user --username analista --email analista@example.invalid --nombre Analista
.\.venv\Scripts\python -m flask --app run import-csv --path "$env:FRAUDE_CSV"
.\.venv\Scripts\python run.py
```

Abre http://127.0.0.1:5000. Las cuentas usan las contraseñas que introduces por consola. `create-admin` también actualiza al administrador existente. En los siguientes arranques basta el último comando.

**Actualización desde Fase 5.** Conserva tu base, `.env`, entorno y archivos del modelo. Instala las dependencias finales y ejecuta `db upgrade` con una copia de respaldo de la base. La revisión `0002` cambia a `nueva` las filas históricas anteriores a enero de 2023. La validación de ID se aplica al limpiar archivos. La migración conserva los ID originales de cargas previas. Abre una nueva vista previa si tenías una pendiente antes de actualizar.

## Gunicorn y HTTPS detrás de un proxy

Gunicorn se instala con `requirements.txt` en Linux. Para un despliegue con Nginx y Gunicorn en el mismo servidor, termina TLS en Nginx y configura en `.env`:

```dotenv
APP_ENV=produccion
COOKIE_SECURE=1
TRUSTED_PROXIES=1
```

Configura también `SECRET_KEY`, `ADMIN_PASSWORD` y `DATABASE_URL` con valores privados del entorno. El arranque valida las dos primeras variables. La contraseña efectiva de la cuenta se introduce en `create-admin`. En Linux, desde el directorio del proyecto y con el entorno virtual activo:

```bash
python -m pip install -r requirements.txt
python -m flask --app run db upgrade
gunicorn --bind 127.0.0.1:8000 --workers 2 --timeout 120 --forwarded-allow-ips='' run:app
```

Ejemplo de bloque dentro de un servidor HTTPS de Nginx con certificado y nombre de dominio ya configurados:

```nginx
location / {
    client_max_body_size 16m;
    proxy_read_timeout 120s;
    proxy_set_header Host $server_name;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:8000;
}
```

**TRUSTED_PROXIES cuenta saltos.** El valor predeterminado `0` deja ProxyFix desactivado. En acceso directo, la bitácora y el límite de login usan la IP de la conexión. Con valor `1`, el ejemplo sobrescribe las cabeceras recibidas del cliente. Con varios proxies, configura el número exacto de valores añadidos por los saltos de confianza en `X-Forwarded-For`. El proxy de borde debe sobrescribir la cadena externa; los siguientes añaden su salto. El último proxy debe fijar un único `X-Forwarded-Proto` con el esquema externo validado. La aplicación usa esos valores para IP y esquema. Host, puerto y prefijo reenviados quedan fuera de ProxyFix. Restringe el acceso al puerto de Gunicorn al proxy. Un conteo de saltos por sí solo no autentica al emisor. [Werkzeug](https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/) · [Gunicorn](https://gunicorn.org/deploy/)

## Pruebas y comprobación del modelo

Con `FRAUDE_CSV` y `FRAUDE_REFERENCIA` configuradas como arriba, y el joblib en su carpeta:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m pytest -q -rs
```

Las pruebas unitarias usan SQLite en memoria y un pipeline sintético identificado como ejemplo. Las pruebas con archivos reales se omiten individualmente si faltan sus insumos. El CSV de referencia se compara por ID con tolerancia absoluta de 1e-12. En prueba se esperan 16.625 transacciones, 3.300 alertas y 1 falsa alerta. La sección Desempeño del manual contiene las métricas.

## Revisión de seguridad y alcance

Se revisaron autenticación y autorización en rutas HTML, API y descargas; CSRF en operaciones de escritura; redirección interna tras login; auditoría y bloqueo temporal por IP; caducidad y propiedad de los temporales; límites de carga; validación de ID; salida CSV; secretos y contenido del ZIP. La suite de regresión comprueba los controles en sus rutas habituales. Cada exportación CSV del servidor convierte en texto las celdas y cabeceras que comienzan por un operador de fórmula, incluso tras espacios o BOM. Esta protección se aplica al exportar y conserva el archivo de entrada.

El límite de login es de cinco fallos en cinco minutos por IP. La base conserva los eventos para todos los procesos. Las sesiones usan cookies HttpOnly y SameSite=Lax. El administrador importa datos; ambos roles pueden predecir, consultar y revisar alertas. Las bibliotecas de gráficos y tablas se cargan por CDN. El despliegue Linux y la terminación TLS deben comprobarse en el servidor de destino.

Datos sintéticos con fines académicos (prueba de concepto). No usar para decisiones reales.

## Ejecutar la entrega con simulación

En una copia nueva de este ZIP, extrae la carpeta completa y ejecuta desde ella en PowerShell:

```powershell
.\scripts\iniciar.ps1
```

El asistente prepara el entorno y la base. Si ya tienes la instalación anterior configurada, usa `.\.venv\Scripts\python.exe -m flask --app run run`. Abre http://127.0.0.1:5000/prediccion/en-vivo y selecciona `demostracion/muestra_100.csv`. Los insumos académicos están incluidos en `insumos/`. La [guía de exposición](demostracion/GUIA.md) incluye los resultados esperados y texto para el documento.

### Opción de demostración en Render

Configuración propuesta para un servicio web Python con este directorio como raíz. Usa `pip install -r requirements.txt` en Build Command y `gunicorn --bind 0.0.0.0:$PORT run:app` en Start Command. Configura Python 3.13.0, `MODEL_FILES=insumos`, `APP_ENV=produccion`, `COOKIE_SECURE=1`, una `SECRET_KEY` aleatoria y `ADMIN_PASSWORD` como secreto de entorno. Ajusta `TRUSTED_PROXIES` al número verificado de proxies de confianza. Apunta `DATABASE_URL` a PostgreSQL. Desde un entorno autorizado conectado a esa base, ejecuta `python -m flask --app run db upgrade` y `python -m flask --app run create-admin` para configurar la cuenta de forma interactiva. Para poblar los paneles usa el flujo de importación del manual.

El sistema de archivos de una instancia gratuita es efímero y PostgreSQL gratuito caduca a los 30 días. Para evaluar esta alternativa hace falta aprovisionar la base y el servicio en una cuenta y comprobar memoria, tiempos de carga y acceso HTTPS con el modelo real. Esta entrega se verificó localmente. [Guía de Flask en Render](https://render.com/docs/deploy-flask) · [Condiciones del plan gratuito](https://render.com/docs/free)
