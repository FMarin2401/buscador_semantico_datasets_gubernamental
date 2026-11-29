# Pruebas de sistema (Tema 10)

| Archivo | Qué es |
|---|---|
| [`prompt_contexto.md`](prompt_contexto.md) | Los tres prompts usados con Claude Code: contexto, diseño y ejecución |
| [`contexto_pruebas.md`](contexto_pruebas.md) | Requisitos con su documento fuente, datos de prueba, cobertura automatizada y dudas resueltas |
| [`matriz_pruebas.xlsx`](matriz_pruebas.xlsx) | Plantilla del Tema 10 llenada: plan, 28 casos, trazabilidad, defectos y métricas |
| [`casos.json`](casos.json) | Fuente de la matriz (se edita aquí, no en el Excel) |
| [`llenar_matriz.py`](llenar_matriz.py) | Genera el Excel desde la plantilla y `casos.json` |
| [`ejecutar_casos.py`](ejecutar_casos.py) | Ejecuta los casos en Chromium con Playwright y toma las capturas |
| [`resultados_ejecucion.json`](resultados_ejecucion.json) | Lo observado en la ejecución, caso por caso |
| [`evidencias/`](evidencias/) | Una captura por caso (`CP-01.png` …) y capturas intermedias de los casos con varios pasos |

## Cómo repetir la ejecución

```bash
docker compose up -d --build --wait
pip install playwright openpyxl && playwright install chromium
python docs/pruebas/ejecutar_casos.py     # ~6 min: respeta los límites de peticiones por minuto
python docs/pruebas/llenar_matriz.py      # tras pasar los resultados revisados a casos.json
```

El administrador sale del `.env`; el editor `editor_qa` se crea con una contraseña aleatoria que solo vive en memoria. Ninguna contraseña queda en archivos ni capturas.

## Resumen de la ejecución (ciclo 2, 28/11/2026)

| Métrica | Valor |
|---|---|
| Casos diseñados / ejecutados | 28 / 28 |
| Aprobados · Fallidos · Bloqueados | 28 · 0 · 0 |
| Aprobación sobre ejecutados | 100 % |
| Requisitos sin casos | 0 de 23 |
| Defectos abiertos | 0 |
| Criterio de salida (≥ 90 %, 0 Crítica/Alta, 0 sin ejecutar, 0 requisitos sin casos) | **Cumple** |

Técnicas: partición de equivalencia (13), valores límite (4), conjetura de errores (3), exploratoria (3), transición de estados (2), tabla de decisión (2); el caso de humo no lleva técnica.

## Casos que se corrigieron durante la ejecución

Cuando lo obtenido no coincidió con lo esperado, se analizó antes de marcar el caso. En todos los casos el problema estaba en el diseño o en la verificación del caso, no en la aplicación:

| Caso | Lo que pasó | Decisión |
|---|---|---|
| CP-06 | El script marcó «no alfabético» porque comparaba sin reglas del español («Árboles» quedaba después de «Viveros») | La aplicación ordena bien; se corrigió la comparación (sin acentos) |
| CP-11 | Diseñado con los tres campos inválidos a la vez: el correo bloqueaba el envío y los límites del nombre y del mensaje nunca se probaban | Se agregó el paso 4 (correo válido, nombre de 2 y mensaje de 9): la página tampoco lo envía y avisa «mínimo 3 caracteres» |
| CP-13 | El mensaje en pantalla trae punto final («incorrectos.»); el esperado se citó sin él | Aprobado: el requisito es que el mensaje sea el mismo en los dos casos, y lo es |
| CP-16 | El reporte desaparecía de la tabla al avanzar, porque el filtro empieza en «Abiertos» | Se agregó a los pasos elegir «Todos» |
| CP-25 | En «/» no se vio `Strict-Transport-Security` | Chromium no la reporta al servir la página de su caché por HTTP; el servidor sí la envía (curl, también en el 304). Se rediseñó el paso 1 con la caché desactivada y se re-ejecutó |

## Por qué la matriz basta para afirmar que no hay defectos

No se encontraron defectos en esta ejecución. Eso no prueba que no existan (primer principio de ISTQB), pero la matriz da una base suficiente para el alcance de esta entrega:

1. **Trazabilidad completa:** los 23 requisitos del contexto, sacados de documentos (plan, solicitudes de cambio, diseño de la API, DDA y `seguridad.md`), tienen al menos un caso, y los de riesgo alto tienen más de uno (búsqueda, sesión, roles).
2. **Casos negativos en cada regla:** valores límite justo antes y justo después de cada límite documentado (1/2 y 300/301 caracteres, 9/10, nombre de 2, 5.º/6.º intento de login), transiciones prohibidas (reabrir un resuelto → 409), permisos negados (editor → 403, sin sesión → 401, cookie alterada → 401) y entradas maliciosas (archivo duplicado, binario renombrado).
3. **Resultados medibles y verificados:** cada caso compara un código HTTP, un estado o un texto visible contra el documento, y su captura muestra lo observado. Cinco discrepancias se investigaron hasta su causa antes de decidir (tabla anterior).
4. **Dos niveles de prueba:** además de la matriz, las 76 pruebas de `pytest` cubren las mismas reglas desde la API, incluidas las que no se pueden provocar desde la interfaz (expiración del token, registro de eventos de seguridad, cascadas en la base).
5. **Lo que queda fuera está declarado** en el plan de pruebas: Azure, archivos mayores a 25 MB, otros navegadores y la precisión del modelo sobre las 100 consultas (que mide `scripts/evaluate_model.py`).

## Observaciones (no son defectos)

- **Datos de prueba que confunden la búsqueda:** un dataset con descripción sin sentido («Padron de comercios 2025», de pruebas anteriores en la base local) aparece primero en consultas que no tienen que ver con él (CP-03). El dataset correcto sigue en el Top-5, pero muestra que el portal publica cualquier descripción. Mejora propuesta: revisión de metadatos antes de publicar (Plan §14, R-11) o un aviso cuando la descripción es demasiado corta.
- **Avisos de validación en inglés:** los muestra el navegador (Chromium de Playwright viene en inglés), no el portal; en un navegador en español salen en español.
- **El aviso flotante (toast) de una acción sigue visible unos segundos** y aparece en la captura de la acción siguiente (CP-18 a CP-20); el resultado de cada caso se lee en el mensaje del formulario.

## Qué automatizar primero

Los 27 casos de interfaz ya se repiten con `ejecutar_casos.py`. Si hubiera que elegir un conjunto mínimo de regresión para cada despliegue: **CP-02** (búsqueda coloquial, la razón de ser del portal), **CP-08 y CP-16** (flujo completo de la SC-001), **CP-12 y CP-22** (sesión y roles, el mayor riesgo de seguridad) y **CP-27** (tiempo de respuesta), porque cubren los requisitos de mayor impacto y fallan rápido si algo se rompe.
