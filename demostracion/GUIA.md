# Simulación de transacciones en Flask

## Guion de exposición

1. Inicia sesión y abre **Predicción y simulación → En vivo**. Selecciona `demostracion/muestra_100.csv`. La muestra conserva las primeras 100 operaciones del archivo de referencia de prueba según su orden cronológico. Permite una demostración breve y su tasa de alertas describe únicamente ese tramo.
2. Elige **Hora**, selecciona **5×** o **10×** e inicia la reproducción. La línea cuenta operaciones por intervalo. Un pico indica concentración de actividad y el modelo evalúa por separado cada operación. La fecha de la tabla procede del CSV y el reloj indica segundos de reproducción activa.
3. Pausa para leer los indicadores y examinar un punto de la línea. Reanuda y espera al final. Los resultados esperados son **100 evaluadas, 12 posibles fraudes y 12 % de alertas**.
4. Muestra el ranking. Cada barra suma las operaciones con alerta y sin alerta del usuario. A la derecha se presenta el importe medio de cada nivel. Los límites se fijan con los percentiles empíricos 20, 40, 60 y 80 del archivo válido. Los empates en un límite se asignan al nivel inferior. Un guion indica un nivel vacío. La muestra tiene un mínimo de **1,93** y un máximo de **457,89**.
5. Selecciona **Todas** en la tabla y avanza a la segunda página. Cada página contiene hasta 25 registros. Durante la reproducción, las páginas posteriores conservan la lista que se estaba leyendo. Vuelve a la primera para recuperar las llegadas recientes.
6. Carga `insumos/synthetic_fraud_dataset.csv` para explorar un periodo mayor. Desde y Hasta se inicializan con las fechas válidas del archivo. El filtro afecta a toda la vista. Hora, Día, Mes y Año cambian solo la agrupación de la línea. La línea muestra hasta 60 intervalos consecutivos hasta el último evento visible. Los intervalos intermedios sin actividad valen cero. Los KPI y la tabla abarcan todo el rango elegido.
7. Pulsa **Reiniciar** para comenzar otra reproducción del mismo archivo.

## Texto para el documento

La aplicación Flask incorpora una simulación de llegada de transacciones a partir de archivos CSV. La limpieza común valida los registros, identifica duplicados y ordena las operaciones válidas por su fecha original. Durante la reproducción, cada llegada se evalúa con el pipeline guardado de Random Forest y el umbral de 0,41. La interfaz actualiza el número de operaciones, las alertas de posible fraude y su proporción. La serie temporal permite examinar concentraciones de actividad, mientras que el ranking por usuario y los importes medios por quintil describen la distribución de las operaciones observadas. El archivo de simulación se procesa de forma temporal y las predicciones de la sesión se mantienen en la pestaña del navegador. La conexión a una fuente bancaria en tiempo real y la evaluación de autoencoders o clustering corresponden a trabajo futuro.

## Comprobaciones

| Caso | Resultado esperado | Resultado obtenido |
|---|---|---|
| Acceso y desempeño | Acceso autenticado y métricas de prueba originales | Inicio de sesión en Chrome. Precision 0,9997, Recall 0,6207, F1 0,7659, ROC-AUC 0,8132 y AP 0,8091 en la prueba de integración |
| CSV mixto | Ordenar fechas, omitir copia exacta y rechazar fila inválida | Dos válidas en orden cronológico, una omitida y una rechazada |
| Reproducción | Detener, reanudar y terminar con los eventos previstos | Contador estable en pausa y 100 operaciones al finalizar |
| Desconexión durante una llegada | Conservar el cursor y permitir reintento | Error visible y reanudación desde el mismo evento |
| Paginación | 10 filas por defecto y páginas de 25 en Todas | Cuatro páginas para 100 operaciones. Página de lectura estable al recibir más eventos |
| Filtro, agrupación y reinicio | Mantener KPI al cambiar escala y limpiar todos los resultados al reiniciar | Cuatro escalas comprobadas, selección vacía con cero eventos y reinicio a cero |
| Pantalla móvil | Contenido ajustado y tablas con desplazamiento propio | Chrome a 390 px de ancho sin desbordamiento de la página |

Las capturas de acceso, reporte, modelo, simulación, usuarios e importes y vista móvil se encuentran junto a esta guía. El navegador usó una cuenta de prueba sobre una copia local de la base.

## Verificación con archivos de referencia

La API preparó las 50.000 operaciones del CSV original con cero rechazos y cero omisiones. Se reprodujeron de principio a fin las 100 operaciones de la muestra de exposición. Los 100 puntajes coincidieron con la referencia de Power BI con diferencias inferiores a 10⁻¹². Un segundo CSV de prueba, con registros en 2023 y 2024 y sin User_ID ni Fraud_Label, mostró dos puntos anuales, contó correctamente las horas de días distintos y presentó el mensaje de usuarios sin identificar. La suite de Flask finalizó con 65 pruebas aprobadas.
