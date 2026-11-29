#!/usr/bin/env bash
# Gobierno y costos (Tema 8): etiquetas en el grupo y los recursos, presupuesto mensual con alertas al 50, 75 y 90 %
# y rol de Lector para el profesor sobre el grupo de recursos. Se puede ejecutar varias veces: no duplica nada.
#   export PROFESOR=28008@iberoleon.edu.mx      # Cuenta del profesor (mismo tenant de la universidad)
#   export CORREO_ALERTAS=<tu correo>           # Opcional; por defecto, la cuenta con la que iniciaste sesión
set -euo pipefail
source "$(dirname "$0")/config.sh"

PROFESOR="${PROFESOR:-28008@iberoleon.edu.mx}"
CORREO_ALERTAS="${CORREO_ALERTAS:-$(az account show --query user.name -o tsv)}"
SUB_ID=$(az account show --query id -o tsv)
GRUPO_ID=$(az group show -n "$GRUPO" --query id -o tsv)

echo "Etiquetas (merge: conserva las que ya existan)"
az tag update --resource-id "$GRUPO_ID" --operation merge --tags "${ETIQUETAS[@]}" -o none
for RECURSO in "$REGISTRO" "$ENTORNO" "$APP" "$POSTGRES"; do
  ID=$(az resource list -g "$GRUPO" --query "[?name=='${RECURSO}'].id | [0]" -o tsv)
  [ -n "$ID" ] && az tag update --resource-id "$ID" --operation merge --tags "${ETIQUETAS[@]}" -o none && echo "  $RECURSO"
done
# El workspace de Log Analytics lo crea Azure con nombre aleatorio: se etiqueta el que usa el entorno
WS_ID=$(az containerapp env show -g "$GRUPO" -n "$ENTORNO" --query properties.appLogsConfiguration.logAnalyticsConfiguration.customerId -o tsv)
WS=$(az monitor log-analytics workspace list -g "$GRUPO" --query "[?customerId=='${WS_ID}'].id | [0]" -o tsv)
[ -n "$WS" ] && az tag update --resource-id "$WS" --operation merge --tags "${ETIQUETAS[@]}" -o none && echo "  ${WS##*/}"

echo "Presupuesto ${PRESUPUESTO}: ${PRESUPUESTO_USD} USD al mes, alertas al 50, 75 y 90 % a ${CORREO_ALERTAS}"
INICIO="$(date -u +%Y-%m-01)T00:00:00Z"
FIN="$(date -u -d "$(date -u +%Y-%m-01) +1 year" +%Y-%m-%d)T00:00:00Z"
CUERPO=$(sed -e "s/__MONTO__/${PRESUPUESTO_USD}/" -e "s/__INICIO__/${INICIO}/" -e "s/__FIN__/${FIN}/" \
  -e "s/__CORREO__/${CORREO_ALERTAS}/g" "$(dirname "$0")/presupuesto.json")
az rest --method put -o none \
  --url "https://management.azure.com/subscriptions/${SUB_ID}/providers/Microsoft.Consumption/budgets/${PRESUPUESTO}?api-version=2023-05-01" \
  --body "$CUERPO"

echo "Rol de Lector para ${PROFESOR} sobre ${GRUPO}"
PROFESOR_ID=$(az ad user show --id "$PROFESOR" --query id -o tsv)
if [ -z "$(az role assignment list --assignee "$PROFESOR_ID" --scope "$GRUPO_ID" --role Reader --query "[0].id" -o tsv)" ]; then
  az role assignment create --assignee-object-id "$PROFESOR_ID" --assignee-principal-type User \
    --role Reader --scope "$GRUPO_ID" -o none
fi
az role assignment list --scope "$GRUPO_ID" --query "[].{quien:principalName, rol:roleDefinitionName}" -o table
