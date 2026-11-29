# Solicitudes de cambio

Registro de los cambios de requerimiento del Buscador Semántico de Datasets Gubernamentales.

| Folio | Título | Estado | Fecha de registro |
|---|---|---|---|
| SC-001 | Reportar problemas en un dataset | Implementada | 2026-11-01 |
| SC-002 | Contenedores sin privilegios de root | Implementada | 2026-11-28 |
| SC-003 | Actualizar dependencias con vulnerabilidades conocidas | Implementada | 2026-11-28 |
| SC-004 | Endurecer cabeceras HTTP, CORS y plantillas | Implementada | 2026-11-28 |
| SC-005 | Registrar los eventos de seguridad | Implementada | 2026-11-28 |
| SC-006 | Documentación pública sin credenciales | Implementada | 2026-11-28 |
| SC-007 | Menor privilegio en Azure: usuario de base de datos e identidad administrada | Implementada | 2026-11-28 |

---

## SC-001: Reportar problemas en un dataset

| Campo | Valor |
|---|---|
| **Folio** | SC-001 |
| **Solicitante** | Unidad de Transparencia del Municipio de León |
| **Fecha de registro** | 2026-11-01 |
| **Prioridad** | Media |
| **Estado** | Implementada (2026-11-01) |
| **Rama / PR** | `feat/modelo-datos-sc001` |

### Descripción

Hoy, si un ciudadano encuentra un error en un dataset (coordenadas equivocadas, información vieja, un archivo que no abre), solo puede escribir al buzón general de contacto. El mensaje no dice de qué dataset se trata, no tiene seguimiento y el equipo no sabe qué conjuntos de datos acumulan más problemas.

**Requerimiento:** desde la ficha técnica de cada dataset, el ciudadano puede reportar un problema indicando su tipo, una descripción y, si quiere, su correo. El equipo municipal atiende los reportes desde el panel de administración, donde cada uno avanza por estados hasta resolverse.

### Reglas de negocio

1. Un reporte siempre pertenece a un dataset que existe. Si el dataset no existe, la API responde `404`.
2. El tipo es uno de: `datos_incorrectos`, `desactualizado`, `archivo_danado`, `otro`.
3. La descripción tiene entre 10 y 1000 caracteres. El correo es opcional, pero si se envía debe ser válido.
4. Todo reporte nace en estado `abierto`.
5. Los estados avanzan y nunca retroceden: `abierto` → `en_revision` → `resuelto`, o directo de `abierto` a `resuelto`. Un reporte `resuelto` queda cerrado. Cualquier otra transición responde `409 Conflict`.
6. Cualquier persona puede reportar, sin sesión, con un límite de 5 reportes por minuto por IP (`429`). Solo los funcionarios con sesión ven y atienden los reportes, y solo un administrador puede borrarlos (`403` para un editor).
7. Cada cambio de estado y cada borrado quedan en la bitácora de auditoría, con el funcionario que lo hizo.
8. Al eliminar un dataset se eliminan también sus reportes.

### Impacto por capa

#### Base de datos

| Cambio | Detalle |
|---|---|
| Tabla nueva `reportes_dataset` | `id` (PK), `id_dataset` (FK → `datasets.id`, `ON DELETE CASCADE`), `tipo` (CHECK), `descripcion`, `email_contacto` (opcional), `estado` (CHECK, por defecto `abierto`), `fecha_creacion`, `fecha_actualizacion`, `atendido_por_id` (FK → `usuarios.id`, `ON DELETE SET NULL`) |
| Tabla nueva `datasets` | Requisito de la SC: un reporte necesita una llave foránea hacia su dataset, y el catálogo solo existía en ChromaDB. La tabla es el registro relacional del catálogo y se sincroniza con ChromaDB al arrancar y en cada alta, edición o baja del panel |
| Índice `ix_reportes_estado_fecha` | `(estado, fecha_creacion)` para la bandeja del panel. Justificación en `db/objetos_bd.sql` |
| Vista `v_resumen_datasets` | Descargas, reportes totales y pendientes por dataset |
| Migración | `api/alembic/versions/0002_integridad_y_reportes.py` (incluye también las FK y los CHECK de las tablas existentes) |

#### API

| Método | Ruta | Acceso | Respuestas |
|---|---|---|---|
| POST | `/api/datasets/{id_dataset}/reportes` | Público (5/min por IP) | `201`, `404`, `422`, `429` |
| GET | `/api/admin/reportes?estado=` | Sesión (admin o editor) | `200`, `401`, `422` |
| GET | `/api/admin/reportes/resumen-datasets` | Sesión | `200`, `401` |
| PATCH | `/api/admin/reportes/{id_reporte}` | Sesión | `200`, `401`, `404`, `409`, `422` |
| DELETE | `/api/admin/reportes/{id_reporte}` | Solo administrador | `200`, `401`, `403`, `404` |

