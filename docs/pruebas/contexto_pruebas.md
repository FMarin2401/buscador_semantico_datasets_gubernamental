# Contexto de pruebas de sistema

Portal de Datos Abiertos del Municipio de León con búsqueda semántica. Resultado del prompt 1 de [`prompt_contexto.md`](prompt_contexto.md), ejecutado con Claude Code el 2026-11-28 y revisado a mano. Es la base de la matriz [`matriz_pruebas.xlsx`](matriz_pruebas.xlsx).

**Documentos fuente** (los requisitos salen de aquí, no del código):

| Abreviatura | Documento |
|---|---|
| Plan | Plan de proyecto v2.0 (entregable `01_Plan_y_Prototipo/Plan_de_proyecto.docx`): §3 objetivos, §5 justificación del modelo, §6 alcance, §8 indicadores |
| SC | [`docs/solicitudes_cambio.md`](../solicitudes_cambio.md) |
| API | [`docs/entrega/03_API/Diseno_API.md`](../entrega/03_API/Diseno_API.md): §2 endpoints, §3 códigos, §4 reglas de negocio, §5 seguridad |
| DDA | [`docs/entrega/02_Datos/DDA.md`](../entrega/02_Datos/DDA.md) |
| SEG | [`docs/seguridad.md`](../seguridad.md) |
| README | [`README.md`](../../README.md) |

## Requisitos

| Clave | Requisito (una línea) | Tipo | Fuente |
|---|---|---|---|
| RQ-01 | Una consulta en lenguaje coloquial encuentra el dataset correcto entre los 5 primeros resultados, aunque no comparta palabras con su título | Funcional | Plan §3 (objetivo 1), §6.1 |
| RQ-02 | Una consulta sin relación con el catálogo no muestra resultados sin relación: aparece un mensaje claro de búsqueda sin coincidencias | Funcional | Plan §6.1 («mensajes claros cuando ninguna coincidencia alcanza el umbral»), §5.5 |
| RQ-03 | La consulta de búsqueda tiene entre 2 y 300 caracteres; fuera de ese rango la API responde `422` | Validación | API §2 |
| RQ-04 | El explorador filtra por una o varias categorías y ordena por mejor coincidencia, más recientes o alfabético | Funcional | Plan §6.1 |
| RQ-05 | La ficha de un dataset permite descargarlo en CSV, JSON, XML y, si tiene coordenadas, GeoJSON; cada descarga suma al contador | Funcional | Plan §3 (objetivo 6), §6.1; API §2 |
| RQ-06 | SC-001: el ciudadano reporta un problema desde la ficha, sin sesión; el tipo es de la lista, la descripción tiene 10 a 1000 caracteres y el reporte nace `abierto` con folio | Funcional (SC) | SC-001 reglas 1 a 4 y 6 |
| RQ-07 | SC-001: el reporte avanza `abierto → en_revision → resuelto` (o directo a `resuelto`) y nunca retrocede; reabrir uno resuelto responde `409` | Funcional (SC) | SC-001 regla 5; API §4 |
| RQ-08 | SC-001: los funcionarios con sesión atienden los reportes y solo un administrador puede borrarlos (`403` para un editor) | Seguridad (SC) | SC-001 regla 6 |
| RQ-09 | El formulario de contacto pide nombre (3 a 100 caracteres), correo válido y mensaje (10 a 2000); el mensaje llega al Buzón ciudadano del panel | Funcional | Plan §6.1, §6.2; DDA §6 |
| RQ-10 | Con usuario y contraseña correctos se entra al panel; con datos incorrectos aparece el mismo mensaje genérico «Usuario o contraseña incorrectos», exista o no el usuario | Seguridad | Plan §3 (objetivo 3); API §3, §5 |
| RQ-11 | Sin sesión, o con una sesión alterada o expirada, el panel no muestra datos y la API responde `401` | Seguridad | Plan §3 (objetivo 3); API §3, §5 |
| RQ-12 | Un editor puede publicar y editar datasets, pero no borrar datasets ni administrar usuarios: la API responde `403` | Seguridad | Plan §6.2; API §2 (rutas 🛡️), §3 |
| RQ-13 | Un funcionario publica un dataset (CSV ≤ 25 MB, categoría oficial) y queda disponible en el catálogo y en la búsqueda | Funcional | Plan §6.2; API §2 |
| RQ-14 | Publicar un archivo idéntico a uno existente se rechaza con `409` | Funcional | Plan §3 (objetivo 4); API §4 |
| RQ-15 | Un archivo que no se puede leer como CSV se rechaza con `400`, aunque tenga extensión `.csv` | Validación | API §4, §5 |
| RQ-16 | Al eliminar un dataset desaparece del catálogo y de la búsqueda junto con su archivo, su contador y sus reportes | Funcional | Plan §3 (objetivo 4); SC-001 regla 8; API §2 |
| RQ-17 | La bitácora registra fecha, hora, usuario y acción de cada publicación y eliminación, y se exporta en CSV | Funcional | Plan §3 (objetivo 5), §6.2 |
| RQ-18 | No se dan de alta dos funcionarios con el mismo usuario (`409`) y un administrador no puede borrar su propia cuenta (`400`) | Funcional | Plan §6.2; API §4 |
| RQ-19 | RNF seguridad: las respuestas traen CSP con `frame-ancestors`, `X-Frame-Options`, `nosniff`, HSTS, `Permissions-Policy` y COOP/CORP, `Server` sin versión, y la documentación pública no muestra credenciales | No funcional | SEG (SC-004, SC-006); API §5 |
| RQ-20 | RNF seguridad: el login acepta 5 intentos por minuto por IP; el siguiente responde `429` | No funcional | API §5 («Límite de peticiones»); Plan §14 (R-04, R-05) |
| RQ-21 | RNF disponibilidad: el stack levanta con `docker compose up --build` y la sonda de preparación responde `200` con los tres componentes en `ok` | No funcional | README («Instalación y ejecución»); API §2; Plan §8 (I-07) |
| RQ-22 | RNF eficiencia: con el servicio encendido, el percentil 95 del tiempo de respuesta de la búsqueda es menor a 1.5 s | No funcional | Plan §8 (I-06) |
| RQ-23 | RNF accesibilidad: el control de tamaño de letra cambia la tipografía del portal y la página se usa en un celular (375 px) sin desplazamiento horizontal | No funcional | Plan §4 («Accesibilidad y diseño adaptativo»), §6.1 |

