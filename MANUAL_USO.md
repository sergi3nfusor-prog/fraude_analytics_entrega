# Manual de uso · Fraude Analytics

## Iniciar sesión

Abre el sitio e introduce tu usuario y contraseña. El administrador puede importar transacciones. El analista y el administrador tienen acceso a Reporte general, Alertas, Desempeño del modelo y Predicción. Cierra la sesión desde el encabezado al terminar. Después de cinco intentos fallidos por IP, espera cinco minutos antes de reintentar.

## Preparar un CSV

Usa UTF-8 (con o sin BOM), separador coma, cabeceras únicas y hasta 16 MB. Si un número usa coma decimal, encierra la celda entre comillas. El orden de las columnas es libre.

| Obligatorias | Campos |
|---|---|
| Identificación y fecha | Transaction_ID, Timestamp |
| Numéricas | Transaction_Amount, IP_Address_Flag, Failed_Transaction_Count_7d, Card_Age, Transaction_Distance |
| Categóricas | Transaction_Type, Device_Type, Location, Merchant_Category, Card_Type, Authentication_Method |

`Timestamp` tiene formato `AAAA-MM-DD HH:MM:SS`. `Transaction_ID` es obligatorio. `User_ID` puede faltar o estar vacío. Ambos admiten hasta 64 caracteres después del recorte de espacios y BOM: letras, dígitos decimales, guion bajo, guion y punto. Se admiten letras Unicode, por ejemplo Ñ. Las banderas válidas son 0 y 1. Las variables de conteo y antigüedad requieren enteros. Las columnas opcionales incluyen `Fraud_Label` y `Risk_Score`: la etiqueta permite evaluar el desempeño; el modelo excluye `Risk_Score`. Se informan las columnas adicionales.

## Importar y revisar la cuarentena

1. Abre **Importar CSV**, selecciona el archivo y pulsa **Ver vista previa**. La imputación viene desactivada. Si la activas, los vacíos de las variables de entrada se completan con medianas o modas del entrenamiento.
2. Revisa filas limpias, corregidas, imputadas, omitidas y rechazadas. Una fila limpia cuenta como corregida una sola vez por espacios extremos, BOM en sus valores o coma decimal. La conversión de tipos no incrementa ese contador. Las categorías nuevas y las discrepancias de fin de semana generan avisos.
3. Descarga **rechazadas.csv** antes de confirmar o cancelar. La columna `motivo_rechazo` reúne todos los motivos. Se conservan las columnas originales; los textos con inicio de fórmula llevan un apóstrofo al exportar. Corrige los valores en el archivo fuente para reintentar.
4. Pulsa **Confirmar y cargar** para puntuar e insertar las filas limpias en lotes de 500. Un ID ya cargado se omite. Los duplicados exactos válidos se omiten tras la primera fila; un mismo ID con contenido distinto en el archivo envía el grupo a cuarentena. Si todo se rechaza, la confirmación queda bloqueada. Más del 30 % de filas rechazadas o imputadas activa una advertencia.
5. **Cancelar** descarta la vista previa. El token pertenece al usuario y caduca al cabo de una hora.

Para revisar localmente sin conexión a la base, ejecuta `python -m app.data.preview archivo.csv --rechazadas rechazadas.csv`. La CLI `python -m flask --app run import-csv --path archivo.csv` muestra la vista previa y solicita confirmación. Acepta `--yes` y `--imputar`. `python -m flask --app run score-all` vuelve a puntuar las transacciones guardadas.

## Consultar reportes y revisar alertas

La partición inicial es **prueba**. Las fechas de enero a agosto de 2023 corresponden a entrenamiento, y las de septiembre a diciembre de 2023 a prueba. Una fecha anterior al 1 de enero de 2023 o desde el 1 de enero de 2024 corresponde a **nueva**. La selección **todas** incluye las tres particiones. El aviso de entrenamiento recuerda que el modelo ya vio esas filas.

En **Reporte general**, cambia mes, tipo, dispositivo o riesgo. Las tarjetas, los cuatro gráficos y la tabla siguen la selección. Abre **Ver valores** para leer las cifras exactas, incluidos los niveles con cero transacciones. En prueba hay 3.299 de riesgo Muy Alto, 1 Alto, 13.325 Medio y 0 Bajo.

En **Alertas**, la cola empieza por el mayor puntaje. Abre **Revisar**, elige pendiente, en revisión, confirmada o descartada, agrega una nota de hasta 300 caracteres y guarda. El cambio queda en la bitácora. Usa **Exportar CSV** para descargar la selección.

## Desempeño del modelo

Los indicadores y curvas usan las transacciones etiquetadas de la partición seleccionada. La comparación de algoritmos procede del archivo de apoyo. El panel muestra un aviso cuando falta un insumo; si faltan etiquetas, muestra el estado correspondiente. En prueba, con el modelo original y umbral 0,41:

| Precision | Recall | F1 | ROC-AUC | Average Precision |
|---:|---:|---:|---:|---:|
| 0,9997 | 0,6207 | 0,7659 | 0,8132 | 0,8091 |

La matriz da VN 11.309, FP 1, FN 2.016, VP 3.299. La variable de mayor importancia es `Failed_Transaction_Count_7d` (0,8338). Las curvas dibujan hasta 350 puntos. Las métricas se calculan con la serie completa.

## Predecir sin cargar transacciones

- **Individual.** Introduce fecha, hora y las once variables. El formulario deriva las variables de calendario, genera un identificador temporal `TEMP_` y aplica la limpieza común. Con un puntaje igual o superior al umbral aparece «Alerta: bloquear y revisar». Al terminar se conservan tus valores. La tabla inferior muestra las 15 transacciones importadas más recientes.
- **Lote.** Sube un CSV con las columnas obligatorias. La descarga `predicciones_lote.zip` contiene `predicciones.csv` con las filas válidas y tres resultados, y `predicciones_rechazadas.csv` con los motivos. Un archivo con solo las cabeceras correctas devuelve los dos CSV con sus cabeceras y cero filas. Puedes evaluar ID ya presentes en la base. Ambos flujos registran el evento de auditoría y conservan los conteos de transacciones y cargas.

El puntaje es un indicador de orden, no una probabilidad calibrada. Si se informa una versión incompatible, usa el entorno con scikit-learn 1.6.1 y el modelo académico correspondiente. Si se informa un archivo dañado, vuelve a copiar el joblib original. Los datos son sintéticos y los resultados no se generalizan a entidades reales.

## Predicción y simulación

Desde el menú lateral, abre En vivo, Individual o Por lote. Para reproducir datos, elige un CSV y pulsa Iniciar. Consulta el [guion de demostración](demostracion/GUIA.md) para interpretar los gráficos, los filtros y la paginación.
La vista En vivo muestra el puntaje de las últimas 60 operaciones en orden de llegada. Los puntos ámbar identifican alertas. Hora, Día, Mes y Año muestran conteos por intervalo. Rápida evalúa bloques de 100 y dibuja la evolución en grupos pequeños. Máxima evalúa hasta 1.000 operaciones por solicitud. La velocidad efectiva depende del servidor y la conexión.