Código en `api/app/api/reportes.py`. Cada endpoint está documentado en `/docs` con su descripción, esquemas, ejemplos y códigos de respuesta.

**Prueba negativa principal:** marcar un reporte como `resuelto` e intentar devolverlo a `abierto` con `PATCH /api/admin/reportes/{id}` → `409 {"detail": "Un reporte resuelto no se puede reabrir ni modificar."}`.

#### Frontend

| Pantalla | Cambio |
|---|---|
| Ficha técnica del dataset (`explorar_datos.html`, `js/busqueda.js`) | Sección «¿Encontraste un problema?» con el formulario de reporte. Muestra el folio al enviarlo y mensajes de error claros para `422`, `429` y fallas de conexión |
| Panel de administración (`admin.html`, `js/admin.js`) | Pestaña «Reportes de Datasets»: filtro por estado, tabla con estados de color, botones solo para las transiciones permitidas, borrado solo para administradores, estados vacío y de error, y la tabla «Datasets con reportes» que lee la vista |

### Verificación

- En docker compose (PostgreSQL): crear un reporte (`201`); tipo inválido (`422`); dataset inexistente (`404`); listar sin sesión (`401`); `abierto` → `en_revision` (`200`); `en_revision` → `abierto` (`409`); `en_revision` → `resuelto` (`200`); `resuelto` → `abierto` (`409`); reporte inexistente (`404`).
- Un `INSERT` directo con `estado = 'cerrado'` lo rechaza el CHECK `ck_reportes_estado`.
- Al borrar un dataset desde el panel se borran su contador de descargas y sus reportes.
- En Chromium: envío desde la ficha con folio, validación nativa de la descripción corta, bandeja del panel, cambio de estado con aviso, filtro por estado; sin errores de consola y sin desborde horizontal en móvil.
- La migración 0002 se aplicó también sobre una copia de una base SQLite existente (esquema 0001 con datos), y se probaron el downgrade y el nuevo upgrade.

---

## Solicitudes de seguridad (examen final, Tema 9)

Las SC-002 a SC-007 salen de la matriz de hallazgos de [`docs/seguridad.md`](seguridad.md): las pidió el responsable técnico del portal después de escanear la versión publicada con Gitleaks, Bandit, pip-audit, Semgrep, Trivy y ZAP (reportes en `docs/evidencias/antes/`) y de revisar a mano lo que las herramientas no detectan. Todas son de la rama `feat/seguridad`, registradas el 2026-11-28. La columna «Hallazgos» remite a los ID de la matriz.

## SC-002: Contenedores sin privilegios de root

| Campo | Valor |
|---|---|
| **Folio** | SC-002 |
| **Prioridad** | Alta |
| **Hallazgos** | H-01 (contenedores como root), H-04 (sin `HEALTHCHECK`), H-05 (pruebas en la imagen de producción) |
| **Estado** | Implementada (2026-11-28) |

### Descripción

Las tres imágenes (`api/Dockerfile`, `Dockerfile.azure` y `frontend/Dockerfile`) ejecutaban su proceso como root. Si alguien lograra ejecutar código dentro del contenedor (por ejemplo, con una vulnerabilidad de una dependencia), tendría todos los permisos del contenedor.

### Reglas

1. Ningún contenedor del proyecto corre como root.
2. El usuario de la app solo puede escribir donde la app lo necesita (`data/` y `logs/`); el código es de solo lectura para él.
3. Cada imagen declara un `HEALTHCHECK`.
4. La imagen de producción (Azure) no lleva la carpeta de pruebas.

### Impacto por capa

| Capa | Cambio |
|---|---|
| Docker | `api/Dockerfile` y `Dockerfile.azure`: usuario `app` (UID 10001), `chown` solo de `data/` y `logs/`, `USER app`, `HEALTHCHECK` contra `/api/health/ready`; el modelo se guarda en `HF_HOME=/app/.cache/huggingface` (legible) con `HF_HUB_OFFLINE=1`. `frontend/Dockerfile`: imagen `nginxinc/nginx-unprivileged:1.27.5-alpine` y `HEALTHCHECK` |
| Compose | El frontend escucha en el puerto 8080 del contenedor (`${PUERTO_WEB:-8080}:8080`) |
| Pruebas | `pytest.ini` desactiva la caché de pytest (el código es de solo lectura); `Dockerfile.azure.dockerignore` excluye `api/tests/` |
| Azure | Nueva imagen |

