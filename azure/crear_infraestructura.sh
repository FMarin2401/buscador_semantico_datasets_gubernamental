#!/usr/bin/env bash
# Crea desde cero la infraestructura de la demo en Azure. Solo hace falta una vez (o para reconstruir todo en otra
# suscripción); para publicar una versión nueva se usa desplegar.sh.
#
# Requisitos: az CLI con la extensión containerapp, sesión iniciada (az login) y Docker para la primera imagen.
# Secretos: se leen de variables de entorno y nunca se escriben en el repositorio.
#   export SECRET_KEY=...         # JWT; por ejemplo: python -c "import secrets; print(secrets.token_urlsafe(48))"
#   export ADMIN_USER=...         # Administrador inicial del panel
#   export ADMIN_PASSWORD=...
#   export POSTGRES_PASSWORD=...  # Contraseña del administrador de PostgreSQL
#   export IP_ADMIN=$(curl -s https://api.ipify.org)   # IP que podrá conectarse a PostgreSQL desde fuera de Azure
set -euo pipefail
source "$(dirname "$0")/config.sh"

: "${SECRET_KEY:?Define SECRET_KEY}" "${ADMIN_USER:?Define ADMIN_USER}" "${ADMIN_PASSWORD:?Define ADMIN_PASSWORD}"
: "${POSTGRES_PASSWORD:?Define POSTGRES_PASSWORD}" "${IP_ADMIN:?Define IP_ADMIN}"
VERSION="${1:-v9}"

az account set --subscription "$SUSCRIPCION"

echo "1/7 Grupo de recursos"
az group create -n "$GRUPO" -l "$REGION" --tags "${ETIQUETAS[@]}" -o none

echo "2/7 Registro de contenedores (Basic)"
az acr create -g "$GRUPO" -n "$REGISTRO" --sku Basic --admin-enabled true --tags "${ETIQUETAS[@]}" -o none

echo "3/7 PostgreSQL Flexible Server (configuración del beneficio gratuito de Azure for Students)"
# B1ms, 32 GB sin auto-crecimiento, respaldo de 7 días, sin alta disponibilidad ni respaldo geo-redundante:
# cambiar cualquiera de estos valores sale del beneficio gratuito y genera cobro.
az provider register -n Microsoft.DBforPostgreSQL --wait
az postgres flexible-server create -g "$GRUPO" -n "$POSTGRES" -l "$REGION" \
  --tier Burstable --sku-name Standard_B1ms --storage-size 32 --storage-auto-grow Disabled --version 16 \
  --backup-retention 7 --geo-redundant-backup Disabled --zonal-resiliency Disabled \
  --admin-user "$POSTGRES_ADMIN" --admin-password "$POSTGRES_PASSWORD" \
  --public-access 0.0.0.0 --tags "${ETIQUETAS[@]}" --yes -o none   # 0.0.0.0 = solo servicios de Azure, no todo internet
az postgres flexible-server db create -g "$GRUPO" --server-name "$POSTGRES" --name "$BASE" -o none
az postgres flexible-server firewall-rule create -g "$GRUPO" --server-name "$POSTGRES" --name ip-admin \
  --start-ip-address "$IP_ADMIN" --end-ip-address "$IP_ADMIN" -o none

echo "4/7 Entorno de Container Apps (WorkloadProfiles)"
az containerapp env create -g "$GRUPO" -n "$ENTORNO" -l "$REGION" --environment-mode WorkloadProfiles \
  --tags "${ETIQUETAS[@]}" -o none

echo "5/7 Primera imagen"
"$(dirname "$0")/desplegar.sh" --solo-imagen "$VERSION"

echo "6/7 Container App"
ACR_PASSWORD=$(az acr credential show -n "$REGISTRO" --query "passwords[0].value" -o tsv)
DATABASE_URL="postgresql+psycopg2://${POSTGRES_ADMIN}:${POSTGRES_PASSWORD}@${POSTGRES}.postgres.database.azure.com:5432/${BASE}?sslmode=require"
az containerapp create -g "$GRUPO" -n "$APP" --environment "$ENTORNO" \
  --image "${SERVIDOR_REGISTRO}/${REPOSITORIO}:${VERSION}" \
  --registry-server "$SERVIDOR_REGISTRO" --registry-username "$REGISTRO" --registry-password "$ACR_PASSWORD" \
  --ingress external --target-port 8000 --cpu 1 --memory 2Gi --min-replicas 0 --max-replicas 1 \
  --secrets "secret-key=${SECRET_KEY}" "admin-password=${ADMIN_PASSWORD}" "database-url=${DATABASE_URL}" \
  --env-vars ENVIRONMENT=production "ADMIN_USER=${ADMIN_USER}" "ALLOWED_ORIGINS=${URL_PUBLICA}" \
    SECRET_KEY=secretref:secret-key ADMIN_PASSWORD=secretref:admin-password DATABASE_URL=secretref:database-url \
  --tags "${ETIQUETAS[@]}" -o none
# Las sondas no tienen parámetros en "create": se aplican con la plantilla YAML (startup da ~4 min al modelo)
IMAGEN="${SERVIDOR_REGISTRO}/${REPOSITORIO}:${VERSION}" ADMIN_USER="$ADMIN_USER" URL_PUBLICA="$URL_PUBLICA" \
  envsubst < "$(dirname "$0")/plantilla_app.yaml" > /tmp/plantilla_app.yaml
az containerapp update -g "$GRUPO" -n "$APP" --yaml /tmp/plantilla_app.yaml -o none
rm -f /tmp/plantilla_app.yaml

echo "7/7 Gobierno: etiquetas, presupuesto y rol de Lector"
"$(dirname "$0")/gobierno.sh"

cat <<EOF

Listo. Pasos manuales que faltan (ver azure/README.md):
  - Dominio propio: CNAME ${DOMINIO} -> $(az containerapp show -g "$GRUPO" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)
    y TXT asuid con el código de verificación; después:
    az containerapp hostname add/bind -g $GRUPO -n $APP --hostname $DOMINIO --environment $ENTORNO --validation-method CNAME
  - Verificación: azure/verificar.sh
EOF
