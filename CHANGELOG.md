# Historial de cambios

## Entrega al compañero · v1

- Iniciadores para SQLite y PostgreSQL con Docker, puerto configurable, pruebas y apertura del navegador.
- Dos distribuciones: código y paquete completo con insumos sintéticos, documentación de auditoría y manifiesto SHA-256.

## Fase 6 · entrega final v1 · 2026-11-26

- ProxyFix configurable mediante TRUSTED_PROXIES. El valor inicial 0 usa la IP de la conexión. El README explica el conteo de saltos y el despliegue Gunicorn detrás de HTTPS.
- Validación de Transaction_ID y User_ID con un máximo de 64 letras, dígitos, guiones, guiones bajos o puntos. Los ID inválidos pasan a cuarentena. User_ID sigue siendo opcional.
- Neutralización de fórmulas en celdas y cabeceras de todas las exportaciones CSV del servidor, incluidos los dos CSV de predicción y la cuarentena. Se renuevan las vistas previas creadas con la versión anterior.
- Las fechas anteriores y posteriores a 2023 se clasifican como nueva. La migración 0002 reclasifica las transacciones anteriores a 2023 ya guardadas.
- Mensajes distintos para versión incompatible, archivo ausente, formato dañado y permiso de lectura. Un lote con solo cabeceras válidas devuelve dos CSV vacíos con cabeceras.
- Gunicorn como dependencia de despliegue en Unix y pytest en requirements-dev.txt. Manual de uso, guía de actualización y revisión de los controles de seguridad en el README.
- Nuevos archivos: MANUAL_USO.md, requirements-dev.txt, app/data/export_csv.py, migrations/versions/0002_particion.py y tests/test_cierre.py.
- Archivos modificados: README.md, CHANGELOG.md, .env.example, requirements.txt, app/__init__.py, app/config.py, app/data/{schema,cleaning,preview,uploads,routes}.py, app/dashboard/routes.py, app/prediccion/services.py, app/ml/loader.py y tests/test_carga.py.

## Fase 5 · v1

- Panel de desempeño con cinco métricas por partición, curvas ROC y precision–recall, importancia, matriz, comparación y limitaciones.
- Predicción individual con ID temporal y limpieza común. Predicción por lote con dos CSV de salida y trazabilidad en la bitácora.
- Métricas y casos de cuatro y cero fallos verificados con el modelo real y en Chrome.

## Fase 4 · v1

- Reporte general y Alertas con filtros, tarjetas, cuatro gráficos por panel, exportaciones y tablas paginadas.
- Seguimiento de alertas con estado, nota, CSRF y auditoría para ambos roles.
- Tema café adaptable a móvil, aviso de partición y valores accesibles para cada gráfico.
- Conteos y KPIs contrastados con la API y el navegador. Migración e importación completas en PostgreSQL 18.2.

## Fase 3 · v1

- Modelo real con scikit-learn 1.6.1, umbral del resumen y verificación de integridad del bloque limpio antes de puntuar.
- Importación web en dos pasos y CLI compartida, cuarentena descargable, auditoría, lotes de 500 y recálculo completo.
- Verificadas la carga de 50.000 transacciones, las métricas de prueba y las 16.625 probabilidades de referencia por ID.

## Fase 2 · v2

- El contador de correcciones cuenta cada fila una vez por cambios de espacios, BOM o coma decimal. Se verificó cero con el CSV original y se añadió la prueba de regresión.

## Fase 2 · v1 · 2026-11-25

- Esquema, referencias de entrenamiento, limpieza por bloques, cuarentena y vista previa local.
- Pruebas con archivos mixtos, columnas opcionales, imputación y duplicados entre bloques.
- Reproducción con el CSV real de los conteos de limpieza, particiones, positivos en prueba y tasas de etiqueta por número de fallos.

## Fase 1 · v1 · 2026-11-25

- Base Flask con factory, blueprints, migración inicial de las cinco tablas y CLI de cuentas.
- Inicio y cierre de sesión, roles, CSRF, bitácora y bloqueo temporal después del quinto intento fallido por IP.
- Plantillas en español y rutas de entrada protegidas para reporte e importación.
- Pruebas de acceso, configuración, CLI y migración. Versión de Python documentada y scikit-learn fijado en 1.6.1.
- Decisión de Fase 5 registrada: ID individual TEMP_, sin consulta de duplicados ni inserción de transacciones.

## Simulación v1

Añadida la modalidad En vivo con puntuación por evento, controles de reproducción, filtro temporal, actividad por intervalo, ranking apilado de usuarios, cinco niveles de importe y tabla paginada. Se incluye una muestra reproducible, evidencia de escritorio y móvil, pruebas de integración y guía de exposición.
