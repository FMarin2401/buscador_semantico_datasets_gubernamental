# Despliegue en Microsoft Azure

La demo pública corre en **Azure Container Apps** con la base relacional en **Azure Database for PostgreSQL Flexible Server**, dentro de una suscripción *Azure for Students* (región Mexico Central).

| | URL |
|---|---|
| Portal (frontend) | https://buscador.frankmarincas.dev |
| Documentación de la API (Swagger) | https://buscador.frankmarincas.dev/docs |
| Documentación de la API (ReDoc) | https://buscador.frankmarincas.dev/redoc |
| Especificación OpenAPI | https://buscador.frankmarincas.dev/openapi.json |

El diagrama de despliegue está en la página «Despliegue en Azure» del DAR: [`docs/entrega/01_Arquitectura/DAR_Despliegue_Azure.png`](../docs/entrega/01_Arquitectura/DAR_Despliegue_Azure.png) (fuente editable en `DAR_Arquitectura.drawio`, generada con `generar_dar_azure.py`).

## Recursos

| Recurso | Nombre | Configuración |
|---|---|---|
| Grupo de recursos | `rg-portal-datos` | Mexico Central |
| Container App | `app-buscador-datos` | 1 vCPU, 2 GiB, de 0 a 1 réplica, ingress HTTPS externo al puerto 8000, sondas de startup, readiness y liveness |
| Entorno de Container Apps | `env-buscador` | Modo WorkloadProfiles, perfil Consumption (admite dominio propio y certificado administrado) |
| PostgreSQL Flexible Server | `psql-buscador-1924051` | PostgreSQL 16, Burstable B1ms, 32 GB, respaldo de 7 días, sin alta disponibilidad ni respaldo geo-redundante; base `portal_datos` |
| Container Registry | `acrportaldatos6462` | Nivel Basic, sin usuario administrador (el Container App descarga con su identidad administrada); repositorio `portal-datos-leon` (etiquetas `v5` a `v11`) |
| Log Analytics | `workspace-rgportaldatosCgMw` | Logs del entorno (lo creó Azure con nombre aleatorio) |
| Presupuesto | `presupuesto-buscador-mensual` | 10 USD al mes sobre la suscripción, alertas por correo al 50, 75 y 90 % |
| Rol | Lector (*Reader*) | Profesor de la materia, con alcance en el grupo de recursos |

**Convención de nombres y etiquetas (Tema 8).** Los recursos llevan las etiquetas `alumno=192405-1`, `curso=ingsw-2026`, `ambiente=dev` y `proyecto=buscador-semantico`. El servidor de PostgreSQL sigue el patrón `psql-<proyecto>-<matrícula>`. El grupo, el registro y el entorno se crearon antes de que se viera la convención y Azure no permite renombrarlos; recrearlos implicaría mover el dominio y el certificado, así que se conservaron y se etiquetaron.

**Seguridad en la nube.** Los secretos (`secret-key`, `admin-password`, `database-url`) viven como secretos del Container App y se referencian con `secretRef`; nunca están en la imagen ni en el repositorio. La aplicación se conecta a PostgreSQL con `portal_app`, que solo entra a `portal_datos` y no tiene privilegios de servidor, y descarga su imagen con una identidad administrada con el rol `AcrPull`; el usuario administrador del registro está desactivado (SC-007). PostgreSQL solo acepta conexiones de servicios de Azure y de la IP del administrador, con SSL obligatorio. CORS acepta solo el dominio público. El ingress no permite HTTP: redirige a HTTPS. El contenedor corre sin root (SC-002). Detalle en [`docs/seguridad.md`](../docs/seguridad.md).

## Scripts

Todos leen los nombres de [`config.sh`](config.sh) y ninguno contiene secretos.

| Script | Para qué |
|---|---|
| [`crear_infraestructura.sh`](crear_infraestructura.sh) | Crea todo desde cero (grupo, registro, PostgreSQL, entorno, primera imagen, Container App con su [plantilla](plantilla_app.yaml), gobierno). Solo se usa para reconstruir la infraestructura o llevarla a otra suscripción |
| [`desplegar.sh`](desplegar.sh) | Publica una versión: verifica el índice, construye `Dockerfile.azure`, sube la imagen y actualiza el Container App. Con `--sin-construir vN` regresa a una versión anterior |
| [`gobierno.sh`](gobierno.sh) | Aplica las etiquetas, el presupuesto con alertas ([`presupuesto.json`](presupuesto.json)) y el rol de Lector del profesor. Se puede ejecutar varias veces |
| [`verificar.sh`](verificar.sh) | Comprueba el despliegue desde fuera: readiness, PostgreSQL, inicio, `/docs`, búsqueda semántica, `401` del panel, HSTS, CSP y redirección a HTTPS |

### Crear la infraestructura desde cero

```bash
az login
az extension add --name containerapp --upgrade
export SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
export ADMIN_USER=<usuario del panel>
export ADMIN_PASSWORD=<contraseña del panel>
export POSTGRES_PASSWORD=<contraseña del administrador de PostgreSQL>
export APP_DB_PASSWORD=<contraseña de portal_app>
export IP_ADMIN=$(curl -s https://api.ipify.org)
azure/crear_infraestructura.sh v10
```

Después falta el dominio propio, que es manual porque depende del DNS (en este proyecto, Cloudflare con el proxy apagado): un `CNAME` hacia el FQDN del Container App, un `TXT asuid.<subdominio>` con el código de verificación y `az containerapp hostname add` + `bind` con certificado administrado.

### Publicar una versión nueva

```bash
azure/desplegar.sh v10            # construye, sube, despliega y verifica
azure/desplegar.sh --sin-construir v9   # volver a la versión anterior (antes de las correcciones de seguridad)
```

`az containerapp update --image` solo cambia la imagen: sondas, escala, variables, secretos y dominio se conservan. Las migraciones de Alembic se aplican solas al arrancar la nueva revisión.

### Verificar

```bash
azure/verificar.sh
```

Resultado del 2026-11-29 con `v11`: las 9 verificaciones en `OK`.

## Costos

| Servicio | Costo esperado |
|---|---|
| Container Apps (mín. 0 réplicas) | Prácticamente cubierto por la cuota gratuita mensual de vCPU-segundos y GiB-segundos |
| PostgreSQL Flexible B1ms + 32 GB | Dentro del beneficio gratuito de Azure for Students: 750 h al mes durante 12 meses |
| Container Registry Basic | ~5 USD al mes (lo principal del gasto) |
| Log Analytics | Dentro de los 5 GB gratuitos al mes |

Palancas de ahorro aplicadas: escala a cero, una sola réplica, el nivel más chico que funciona y límite de gasto de la suscripción activado (si el crédito se acaba, Azure deshabilita los recursos en lugar de cobrar). El día de una presentación conviene subir temporalmente el mínimo a 1 réplica para evitar el arranque en frío:

```bash
az containerapp update -g rg-portal-datos -n app-buscador-datos --min-replicas 1   # antes de la presentación
az containerapp update -g rg-portal-datos -n app-buscador-datos --min-replicas 0   # después
```

## Límite conocido

ChromaDB y los CSV viajan dentro de la imagen. Un dataset publicado o editado desde el panel funciona mientras el contenedor está encendido, pero al reiniciar vuelve el catálogo de la imagen. Los datos relacionales (usuarios, bitácora, mensajes, descargas y reportes de los datasets de la imagen) sí persisten en PostgreSQL. Para conservar también el catálogo haría falta un volumen de Azure Files montado en `data/`.
