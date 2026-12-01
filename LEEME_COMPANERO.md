# Fraude Analytics · Inicio rápido

Extrae **todo el ZIP** en una carpeta donde puedas escribir. Necesitas Python 3.12 o 3.13 y conexión para la primera instalación. Docker Desktop se usa solo para PostgreSQL. Abre una terminal dentro de `fraude_analytics_entrega`.

1. **SQLite.** En Windows ejecuta `powershell -ExecutionPolicy Bypass -File .\scripts\iniciar.ps1`. En macOS/Linux ejecuta `bash scripts/iniciar.sh`. Se crea el entorno local, se instalan dependencias y se prepara la base. En el primer inicio introduce y confirma la contraseña de tu administrador. Acepta cargar las 50.000 transacciones sintéticas. El script ejecuta las pruebas y abre http://127.0.0.1:5000. El usuario inicial es `admin`.
2. **PostgreSQL 18 con Docker.** Inicia Docker Desktop. Ejecuta `powershell -ExecutionPolicy Bypass -File .\scripts\postgres.ps1` o `bash scripts/postgres.sh`. Introduce una contraseña propia para PostgreSQL y conserva esa misma clave para reiniciar. La contraseña de la cuenta web se pide aparte. El contenedor usa el puerto local 55432 y un volumen persistente. Puedes personalizar puerto, usuario y base copiando `.env.postgres.example` a `.env.postgres` antes del primer inicio.
3. **Detener y reiniciar.** Pulsa Ctrl+C en la terminal y repite el mismo comando para volver. Para detener también el contenedor, usa Docker Desktop. Conserva su volumen. Para omitir pruebas, añade `-SaltarPruebas` o `--saltar-pruebas`. Para ejecutar únicamente la suite, usa `-SoloPruebas` o `--solo-pruebas`.
4. **Problemas habituales.** Si el puerto web está ocupado, añade `-Puerto 5001` o `--puerto 5001`. Si falta el modelo o el CSV, extrae de nuevo la carpeta `insumos`. Si pip falla, comprueba Python y la conexión. Sin internet, prepara antes las dependencias o una caché de ruedas compatible. Los gráficos y tablas usan CDN; sin ellos se muestran valores y paginación básica. Si el navegador no se abre, usa la URL de la terminal.

`MANUAL_USO.md` explica Reporte, Alertas, Modelo y Predicción. `SHA256SUMS.txt` identifica cada archivo distribuido salvo el propio manifiesto.

> **Para la auditoría:** abre esta carpeta con tu asistente de IA (ideal: uno que pueda leer archivos y ejecutar comandos), pega el contenido de `auditoria/PROMPT_AUDITORIA.md` y sigue sus instrucciones.