Las SC-002, SC-003, SC-005 y SC-007 no tienen efecto visible para el usuario (contenedores, dependencias, registro interno y configuración de Azure): se comprueban con los comandos de `docs/seguridad.md` y con `pytest`, no con casos de sistema.

## Datos de prueba disponibles

| Dato | Detalle | Uso |
|---|---|---|
| Catálogo de ejemplo | 75 datasets de `db/seed/catalogo_maestro.csv` en 10 categorías oficiales (Movilidad y Medio Ambiente, 13 cada una). Se cargan solos en el primer arranque | Búsqueda, filtros, ficha, descargas, reportes |
| Datasets con coordenadas | *Centros de Acopio de Neumáticos* (`Latitud`, `Longitud`), *Reportes de Fallas en Alumbrado Público*, *Bebederos Públicos* y otros | Descarga GeoJSON |
| Consultas coloquiales | `api/eval/ground_truth.json` (100 consultas con su dataset correcto), por ejemplo #47 «¿Dónde tiro las llantas viejas de mi carro?» → *Centros de Acopio de Neumáticos* y #33 «Se fundió el foco de la calle, está todo oscuro.» → *Reportes de Fallas en Alumbrado Público* | RQ-01 |
| Consultas fuera de tema | `api/eval/consultas_fuera_de_tema.json` (30), por ejemplo «receta de pastel de chocolate» | RQ-02 |
| Administrador | Se crea en el primer arranque con `ADMIN_USER` y `ADMIN_PASSWORD` del `.env` | Panel, roles, bitácora |
| Editor | No viene sembrado: el caso de alta de funcionarios lo crea desde «Equipo y accesos» (`editor_qa`), con una contraseña que no se escribe en ningún archivo | RQ-08, RQ-12 |
| CSV para publicar | Se generan en la ejecución: uno válido con contenido único (para no chocar con la detección de duplicados) y uno binario renombrado a `.csv` | RQ-13 a RQ-16 |

El ambiente de ejecución no es una base recién sembrada: tiene los 75 datasets de ejemplo más uno publicado en pruebas anteriores («Padron de comercios 2025», categoría Economía, 76 en total), y los mensajes, reportes y eventos de bitácora de esas pruebas. Por eso los casos crean sus propios datos (reporte, mensaje, dataset, editor) en lugar de depender de registros existentes.

## Cobertura automatizada actual

`docker compose exec api pytest`: 76 pruebas en verde en una base temporal (las funciones parametrizadas cuentan por cada valor).

