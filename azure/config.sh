# Nombres y parámetros del despliegue en Azure. Lo cargan los demás scripts con: source "$(dirname "$0")/config.sh"
# Convención del Tema 8: <prefijo>-<proyecto>-<ambiente> y etiquetas alumno/curso/ambiente en todo lo que se crea.
# El grupo, el registro y el entorno se crearon antes de adoptar la convención y Azure no permite renombrarlos;
# los recursos nuevos (PostgreSQL) ya la siguen y todos llevan las etiquetas.

SUSCRIPCION="Azure for Students"
REGION="mexicocentral"                       # Una de las regiones permitidas por la política de la suscripción
GRUPO="rg-portal-datos"
REGISTRO="acrportaldatos6462"                # Solo letras y números; único en todo Azure
REPOSITORIO="portal-datos-leon"
ENTORNO="env-buscador"                       # Modo WorkloadProfiles (los entornos Express no admiten dominio propio)
APP="app-buscador-datos"
POSTGRES="psql-buscador-1924051"             # psql-<proyecto>-<matrícula>: el nombre es único en todo Azure
BASE="portal_datos"
POSTGRES_ADMIN="portaladmin"
DOMINIO="buscador.frankmarincas.dev"
PRESUPUESTO="presupuesto-buscador-mensual"
PRESUPUESTO_USD=10

ETIQUETAS=(alumno=192405-1 curso=ingsw-2026 ambiente=dev proyecto=buscador-semantico)

URL_PUBLICA="https://${DOMINIO}"
SERVIDOR_REGISTRO="${REGISTRO}.azurecr.io"
