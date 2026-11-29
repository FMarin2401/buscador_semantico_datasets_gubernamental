# Contenedor del frontend: renderiza las plantillas Jinja2 a HTML estático y las sirve con nginx,
# que además reenvía /api y la documentación al contenedor de la API (ver nginx.conf).

# Etapa 1: plantillas -> HTML
FROM python:3.12-slim AS render
RUN pip install --no-cache-dir jinja2==3.1.6
WORKDIR /src
COPY . .
RUN python render.py /dist

# Etapa 2: servidor web. SC-002: imagen oficial de nginx sin privilegios (usuario nginx, puerto 8080):
# la imagen normal arranca el proceso maestro como root para poder abrir el puerto 80.
FROM nginxinc/nginx-unprivileged:1.27.5-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=render /dist/ /usr/share/nginx/html/
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/
COPY assets/ /usr/share/nginx/html/assets/
# La imagen base ya corre como nginx (UID 101); se declara aquí para que quede explícito y lo vean los escáneres
USER nginx
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