| Archivo | Pruebas | Cubre |
|---|---|---|
| `test_datasets.py` | 18 | Publicación con y sin sesión, CSV inválido y extensión distinta (`400`), duplicado (`409`), categoría fuera de la lista (`422`), edición, borrado (solo administrador), descargas en los 4 formatos, vista previa, búsqueda por significado, búsqueda sin relación y consulta de 1 carácter (`422`) (RQ-01 a RQ-03, RQ-05, RQ-12 a RQ-16) |
| `test_reportes.py` | 18 | SC-001 completa: creación, validaciones, `404`, transiciones permitidas y prohibidas (`409`), borrado solo de administrador, cascada, bitácora (RQ-06 a RQ-08, RQ-16) |
| `test_usuarios.py` | 12 | Login correcto y genérico ante errores, cookie HttpOnly, token alterado, alta duplicada (`409`), auto-baja (`400`), `403` de editor (RQ-10 a RQ-12, RQ-18) |
| `test_seguridad.py` | 16 | Cabeceras, CORS, registro de eventos de seguridad, documentación sin credenciales (RQ-19, RQ-11, RQ-12) |
| `test_documentacion.py` | 7 | Que cada endpoint de `/docs` tenga resumen, descripción, ejemplos y errores |
| `test_contacto.py` | 5 | Envío y lectura en el buzón, correo inválido y mensaje corto (`422`), buzón solo con sesión, borrado solo de administrador (RQ-09) |

**Sin cobertura automatizada:** la interfaz (ficha, formularios, mensajes en pantalla, filtros, accesibilidad), la precisión del modelo dentro de la app con el catálogo real (RQ-01, RQ-02: las pruebas usan un catálogo temporal; la precisión se mide aparte con `scripts/evaluate_model.py`), el límite de 5 logins por minuto contra la app levantada (RQ-20 sí tiene prueba en `test_usuarios.py`, pero sin nginx), el tiempo de respuesta (RQ-22) y el arranque del stack (RQ-21). La matriz se concentra en eso.

## Dudas y contradicciones encontradas

| # | Duda | Resolución |
|---|---|---|
| 1 | El plan v1.0 hablaba de un umbral de 0.60 y del modelo MiniLM; el sistema usa e5-small con umbral 0.19 | El plan v2.0 (§5) ya documenta el cambio. Los casos no dependen del valor del umbral, sino del comportamiento visible (RQ-01, RQ-02) |
| 2 | El plan dice que la sesión expira a los 30 minutos «de inactividad», pero la API (§5) dice que el JWT expira a los 30 minutos de emitido, sin renovarse con la actividad | Se toma la API, que es más específica. No se espera 30 minutos en la ejecución: la sesión inválida se prueba alterando la cookie (RQ-11), y la expiración la cubre `test_usuarios.py` |
| 3 | Los documentos no fijan el texto exacto de varios mensajes de la interfaz (confirmación del contacto, del reporte y de la publicación) | Los mensajes literales que no están en un documento se marcan «(texto por confirmar)» en la matriz; el criterio es que el mensaje comunique lo mismo que el requisito |
| 4 | La API documenta `429` con el cuerpo `{"error": "Rate limit exceeded: 5 per 1 minute"}`, en inglés, mientras la convención del proyecto pide mensajes legibles en español | Se acepta lo documentado en la API para RQ-20; queda como observación para el comité, no como defecto |
| 5 | RQ-22 viene de un indicador del plan (I-06) que menciona «percentil 95» pero no cuántas mediciones | Se toman 10 búsquedas seguidas de las consultas del ground truth (menos que el límite de 15 por minuto) y se reporta el máximo como cota del percentil 95 |
| 6 | El límite de 5 intentos de login por minuto afecta a todos los casos que inician sesión desde la misma IP | El orden de la matriz deja el caso de `429` al final de los de sesión y pide esperar un minuto antes de los siguientes |
| 7 | En la base local hay un dataset de pruebas anteriores («Padron de comercios 2025») con una descripción sin sentido («óiajgpaoñdifjvnñosadifv»). Su vector queda cerca de muchos otros y aparece arriba en búsquedas que no tienen que ver con él (por ejemplo, 1.º en la consulta de CP-03) | No es un requisito incumplido: el dataset correcto sigue en el Top-5. Se deja en la base para que la ejecución refleje el ambiente real y se anota en CP-03. Ningún documento pide validar que la descripción tenga sentido; se propone como mejora (revisión humana de metadatos, Plan §14 R-11). No existe en Azure, que solo tiene el catálogo de ejemplo |
