# Imagen de la API para docker compose: solo el backend. El frontend va en su propio contenedor (frontend/Dockerfile)
# y la base de datos en PostgreSQL. La imagen de Azure, con todo en un contenedor, es ../Dockerfile.azure.
FROM python:3.12-slim

# Evitar que Python escriba archivos .pyc y forzar salida de logs inmediata en consola
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# El modelo se guarda en una carpeta de la app y no en /root/.cache, que el usuario sin privilegios no puede leer
ENV HF_HOME=/app/.cache/huggingface

WORKDIR /app

# Instalar dependencias del sistema necesarias para compilar librerías y LXML (curl lo usa el healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libxml2-dev \
    libxslt-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar e instalar requirements primero
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Precargar el modelo de Hugging Face en la imagen para arranque inmediato
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"
ENV HF_HUB_OFFLINE=1

# Datos de ejemplo (db/seed): catálogo revisado y CSV del municipio. Llegan como contexto adicional "seed"
# desde docker-compose.yml, porque viven fuera de esta carpeta
COPY --from=seed . /app/seed/
ENV CARPETA_ORIGINALES=/app/seed/csv/ \
    CATALOGO_REVISADO=/app/seed/catalogo_maestro.csv

# Copiar el resto del código del proyecto
COPY . .

# SC-002: la API corre con un usuario sin privilegios. El código queda de root (solo lectura para la app) y el
# usuario solo puede escribir donde la app lo necesita: data/ (ChromaDB, CSV publicados) y logs/. El modelo
# queda de root y legible: HF_HUB_OFFLINE evita que Hugging Face intente escribir o descargar al arrancar.
# Los volúmenes nuevos de compose heredan estos permisos; uno creado antes de la SC-002 sigue siendo de root
# (docker compose down -v lo recrea).
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p data/chroma_db data/raw logs \
    && chown -R app:app data logs
USER app

EXPOSE 8000

# Docker marca el contenedor como sano solo cuando el modelo cargó y la base responde (compose usa la misma sonda)
HEALTHCHECK --interval=10s --timeout=5s --start-period=180s --retries=6 \
    CMD curl -fsS http://localhost:8000/api/health/ready || exit 1

# Indexa la semilla (idempotente: en el primer arranque carga los datasets y después no duplica nada) y arranca la API.
# La IP del rate limit la toma app/limiter.py del último valor de X-Forwarded-For, el que agrega nginx.
CMD ["sh", "-c", "python scripts/migrate_chroma.py && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=* --no-server-header"]
