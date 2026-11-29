#!/usr/bin/env bash
# Genera los reportes de seguridad de docs/evidencias/<antes|despues>/ con los comandos de la guía del Tema 9,
# adaptados al proyecto (ver docs/seguridad.md, sección «Cómo se escaneó»).
#
# Uso, desde la raíz del repositorio y con la app levantada (docker compose up -d --build --wait):
#   docs/evidencias/escanear.sh despues
#   docs/evidencias/escanear.sh azure        # solo el baseline de ZAP contra la URL pública (zap-azure.*)
#
# Solo se escanea la aplicación propia y nunca con el escaneo activo de ZAP (zap-full-scan.py).
set -uo pipefail
cd "$(dirname "$0")/../.."
DESTINO="${1:?Indica antes, despues o azure}"
URL_AZURE="https://buscador.frankmarincas.dev"
ZAP="docker run --rm --add-host=host.docker.internal:host-gateway -v $PWD:/zap/wrk:rw ghcr.io/zaproxy/zaproxy:2.16.1"

if [ "$DESTINO" = "azure" ]; then
  $ZAP zap-baseline.py -t "$URL_AZURE" -r docs/evidencias/despues/zap-azure.html -J docs/evidencias/despues/zap-azure.json
  exit 0
fi
OUT="docs/evidencias/$DESTINO"; mkdir -p "$OUT"
YO="--user $(id -u):$(id -g)"
# Fuera del alcance: el entorno virtual (librerías de terceros), datos generados, material del curso,
# la copia de la entrega anterior y los propios reportes
EXCLUIR_SEMGREP="--exclude env --exclude api/data --exclude curso --exclude salida_entrega --exclude docs/evidencias"
EXCLUIR_TRIVY="--skip-dirs /src/env --skip-dirs /src/api/data --skip-dirs /src/curso --skip-dirs /src/salida_entrega --skip-dirs /src/docs/evidencias"

echo "a) Gitleaks (archivos y, aparte, historial de git)"
docker run --rm $YO -v "$PWD:/repo" ghcr.io/gitleaks/gitleaks:v8.28.0 dir /repo --config /repo/.gitleaks.toml \
  --redact -v --report-format json --report-path "/repo/$OUT/gitleaks.json"
docker run --rm $YO -v "$PWD:/repo" ghcr.io/gitleaks/gitleaks:v8.28.0 git /repo \
  --redact --report-format json --report-path "/repo/$OUT/gitleaks-historial.json"

echo "b) Bandit y pip-audit dentro del contenedor de la API (como root: el usuario de la app no instala paquetes)"
docker compose exec -T -u root api pip install -q bandit==1.8.6 pip-audit==2.9.0
docker compose exec -T api bandit -r app alembic > "$OUT/bandit.txt"
# --no-deps --disable-pip audita las versiones fijadas sin reinstalar todo (torch se baja de otro índice)
docker compose exec -T -u root api pip-audit -r requirements.txt --no-deps --disable-pip -f markdown > "$OUT/pip-audit.md"

echo "c) Semgrep"
docker run --rm $YO -v "$PWD:/src" semgrep/semgrep:1.140.0 semgrep scan --config p/python --config p/javascript \
  --config p/owasp-top-ten --metrics=off --no-git-ignore $EXCLUIR_SEMGREP --text --output "/src/$OUT/semgrep.txt"

echo "d) Trivy (dependencias, secretos y Dockerfiles)"
docker run --rm -v "$PWD:/src" -v trivy-cache:/root/.cache aquasec/trivy:0.67.2 fs --scanners vuln,secret,misconfig \
  $EXCLUIR_TRIVY --output "/src/$OUT/trivy.txt" /src

echo "e) ZAP: baseline del frontend y escaneo de la API con openapi.json (la API se publica por nginx en el 8080)"
$ZAP zap-baseline.py -t http://host.docker.internal:8080 -r "$OUT/zap-local.html" -J "$OUT/zap-local.json"
# -O fija el servidor: openapi.json no declara uno y ZAP probaba también el puerto 80 del equipo (un IIS de Windows,
# ajeno al proyecto). Los reportes del 2026-11-28 se generaron sin -O; en docs/seguridad.md solo se cuenta el sitio :8080
$ZAP zap-api-scan.py -t http://host.docker.internal:8080/openapi.json -f openapi -O http://host.docker.internal:8080 \
  -r "$OUT/zap-api.html" -J "$OUT/zap-api.json"

ls -la "$OUT"
