# Seguridad: matriz de hallazgos y correcciones

Aplicación de las fases 0 a 4 de la *Guía de seguridad para tu proyecto* (Tema 9) al Portal de Datos Abiertos con búsqueda semántica. Fecha de los escaneos: 2026-11-28.

| Fase | Qué se hizo | Evidencia |
|---|---|---|
| 0. Línea base | Escaneo de la versión publicada (`v9`) con seis herramientas | `docs/evidencias/antes/` |
| 1. Matriz | Cada hallazgo de las herramientas y de la revisión manual, con categoría OWASP Top 10:2025, riesgo y decisión | [Matriz de hallazgos](#matriz-de-hallazgos) |
| 2. Corregir | Una solicitud de cambio por corrección, con pruebas automáticas | SC-002 a SC-007 en [`solicitudes_cambio.md`](solicitudes_cambio.md); `api/tests/test_seguridad.py` |
| 3. Publicar | Nueva versión en Azure con etiqueta nueva (`v10`) y cambios de configuración (SC-007) | `azure/desplegar.sh v10` |
| 4. Comprobar | Mismos escaneos en local, baseline de ZAP contra la URL pública y comparación | `docs/evidencias/despues/` y [Antes y después](#antes-y-después) |

## Cómo se escaneó

Comandos de la guía, adaptados al proyecto. El script [`docs/evidencias/escanear.sh`](evidencias/escanear.sh) los reproduce (`antes`, `despues` o `azure`).

| Herramienta (versión) | Tipo | Reporte | Adaptación al proyecto |
|---|---|---|---|
| Gitleaks 8.28.0 | Secretos | `gitleaks.json` (archivos) y `gitleaks-historial.json` (historial de git) | Además de `dir`, se revisó el historial con `git`. [`.gitleaks.toml`](../.gitleaks.toml) excluye `env/` (entorno virtual), `api/data/` (datos generados) y `curso/` |
| Bandit 1.8.6 | SAST Python | `bandit.txt` | Sobre `app` y `alembic` dentro del contenedor de la API |
| pip-audit 2.9.0 | SCA | `pip-audit.md` | `--no-deps --disable-pip`: audita las versiones fijadas sin reinstalar (torch viene del índice de PyTorch). Después de la SC-002 se ejecuta con `-u root`, porque el usuario de la app no puede instalar paquetes |
| Semgrep CE 1.140.0 | SAST multilenguaje | `semgrep.txt` | Reglas `p/python`, `p/javascript` y `p/owasp-top-ten`, excluyendo `env/`, `api/data/`, `curso/`, `salida_entrega/` y los propios reportes |
| Trivy 0.67.2 | SCA, secretos y Dockerfiles | `trivy.txt` | Mismas exclusiones |
| ZAP 2.16.1 | DAST | `zap-local.*`, `zap-api.*`, `zap-azure.*` | La API no publica el puerto 8000: el baseline y el escaneo de la API van por nginx (`:8080/openapi.json`). En Azure, solo baseline. Nunca escaneo activo (`zap-full-scan.py`) |

**Sitio ajeno en el escaneo de la API.** `openapi.json` no declara servidor, y `zap-api-scan.py` probó también `http://host.docker.internal` (puerto 80), donde el equipo de desarrollo tiene un IIS de Windows. Ese sitio no es del proyecto: en los conteos solo se considera `:8080`. El script ya fija el servidor con `-O` para próximos escaneos.

## Revisión manual

Lo que las herramientas no detectan, revisado en el código y en Azure:

| Pregunta de la guía | Resultado |
|---|---|
| ¿Endpoints que modifican datos sin autenticación ni roles? | No. Toda ruta que modifica datos exige sesión (`verificar_token`); borrar datasets, mensajes y reportes, y administrar usuarios, exige rol de administrador (`requiere_admin`). Los únicos `POST` públicos son contacto y reportes ciudadanos, con validación y límite de 5 por minuto. Cubierto por pruebas de 401 y 403 |
| ¿Secretos en archivos que se comparten? | `.env` no se versiona y nunca estuvo en el historial (Gitleaks `git`). `.env.example` solo tiene valores locales. Hallazgos H-13 y H-25 |
| ¿CORS abierto? | Solo el origen de `ALLOWED_ORIGINS`, pero con métodos y cabeceras comodín. H-20 |
| ¿Límite de peticiones? | SlowAPI: login, contacto y reportes 5/min, búsqueda 15/min, vista previa 30/min, con la IP real (último valor de `X-Forwarded-For`). Sin límite en nginx. H-23 |
| ¿Contenedores como root? | Sí, los tres. H-01 |
| ¿Swagger público en producción? | Sí, por diseño. H-21; además mostraba credenciales, H-16 |
| ¿El componente de IA usa texto del usuario sin validar? | La consulta se valida (2 a 300 caracteres) antes de generar el embedding, y los resultados se muestran con `escaparHTML`. El modelo de embeddings no genera texto ni ejecuta acciones, así que la inyección de prompts (LLM01) y la agencia excesiva (LLM06) no aplican. Gemini solo se usa fuera de línea y sus metadatos se validan contra las categorías oficiales y los revisa un funcionario. Sin hallazgo |
| Otros | La app se conectaba a PostgreSQL como administrador (H-18) y el registro de imágenes tenía su usuario administrador activo (H-19). No se registraban logins fallidos ni rechazos 401/403 (H-17) |

## Matriz de hallazgos

Un mismo problema reportado por varias herramientas cuenta una vez. Riesgo: Alto, Medio o Bajo según impacto y probabilidad en este sistema. Estado después de la fase 4: **Cerrado** (la corrección se comprobó), **Aceptado** (riesgo asumido con su mitigación) o **Descartado** (falso positivo).

| ID | Hallazgo | OWASP 2025 | Detectó | Riesgo | Decisión | Justificación | Estado |
|---|---|---|---|---|---|---|---|
| H-01 | Las tres imágenes ejecutan su proceso como root | A02 Configuración incorrecta | Trivy (DS002 ×3), Semgrep (`missing-user`), aviso de pip | Alto | Corregir | Un fallo en cualquier dependencia daría control total del contenedor | Cerrado (SC-002): API y Azure con UID 10001, frontend con `nginx`; Trivy y Semgrep sin el hallazgo |
| H-02 | 48 vulnerabilidades con versión corregida en 11 dependencias (certifi con CA comprometidas, aiohttp, urllib3, filelock, oauthlib, pyasn1, dnspython, multidict, opentelemetry, pytest, setuptools) | A03 Cadena de suministro | pip-audit, Trivy | Alto | Corregir | Hay versión corregida para todas; incluye 3 críticas | Cerrado (SC-003): 0 en pip-audit y Trivy |
| H-03 | chromadb 1.5.9: 4 vulnerabilidades sin versión corregida (ejecución de código y autorización entre *tenants*) | A03 Cadena de suministro | pip-audit, Trivy | Medio | Aceptar | Las cuatro afectan los endpoints HTTP del **servidor** de Chroma (`/api/v2/tenants/...`). El proyecto usa `PersistentClient` embebido en el proceso: no hay servidor de Chroma ni puerto expuesto. No existe versión corregida | Aceptado: revisar en cada escaneo si sale una versión corregida |
| H-04 | Las imágenes no declaran `HEALTHCHECK` | A02 | Trivy (DS026 ×3) | Bajo | Corregir | Docker no puede saber si el contenedor está sano | Cerrado (SC-002) |
| H-05 | La imagen de producción incluye las pruebas | A02 | Revisión (checklist del Tema 9) | Bajo | Corregir | Superficie innecesaria en producción | Cerrado (SC-002): `api/tests/` fuera de la imagen de Azure. pytest sigue instalado porque hay un solo `requirements.txt` (la imagen de compose sí corre las pruebas) |
| H-06 | El servidor anuncia su versión (`nginx/1.27.5` en la cabecera y en páginas de error; `uvicorn` en Azure) | A02 | ZAP (10036, 10009) | Bajo | Corregir | Facilita buscar vulnerabilidades de esa versión | Cerrado (SC-004): `server_tokens off` y `--no-server-header` |
| H-07 | La CSP no define `frame-ancestors` ni `form-action`, que no heredan de `default-src` | A02 | ZAP (10055) | Medio | Corregir | Sin `frame-ancestors`, la protección contra *clickjacking* depende solo de `X-Frame-Options` | Cerrado (SC-004) |
| H-08 | La CSP permite `style-src 'unsafe-inline'` | A02 | ZAP (10055) | Medio | Aceptar | Hay unos 70 estilos en línea en HTML y JS; quitarlos implica rehacer casi todas las pantallas. Mitigación: `script-src` no admite nada en línea (un script inyectado no se ejecuta), y todo texto dinámico pasa por `escaparHTML`/`escaparAtributo` | Aceptado (la guía contempla este caso) |
| H-09 | Falta `Permissions-Policy` | A02 | ZAP (10063) | Bajo | Corregir | El portal no usa cámara, micrófono, ubicación ni pagos | Cerrado (SC-004) |
| H-10 | Aislamiento insuficiente entre sitios (Spectre): faltan COOP, CORP y COEP | A02 | ZAP (90004) | Bajo | Corregir | — | Parcial (SC-004): COOP y CORP agregadas. COEP (`require-corp`) no, porque obliga a que todo recurso de otro origen (Chart.js, Swagger) declare CORP; queda aceptado |
| H-11 | `/docs` y `/redoc` cargan Swagger y ReDoc de un CDN sin SRI y con `script-src 'unsafe-inline'` | A08 Integridad | ZAP (90003, 10017, 10055) | Medio | Aceptar | Así los genera FastAPI. Mitigación: la CSP de esas páginas solo admite scripts de `cdn.jsdelivr.net`, las páginas no muestran contenido de usuarios y la cookie de sesión es HttpOnly. Mejora futura: servir Swagger desde la imagen | Aceptado |
| H-12 | Gitleaks marca la contraseña de ejemplo de Swagger, un JWT falso y contraseñas de prueba (y sus copias en `salida_entrega/`) | A04 Criptografía | Gitleaks | Bajo | Falso positivo | Son ejemplos y datos de prueba: el JWT termina en `firma-falsa` y no hay contraseñas reales | Descartado |
| H-13 | Secretos reales en `.env` (clave de Gemini y `SECRET_KEY` local) | A04 | Gitleaks | Bajo | Aceptar | Es el archivo local de configuración: está en `.gitignore`, nunca entró al historial (Gitleaks `git` no lo reporta) y no viaja en la entrega | Aceptado |
| H-14 | nginx reenvía la cabecera `Host` del cliente a la API | A05 Inyección | Semgrep (`request-host-used`) | Bajo | Falso positivo | Hay un solo bloque `server` y la API no usa `Host` para construir URLs ni para decidir permisos | Descartado |
| H-15 | `render.py` crea el entorno de Jinja2 sin autoescape | A05 | Semgrep | Bajo | Corregir | Hoy las plantillas no reciben texto de usuarios, pero así queda seguro por omisión | Cerrado (SC-004): HTML idéntico al anterior |
| H-16 | El `/docs` público de producción mostraba el usuario administrador y la contraseña de ejemplo | A07 Autenticación | Revisión manual | Medio | Corregir | La contraseña de producción es otra (un intento con la del ejemplo dio `401`), pero exponer usuario y contraseña probable invita a intentarlo | Cerrado (SC-006); prueba `test_openapi_no_expone_usuario_ni_contrasena_de_ejemplo` |
| H-17 | No se registraban logins fallidos ni rechazos 401/403 | A09 Registro y alertas | Revisión manual | Medio | Corregir | Sin registro no se detecta un ataque de fuerza bruta o de escalamiento | Cerrado (SC-005); seis pruebas en `test_seguridad.py` |
| H-18 | La app se conectaba a PostgreSQL con el administrador del servidor | A01 Control de acceso (menor privilegio) | Revisión manual | Medio | Corregir | Quien obtuviera la cadena de conexión controlaría todo el servidor | Cerrado (SC-007): `portal_app` sin privilegios de servidor |
| H-19 | El registro de imágenes tenía su usuario administrador activo y su contraseña como secreto | A08 Integridad | Revisión manual (superficie ④ del Tema 9) | Medio | Corregir | Con esa contraseña se podrían publicar imágenes | Cerrado (SC-007): identidad administrada con `AcrPull`; administrador desactivado |
| H-20 | CORS con métodos y cabeceras comodín (`*`) | A02 | Revisión manual | Bajo | Corregir | Solo se necesitan GET, POST, PUT, PATCH, DELETE y `Content-Type` | Cerrado (SC-004); cuatro pruebas de CORS |
| H-21 | Swagger y ReDoc públicos en producción | A02 | Revisión manual | Bajo | Aceptar | Es parte del alcance: la vista «APIs» los ofrece a desarrolladores cívicos para consumir los datos abiertos. Los endpoints de administración siguen exigiendo sesión y rol | Aceptado |
| H-22 | El firewall de PostgreSQL admite todos los servicios de Azure (regla 0.0.0.0) | A02 | Revisión manual | Bajo | Aceptar | Container Apps en perfil de consumo no tiene IP de salida fija. Mitigación: SSL obligatorio, contraseñas largas y aleatorias, y el usuario de la app sin privilegios (SC-007). Nunca se abre el rango completo | Aceptado |
| H-23 | Sin límite de peticiones en nginx ni bloqueo de cuenta tras intentos fallidos | A07 | Revisión manual | Bajo | Aceptar | SlowAPI limita el login a 5 por minuto por IP en los dos despliegues (Azure no tiene nginx), el tiempo de respuesta no revela qué usuarios existen y ahora los intentos fallidos quedan registrados (SC-005) | Aceptado |
| H-24 | Alertas informativas de ZAP: comentarios en el código, contenido cacheable, `Content-Type` inesperado en rutas inexistentes, respuestas 4xx, "aplicación web moderna", petición de autenticación y "ZAP desactualizado" | — | ZAP | Bajo | Falso positivo | Son informativas o del propio escáner: los comentarios no contienen datos sensibles, las páginas públicas sí pueden guardarse en caché y las respuestas 4xx son las esperadas en un escaneo | Descartado |
| H-25 | `.env.example` usaba el mismo usuario administrador que producción | A07 | Revisión manual | Bajo | Corregir | El repositorio es público | Cerrado (SC-006): `admin_local` |
| H-26 | `portal_app` todavía puede conectarse a las bases de sistema de Azure (`azure_maintenance`, `azure_sys`) | A01 | Revisión manual (al comprobar SC-007) | Bajo | Aceptar | Azure las administra y el administrador del servidor no es su dueño, así que no puede quitar ese permiso. No contienen datos del portal | Aceptado |
| H-27 | Semgrep marca `azure/plantilla_app.yaml` como manifiesto de Kubernetes sin `allowPrivilegeEscalation: false` | A02 | Semgrep (después) | Bajo | Falso positivo | Es una plantilla de Azure Container Apps, que no admite `securityContext`; el contenedor ya corre sin root (SC-002) | Descartado |
| H-28 | Ingress del Container App externo | A02 | Comprobación de la guía (`ingress.external`) | Bajo | Aceptar | La guía asume dos Container Apps (front y API, con la API interna). Este proyecto publica un solo contenedor que sirve las páginas y la API en el mismo origen, así que su ingress tiene que ser externo; los endpoints de administración exigen sesión | Aceptado |

**Sin hallazgos:** Bandit (0 problemas en 1,923 líneas de `app` y `alembic`, antes y después). pip-audit no puede auditar `torch 2.14.1+cpu` porque viene del índice de PyTorch y no de PyPI; Trivy sí lo revisó y no reporta vulnerabilidades.

**Cada hallazgo de riesgo alto tiene su SC:** H-01 → SC-002 y H-02 → SC-003.

## Antes y después

Conteos de los reportes de `docs/evidencias/antes/` (versión `v9`) y `docs/evidencias/despues/` (versión corregida). En ZAP se cuentan los tipos de alerta de riesgo bajo o mayor del sitio del proyecto.

| Herramienta | Hallazgos antes | Hallazgos después | SC que los cerró | Lo que queda |
|---|---|---|---|---|
| Gitleaks (archivos) | 9 | 10 | — | Todos falsos positivos o aceptados (H-12, H-13); el nuevo es el JWT falso de `test_seguridad.py` |
| Gitleaks (historial) | 3 | 3 | — | Falsos positivos (H-12) |
| Bandit | 0 | 0 | — | — |
| pip-audit | 50 en 12 paquetes | 4 en 1 paquete | SC-003 | chromadb (H-03) |
| Semgrep | 3 | 2 | SC-002, SC-004 | Falsos positivos (H-14, H-27) |
| Trivy, dependencias | 52 (3 críticas, 24 altas, 21 medias, 4 bajas) | 4 (2 críticas, 2 altas) | SC-003 | chromadb (H-03) |
| Trivy, Dockerfiles | 6 (3 altas, 3 bajas) | 0 | SC-002 | — |
| ZAP baseline local | 9 tipos (3 medios, 6 bajos) | 6 tipos (3 medios, 3 bajos) | SC-004 | H-08, H-10 (COEP), H-11, H-24 |
| ZAP API local | 4 tipos (bajos) | 1 tipo (bajo) | SC-004 | `Content-Type` inesperado en rutas inexistentes (H-24) |
| ZAP baseline Azure | — (la guía lo pide solo después) | 5 tipos (2 medios, 3 bajos) | SC-004, publicado en `v10` | H-08, H-10 (COEP), H-11, H-24 |
| Revisión manual | 9 hallazgos (H-16 a H-23, H-25) | 0 abiertos | SC-004 a SC-007 | Aceptados: H-21, H-22, H-23 |

En ZAP local aparece después una alerta nueva, «CSP: script-src unsafe-inline», en `/docs`: es la CSP propia de la documentación, que Swagger necesita (H-11), evaluada ahora que la CSP define todas sus directivas. En Azure, `zap-azure` ya no muestra la versión del servidor ni la falta de `Permissions-Policy` o de `frame-ancestors`.

## Cómo se comprueba

| Corrección | Comando o prueba |
|---|---|
| SC-002 | `docker compose exec api id -u` → `10001`; `docker compose exec frontend id -un` → `nginx`; Trivy sin DS002 ni DS026 |
| SC-003 | `docker compose exec -u root api pip-audit -r requirements.txt --no-deps --disable-pip` → solo chromadb; `docker compose exec api pip check` → sin conflictos |
| SC-004 | `curl -s -D - -o /dev/null https://buscador.frankmarincas.dev/` (sin `Server`, con `Permissions-Policy`, COOP, CORP y la CSP completa; ver `evidencias/despues/curl-azure.txt`); pruebas de cabeceras y CORS en `test_seguridad.py` |
| SC-005 | Pruebas de 401 (sin sesión, token alterado) y 403 (editor en ruta de administrador) que además verifican el registro; `docker compose logs api \| grep "seguridad:"` |
| SC-006 | `test_openapi_no_expone_usuario_ni_contrasena_de_ejemplo` |
| SC-007 | `az acr show -n acrportaldatos6462 --query adminUserEnabled` → `false`; `az containerapp show ... --query "properties.configuration.registries[0].identity"` → `system`; `pg_stat_activity` muestra la app como `portal_app` |
| En Azure | `curl -s -i https://buscador.frankmarincas.dev/api/admin/reportes` → `401`; `azure/verificar.sh` → 9 de 9; `docs/evidencias/escanear.sh azure` |

Pruebas automáticas: 76 en verde dentro del contenedor (`docker compose exec api pytest`), 16 de ellas nuevas en `api/tests/test_seguridad.py`.

## Riesgos aceptados y su mitigación

| Riesgo | Mitigación | Cuándo revisarlo |
|---|---|---|
| H-03 chromadb sin versión corregida | No hay servidor de Chroma expuesto | En cada escaneo de dependencias |
| H-08 estilos en línea | `script-src` sin `'unsafe-inline'`; escape de todo texto dinámico | Al rediseñar pantallas: mover estilos a CSS |
| H-10 sin COEP | COOP y CORP activas | Si se sirven Chart.js y Swagger desde la imagen |
| H-11 Swagger desde CDN sin SRI | CSP limitada a jsDelivr; sin contenido de usuarios; cookie HttpOnly | Servir Swagger y ReDoc desde la imagen |
| H-21 documentación pública | Endpoints de administración con sesión y rol | — (es parte del alcance) |
| H-22 firewall con servicios de Azure | SSL, contraseñas largas, `portal_app` sin privilegios | Si el entorno obtiene IP de salida fija |
| H-23 sin bloqueo de cuenta | SlowAPI 5/min por IP y registro de intentos fallidos | Si los registros muestran ataques de fuerza bruta |
| H-26 bases de sistema de Azure | Sin datos del portal | — |
| H-28 ingress externo | Un solo contenedor en el mismo origen; administración con sesión | Si se separan front y API |
