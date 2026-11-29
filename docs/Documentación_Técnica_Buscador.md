# Documentación Técnica Buscador Semántico de Datasets Gubernamentales

**Proyecto:** Portal de Datos Abiertos del Municipio de León, Guanajuato
**Autor:** [Francisco Marin Castillo](https://frankmarincas.dev/)
**Repositorio:** https://github.com/FMarin2401/buscador_semantico_datasets_gubernamental
**Última actualización:** 2026-11-01

---
	
## Índice

1. [Descripción general](#1-descripción-general)
2. [Arquitectura](#2-arquitectura)
3. [Estructura del repositorio](#3-estructura-del-repositorio)
4. [Configuración y variables de entorno](#4-configuración-y-variables-de-entorno)
5. [Instalación y ejecución](#5-instalación-y-ejecución)
6. [Motor de búsqueda semántica](#6-motor-de-búsqueda-semántica)
7. [Persistencia de datos](#7-persistencia-de-datos)
8. [Referencia de la API](#8-referencia-de-la-api)
9. [Autenticación y control de acceso](#9-autenticación-y-control-de-acceso)
10. [Gestión de datasets](#10-gestión-de-datasets)
11. [Frontend](#11-frontend)
12. [Scripts de ingesta y evaluación](#12-scripts-de-ingesta-y-evaluación)
13. [Seguridad](#13-seguridad)
14. [Monitoreo y logging](#14-monitoreo-y-logging)
15. [Despliegue con Docker](#15-despliegue-con-docker)
16. [Historial de problemas resueltos](#16-historial-de-problemas-resueltos)
17. [Problemas conocidos y trabajo futuro](#17-problemas-conocidos-y-trabajo-futuro)

---

## 1. Descripción general

El proyecto es un portal web de datos abiertos con un **buscador semántico**. Encuentra conjuntos de datos (datasets) municipales a partir de consultas en lenguaje natural y coloquial, por ejemplo *"¿dónde tiro mis teles viejas?"* o *"se fundió el foco de la calle"*. No exige que la consulta contenga las palabras exactas del título del dataset.

Para lograrlo, convierte tanto las consultas como los metadatos de cada dataset en **embeddings** (vectores densos) y compara su similitud coseno en una base de datos vectorial.

### Capacidades principales

| Área           | Funcionalidad                                                                                                                                             |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ciudadanía     | Búsqueda semántica, exploración del catálogo con filtros, descarga en CSV/JSON/XML/GeoJSON, formulario de contacto                                        |
| Administración | Dashboard con KPIs y gráficas, publicación, edición y eliminación de datasets, buzón ciudadano, gestión de funcionarios, bitácora de auditoría exportable |
| Ingesta        | Generación automática de metadatos (título, descripción, dependencia, categoría) con Google Gemini, revisión humana y carga idempotente a ChromaDB         |
| Calidad        | Evaluación contra un *ground truth* de 100 consultas (Recall@1/5/10, MRR) y 30 consultas fuera de tema; comparación de modelos de embeddings             |

### Stack tecnológico

| Capa            | Tecnología                                                                     |
| --------------- | ------------------------------------------------------------------------------ |
| API             | Python 3.12, FastAPI, Uvicorn, Starlette                                       |
| NLP             | Sentence Transformers (`intfloat/multilingual-e5-small`), PyTorch (CPU)        |
| IA generativa   | Google Gemini (`google-genai`) — solo en el script de ingesta                  |
| Base vectorial  | ChromaDB (cliente persistente, métrica coseno, índice HNSW)                    |
| Base relacional | SQLAlchemy 2 + Alembic — SQLite en local / PostgreSQL en producción            |
| Seguridad       | PyJWT (JWT HS256), pwdlib + Argon2, SlowAPI (rate limiting)                    |
| Procesamiento   | Pandas, LXML                                                                   |
| Frontend        | HTML5, CSS3, JavaScript sin frameworks, Jinja2 (servido por FastAPI), Chart.js |
| Infraestructura | Docker, Docker Compose                                                         |

---

## 2. Arquitectura

```mermaid
flowchart LR
    subgraph Cliente
        U[Ciudadano] --> FE[Frontend HTML/JS]
        A[Funcionario] --> FE
    end

    FE -->|HTTP / JSON| API[FastAPI<br/>app/main.py]

    subgraph Backend
        API --> R1[search.py]
        API --> R2[manipulate_datasets.py]
        API --> R3[auth.py / users.py]
        API --> R4[contact.py]
        API --> R5[pages.py]
        R1 & R2 --> NLP[nlp_model.py<br/>multilingual-e5-small]
        R1 & R2 --> CH[(ChromaDB<br/>data/chroma_db)]
        R1 & R2 & R3 & R4 --> SQL[(SQLite / PostgreSQL)]
        R2 --> FS[(Archivos CSV<br/>data/raw)]
    end

    subgraph Ingesta offline
        CSV[db/seed/csv] --> S1[analyze_csv.py] -->|Gemini| CATG[catalogo_maestro_procesado.csv]
        CATG -->|revisión humana| CAT[catalogo_maestro.csv]
        CAT --> S2[migrate_chroma.py] --> CH
        S2 --> FS
    end
```

### Contenedores (docker compose)

```mermaid
flowchart LR
    B[Navegador] -->|HTTP :8080| FE[frontend<br/>nginx]
    FE -->|HTTP / JSON<br/>/api, /docs| API[api<br/>FastAPI + e5 + ChromaDB]
    API -->|SQL :5432| DB[(db<br/>PostgreSQL 16)]
    subgraph red_web
        FE
        API
    end
    subgraph red_privada [red_privada, internal]
        DB
    end
```

- **frontend**: nginx sirve las páginas (las plantillas Jinja2 se renderizan a HTML estático al construir la imagen, con `frontend/render.py`) y reenvía `/api`, `/docs`, `/redoc` y `/openapi.json` a la API. Todo queda en el mismo origen, así que la cookie de sesión y la CSP `connect-src 'self'` funcionan igual que con un solo contenedor. Es el único servicio con puerto publicado.
- **api**: FastAPI con el modelo de embeddings y ChromaDB embebida (volúmenes `chroma` y `raw`). Antes de iniciar, ejecuta `scripts/migrate_chroma.py` sobre la semilla de `db/seed/`.
- **db**: PostgreSQL en una red `internal`: no tiene salida a internet ni es accesible desde el host; solo la API lo alcanza. El esquema lo crea Alembic al arrancar la API.

En Azure se usa un solo contenedor (`Dockerfile.azure`) con API y frontend juntos y un PostgreSQL Flexible Server: ver [15. Despliegue con Docker](#15-despliegue-con-docker).

### Persistencia híbrida

- **ChromaDB** guarda el índice semántico: el ID, el título, el embedding y los metadatos de cada dataset. Es la **fuente de verdad del catálogo**.
- **La base relacional** guarda usuarios, mensajes de contacto, la bitácora de auditoría, los contadores de descargas, los reportes de la SC-001 y la tabla `datasets`, que es el registro relacional del catálogo de ChromaDB: existe para que descargas y reportes tengan llave foránea. Se sincroniza con ChromaDB al arrancar (`app/db_core/sincronizacion.py`) y en cada alta, edición o baja del panel. Su esquema se versiona con **Alembic**.
- **El sistema de archivos** (`data/raw/{id}.csv`) guarda los archivos CSV originales. El nombre de cada archivo es el ID del dataset en ChromaDB.

### Ciclo de vida de la aplicación (`lifespan`)

Al arrancar, `app/main.py` hace lo siguiente:

1. **Aplica las migraciones** de Alembic (`aplicar_migraciones()` en `app/db_core/migraciones.py`). Si la base ya tiene tablas pero no tiene control de versiones (bases creadas antes de Alembic con `create_all`), la registra automáticamente como la revisión inicial `0001`.
2. Si la tabla `usuarios` está vacía, crea un administrador inicial con `ADMIN_USER` y `ADMIN_PASSWORD`. Si faltan esas variables, el arranque falla.
3. **Sincroniza la tabla `datasets`** con ChromaDB (`sincronizar_datasets()`): inserta los que faltan, actualiza los que cambiaron y borra los que ya no están, con sus descargas y reportes.
4. **Comprueba la compatibilidad del índice**: compara el modelo con que se indexó ChromaDB (metadato `modelo_embeddings` de la colección) con el que usa la app. Si no coinciden, marca `app_state["modelo_compatible"] = False` y lo registra como error (ver [6. Protección contra índices incompatibles](#protección-contra-índices-incompatibles)).
5. Ejecuta un **warm-up**: genera un embedding de prueba y lanza una consulta a ChromaDB para cargar el modelo y el índice en RAM. Si funciona, marca `app_state["warmup_ready"] = True`.

El *readiness probe* solo responde `200` cuando el warm-up terminó, el índice es compatible y la base relacional responde.

---

## 3. Estructura del repositorio

Las rutas de la API que aparecen en el resto de este documento (`app/...`, `scripts/...`, `data/...`) son relativas a la carpeta `api/`.

```
buscador_semantico_datasets_gubernamental/
├── api/                         # Backend (contenedor "api")
│   ├── app/
│   │   ├── main.py              # App FastAPI, lifespan, middlewares (CSP), CORS, health checks
│   │   ├── nlp_model.py         # Modelo e5, prefijos query/passage, umbral de distancia
│   │   ├── db_chroma.py         # Cliente ChromaDB y helpers (buscar, listar, guardar, upsert, modelo indexado)
│   │   ├── security.py          # Cifrado y verificación de contraseñas (Argon2, migración de bcrypt)
│   │   ├── limiter.py           # Instancia de SlowAPI (rate limit por IP)
│   │   ├── catalogo.py          # Categorías oficiales
│   │   ├── db_core/
│   │   │   ├── connection.py    # Engine SQLAlchemy (SQLite/PostgreSQL), SessionLocal, get_db
│   │   │   ├── migraciones.py   # Aplica las migraciones de Alembic al arrancar
│   │   │   ├── models.py        # Modelos ORM, con sus FK y CHECK
│   │   │   ├── sincronizacion.py # Copia el catálogo de ChromaDB a la tabla datasets
│   │   │   └── auditoria.py     # registrar_evento_auditoria()
│   │   └── api/
│   │       ├── search.py        # /api/buscar, /api/catalogos
│   │       ├── manipulate_datasets.py # CRUD de datasets, descargas, bitácora
│   │       ├── auth.py          # Login/logout JWT, dependencias de autorización
│   │       ├── users.py         # Gestión de funcionarios
│   │       ├── contact.py       # Buzón ciudadano
│   │       ├── reportes.py      # SC-001: reportes de problemas en datasets
│   │       ├── esquemas.py      # Esquemas de error compartidos para OpenAPI
│   │       └── pages.py         # Páginas HTML (solo si la imagen incluye el frontend)
│   ├── alembic/                 # Migraciones (0001 esquema inicial, 0002 integridad referencial y reportes)
│   ├── alembic.ini
│   ├── scripts/
│   │   ├── config_pipeline.py   # Rutas y categorías oficiales compartidas por la ingesta
│   │   ├── analyze_csv.py       # Generación de metadatos con Gemini
│   │   ├── migrate_chroma.py    # Carga idempotente del catálogo a ChromaDB
│   │   ├── evaluate_model.py    # Evaluación: Recall@k, MRR, consultas fuera de tema, calibración del umbral
│   │   └── comparar_modelos.py  # Comparación de modelos de embeddings sin modificar ChromaDB
│   ├── eval/
│   │   ├── ground_truth.json    # 100 consultas coloquiales con su dataset esperado
│   │   ├── consultas_fuera_de_tema.json # 30 consultas que ningún dataset debería responder
│   │   ├── resultados/          # Métricas en JSON (baseline, comparación, e5_small)
│   │   └── experimentos/        # Documentación de cada experimento
│   ├── tests/                   # Pruebas automatizadas con pytest (sección 11.1)
│   ├── pytest.ini
│   ├── data/                    # (ignorado por git) chroma_db, raw, clean, usuarios.db
│   ├── logs/                    # (ignorado por git) auditoria.log
│   ├── Dockerfile               # Imagen de la API para docker compose
│   └── requirements.txt
├── frontend/                    # Contenedor "frontend"
│   ├── *.html                   # Páginas (plantillas Jinja2)
│   ├── css/style.css            # Estilos Mobile-First
│   ├── js/                      # Lógica de cliente por página
│   ├── assets/                  # Logo y favicon
│   ├── render.py                # Convierte las plantillas en HTML estático para nginx
│   ├── nginx.conf               # Estáticos, cabeceras de seguridad y proxy a la API
│   └── Dockerfile
├── db/
│   ├── seed/                    # Datos de ejemplo: catalogo_maestro.csv (revisado) y csv/ (75 CSV del municipio)
│   └── objetos_bd.sql           # Índice y vista de PostgreSQL, con su justificación
├── docs/                        # Esta documentación, la revisión de código y solicitudes_cambio.md
│   └── entrega/                 # Entregables del 2.º parcial: 01_Arquitectura (C4, DAR), 02_Datos (DER, DDA), 03_API (Diseño de API)
├── CLAUDE.md                    # Instrucciones permanentes del proyecto (convenciones, reglas, comandos)
├── docker-compose.yml           # frontend + api + db (PostgreSQL)
├── Dockerfile.azure             # Imagen de un solo contenedor para Azure (+ Dockerfile.azure.dockerignore)
├── azure/                       # Scripts del despliegue en Azure (ver azure/README.md)
└── .env.example                 # Variables de ejemplo para docker compose
```

---

## 4. Configuración y variables de entorno

Las variables se leen del archivo `.env` en la raíz del proyecto (`cp .env.example .env`). Ese archivo está excluido de git y de las imágenes Docker; docker compose lo pasa al contenedor de la API.

| Variable | Obligatoria | Descripción | Valor por defecto |
|---|---|---|---|
| `SECRET_KEY` | **Sí** | Clave para firmar los JWT. Sin ella, la app no arranca. | — |
| `ADMIN_USER` | Sí, en el primer arranque | Usuario del administrador inicial | — |
| `ADMIN_PASSWORD` | Sí, en el primer arranque | Contraseña del administrador inicial | — |
| `GEMINI_API_KEY` | Solo para `analyze_csv.py` | API key de Google Gemini | — |
| `GEMINI_MODEL` | No | Modelo de Gemini que usa `analyze_csv.py` | `gemini-3.6-flash` |
| `ALLOWED_ORIGINS` | No | Orígenes CORS permitidos, separados por comas | `http://localhost:8000` (en `.env.example`: `http://localhost:8080`) |
| `DATABASE_URL` | No | URL de PostgreSQL. Si no se define, se usa SQLite en `data/usuarios.db`. Docker compose la arma con las variables `POSTGRES_*` | — |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | No (compose) | Credenciales del contenedor `db` | `portal` / `portal_local` / `portal_datos` |
| `PUERTO_WEB` | No (compose) | Puerto del host donde se publica el frontend | `8080` |
| `CARPETA_ORIGINALES` / `CATALOGO_REVISADO` | No | Rutas de la semilla para la ingesta. La imagen de la API las apunta a `/app/seed/` | `../db/seed/csv/` y `../db/seed/catalogo_maestro.csv` |
| `ENVIRONMENT` | No | Con el valor `production`, la cookie de sesión lleva el flag `Secure` | `local` |
| `LOG_LEVEL` | No | Nivel de logging. `DEBUG` registra el detalle de cada búsqueda | `INFO` |

Ejemplo:

```env
GEMINI_API_KEY=tu_api_key
SECRET_KEY=una_cadena_larga_y_aleatoria
ADMIN_USER=admin_local
ADMIN_PASSWORD=contraseña_segura
ALLOWED_ORIGINS=http://localhost:8080
# DATABASE_URL=postgresql://usuario:pass@host:5432/portal
# ENVIRONMENT=production
# LOG_LEVEL=DEBUG
```

> Para generar una `SECRET_KEY` segura: `python -c "import secrets; print(secrets.token_urlsafe(64))"`

---

## 5. Instalación y ejecución

### Con Docker (recomendado)

```bash
git clone https://github.com/FMarin2401/buscador_semantico_datasets_gubernamental.git
cd buscador_semantico_datasets_gubernamental
cp .env.example .env
docker compose up --build
```

La aplicación queda en `http://localhost:8080` y la documentación de la API en `http://localhost:8080/docs` y `/redoc`. El README de la raíz detalla cómo detener, reiniciar y los problemas comunes.

### Local sin Docker

```bash
python -m venv venv
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r api/requirements.txt   # Incluye torch para CPU desde el índice de PyTorch
cd api
python scripts/migrate_chroma.py      # Indexa db/seed en data/chroma_db
uvicorn app.main:app --reload
```

La aplicación queda disponible en `http://localhost:8000` con SQLite, y la API sirve también el frontend desde `../frontend`.

Al arrancar, la app crea o actualiza las tablas relacionales con Alembic; no hace falta ningún paso manual. ChromaDB crea `data/chroma_db` automáticamente.

### Carga inicial del catálogo

En Docker la semilla se carga sola. Sin Docker, si arrancas con una base vectorial vacía, consulta la sección [12. Scripts](#12-scripts-de-ingesta-y-evaluación) para poblarla desde los CSV del municipio. También puedes publicar datasets uno por uno desde el panel de administración.

### Cambios en el esquema de la base relacional

Desde `api/`:

```bash
alembic revision --autogenerate -m "descripcion del cambio"  # Revisar el archivo generado en alembic/versions/
alembic upgrade head                                         # O simplemente reiniciar la app
```

---

## 6. Motor de búsqueda semántica

### Modelo

- **`intfloat/multilingual-e5-small`** (Sentence Transformers): multilingüe, genera vectores de **384 dimensiones** y ocupa lo mismo que el modelo anterior (`paraphrase-multilingual-MiniLM-L12-v2`).
- Se eligió comparando cuatro modelos contra el *ground truth*: sube el Recall@5 de **78 % a 95 %** (ver `eval/experimentos/2026-10-21_comparacion_modelos.md` y `2026-10-22_implementacion_e5.md`).
- Se carga una sola vez al importar `app/nlp_model.py`, y la imagen Docker lo descarga durante el build.

### Prefijos `query:` y `passage:`

Los modelos e5 se entrenaron con prefijos, y sin ellos rinden bastante peor. `app/nlp_model.py` expone funciones separadas para que ningún punto del código pueda olvidarlos:

| Función | Prefijo | Uso |
|---|---|---|
| `generar_embedding_consulta(texto)` / `generar_embeddings_consultas(lista)` | `"query: "` | Búsquedas de la ciudadanía y evaluación |
| `generar_embedding_documento(texto)` / `generar_embeddings_documentos(lista)` | `"passage: "` | Textos de los datasets que se indexan |

Los vectores se normalizan (`normalize_embeddings=True`).

### Texto indexado

Cada dataset se representa con este texto compuesto, generado por `texto_para_indexar()` (lo comparten el panel y `migrate_chroma.py`):

```
"{titulo}. {descripcion} Dependencia: {dependencia}"
```

En ChromaDB, el campo `document` guarda solo el **título**. El embedding, en cambio, se calcula con el texto compuesto completo (con el prefijo `passage: `).

### Flujo de una búsqueda (`GET /api/buscar`)

1. Genera el embedding del `prompt` del usuario (con el prefijo `query: `).
2. Consulta ChromaDB por los **10 vecinos más cercanos** (distancia coseno, índice HNSW).
3. Filtra los resultados con un **umbral de distancia ≤ 0.19** (`UMBRAL_DISTANCIA` en `app/nlp_model.py`) y, además, solo deja los que están a lo más **0.025 del mejor resultado** (`MARGEN_RELATIVO`, función `filtrar_por_relevancia`). El umbral decide si la consulta tiene resultados; el margen evita rellenar la lista con datasets poco relacionados.
4. Agrega a cada resultado su contador de descargas, consultando solo los IDs que se devuelven.
5. Devuelve los resultados ordenados por cercanía.

### Calibración del umbral

Cada modelo tiene su propia escala de distancias: e5 concentra casi todo entre 0.10 y 0.25, mientras que MiniLM llegaba hasta 1.0. Por eso el umbral vive junto al modelo y **hay que recalibrarlo si se cambia de modelo**:

```bash
python scripts/evaluate_model.py --calibrar
```

El valor 0.19 equilibra los aciertos visibles (89 % de las consultas muestran el dataset correcto en el Top-5) con el rechazo de consultas ajenas (83 % de las 30 consultas fuera de tema no devuelven resultados).

El margen relativo de 0.025 se agregó después (observación del 2.º parcial): con el umbral fijo casi toda consulta mostraba 10 resultados. Conserva el 89 % de aciertos visibles y baja el promedio de resultados mostrados de 7.8 a 4.6; bajar el umbral absoluto a 0.17 lograba algo parecido, pero el acierto caía a 74 %. Detalle en `api/eval/experimentos/2026-11-29_margen_relativo.md`.

### Protección contra índices incompatibles

MiniLM y e5-small generan vectores del **mismo tamaño**, así que si la app usa un modelo y ChromaDB se indexó con otro, **no hay ningún error visible**: la búsqueda simplemente compara vectores incompatibles y devuelve resultados sin sentido. Para evitarlo:

- `migrate_chroma.py` guarda el nombre del modelo en el metadato `modelo_embeddings` de la colección.
- Al arrancar, la app lo compara con `NOMBRE_MODELO`. Si no coinciden, el *readiness probe* responde `503` con el mensaje *"La base vectorial se indexó con otro modelo de embeddings; hay que re-indexarla"*.
- Una colección vacía se marca con el modelo actual al arrancar, para que los datasets que se agreguen desde el panel queden registrados correctamente.

### Enriquecimiento de descripciones

El script de ingesta pide a Gemini que incluya en la descripción **sinónimos y palabras clave** que la ciudadanía suele usar ("teléfono", "horarios", "citas"…). Esto acerca el vocabulario coloquial al de los metadatos oficiales y mejora el recall.

---

## 7. Persistencia de datos

### 7.1 ChromaDB — colección `datasets_gobierno`

| Campo | Contenido |
|---|---|
| `id` | UUID del dataset (también es el nombre del archivo en `data/raw/`). `uuid4` para los subidos desde el panel; `uuid5` determinista para los cargados con `migrate_chroma.py`. Los datasets ya indexados conservan su ID al re-indexar |
| `document` | Título del dataset |
| `embedding` | Vector de 384 dimensiones (e5-small, normalizado) |
| `metadata.dependencia` | Dependencia municipal responsable |
| `metadata.categoria` | Categoría para filtros (una de las 10 oficiales de `scripts/config_pipeline.py`) |
| `metadata.descripcion` | Descripción enriquecida |
| `metadata.fecha_actualizacion` | `YYYY-MM-DD` |
| `metadata.hash_sha256` | Hash del CSV, para detectar duplicados (en todos los datasets) |
| `metadata.archivo_original` | Nombre del CSV de origen (solo en datasets del catálogo cargados con `migrate_chroma.py`) |

**Metadato de la colección:** `modelo_embeddings` = modelo con que se generaron los vectores (lo comprueba la app al arrancar).

### 7.2 Base relacional (SQLAlchemy + Alembic)

`app/db_core/connection.py` elige el motor según `DATABASE_URL`:

- **Producción:** PostgreSQL (por ejemplo, Azure Database for PostgreSQL), usando `psycopg2-binary`.
- **Desarrollo:** SQLite en `data/usuarios.db`.

```mermaid
erDiagram
    usuarios ||--o{ bitacora_auditoria : "registra (SET NULL)"
    usuarios ||--o{ datasets : "publica (SET NULL)"
    usuarios ||--o{ reportes_dataset : "atiende (SET NULL)"
    datasets ||--o| descargas_datasets : "cuenta (CASCADE)"
    datasets ||--o{ reportes_dataset : "recibe (CASCADE)"

    usuarios {
        int id PK
        varchar50 username UK "obligatorio"
        varchar255 password_hash "Argon2 (o bcrypt antiguo)"
        varchar20 rol "CHECK admin | editor"
    }
    mensajes_contacto {
        int id PK
        varchar100 nombre
        varchar254 email
        text mensaje
        datetime fecha_envio "UTC"
    }
    bitacora_auditoria {
        int id PK
        varchar50 usuario "nombre al momento del evento"
        int usuario_id FK "opcional"
        varchar50 accion
        text detalles
        datetime fecha_hora "UTC, indexada"
    }
    datasets {
        varchar36 id PK "UUID, mismo que en ChromaDB"
        varchar200 titulo
        text descripcion
        varchar200 dependencia
        varchar100 categoria "CHECK categorías oficiales"
        varchar255 archivo_original UK "opcional"
        varchar64 hash_sha256 UK "opcional"
        date fecha_actualizacion "opcional"
        int publicado_por_id FK "opcional"
    }
    descargas_datasets {
        varchar36 id_dataset PK, FK
        int total_descargas "CHECK >= 0"
    }
    reportes_dataset {
        int id PK
        varchar36 id_dataset FK
        varchar30 tipo "CHECK 4 valores"
        text descripcion
        varchar254 email_contacto "opcional"
        varchar20 estado "CHECK abierto | en_revision | resuelto"
        datetime fecha_creacion "UTC"
        datetime fecha_actualizacion "opcional"
        int atendido_por_id FK "opcional"
    }
```

- **Valores acotados:** `rol`, `categoria`, `tipo` y `estado` se validan en la API (Pydantic) y además con `CHECK` en la base, para que ningún otro cliente pueda guardar un valor fuera de la lista.
- **Borrado:** al eliminar un dataset se borran su contador y sus reportes (`ON DELETE CASCADE` en PostgreSQL; el ORM también los borra, porque SQLite no aplica llaves foráneas por defecto). Al eliminar un usuario, sus referencias quedan en `NULL`; la bitácora conserva el nombre en `usuario`.
- **Objetos adicionales:** índice `ix_reportes_estado_fecha` y vista `v_resumen_datasets`, documentados en `db/objetos_bd.sql`.

El esquema se versiona con **Alembic** (`alembic/versions/`). La app aplica las migraciones pendientes al arrancar. Con una sola réplica es seguro; con varias, conviene ejecutarlas como un paso previo del despliegue.

---

## 8. Referencia de la API

Leyenda de acceso: 🌐 público · 🔑 sesión válida (admin o editor) · 🛡️ solo administrador

La referencia completa e interactiva está en **`/docs`** (Swagger) y `/redoc`: cada endpoint tiene resumen, descripción, esquemas de entrada y salida con ejemplos y sus códigos de respuesta, y se puede probar desde ahí (primero `POST /api/login`; el navegador guarda la cookie). La sesión se declara en OpenAPI como el esquema `APIKeyCookie` (`access_token`), así que los endpoints protegidos aparecen con candado. Los esquemas compartidos de error están en `app/api/esquemas.py`. La prueba `tests/test_documentacion.py` falla si un endpoint queda sin documentar.

### Búsqueda y catálogo

| Método | Ruta | Acceso | Límite | Descripción |
|---|---|---|---|---|
| GET | `/api/buscar?prompt=...` | 🌐 | 15/min por IP | Búsqueda semántica. `prompt` de 2 a 300 caracteres (`422` si no) |
| GET | `/api/catalogos` | 🌐 | — | Catálogo completo con contadores de descargas |
| GET | `/api/categorias` | 🌐 | — | Las 10 categorías oficiales (`app/catalogo.py`), para los selectores del panel |
| GET | `/api/datasets/{id}/vista-previa` | 🌐 | 30/min por IP | Columnas, primeras 5 filas (como texto, tal como están en el archivo) y totales. No suma al contador de descargas |
| GET | `/api/descargar/{id}?formato=csv\|json\|xml\|geojson` | 🌐 | — | Descarga el dataset e incrementa su contador. `id` debe ser un UUID y `formato` uno de los cuatro (`422` si no, sin contar la descarga) |

**Ejemplo de respuesta de `/api/buscar`:**

```json
{
  "busqueda": "dónde tiro mis llantas viejas",
  "resultados": [
    {
      "id": "3f2c...-uuid",
      "dataset_recomendado": "Centros de Acopio de Neumáticos",
      "descripcion": "Ubicación de centros de acopio de llantas...",
      "dependencia": "Dirección General de Medio Ambiente",
      "categoria": "Medio Ambiente",
      "fecha_actualizacion": "2026-10-22",
      "distancia": 0.1612,
      "descargas": 14
    }
  ]
}
```

`fecha_actualizacion` es `null` si el dataset no tiene fecha; el frontend muestra "Sin fecha".

### Autenticación

| Método | Ruta | Acceso | Límite | Descripción |
|---|---|---|---|---|
| POST | `/api/login` | 🌐 | 5/min por IP | Body `{"usuario", "password"}` (máx. 50 y 128 caracteres). Si las credenciales son válidas, emite una cookie `access_token` |
| POST | `/api/logout` | 🌐 | — | Elimina la cookie de sesión |
| GET | `/api/auth/me` | 🔑 | — | Devuelve `{username, rol}` del usuario en sesión |

### Administración de datasets

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/admin/datasets` | 🔑 | Lista el catálogo para el panel |
| POST | `/api/admin/subir` | 🔑 | Publica un dataset (`multipart/form-data`: `titulo` ≤ 200, `descripcion` ≤ 2000, `dependencia` ≤ 200, `categoria` ≤ 100, `archivo`). `201`; `409` si el mismo archivo ya está publicado |
| PUT | `/api/admin/datasets/{id}` | 🔑 | Actualiza los metadatos y regenera el embedding. `404` si no existe |
| DELETE | `/api/admin/datasets/{id}` | 🛡️ | Borra el vector, el CSV, la fila de `datasets`, su contador y sus reportes. `404` si no existe |

### Auditoría

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/admin/bitacora` | 🛡️ | Últimos 15 eventos |
| GET | `/api/admin/bitacora/exportar` | 🛡️ | Historial completo en CSV (`bitacora_auditoria_YYYYMMDD_HHMM.csv`) |

### Usuarios

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/admin/usuarios` | 🛡️ | Lista los funcionarios |
| POST | `/api/admin/usuarios` | 🛡️ | Crea un funcionario: `username` (3–50), `password` (6–72), `rol` (`admin`\|`editor`) |
| DELETE | `/api/admin/usuarios/{id}` | 🛡️ | Elimina un funcionario (no se puede eliminar la propia cuenta) |

### Contacto

| Método | Ruta | Acceso | Límite | Descripción |
|---|---|---|---|---|
| POST | `/api/contacto` | 🌐 | 5/min por IP | `nombre` (3–100), `email` válido, `mensaje` (10–2000) |
| GET | `/api/admin/mensajes` | 🔑 | — | Lista los mensajes del buzón |
| DELETE | `/api/admin/mensajes/{id}` | 🛡️ | — | Elimina un mensaje |

### Reportes de datasets (SC-001)

Ver [docs/solicitudes_cambio.md](solicitudes_cambio.md).

| Método | Ruta | Acceso | Límite | Descripción |
|---|---|---|---|---|
| POST | `/api/datasets/{id}/reportes` | 🌐 | 5/min por IP | `tipo` (`datos_incorrectos`, `desactualizado`, `archivo_danado`, `otro`), `descripcion` (10–1000), `email_contacto` opcional. `201` en estado `abierto`; `404` si el dataset no existe |
| GET | `/api/admin/reportes?estado=` | 🔑 | — | Lista los reportes, del más reciente al más antiguo |
| GET | `/api/admin/reportes/resumen-datasets` | 🔑 | — | Descargas y reportes por dataset (vista `v_resumen_datasets`) |
| PATCH | `/api/admin/reportes/{id}` | 🔑 | — | Cambia el estado. Solo avanza (`abierto` → `en_revision` → `resuelto`); otra transición o reabrir un resuelto devuelve `409` |
| DELETE | `/api/admin/reportes/{id}` | 🛡️ | — | Elimina un reporte |

### Monitoreo

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/status` | Comprueba que el servidor responde |
| GET | `/api/health/live` | *Liveness probe* |
| GET | `/api/health/ready` | *Readiness probe*: verifica el warm-up, la compatibilidad del índice vectorial con el modelo y la conexión a la BD. Devuelve `503` si algo falla. Siempre incluye `components` (`db_relacional`, `nlp_chromadb`, `indice_vectorial`) y `modelo`: el panel de administración muestra ese estado real |

### Páginas y estáticos

`pages.py` sirve las páginas HTML: `/`, `/explorar_datos.html`, `/gobierno_abierto.html`, `/apis.html`, `/guia_usuario.html`, `/contacto.html`, `/preguntas_frecuentes.html`, `/aviso_privacidad.html`, `/terminos_uso.html`, `/politicas_datos_abiertos.html`, `/login.html` y `/admin.html`. FastAPI genera además `/docs` (Swagger) y `/redoc`.

Montajes estáticos: `/css`, `/js` y `/assets` (desde `frontend/`). Los CSV **no** se sirven como estáticos: todas las descargas pasan por `/api/descargar`, que las contabiliza.

---

## 9. Autenticación y control de acceso

### Flujo

```mermaid
sequenceDiagram
    participant N as Navegador
    participant API as FastAPI
    participant DB as BD relacional
    N->>API: POST /api/login {usuario, password}
    API->>DB: Buscar usuario
    API->>API: verificar_password (Argon2; hash ficticio si no existe)
    API->>DB: (si el hash era bcrypt) guardar hash Argon2 nuevo
    API-->>N: Set-Cookie: access_token=JWT (HttpOnly, SameSite=Lax, 30 min)
    N->>API: GET /api/admin/... (cookie automática)
    API->>API: jwt.decode → sub
    API->>DB: (si requiere_admin) verificar rol == admin
    API-->>N: 200 / 401 / 403
```

- **Token:** JWT HS256 (PyJWT) con los claims `sub` (usuario), `rol` y `exp`. Expira a los **30 minutos**. Un token vencido, alterado o firmado con otra clave responde `401`.
- **Transporte:** cookie `HttpOnly`, lo que impide que JavaScript lea el token y reduce el riesgo de XSS. Tiene `SameSite=Lax` y lleva `Secure` cuando `ENVIRONMENT=production`.
- **Contraseñas** (`app/security.py`):
  - Las nuevas se cifran con **Argon2**.
  - Los hashes **bcrypt** creados antes con passlib se siguen aceptando y se **migran a Argon2** la primera vez que el usuario inicia sesión. Para verificarlos se trunca la contraseña a 72 bytes, igual que hacía bcrypt 4, así que las contraseñas largas con acentos siguen funcionando.
  - Si el usuario no existe, se verifica contra un **hash ficticio** para que el tiempo de respuesta sea el mismo y no se pueda averiguar qué usuarios existen.
- **Dependencias de FastAPI:**
  - `verificar_token`: exige una sesión válida y devuelve el nombre de usuario.
  - `requiere_admin`: además, consulta el rol **en la base de datos** (no en el token), así que un cambio de rol surte efecto de inmediato.

### Roles

| Acción | `editor` | `admin` |
|---|:---:|:---:|
| Ver el catálogo y los mensajes del panel | ✅ | ✅ |
| Publicar y editar datasets | ✅ | ✅ |
| Eliminar datasets | ❌ | ✅ |
| Eliminar mensajes | ❌ | ✅ |
| Ver y exportar la bitácora | ❌ | ✅ |
| Gestionar funcionarios | ❌ | ✅ |

---

## 10. Gestión de datasets

### Publicación (`POST /api/admin/subir`)

Las validaciones se aplican en este orden:

1. Los campos de texto respetan sus longitudes máximas (`422` si no).
2. La extensión debe ser `.csv`.
3. El tamaño máximo es **25 MB** (`413` si se supera).
4. El contenido debe ser un **CSV legible**: se rechazan los archivos binarios renombrados (con bytes nulos) y los que pandas no puede leer, ni en `utf-8` ni en `latin-1`. No se confía en el `content-type`, que lo manda el navegador y se puede falsificar.
5. Se calcula el **SHA-256** del contenido y se busca en ChromaDB con un filtro (`where={"hash_sha256": ...}`). Si ya existe, se responde `409 Conflict`.

Después:

6. Se genera el embedding **antes** de escribir nada.
7. Se guarda el archivo en `data/raw/{uuid}.csv` y se inserta en ChromaDB. Si ChromaDB falla, el CSV se borra (no quedan archivos huérfanos) y se responde `500` con un mensaje genérico.
8. El evento se registra en la bitácora (tabla y `logs/auditoria.log`).

### Edición (`PUT /api/admin/datasets/{id}`)

Reemplaza el título, la descripción, la dependencia y la categoría, **regenera el embedding** y actualiza la fecha. Parte de los metadatos existentes, así que **conserva `hash_sha256` y `archivo_original`**. Sin `archivo_original`, `migrate_chroma.py` no reconocería el dataset y lo duplicaría.

### Eliminación (`DELETE /api/admin/datasets/{id}`)

Borra en cascada lógica:

1. El registro en ChromaDB.
2. El archivo `data/raw/{id}.csv`.
3. El contador en `descargas_datasets`.

También registra el evento en la bitácora.

### Descarga y conversión de formatos

| Formato | Implementación |
|---|---|
| `csv` | Se entrega el archivo original (`FileResponse`) |
| `json` | `DataFrame.to_json(orient="records")` |
| `xml` | `DataFrame.to_xml()`, con los nombres de columna saneados (`\W+` → `_`) |
| `geojson` | Un `Feature` por fila. Si existen las columnas `latitud`/`lat` y `longitud`/`lon` con valores numéricos, se genera una geometría `Point`; si no, `geometry: null` |

La lectura intenta primero con `utf-8` y, si falla, recurre a `latin-1`. Cada descarga válida incrementa el contador; un formato inválido se rechaza (`422`) antes de contar.

---

## 11. Frontend

FastAPI sirve el frontend como plantillas Jinja2, sin build ni frameworks pesados.

| Página | Script | Función |
|---|---|---|
| `index.html` | `index.js` | Portada con caja de búsqueda; redirige a la exploración |
| `explorar_datos.html` | `busqueda.js` | Búsqueda semántica, filtro por categoría (botón **Filtros** con contador, visible también en móvil), ordenamiento, paginación, ficha técnica (descripción, categoría y vista previa del CSV; se cierra con Escape y devuelve el foco) y descarga en varios formatos. Sincroniza los filtros con la URL |
| `login.html` | `login.js` | Inicio de sesión |
| `admin.html` | `admin.js` | Panel con pestañas: **Dashboard** (KPIs, gráfica ordenada de Chart.js y salud real del sistema desde `/api/health/ready`), **Subir** y **Gestionar catálogo** (categorías solo de la lista oficial), **Buzón ciudadano**, **Funcionarios**. En móvil el menú lateral pasa a una fila superior. Oculta opciones según el rol (`/api/auth/me`) |
| `contacto.html` | `contacto.js` | Formulario del buzón ciudadano |
| Páginas informativas | — | Gobierno abierto, APIs, guía de usuario, FAQ, aviso de privacidad, términos de uso, políticas de datos abiertos |
| Todas | `accesibilidad.js` | Controles de accesibilidad |

**Buenas prácticas aplicadas:**

- Las funciones `escaparHTML` y `escaparAtributo` previenen XSS al pintar datos del servidor.
- **Todo el JavaScript vive en archivos `.js`**: no hay scripts inline ni atributos `onclick=`, lo que permite una CSP sin `'unsafe-inline'`.
- **Chart.js** se carga con versión fija (`chart.js@4.5.1`) y firma **SRI** (`integrity`): si el archivo del CDN cambia, el navegador se niega a ejecutarlo.
- Los inputs tienen los mismos `maxlength` que valida el backend.
- **Botones:** `.btn-primary` (relleno) para la acción principal de cada pantalla y `.btn-outline` (delineado) para las secundarias.
- **Accesibilidad verificada** con Playwright en 17 pantallas (escritorio 1366 px y móvil 390 px): contraste WCAG AA en todo el texto, elementos táctiles de al menos 24 px y sin desborde horizontal en móvil.
- El CSS es Mobile-First, con Flexbox y Grid.
- La autorización se hace siempre en el servidor. El ocultamiento de opciones en el cliente es solo para la experiencia de usuario.

---

## 11.1 Pruebas automatizadas (`api/tests/`)

Suite de **pytest** que ejercita la API completa con el `TestClient` de FastAPI:

```bash
docker compose exec api pytest      # Dentro del contenedor (pytest viene en la imagen)
cd api && pytest                    # Sin Docker, con el entorno virtual
```

- **Aislamiento:** cada corrida trabaja en una carpeta temporal con su propia SQLite, ChromaDB, `data/raw` y logs (`tests/conftest.py`). No toca los datos de desarrollo ni el PostgreSQL del contenedor. Usa el modelo de embeddings real, porque las pruebas de búsqueda dependen de él.
- **Sesiones:** inicia sesión una vez como administrador y como editor; los fixtures `como_admin`, `como_editor`, `sin_sesion` y `sesion(rol)` cambian la cookie. El rate limit se reinicia antes de cada prueba.

| Archivo | Qué cubre |
|---|---|
| `test_reportes.py` | SC-001: creación pública, validaciones (`422`), dataset inexistente (`404`), límite (`429`), flujo de estados, **prueba negativa** (reabrir un reporte resuelto → `409`), retroceso (`409`), permisos de editor (`403`), bitácora, vista de resumen y borrado en cascada |
| `test_datasets.py` | Publicar (`201`), duplicado por hash (`409`), categoría no oficial (`422`), archivo que no es CSV (`400`), editar y borrar (`404`, `403`), descargas en 4 formatos con su contador, vista previa, búsqueda semántica por significado y umbral |
| `test_usuarios.py` | Login, cookie `HttpOnly`, mismo error para usuario inexistente, límite de intentos (`429`), token alterado, alta y baja de funcionarios, duplicado (`409`), rol inválido (`422`), no borrarse a sí mismo (`400`), editor sin acceso (`403`) |
| `test_contacto.py` | Buzón: envío, validaciones y permisos |
| `test_documentacion.py` | Que `/openapi.json` documente cada endpoint: resumen y descripción, esquema de respuesta, ejemplo en cada cuerpo de entrada, `401` y cookie en los protegidos, y algún código de error en los que reciben datos |

---

### Pruebas de sistema

Además de `pytest`, la matriz de casos de sistema del Tema 10 vive en `docs/pruebas/`: `contexto_pruebas.md` (23 requisitos con su documento fuente), `casos.json` (28 casos, fuente de `matriz_pruebas.xlsx`, generado con `llenar_matriz.py` sobre la plantilla del curso), `ejecutar_casos.py` (los ejecuta en Chromium con Playwright, respeta los límites de peticiones y toma una captura por caso en `evidencias/`) y `LEEME.md` con el resumen de la ejecución.

---

## 12. Scripts de ingesta y evaluación

Se pueden ejecutar desde cualquier carpeta: cada script se ubica en la raíz del proyecto. Las rutas y las categorías oficiales del pipeline están en `scripts/config_pipeline.py`.

### Pipeline de ingesta

```
db/seed/csv/*.csv
        │  analyze_csv.py (Gemini)
        ▼
data/clean/catalogo_maestro_procesado.csv   ← salida sin revisar
        │  revisión humana (intencional)
        ▼
db/seed/catalogo_maestro.csv             ← versión revisada
        │  migrate_chroma.py
        ▼
ChromaDB + data/raw/{id}.csv
```

La revisión humana es intencional: Gemini puede inventar una dependencia que suene oficial o describir mal un dataset.

### 12.1 `scripts/analyze_csv.py` — metadatos con IA

1. Lee cada CSV de `db/seed/csv/` que todavía no esté en el catálogo.
2. Envía una muestra de **5 filas** a Gemini (`GEMINI_MODEL`, por defecto `gemini-3.6-flash`).
3. Usa **salida estructurada**: un esquema Pydantic con `titulo`, `descripcion`, `dependencia` y `categoria`. `categoria` es un `Enum` con las 10 categorías oficiales, así que Gemini no puede inventar otra.
4. Ante errores temporales (429, 5xx o fallas de red) reintenta con **backoff exponencial** (2, 4, 8, 16 s). Un error de la solicitud (4xx) no se reintenta.
5. Guarda el catálogo después de cada archivo, así que si se interrumpe no se pierde lo ya procesado.

```bash
python scripts/analyze_csv.py                   # Solo procesa los CSV nuevos
python scripts/analyze_csv.py --forzar          # Vuelve a procesar todos
python scripts/analyze_csv.py --solo-columnas   # Privacidad: envía solo los encabezados, sin filas
```

> **Privacidad:** las filas de muestra se envían a la API de Google. Para archivos con datos personales, usa `--solo-columnas`.

### 12.2 `scripts/migrate_chroma.py` — carga idempotente

1. Lee `db/seed/catalogo_maestro.csv` (la versión revisada).
2. **Reutiliza el ID** de los datasets que ya están indexados (los busca por `archivo_original`), así que conservan su CSV en `data/raw/` y su contador de descargas. Los nuevos reciben un `uuid5` determinista.
3. Calcula `hash_sha256`, para que el panel detecte duplicados.
4. Recalcula los embeddings **de todos los datasets**, incluidos los subidos desde el panel, en lote, y los guarda con `upsert`.
5. Registra el modelo en el metadato `modelo_embeddings` de la colección.

```bash
python scripts/migrate_chroma.py --simular  # Muestra qué cambiaría
python scripts/migrate_chroma.py
```

Se puede ejecutar las veces que haga falta: no duplica datasets. Es el paso obligatorio después de **cambiar de modelo de embeddings**.

### 12.3 `scripts/evaluate_model.py` — calidad del buscador

Evalúa directamente contra ChromaDB, sin pasar por la API (así no le afectan el rate limit ni el umbral):

- **Recall@1, @5 y @10** y **MRR@10** sobre las 100 consultas de `eval/ground_truth.json`. El objetivo de la planeación es **Recall@5 ≥ 85 %**.
- **Recall@5 visible:** el dataset correcto en el Top-5 **y** dentro del umbral de la API, que es lo que realmente ve la ciudadanía.
- **Rechazo de consultas ajenas:** porcentaje de las 30 consultas de `eval/consultas_fuera_de_tema.json` que el umbral filtra.

```bash
python scripts/evaluate_model.py
python scripts/evaluate_model.py --calibrar --salida eval/resultados/e5_small.json
```

Si ChromaDB se indexó con otro modelo, el script se detiene y pide re-indexar.

**Resultados actuales (e5-small, umbral 0.19):** Recall@5 95 %, Recall@5 visible 89 %, rechazo de consultas ajenas 83 %.

### 12.4 `scripts/comparar_modelos.py` — comparación de modelos

Codifica en memoria los datasets indexados y las consultas con varios modelos (MiniLM, mpnet, e5-small, e5-base), **sin modificar ChromaDB**, y reporta las métricas y las distancias para calibrar el umbral.

```bash
python scripts/comparar_modelos.py
python scripts/comparar_modelos.py minilm e5-small --salida eval/resultados/comparacion.json
```

---

## 13. Seguridad

| Control | Implementación |
|---|---|
| Contraseñas | **Argon2** (pwdlib). Los hashes bcrypt antiguos se migran al iniciar sesión |
| Enumeración de usuarios | Verificación contra un hash ficticio cuando el usuario no existe, para igualar los tiempos de respuesta |
| Sesión | JWT (PyJWT) en una cookie `HttpOnly` y `SameSite=Lax`, `Secure` en producción, expiración de 30 min |
| Autorización | RBAC en el servidor; el rol se verifica contra la BD |
| Fuerza bruta / abuso | SlowAPI: login 5/min, contacto 5/min, búsqueda 15/min por IP. La IP se toma del **último** valor de `X-Forwarded-For` (el que agrega el proxy más cercano), no del primero, que el cliente podría inventar si algún proxy conserva la cabecera (`app/limiter.py`). El ingress de Azure reemplaza la cabecera con la IP real |
| Validación de entradas | Longitudes máximas en búsqueda, login, formularios y metadatos; IDs como `UUID`; formatos de descarga como `Literal` |
| Cabeceras HTTP | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Strict-Transport-Security`, `Referrer-Policy`, `Content-Security-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy` y `Cross-Origin-Resource-Policy` (SC-004). Sin versión en `Server`: `server_tokens off` en nginx y Uvicorn con `--no-server-header` |
| CSP | Portal: `script-src` sin `'unsafe-inline'` y limitado a `'self'` y a la versión fija de Chart.js; `frame-ancestors 'none'`, `form-action 'self'`, `base-uri 'self'` y `object-src 'none'`. `style-src` conserva `'unsafe-inline'` (riesgo aceptado H-08). `/docs` y `/redoc` tienen una CSP propia, porque FastAPI las genera con un script inline y recursos de CDN |
| Dependencias del frontend | Chart.js con versión fija y SRI |
| CORS | Lista blanca configurable (`ALLOWED_ORIGINS`), solo con los métodos GET, POST, PUT, PATCH y DELETE y la cabecera `Content-Type` (SC-004) |
| Subida de archivos | Validación de extensión, tamaño y contenido (CSV legible, no binario); el archivo se renombra a un UUID (evita *path traversal*); detección de duplicados por SHA-256 |
| Errores | Los `500` devuelven un mensaje genérico; el detalle va al log con `logger.exception` |
| Inyección SQL | Consultas mediante el ORM de SQLAlchemy |
| XSS | Escapado en el frontend y CSP restrictiva |
| Secretos | `.env` excluido de git y de la imagen Docker |
| Imagen Docker | `.dockerignore` excluye `usuarios.db` (hashes de contraseñas), los CSV originales, `docs/`, `eval/`, `logs/` y, en la imagen de Azure, las pruebas. Los contenedores corren sin root: la API con el usuario `app` (UID 10001), que solo escribe en `data/` y `logs/`, y el frontend con la imagen `nginx-unprivileged` (SC-002) |
| Dependencias | Versiones fijadas; las que tenían vulnerabilidades con versión corregida se actualizaron (SC-003). Quedan las de chromadb, que afectan a su servidor HTTP, no usado (riesgo aceptado H-03) |
| Auditoría | Registro dual: tabla `bitacora_auditoria` y `logs/auditoria.log` |
| Eventos de seguridad | Logger `seguridad` (SC-005): login exitoso y fallido, peticiones sin sesión, tokens inválidos y accesos denegados por rol, con usuario, IP, método y ruta; nunca la contraseña ni el token |
| Azure | La app se conecta a PostgreSQL con `portal_app`, sin privilegios de servidor, y descarga su imagen con identidad administrada; el administrador del registro está desactivado (SC-007) |

La matriz de hallazgos, las decisiones y la comparación de los escaneos antes y después están en [`seguridad.md`](seguridad.md).

---

## 14. Monitoreo y logging

- **Logging:** nivel `INFO` por defecto (`LOG_LEVEL`), que se envía a consola y a `logs/auditoria.log`. Con `LOG_LEVEL=DEBUG` se registran además el prompt y las distancias del top 10 de cada búsqueda, algo útil para depurar, pero que no conviene en producción.
- **Health checks** para orquestadores (Docker, Kubernetes, Azure Container Apps):
  - Liveness: `GET /api/health/live`
  - Readiness: `GET /api/health/ready` (devuelve `503` hasta que termina el warm-up, si el índice vectorial se creó con otro modelo o si la BD no responde)

---

## 15. Despliegue con Docker

### Compose (`docker-compose.yml`): tres contenedores

```bash
cp .env.example .env
docker compose up --build
```

| Servicio | Construcción | Puerto en el host | Redes | Volúmenes |
|---|---|---|---|---|
| `frontend` | `frontend/Dockerfile`: etapa Python que renderiza las plantillas (`render.py`) y etapa `nginxinc/nginx-unprivileged:1.27.5-alpine` (sin root, SC-002) | `${PUERTO_WEB:-8080}` → 8080 | `red_web` | — |
| `api` | `api/Dockerfile`, con `db/seed` como contexto adicional (`seed`) copiado a `/app/seed` | ninguno | `red_web`, `red_privada` | `chroma` → `/app/data/chroma_db`, `raw` → `/app/data/raw` |
| `db` | `postgres:16.10-alpine` | ninguno | `red_privada` (`internal: true`) | `pgdata` |

- **Orden de arranque:** `db` (healthcheck `pg_isready`) → `api` (healthcheck `/api/health/ready`, con `start_period` de 180 s para la carga del modelo) → `frontend`.
- **Arranque de la API:** `python scripts/migrate_chroma.py && exec uvicorn ...`. El script es idempotente: el primer arranque indexa los 75 datasets de la semilla y los siguientes los dejan igual. Después, el `lifespan` aplica las migraciones de Alembic en PostgreSQL y crea el administrador inicial.
- **Imagen de la API:** igual que la de Azure (modelo descargado durante el build, `curl` para el healthcheck), pero sin el frontend y sin `data/`: arranca vacía y se llena con la semilla. Como no existe la carpeta `frontend`, no monta las páginas (`pages.FRONTEND_DIR` es `None`).
- **nginx:** reenvía `/api/`, `/docs`, `/redoc` y `/openapi.json` con `X-Forwarded-For $proxy_add_x_forwarded_for` (el limiter usa la última IP, la del cliente) y `client_max_body_size 26m`. Agrega a las páginas las mismas cabeceras de seguridad y CSP que el middleware de `main.py`; si cambian allá, hay que cambiarlas en `frontend/nginx.conf`.
- **Reiniciar desde cero:** `docker compose down -v` borra los volúmenes; el siguiente `up` vuelve a cargar la semilla.

### Imagen de Azure (`Dockerfile.azure`)

- Se construye desde la raíz: copia `api/` a `/app` y `frontend/` a `/app/frontend`, así FastAPI sirve las páginas y la API en un solo contenedor. Usa su propio `Dockerfile.azure.dockerignore`.
- Base `python:3.12-slim`, con las dependencias de sistema para compilar LXML.
- **Descarga el modelo `intfloat/multilingual-e5-small` durante el build**, para que el contenedor arranque sin depender de Hugging Face.
- Copia `api/data/chroma_db` y `api/data/raw` desde la máquina donde se construye: **sin volumen** (como en Azure Container Apps), esos son los datasets que sirve la app. `api/data/` no está en git, así que **hay que re-indexar con `migrate_chroma.py` antes de construir** si cambió el modelo o el catálogo. Si se olvida, el *readiness* responde `503` en lugar de servir búsquedas incorrectas.
- Uvicorn arranca con `--proxy-headers --forwarded-allow-ips=*` para respetar `X-Forwarded-Proto`, porque Azure termina el HTTPS. Con `*`, Uvicorn toma la **primera** IP de `X-Forwarded-For`, que detrás de un proxy que conserve la cabecera podría falsificar el cliente; por eso el rate limit no usa esa IP, sino la última (ver [13. Seguridad](#13-seguridad)). En Azure la cabecera trae una sola IP, la real.

### Azure Container Apps

Los scripts y pasos reproducibles están en [`azure/`](../azure/README.md): `crear_infraestructura.sh` (todo desde cero), `desplegar.sh` (versión nueva o regreso a una anterior), `gobierno.sh` (etiquetas, presupuesto con alertas al 50/75/90 % y rol de Lector del profesor) y `verificar.sh` (comprobación externa). El diagrama de despliegue es la página «Despliegue en Azure» de `docs/entrega/01_Arquitectura/DAR_Arquitectura.drawio`, exportada como `DAR_Despliegue_Azure.png`.

| Recurso | Valor |
|---|---|
| Dominio | **https://buscador.frankmarincas.dev** (certificado administrado gratuito de Azure, se renueva solo) |
| Container App | `app-buscador-datos` (grupo `rg-portal-datos`, región Mexico Central) |
| Entorno | `env-buscador`, modo **WorkloadProfiles** (perfil Consumption) |
| URL de Azure | https://app-buscador-datos.reddune-b857c04d.mexicocentral.azurecontainerapps.io (sigue funcionando junto al dominio) |
| DNS | Cloudflare: `CNAME buscador` → URL de Azure y `TXT asuid.buscador` con el código de verificación. El proxy de Cloudflare debe quedar **apagado** ("DNS only"): con él encendido, Azure no puede emitir el certificado y todas las visitas llegarían con IPs de Cloudflare, lo que rompería el rate limit |
| Registro | `acrportaldatos6462.azurecr.io/portal-datos-leon` (ACR Basic) |
| Versión desplegada | **`v11`** (desde 2026-11-29: ejemplos completos de respuesta en Swagger y margen relativo en la búsqueda, observaciones del 2.º parcial). En el registro se conservan `v10` (correcciones de seguridad SC-002 a SC-006), `v9` (PostgreSQL, antes de las correcciones), `v8` (SQLite efímera), `v7` (rediseño del frontend), `v6` (fases 1 a 6 y e5) y `v5` (anterior a la revisión, con MiniLM) |
| Recursos | 1 vCPU, 2 GiB |
| Escala | Mínimo 0, máximo **1** réplica: se apaga cuando nadie lo usa (la primera visita espera la carga del modelo) y con una sola réplica la ChromaDB de la imagen y el rate limit son consistentes |
| Base relacional | **Azure Database for PostgreSQL Flexible Server** `psql-buscador-1924051` (PostgreSQL 16, Burstable B1ms, 32 GB sin auto-crecimiento, respaldo de 7 días, sin alta disponibilidad ni respaldo geo-redundante: la configuración del beneficio gratuito de Azure for Students). Base `portal_datos`; firewall con los servicios de Azure y la IP del administrador; SSL obligatorio. Etiquetas `alumno`, `curso` y `ambiente`. El Container App la recibe en `DATABASE_URL` (secreto `database-url`). Usuarios, bitácora, mensajes, descargas y reportes persisten entre reinicios |
| Límite conocido | ChromaDB y `data/raw` siguen dentro de la imagen. Un dataset publicado o editado desde el panel funciona mientras el contenedor esté encendido, pero al reiniciar vuelve el catálogo de la imagen y la sincronización retira de PostgreSQL lo que no esté en él (con sus descargas y reportes). Para conservarlos haría falta un volumen de Azure Files para `data/` |
| Variables | `ENVIRONMENT=production`, `ALLOWED_ORIGINS`; `SECRET_KEY`, `ADMIN_PASSWORD` y `DATABASE_URL` como **secretos** del Container App (`secretRef`) |
| Probes | **Startup** y **readiness** en `/api/health/ready` (el tráfico solo llega cuando el modelo cargó y el índice es compatible); **liveness** en `/api/health/live` |

Para publicar una versión nueva:

```bash
(cd api && python scripts/migrate_chroma.py --simular)   # Debe mostrar 0 cambios: la imagen copia esta Chroma
docker build -f Dockerfile.azure -t acrportaldatos6462.azurecr.io/portal-datos-leon:vN .
az acr login -n acrportaldatos6462
docker push acrportaldatos6462.azurecr.io/portal-datos-leon:vN
az containerapp update -n app-buscador-datos -g rg-portal-datos --image acrportaldatos6462.azurecr.io/portal-datos-leon:vN
```

Para volver a la versión anterior, el mismo `az containerapp update` con la etiqueta previa: `:v6` deshace solo el rediseño; `:v5` vuelve a antes de la revisión, y trae su propia Chroma indexada con MiniLM, así que es coherente por sí sola.

`az containerapp update --image` solo cambia la imagen: las réplicas, los probes, las variables, los secretos y el dominio se conservan.

> **Entornos Express:** la extensión `containerapp` de la CLI crea entornos en modo **Express** si no se indica otra cosa. Esos entornos **no admiten dominios personalizados** (error `ExpressEnvironmentFeatureNotSupported`). El entorno original (`env-portal-datos-clean`) era Express, y por eso la app se migró a `env-buscador`. Para crear un entorno nuevo, usar siempre `az containerapp env create ... --environment-mode WorkloadProfiles`. El modo no aparece en `az containerapp env show`; se ve en la API REST como `properties.environmentMode`.

### Despliegue de `v6` (2026-10-22)

Verificado contra la URL pública después de desplegar:

- `/api/health/ready` responde `200`; el catálogo tiene los 75 datasets.
- Búsquedas con e5: "dónde tiro mis llantas viejas" → *Centros de Acopio de Neumáticos*; "se fundió el foco de la calle" → *Reportes de Fallas en Alumbrado Público*; "receta de pastel de chocolate" → sin resultados.
- Un login real devuelve la cookie con `HttpOnly; Secure; SameSite=lax`.
- Rate limit: de 16 intentos rápidos de login con IPs falsas en `X-Forwarded-For`, 7 recibieron `429`.
- Chromium (Playwright): las páginas públicas, la búsqueda, `/docs` y `/redoc` cargan sin errores de consola ni de CSP.
- Las sesiones abiertas siguen siendo válidas: los secretos conservan los valores que tenían como variables.

**No medido:** el tiempo de arranque en frío (escala desde 0). El *startup probe* le da hasta ~4 minutos para cargar el modelo.

### Despliegue de `v7` (2026-10-22)

La `v7` agrega el rediseño del frontend (#14): salud real en el panel, categorías oficiales, tarjetas y ficha con vista previa, botones consistentes, móvil y accesibilidad. Solo cambió la imagen; probes, réplicas, secretos y dominio se conservaron.

Verificado en `buscador.frankmarincas.dev`: readiness con estado por componente, `/api/categorias` (10), vista previa de un dataset, ícono de búsqueda SVG y panel sin estados fijos. En Chromium, en escritorio y móvil: tarjetas nuevas, ficha con vista previa, sin desborde horizontal y sin errores de consola ni de CSP.

### Despliegue de `v8` (2026-11-01)

Primera imagen construida con `Dockerfile.azure` desde la estructura `api/` + `frontend/`. Antes de construir, `migrate_chroma.py --simular` mostró 0 cambios (la imagen copia esa Chroma). Solo cambió la imagen; probes, réplicas, secretos y dominio se conservaron (revisión `app-buscador-datos--0000003`).

Verificado en `buscador.frankmarincas.dev`: readiness `200` con los tres componentes en `ok`; al arrancar se aplicaron las migraciones `0001 → 0002` sobre la SQLite nueva y la tabla `datasets` se sincronizó con los 75 datasets; catálogo con 75; "dónde tiro mis llantas viejas" → *Centros de Acopio de Neumáticos*; `/openapi.json` versión 2.0.0 con las rutas de reportes; `POST` de un reporte a un dataset inexistente → `404`; `/api/admin/reportes` sin sesión → `401`; CSP y HSTS presentes. En Chromium, `/docs` muestra los 28 endpoints y el formulario de reporte de la ficha funciona, sin errores de consola.

Para volver a la versión anterior: `az containerapp update ... --image acrportaldatos6462.azurecr.io/portal-datos-leon:v7`.

### PostgreSQL y despliegue de `v9` (2026-11-28)

Se creó el Flexible Server (fue necesario registrar el proveedor `Microsoft.DBforPostgreSQL` en la suscripción):

```bash
az provider register -n Microsoft.DBforPostgreSQL --wait
az postgres flexible-server create -g rg-portal-datos -n psql-buscador-1924051 -l mexicocentral \
  --tier Burstable --sku-name Standard_B1ms --storage-size 32 --storage-auto-grow Disabled --version 16 \
  --backup-retention 7 --geo-redundant-backup Disabled --zonal-resiliency Disabled \
  --admin-user portaladmin --admin-password "<contraseña>" --public-access 0.0.0.0 \
  --tags alumno=192405-1 curso=ingsw-2026 ambiente=dev --yes
az postgres flexible-server db create -g rg-portal-datos --server-name psql-buscador-1924051 --name portal_datos
az postgres flexible-server firewall-rule create -g rg-portal-datos --server-name psql-buscador-1924051 \
  --name <nombre-regla> --start-ip-address <ip> --end-ip-address <ip>
az containerapp secret set -n app-buscador-datos -g rg-portal-datos \
  --secrets "database-url=postgresql+psycopg2://portaladmin:<contraseña>@psql-buscador-1924051.postgres.database.azure.com:5432/portal_datos?sslmode=require"
az containerapp update -n app-buscador-datos -g rg-portal-datos \
  --image acrportaldatos6462.azurecr.io/portal-datos-leon:v9 --set-env-vars DATABASE_URL=secretref:database-url
```

`--public-access 0.0.0.0` crea la regla que admite solo a los servicios de Azure; nunca se abre el rango completo. Antes de desplegar, `alembic upgrade head` y `alembic check` se ejecutaron contra el servidor: 6 tablas, la vista `v_resumen_datasets` y el índice `ix_reportes_estado_fecha`, sin operaciones pendientes. La única modificación de código es `pool_pre_ping=True` en `app/db_core/connection.py`, porque Azure cierra las conexiones inactivas.

Verificado: readiness `200` con `db_relacional` en `ok`; PostgreSQL con el administrador inicial y los 75 datasets sincronizados; un reporte creado con `POST /api/datasets/{id}/reportes` siguió en la base después de reiniciar la revisión (réplica nueva). 60 pruebas en verde.

Para volver a SQLite efímera: `az containerapp update ... --image ...:v8 --remove-env-vars DATABASE_URL`.

### Correcciones de seguridad y despliegue de `v10` (2026-11-28)

`azure/desplegar.sh v10` publicó la imagen con las SC-002 a SC-006 (contenedor sin root, dependencias actualizadas, cabeceras, registro de eventos de seguridad y documentación sin credenciales). La SC-007 cambió la configuración de Azure: la app se conecta con el usuario `portal_app` (secreto `database-url`) y descarga la imagen con su identidad administrada (`AcrPull`); el administrador del registro quedó desactivado. Verificado: `azure/verificar.sh` 9 de 9, cabeceras nuevas sin `Server` (`docs/evidencias/despues/curl-azure.txt`) y baseline de ZAP contra la URL pública sin alertas de fallo (`zap-azure.*`).

`desplegar.sh` ahora espera a que la revisión nueva quede lista antes de verificar: en el primer intento, `verificar.sh` comprobó la `v9`, que siguió atendiendo mientras la `v10` cargaba el modelo.

### Despliegue de `v11` (2026-11-29)

`azure/desplegar.sh v11`: ejemplos completos de respuesta en `/docs` y margen relativo de 0.025 en la búsqueda (observaciones del 2.º parcial). Revisión `app-buscador-datos--0000006`; `verificar.sh` 9 de 9 contra la revisión nueva; en producción, `EstadoServidor` ya trae su ejemplo y «¿Dónde tiro las llantas viejas de mi carro?» devuelve solo *Centros de Acopio de Neumáticos*.

### Dominio propio (2026-10-22)

La app se recreó en el entorno `env-buscador` (WorkloadProfiles) con la misma imagen `v6`, los mismos secretos, probes y escala, y se enlazó `buscador.frankmarincas.dev` con un certificado administrado (emitido por DigiCert). Verificado por el dominio: certificado válido, página de inicio, readiness, búsqueda y login. La app y el entorno Express originales se borraron después.

### Checklist de producción

Marcado = aplicado en el despliegue actual de Azure.

- [x] Definir `ENVIRONMENT=production` (activa la cookie `Secure`).
- [x] Usar una `SECRET_KEY` larga y aleatoria.
- [x] Ajustar `ALLOWED_ORIGINS` al dominio real.
- [x] Configurar `DATABASE_URL` hacia PostgreSQL (Flexible Server, desde `v9`).
- [x] Servir detrás de HTTPS (la cabecera HSTS ya está activa).
- [x] Re-indexar con `migrate_chroma.py` antes de construir la imagen si cambió el modelo o el catálogo.
- [ ] Respaldar periódicamente `api/data/chroma_db` y `api/data/raw`. *Importante: `api/data/` no está en git y la imagen copia la Chroma local, así que la copia de tu máquina es la única. Hay un respaldo de la versión MiniLM en `~/.cache/respaldo_chroma_minilm_2026-10-22`.*
- [x] Mantener `LOG_LEVEL` en `INFO` (el valor por defecto).
- [x] Guardar `SECRET_KEY` y `ADMIN_PASSWORD` como secretos, no como variables en texto plano.
- [x] Configurar los probes de startup, readiness y liveness.

---

## 16. Historial de problemas resueltos

La revisión de código del 2026-10-07 (`docs/pendientes.md`) detectó varios fallos. Esta tabla resume cómo se resolvió cada uno.

| Problema | Causa | Solución | PR |
|---|---|---|---|
| **La evaluación Top-5 no medía nada real** | Comparaba contra `archivo_original`, un campo que `/api/buscar` no devuelve; con la cadena vacía, `"" in texto` siempre es `True`, así que cualquier consulta con resultados contaba como acierto. Además, el rate limit de 15/min respondía `429` a la mayoría de las 100 consultas | `evaluate_model.py` consulta ChromaDB directamente y compara el archivo exacto. La línea base real resultó ser **78 %** | #2 |
| El modelo no alcanzaba la meta del 85 % | MiniLM llegaba a 78 % (y solo 65 % visible con el umbral de 0.60) | Cambio a `multilingual-e5-small` (95 %), umbral recalibrado a 0.19 | #7 |
| La subida de un CSV bloqueaba el servidor | `publicar_dataset` era `async def` con trabajo de CPU (embedding) | Endpoint `def`, que FastAPI ejecuta en un threadpool | #3 |
| Errores internos expuestos al cliente | `detail=f"... {str(e)}"` | Mensaje genérico + `logger.exception` | #3 |
| Logging fijo en `DEBUG` | `level=logging.DEBUG` | `LOG_LEVEL`, `INFO` por defecto | #3 |
| Entradas sin límites | `prompt`, IDs y metadatos sin validar | Longitudes máximas, `UUID`, `Literal` | #3, #8 |
| Dependencias de seguridad sin mantenimiento | `python-jose` y `passlib` (que obligaba a fijar `bcrypt==4.0.1`) | PyJWT y pwdlib con Argon2, con migración automática de los hashes bcrypt | #5 |
| Enumeración de usuarios por tiempo | Si el usuario no existía, no se calculaba ningún hash | Hash ficticio | #5 |
| La imagen Docker incluía `usuarios.db` | `.dockerignore` no excluía `data/` | Se excluyen `usuarios.db`, los CSV originales, `docs/`, `eval/` y `logs/` | #5 |
| Sin migraciones de esquema | `create_all` no modifica tablas existentes | Alembic, con registro automático de las bases anteriores | #6 |
| `migrate_chroma.py` duplicaba el catálogo | `uuid4` nuevo en cada ejecución y `add` en lugar de `upsert` | Reutiliza IDs, `uuid5` para los nuevos, `upsert`, `hash_sha256` | #6 |
| Los scripts de ingesta leían archivos distintos | `analyze_csv.py` escribía `..._procesado.csv` y `migrate_chroma.py` leía `catalogo_maestro.csv` | La diferencia es intencional (revisión humana): se documentó y las rutas se centralizaron en `config_pipeline.py` | #6 |
| La detección de duplicados no cubría la carga masiva | `migrate_chroma.py` no guardaba `hash_sha256` | Ahora lo guarda | #6 |
| Parseo frágil de la respuesta de Gemini | Limpieza de ```` ```json ```` con `replace` y categorías libres | Salida estructurada con Pydantic y `Enum` de categorías | #6 |
| Archivos huérfanos al fallar una subida | El CSV se escribía antes de generar el embedding | Embedding primero; si ChromaDB falla, se borra el CSV | #8 |
| Editar un dataset podía duplicarlo al re-indexar | La edición perdía `archivo_original` | La edición conserva los metadatos existentes | #8 |
| Las descargas por `/data/` no se contaban | `app.mount("/data", StaticFiles(...))` | Se quitó el montaje | #8 |
| Formato inválido sumaba al contador | Se incrementaba antes de validar el formato | `Literal` + validación previa | #8 |
| Fecha por defecto inventada | `meta.get("fecha_actualizacion", "2026-01-01")` | `null` y "Sin fecha" en el frontend | #8 |
| Detección de duplicados lenta | Cargaba toda la colección | Filtro `where={"hash_sha256": ...}` | #8 |
| `datetime.utcnow()` obsoleto | Python 3.12 | `ahora_utc()` | #8 |
| CSP con `'unsafe-inline'` en `script-src` | — | Se quitó (no hay JS inline); CSP propia para `/docs` y `/redoc` | #8, #9 |
| Panel con estado inventado | "Salud de los Servicios" y "Estado del sistema" estaban fijos en el HTML, siempre en verde | Se calculan desde `/api/health/ready` | #14 |
| Categorías libres en el panel | El formulario permitía escribir cualquier categoría, que creaba un filtro nuevo | `<select>` con las 10 oficiales y validación en la API | #14 |
| Tarjetas y ficha poco claras | Dependencia en MAYÚSCULAS antes del título, "Dominio público" sin estilo, formatos de 18 px y una ficha que repetía la tarjeta | Título primero, etiquetas con estilo, botones de 32 px y ficha con vista previa del CSV | #14 |
| Botones principales delineados | `.btn-primary` tenía estilo delineado, así que ingresar o publicar se veían secundarios | `.btn-primary` relleno y `.btn-outline` para lo secundario | #14 |
| Móvil y accesibilidad | Panel y paginación desbordaban en móvil, filtros escondidos, contraste de 2.7:1 en filtros y controles de 16 a 28 px | Diseño adaptable, botón "Filtros" y contraste y tamaños corregidos | #14 |
| Chart.js sin versión fija | `cdn.jsdelivr.net/npm/chart.js` cargaba siempre la última versión | Versión 4.5.1 con SRI; CSP limitada a esa ruta | #10 |
| Rate limit dependiente del proxy | Con `--forwarded-allow-ips=*`, Uvicorn toma la primera IP de `X-Forwarded-For`, que el cliente puede escribir si un proxy conserva la cabecera. **En Azure no era explotable:** los logs muestran que el ingress reemplaza la cabecera con la IP real | Defensa adicional: el rate limit usa la última IP de la cabecera (`obtener_ip_cliente` en `app/limiter.py`) | #11 |
| Configuración de Azure incompleta | Sin probes, hasta 2 réplicas con SQLite y rate limit separados, secretos en texto plano y cookie sin `Secure` | Probes, máximo 1 réplica, secretos con `secretRef` y `ENVIRONMENT=production` | Despliegue `v6` |
| Sin dominio propio | El entorno original de Container Apps era **Express**, que no admite dominios personalizados | Entorno nuevo en modo WorkloadProfiles, dominio `buscador.frankmarincas.dev` con certificado administrado gratuito | Despliegue `v6` |

El análisis detallado de la evaluación y del cambio de modelo está en `eval/experimentos/`.

---

## 17. Problemas conocidos y trabajo futuro

| # | Tema | Detalle |
|---|---|---|
| 1 | IP en los logs de acceso | Los logs de Uvicorn muestran la primera IP de `X-Forwarded-For`. En Azure es la real porque el ingress reemplaza la cabecera, pero detrás de otro proxy podría ser falsa. El rate limit ya no depende de ella |
| 2 | Rate limit por réplica | SlowAPI cuenta en memoria y se reinicia con cada arranque. Con el máximo de 1 réplica es suficiente; si se escala, usar `storage_uri="redis://..."` |
| 3 | Persistencia en Azure Container Apps | Desde `v9` la base relacional es un PostgreSQL Flexible Server y persiste. Siguen dentro del contenedor ChromaDB, `data/raw` y `logs/auditoria.log`: los datasets publicados o editados desde el panel y el log de archivo se pierden al reiniciar (la bitácora en base sí se conserva). La opción más directa sería un volumen de Azure Files para `data/`, o mover los vectores a PostgreSQL con **pgvector** |
| 4 | Umbral fijo | Las distancias de los aciertos y de las consultas ajenas se traslapan: con 0.19 quedan 6 aciertos ocultos por muy poco y 5 consultas ajenas aceptadas. Un umbral relativo o un re-ranker podrían mejorarlo |
| 5 | Nombres propios locales | 5 consultas siguen fuera del Top-5, casi todas por nombres que un modelo general no conoce ("oruga", "Tota Carbajal", "Poliforum"). Candidatas para **fine-tuning** o **búsqueda híbrida** (BM25 + embeddings) |
| 6 | `analyze_csv.py` sin prueba real | La salida estructurada y los reintentos se probaron con un cliente simulado; falta una corrida contra la API de Gemini |
| 7 | Catálogo sin paginación en el servidor | `/api/catalogos` devuelve todo y la paginación se hace en el cliente. Es suficiente para unos cientos de datasets |
| 8 | Pruebas del frontend | La API tiene una suite de pytest (sección 11.1); el frontend se probó con Playwright durante el desarrollo, pero esas pruebas no están en el repositorio |
| 9 | Configuración dispersa | `load_dotenv()` solo se llama en `auth.py` (y en `analyze_csv.py`). `main.py` lee `ADMIN_USER` porque importa `auth.py` antes del `lifespan`: funciona, pero depende del orden de los imports. Se puede centralizar con `pydantic-settings`, que ya está en `requirements.txt` |
| 10 | Tamaño de la imagen | ~3.8 GB, de los que ~1 GB son PyTorch y sus dependencias. Se podría reducir con ONNX Runtime (ya instalado por ChromaDB) y quitando `build-essential` de los Dockerfile |
| 11 | Llaves foráneas en SQLite | SQLite (desarrollo local y pruebas) no aplica llaves foráneas por defecto; el ORM borra en cascada descargas y reportes, pero un `ON DELETE SET NULL` hacia `usuarios` no se aplica ahí. En PostgreSQL se aplican todas |
| 12 | Vista y migraciones en SQLite | En SQLite, Alembic modifica una tabla recreándola (modo *batch*); si la tabla la usa `v_resumen_datasets`, una migración futura tendrá que borrar la vista antes y volver a crearla después |
