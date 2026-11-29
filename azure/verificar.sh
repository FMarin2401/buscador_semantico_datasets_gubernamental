#!/usr/bin/env bash
# Comprueba el despliegue desde fuera, como lo haría un usuario: readiness, página de inicio, búsqueda semántica,
# documentación de la API, protección del panel y cabeceras de seguridad.
set -uo pipefail
source "$(dirname "$0")/config.sh"
URL="${1:-$URL_PUBLICA}"
FALLOS=0

revisar() { # descripción, resultado obtenido, resultado esperado
  if [ "$2" = "$3" ]; then echo "  OK    $1"; else echo "  FALLA $1 (obtenido: $2, esperado: $3)"; FALLOS=$((FALLOS + 1)); fi
}

echo "Esperando a que la app esté lista en $URL (con 0 réplicas, el arranque tarda en cargar el modelo)..."
for _ in $(seq 1 30); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "$URL/api/health/ready")" = "200" ] && break
  sleep 10
done

LISTO=$(curl -s --max-time 30 "$URL/api/health/ready")
revisar "readiness" "$(echo "$LISTO" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status"))' 2>/dev/null)" "ready"
revisar "base relacional (PostgreSQL)" "$(echo "$LISTO" | python3 -c 'import json,sys; print(json.load(sys.stdin)["components"]["db_relacional"])' 2>/dev/null)" "ok"
revisar "página de inicio" "$(curl -s -o /dev/null -w '%{http_code}' "$URL/")" "200"
revisar "documentación de la API (/docs)" "$(curl -s -o /dev/null -w '%{http_code}' "$URL/docs")" "200"
PRIMERO=$(curl -s -G --data-urlencode "prompt=dónde tiro mis llantas viejas" "$URL/api/buscar" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); r=d if isinstance(d,list) else d.get("resultados",[]); print(r[0]["dataset_recomendado"] if r else "sin resultados")' 2>/dev/null)
revisar "búsqueda semántica ('dónde tiro mis llantas viejas')" "$PRIMERO" "Centros de Acopio de Neumáticos"
revisar "panel sin sesión → 401" "$(curl -s -o /dev/null -w '%{http_code}' "$URL/api/admin/reportes")" "401"
CABECERAS=$(curl -s -I "$URL/" | tr -d '\r' | tr 'A-Z' 'a-z')
revisar "cabecera HSTS" "$(echo "$CABECERAS" | grep -c '^strict-transport-security:')" "1"
revisar "cabecera CSP" "$(echo "$CABECERAS" | grep -c '^content-security-policy:')" "1"
revisar "HTTP redirige a HTTPS" "$(curl -s -o /dev/null -w '%{http_code}' "http://${URL#https://}/")" "301"

[ "$FALLOS" -eq 0 ] && echo "Todo en orden." || { echo "$FALLOS verificaciones fallaron."; exit 1; }