**Nota de instalación:** un volumen de compose creado antes de esta SC sigue siendo de root. Se corrige con `docker compose down -v` (vuelve a los datos de ejemplo) o cambiando su dueño: `docker compose run --rm --no-deps -u root --entrypoint chown api -R 10001:10001 /app/data/chroma_db /app/data/raw`.

### Verificación

`docker compose exec api id -u` → `10001`; `docker compose exec frontend id -un` → `nginx`; Trivy sin `DS002` ni `DS026` en `docs/evidencias/despues/trivy.txt`; Semgrep sin `missing-user`.

## SC-003: Actualizar dependencias con vulnerabilidades conocidas

| Campo | Valor |
|---|---|
| **Folio** | SC-003 |
| **Prioridad** | Alta |
| **Hallazgos** | H-02 |
| **Estado** | Implementada (2026-11-28) |

### Descripción

pip-audit y Trivy reportaron 48 vulnerabilidades con versión corregida en 11 paquetes de `api/requirements.txt` (3 críticas, entre ellas certificados raíz comprometidos en `certifi`).

### Reglas

1. Se actualiza cada paquete a la primera versión que corrige sus vulnerabilidades, no a la última por omisión ("no actualizar a ciegas").
2. Las versiones siguen fijadas con `==`.
3. El conjunto debe resolverse sin conflictos y pasar todas las pruebas.

### Impacto por capa

| Capa | Cambio |
|---|---|
| API | `requirements.txt`: aiohttp 3.14.4, certifi 2026.11.20, dnspython 2.9.2, filelock 4.3.2, multidict 6.9.1, oauthlib 4.0.1, pyasn1 0.6.5, pytest 9.0.3, setuptools 84.1.0, urllib3 2.8.0 y la familia opentelemetry 1.45.2 (con semantic-conventions 0.66b2, el nuevo `opentelemetry-exporter-otlp-common` 0.66b2 y yarl 1.25.1, que exigen las anteriores) |
| Azure | Nueva imagen |

### Verificación

`pip install --dry-run -r requirements.txt` sin conflictos antes de construir; pruebas en verde dentro del contenedor; `pip-audit` y Trivy de `docs/evidencias/despues/` solo con las 4 vulnerabilidades de chromadb, que no tienen versión corregida (riesgo aceptado H-03).

## SC-004: Endurecer cabeceras HTTP, CORS y plantillas

| Campo | Valor |
|---|---|
| **Folio** | SC-004 |
| **Prioridad** | Media |
| **Hallazgos** | H-06, H-07, H-09, H-10, H-15, H-20 |
| **Estado** | Implementada (2026-11-28) |

### Descripción

ZAP detectó que nginx anunciaba su versión, que la CSP no definía las directivas que no heredan de `default-src` (`frame-ancestors`, `form-action`), y que faltaban `Permissions-Policy` y las cabeceras de aislamiento entre sitios. CORS aceptaba cualquier método y cabecera del origen permitido.

### Reglas

1. Ninguna respuesta revela la versión del servidor.
2. La CSP de páginas y documentación incluye `frame-ancestors 'none'`, `form-action 'self'`, `base-uri 'self'` y `object-src 'none'`.
3. Todas las respuestas llevan `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin` y `Cross-Origin-Resource-Policy: same-origin`.
4. CORS solo admite el origen configurado, los métodos GET, POST, PUT, PATCH y DELETE, y la cabecera `Content-Type`.
5. Las cabeceras de `api/app/main.py` y `frontend/nginx.conf` son las mismas (regla 4 del CLAUDE.md).

### Impacto por capa

| Capa | Cambio |
|---|---|
| API | `app/main.py`: CSP completa, `Permissions-Policy`, COOP, CORP y CORS explícito. Uvicorn con `--no-server-header` (`api/Dockerfile`, `Dockerfile.azure`) |
| Front | `nginx.conf`: `server_tokens off` y las mismas cabeceras. `render.py`: Jinja2 con `autoescape=True` (el HTML generado es idéntico al anterior) |
| Pruebas | `tests/test_seguridad.py`: cabeceras en páginas y `/docs`, `script-src` sin `'unsafe-inline'`, CORS acepta el origen configurado y rechaza otro origen, cabeceras y métodos no usados |
| Azure | Nueva imagen |

### Verificación

`curl -I` local y en Azure con las cabeceras nuevas y `Server` sin versión; ZAP de `docs/evidencias/despues/` sin las alertas 10036, 10055 (directivas sin herencia), 10063 ni 10009.

## SC-005: Registrar los eventos de seguridad

| Campo | Valor |
|---|---|
| **Folio** | SC-005 |
| **Prioridad** | Media |
| **Hallazgos** | H-17 |
| **Estado** | Implementada (2026-11-28) |

