# Experimento: margen relativo para filtrar resultados poco relacionados

**Fecha:** 2026-11-29
**Antecedente:** retroalimentación del 2.º parcial: «Afinar el umbral de similitud para no mostrar resultados poco relacionados en el top 5».
**Implementación:** `MARGEN_RELATIVO` en `app/nlp_model.py` y `filtrar_por_relevancia` en `app/api/search.py` (pruebas en `tests/test_datasets.py`).

## Problema

La API mostraba todo resultado con distancia coseno ≤ 0.19 (calibrado en el [experimento del 22/10](2026-10-22_implementacion_e5.md)). Con e5-small las distancias se concentran entre 0.15 y 0.24, así que para casi cualquier consulta del catálogo pasaban los 10 resultados que pide la API: el correcto salía arriba, pero lo acompañaban datasets poco relacionados. Ejemplo: «Se fundió el foco de la calle, está todo oscuro» mostraba 10 tarjetas, entre ellas *Red de Ciclovías*.

## Método

- Las 100 consultas de `eval/ground_truth.json` y las 30 de `eval/consultas_fuera_de_tema.json`, contra la ChromaDB del catálogo de ejemplo (75 datasets, la misma que viaja en la imagen de Azure).
- Para cada consulta, los 10 más cercanos (lo que pide la API) y distintos filtros:
  - **Umbral absoluto** más bajo (0.18, 0.17).
  - **Umbral 0.19 + margen relativo:** además, solo los resultados a lo más `margen` de la distancia del mejor.
- Métricas: **acierto visible en el Top-5** (el dataset correcto aparece entre los 5 primeros resultados que el filtro deja ver), **resultados mostrados** por consulta y **consultas ajenas rechazadas** (sin ningún resultado).

## Resultados

| Filtro | Acierto visible Top-5 | Resultados promedio | Mediana | Consultas con más de 5 | Ajenas rechazadas |
|---|---|---|---|---|---|
| Umbral 0.19 (anterior) | 89 % | 7.8 | 10 | 76 | 25/30 |
| Umbral 0.18 | 84 % | 6.3 | 8 | 62 | 26/30 |
| Umbral 0.17 | 74 % | 4.0 | 2 | 32 | 28/30 |
| 0.19 + margen 0.05 | 89 % | 7.2 | 10 | 70 | 25/30 |
| 0.19 + margen 0.04 | 89 % | 6.6 | 8.5 | 62 | 25/30 |
| 0.19 + margen 0.03 | 89 % | 5.2 | 4 | 45 | 25/30 |
| **0.19 + margen 0.025** | **89 %** | **4.6** | **3** | **38** | **25/30** |
| 0.19 + margen 0.02 | 88 % | 3.8 | 2 | 31 | 25/30 |
| 0.19 + margen 0.015 | 88 % | 2.7 | 2 | 16 | 25/30 |

## Decisión

- **Bajar el umbral absoluto no sirve:** a 0.17 quita resultados, pero el acierto visible cae de 89 % a 74 % (el dataset correcto a veces está justo encima del umbral).
- **El margen relativo de 0.025 conserva el 89 %** y reduce los resultados mostrados de 7.8 a 4.6 por consulta (mediana de 10 a 3). Es el margen más estrecho que no pierde aciertos; 0.02 ya pierde uno.
- El rechazo de consultas ajenas no cambia (25/30): lo decide el umbral absoluto, porque el margen se mide desde el mejor resultado.

## Limitaciones

Con 100 consultas, un punto es una consulta. El margen depende del modelo, igual que el umbral: si se cambia de modelo hay que repetir este experimento.
