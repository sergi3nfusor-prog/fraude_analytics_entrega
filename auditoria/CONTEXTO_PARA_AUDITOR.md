# Contexto para la auditoría independiente

Prototipo académico de clasificación y visualización del riesgo con datos sintéticos. Flask y Blueprints, SQLAlchemy, Alembic, Flask-Login, Flask-WTF y scikit-learn. La interfaz usa Jinja, Bootstrap, Chart.js y DataTables.

Entorno de comprobación: Python 3.13.0, scikit-learn 1.6.1. Estimador: RandomForestClassifier. Escenario C. Umbral: 0,41. El puntaje sirve para ordenar transacciones.

Entradas, en el orden de feature_names_in_: Transaction_Amount, Transaction_Type, Device_Type, Location, Merchant_Category, IP_Address_Flag, Failed_Transaction_Count_7d, Card_Type, Card_Age, Transaction_Distance, Authentication_Method, Mes, Hora, Dia_semana, Fin_de_semana.

## Cifras contrastadas

La limpieza se volvió a ejecutar sobre el CSV original. Los indicadores se recalcularon desde las transacciones importadas y se compararon por ID con el CSV de referencia. La importancia procede del joblib. La suite vuelve a importar en una base temporal independiente.

| Concepto | Valor |
|---|---|
| Leídas / limpias / rechazadas | 50.000 / 50.000 / 0 (0 corregidas, 0 imputadas) |
| Avisos | 20.755 de calendario, 2 importes cero y 1 importe mayor al saldo |
| Particiones | Entrenamiento 33.375, prueba 16.625, con 5.315 positivos |
| Alertas | Prueba 3.300 (19,85 %), entrenamiento 6.741 |
| Detectados / falsas alertas / no detectados | 3.299 de 5.315 / 1 / 2.016 |
| Matriz VN / FP / FN / VP | 11.309 / 1 / 2.016 / 3.299 |
| Accuracy / Precision / Recall / F1 / ROC-AUC / AP | 0,8787 / 0,9997 / 0,6207 / 0,7659 / 0,8132 / 0,8091 |
| Muy Alto / Alto / Medio / Bajo | 3.299 / 1 / 13.325 / 0 |
| Mayor importancia | Failed_Transaction_Count_7d = 0,8338 |
| Etiqueta 1 por fallos 0/1/2/3/4 | 15,4 % / 15,4 % / 14,5 % / 15,7 % / 100,0 % |
| Comparación por ID | 16.625 comparadas. Diferencia absoluta máxima 4.44e-16 |

## Mapa de carpetas

- app/auth, data, ml, dashboard y prediccion contienen el acceso, la limpieza e importación, el modelo, los paneles y las predicciones. templates y static contienen la interfaz.
- migrations/versions contiene las revisiones 0001 y 0002. tests incluye datos de ejemplo para pruebas aisladas y verificaciones opcionales con los insumos reales.
- scripts coordina la instalación y el arranque. insumos contiene los cinco originales. Al iniciar, model_files y datos reciben las copias necesarias. instance se crea en el equipo receptor.
- auditoria contiene el prompt y este contexto. README.md cubre instalación y despliegue. MANUAL_USO.md explica las operaciones por rol.

## Rutas leídas de app.url_map

| Ruta | Métodos | Endpoint |
|---|---|---|
| / | GET | inicio |
| /dashboard/<panel>/exportar.csv | GET | dashboard.exportar |
| /dashboard/alertas | GET | dashboard.alertas |
| /dashboard/alertas/estado | POST | dashboard.cambiar_estado |
| /dashboard/api/alertas | GET | dashboard.api_alertas |
| /dashboard/api/filtros | GET | dashboard.filtros |
| /dashboard/api/modelo | GET | dashboard.api_modelo |
| /dashboard/api/reporte | GET | dashboard.api_reporte |
| /dashboard/modelo | GET | dashboard.modelo |
| /dashboard/reporte | GET | dashboard.reporte |
| /data/importar | GET, POST | data.importar |
| /data/importar/<token> | GET | data.vista |
| /data/importar/<token>/<accion> | POST | data.resolver |
| /data/importar/<token>/rechazadas | GET | data.rechazadas |
| /login | GET, POST | auth.login |
| /logout | POST | auth.logout |
| /prediccion | GET, POST | prediccion.individual |
| /prediccion/lote | POST | prediccion.lote |
| /static/<path:filename> | GET | static |

## Pendientes conocidos

- Las funciones completas de gráficos y tablas dependen de los CDN y requieren internet.
- Sin prueba de concurrencia con varios procesos. TLS/Nginx/Gunicorn en servidor real sin comprobar.
- PostgreSQL con Docker no se probó en este entorno. La verificación previa con PostgreSQL 18.2 usó una instancia local.
