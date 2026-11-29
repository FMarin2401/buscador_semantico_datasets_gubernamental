#!/usr/bin/env bash
# Publica una versión nueva en Azure: verifica el índice, construye la imagen, la sube al registro y actualiza el
# Container App. Las sondas, la escala, las variables, los secretos y el dominio se conservan.
#
# Uso (desde cualquier carpeta):
#   azure/desplegar.sh v10                  # construye, sube y despliega
#   azure/desplegar.sh --sin-construir v9   # despliega una etiqueta que ya está en el registro (también sirve para volver atrás)
#   azure/desplegar.sh --solo-imagen v10    # construye y sube, sin desplegar (lo usa crear_infraestructura.sh)
set -euo pipefail
source "$(dirname "$0")/config.sh"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"

MODO="completo"
case "${1:-}" in
  --sin-construir) MODO="sin-construir"; shift ;;
  --solo-imagen)   MODO="solo-imagen"; shift ;;
esac
VERSION="${1:?Indica la etiqueta, por ejemplo v10}"
IMAGEN="${SERVIDOR_REGISTRO}/${REPOSITORIO}:${VERSION}"

if [ "$MODO" != "sin-construir" ]; then
  echo "Verificando que la ChromaDB local coincida con el catálogo (la imagen la copia tal cual)..."
  # Si el resumen muestra nuevos o actualizados, hay que re-indexar con migrate_chroma.py antes de construir
  (cd "$RAIZ/api" && python scripts/migrate_chroma.py --simular | grep -E "nuevos|actualizados|sin cambios")
  read -r -p "¿Muestra 0 nuevos y 0 actualizados? [s/N] " RESPUESTA
  [ "$RESPUESTA" = "s" ] || { echo "Cancelado: re-indexa primero."; exit 1; }

  docker build -f "$RAIZ/Dockerfile.azure" -t "$IMAGEN" "$RAIZ"
  az acr login -n "$REGISTRO"
  docker push "$IMAGEN"
fi

[ "$MODO" = "solo-imagen" ] && exit 0

az containerapp update -g "$GRUPO" -n "$APP" --image "$IMAGEN" \
  --query "{revision:properties.latestRevisionName, imagen:properties.template.containers[0].image}" -o table

# Mientras la revisión nueva carga el modelo, la anterior sigue atendiendo: se espera a que la nueva quede lista
# (latestReadyRevisionName) para que verificar.sh compruebe esta versión y no la anterior
NUEVA=$(az containerapp show -g "$GRUPO" -n "$APP" --query properties.latestRevisionName -o tsv)
echo "Esperando a que ${NUEVA} quede lista..."
for _ in $(seq 1 40); do
  [ "$(az containerapp show -g "$GRUPO" -n "$APP" --query properties.latestReadyRevisionName -o tsv)" = "$NUEVA" ] && break
  sleep 15
done

"$(dirname "$0")/verificar.sh"