### Descripción

La bitácora registraba las acciones administrativas, pero no los intentos de acceso fallidos ni los rechazos por falta de sesión o de permisos (OWASP A09). Sin ese registro no se puede detectar un ataque de fuerza bruta ni un intento de escalar privilegios.

### Reglas

1. Se registran: inicio de sesión exitoso y fallido, petición sin sesión (401), token inválido o expirado (401) y acceso denegado por rol (403).
2. Cada evento lleva usuario (si se conoce), IP, método y ruta.
3. Nunca se registra la contraseña ni el token.
4. Un usuario con saltos de línea no puede inventar líneas falsas en el log.

### Impacto por capa

| Capa | Cambio |
|---|---|
| API | `app/api/auth.py`: logger `seguridad` y función `registrar_evento_seguridad`, llamada desde `verificar_token`, `requiere_admin` y `login_admin`. Los eventos van a la consola (Log Analytics en Azure) y a `logs/auditoria.log` |
| Pruebas | `tests/test_seguridad.py`: login fallido sin la contraseña en el log, login exitoso, 401 sin sesión, 401 con token alterado (sin el token en el log), 403 de un editor en ruta de administrador y usuario con salto de línea |

### Verificación

Pruebas en verde; `docker compose logs api` muestra `seguridad: evento=login_fallido usuario=... ip=... metodo=POST ruta=/api/login`.

## SC-006: Documentación pública sin credenciales

| Campo | Valor |
|---|---|
| **Folio** | SC-006 |
| **Prioridad** | Media |
| **Hallazgos** | H-16, H-25 |
| **Estado** | Implementada (2026-11-28) |

### Descripción

El `/docs` público de producción mostraba, en la descripción y en los ejemplos del login, el usuario administrador real y la contraseña de `.env.example`. La contraseña de producción es otra (un intento con la del ejemplo respondió `401`), pero exponer el usuario y una contraseña "probable" invita a intentar el acceso.

### Reglas

1. La especificación OpenAPI no contiene usuarios reales ni contraseñas.
2. `.env.example` usa valores solo para instalación local, distintos de los de producción.

### Impacto por capa

| Capa | Cambio |
|---|---|
| API | Descripción de la API y del login sin credenciales; ejemplos con el usuario genérico `funcionario_admin` (`main.py`, `auth.py`, `users.py`, `manipulate_datasets.py`, `reportes.py`) |
| Configuración | `.env.example`: `ADMIN_USER=admin_local`, `ADMIN_PASSWORD=Admin_Local_2026` |
| Pruebas | `tests/test_seguridad.py`: `/openapi.json` no contiene el usuario de producción, la contraseña de ejemplo anterior ni la del administrador |
| Azure | Nueva imagen |

## SC-007: Menor privilegio en Azure

| Campo | Valor |
|---|---|
| **Folio** | SC-007 |
| **Prioridad** | Media |
| **Hallazgos** | H-18, H-19 |
| **Estado** | Implementada (2026-11-28) |

### Descripción

La aplicación se conectaba a PostgreSQL con el administrador del servidor y el Container App descargaba su imagen con el usuario administrador del registro (una contraseña guardada como secreto). Si alguien obtuviera la cadena de conexión, tendría control de todo el servidor de base de datos; con la contraseña del registro, podría publicar imágenes.

### Reglas

1. La aplicación se conecta con `portal_app`: solo puede entrar a `portal_datos`, es dueño de sus tablas (Alembic aplica migraciones al arrancar) y no es superusuario, no crea bases ni roles y no pertenece a `azure_pg_admin`.
2. El Container App descarga la imagen con su identidad administrada (rol `AcrPull`); el usuario administrador del registro queda desactivado.

### Impacto por capa

| Capa | Cambio |
|---|---|
| Base de datos | Rol `portal_app`; las tablas y la vista pasan a ser suyas; `REVOKE CONNECT ... FROM PUBLIC` en `portal_datos` y `postgres` |
| Azure | Secreto `database-url` con `portal_app`; identidad administrada del sistema con `AcrPull` sobre el registro; `az containerapp registry set --identity system`; `az acr update --admin-enabled false`; se borró el secreto con la contraseña del registro. `azure/crear_infraestructura.sh` ya crea todo así |

### Verificación

`pg_stat_activity` muestra la app conectada como `portal_app`; `portal_app` no puede crear roles ni entrar a `postgres`; `alembic check` con `portal_app` sin operaciones pendientes; `az acr show --query adminUserEnabled` → `false`; después de desactivar el administrador y reiniciar, la réplica nueva descargó la imagen con la identidad y `azure/verificar.sh` dio 9 de 9.

