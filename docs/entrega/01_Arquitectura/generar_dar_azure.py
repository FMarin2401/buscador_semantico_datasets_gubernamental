"""Agrega (o reemplaza) la página «Despliegue en Azure» en DAR_Arquitectura.drawio.

Se genera con código para que el diagrama coincida con la infraestructura real (azure/) y sea fácil de
actualizar. Exportar a PNG con draw.io (o con la imagen rlespinasse/drawio-desktop-headless):
    drawio -x -f png -p 1 -s 1.5 -o DAR_Despliegue_Azure.png DAR_Arquitectura.drawio
"""
import re
from pathlib import Path
from xml.sax.saxutils import escape

ARCHIVO = Path(__file__).with_name("DAR_Arquitectura.drawio")

# Estilos tomados de la página 1 para que ambas se vean iguales
BASE = "whiteSpace=wrap;html=1;fontSize=12;"
CAJA = BASE + "rounded=1;arcSize=8;"
CONTENEDOR = BASE + "rounded=1;arcSize=6;fillColor=#1168BD;strokeColor=#0B4884;fontColor=#ffffff;verticalAlign=top;spacingTop=8;"
INTERNO = CAJA + "fillColor=#85BBF0;strokeColor=#5A9BD5;fontColor=#0B2545;"
MODELO = CAJA + "fillColor=#E1D5E7;strokeColor=#9673A6;fontColor=#1a1a1a;"
CILINDRO = BASE + "shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#438DD5;strokeColor=#2E6295;fontColor=#ffffff;"
CILINDRO_CLARO = BASE + "shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=8;fillColor=#DAE8FC;strokeColor=#6C8EBF;fontColor=#1a1a1a;fontSize=11;"
EXTERNO = CAJA + "fillColor=#8C8C8C;strokeColor=#6B6B6B;fontColor=#ffffff;"
PERSONA = CAJA + "fillColor=#08427B;strokeColor=#052E56;fontColor=#ffffff;"
FIREWALL = BASE + "fillColor=#F8CECC;strokeColor=#B85450;fontColor=#7a1f1f;fontStyle=1;"
AZURE_SERV = CAJA + "fillColor=#DAE8FC;strokeColor=#6C8EBF;fontColor=#0B2545;"
GOBIERNO = CAJA + "fillColor=#FFF2CC;strokeColor=#D6B656;fontColor=#5c4400;"
LIMITE = BASE + "rounded=1;arcSize=2;dashed=1;dashPattern=8 4;align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontStyle=1;fontSize=13;"
FLECHA = "endArrow=block;endFill=1;html=1;strokeColor=#333333;strokeWidth=1.5;fontSize=11;fontColor=#111111;labelBackgroundColor=#ffffff;"
FLECHA_PUNT = FLECHA + "dashed=1;strokeWidth=1;fontSize=10;"
TEXTO = "text;html=1;align=left;verticalAlign=top;fontSize=13;fontColor=#1a1a1a;whiteSpace=wrap;"

celdas = []


def nodo(id_, valor, x, y, w, h, estilo):
    celdas.append(
        f'<mxCell id="{id_}" value="{escape(valor, {chr(34): "&quot;"})}" style="{estilo}" vertex="1" parent="1">'
        f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
    )


def flecha(id_, origen, destino, etiqueta="", estilo=FLECHA, puntos=None):
    pts = ""
    if puntos:
        pts = "<Array as=\"points\">" + "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in puntos) + "</Array>"
    celdas.append(
        f'<mxCell id="{id_}" value="{escape(etiqueta, {chr(34): "&quot;"})}" style="{estilo}" edge="1" parent="1" '
        f'source="{origen}" target="{destino}"><mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>'
    )


# ---------- título ----------
nodo("az_titulo", "<b style='font-size:22px'>Diagrama de Arquitectura (DAR)</b>&nbsp;&nbsp;Despliegue en la nube: Microsoft Azure",
     40, 20, 1200, 40, "text;html=1;align=left;verticalAlign=middle;fontSize=14;fontColor=#1a1a1a;")

# ---------- límites ----------
nodo("az_azure", "Microsoft Azure · suscripción Azure for Students · región Mexico Central", 320, 80, 1210, 1010,
     LIMITE + "fillColor=none;strokeColor=#0078D4;fontColor=#0B4884;")
nodo("az_rg", "Grupo de recursos rg-portal-datos · etiquetas: alumno=192405-1 · curso=ingsw-2026 · ambiente=dev · proyecto=buscador-semantico",
     345, 130, 1160, 790, LIMITE + "fillColor=#F7FAFD;strokeColor=#6C8EBF;fontColor=#2E4A6B;")
nodo("az_env", "Entorno de Container Apps env-buscador<br><span style='font-weight:normal'>(WorkloadProfiles · perfil Consumption)</span>",
     370, 168, 720, 612, LIMITE + "fillColor=#EAF2FB;strokeColor=#5A84B8;fontColor=#1F3B5C;")

# ---------- usuarios y DNS ----------
nodo("az_nav", "<b>Navegador web</b><br>[Ciudadano / Funcionario / Profesor]<br><br>Portal y panel de administración",
     40, 420, 230, 120, PERSONA)
nodo("az_dns", "<b>DNS (Cloudflare)</b><br>buscador.frankmarincas.dev<br>CNAME → Container App<br>(solo DNS, sin proxy)",
     40, 640, 230, 100, EXTERNO + "fillColor=#B3B3B3;fontColor=#1a1a1a;")

# ---------- entorno de Container Apps ----------
nodo("az_ingress", "Ingress HTTPS<br><br><span style='font-weight:normal'>certificado administrado<br>(gratuito)<br><br>único punto de entrada<br>HTTP → HTTPS</span>",
     392, 400, 150, 190, FIREWALL)
nodo("az_app", "<b style='font-size:15px'>app-buscador-datos</b><br>[Container App · imagen portal-datos-leon:v9]<br>1 vCPU · 2 GiB · réplicas 0 a 1",
     585, 235, 480, 525, CONTENEDOR)
nodo("az_api", "<b>Uvicorn :8000 · FastAPI</b><br>API REST + páginas (Jinja2) · JWT en cookie HttpOnly<br>Pydantic · límite de peticiones · cabeceras de seguridad",
     605, 330, 440, 80, INTERNO)
nodo("az_modelo", "<b>Modelo de ML</b><br>multilingual-e5-small (CPU)<br>(texto → embedding de 384 dimensiones)",
     605, 435, 440, 75, MODELO)
nodo("az_chroma", "<b>ChromaDB</b><br>índice vectorial<br>(dentro de la imagen)", 605, 535, 205, 100, CILINDRO)
nodo("az_csv", "Archivos CSV<br>publicados<br>(dentro de la imagen)", 840, 535, 205, 100, CILINDRO_CLARO)
nodo("az_probes", "Sondas: <b>startup</b> y <b>readiness</b> en /api/health/ready · <b>liveness</b> en /api/health/live<br>Secretos (secretRef): secret-key · admin-password · database-url",
     605, 660, 440, 80, CAJA + "fillColor=#0B4884;strokeColor=#082F5A;fontColor=#ffffff;fontSize=11;")

# ---------- servicios del grupo de recursos ----------
nodo("az_psql", "<b>Azure Database for PostgreSQL</b><br>Flexible Server psql-buscador-1924051<br>PostgreSQL 16 · Burstable B1ms · 32 GB<br>respaldo de 7 días<br><br>usuarios, datasets, reportes, bitácora,<br>descargas, mensajes",
     1150, 300, 320, 230, CILINDRO)
nodo("az_pgfw", "Firewall de PostgreSQL: solo servicios de Azure + IP del administrador · SSL obligatorio",
     1150, 545, 320, 55, FIREWALL + "fontSize=11;")
nodo("az_acr", "<b>Azure Container Registry</b><br>acrportaldatos6462 (Basic)<br>imágenes portal-datos-leon:v5 … v9",
     1150, 660, 320, 90, AZURE_SERV)
nodo("az_logs", "<b>Log Analytics</b><br>workspace-rgportaldatosCgMw<br>logs de la aplicación (stdout)", 380, 810, 300, 85, AZURE_SERV)
nodo("az_rbac", "<b>RBAC · rol Lector (Reader)</b><br>profesor de la materia<br>alcance: grupo de recursos", 720, 810, 330, 85, GOBIERNO)

# ---------- suscripción ----------
nodo("az_costos", "<b>Cost Management · presupuesto-buscador-mensual</b><br>10 USD al mes (suscripción) · alertas por correo al 50, 75 y 90 %<br>PostgreSQL B1ms dentro del beneficio gratuito de 750 h/mes",
     345, 945, 560, 110, GOBIERNO)

# ---------- externos ----------
nodo("az_hf", "<b>Hugging Face Hub</b><br>[Sistema externo]<br>Descarga del modelo", 1590, 330, 270, 100, EXTERNO)
nodo("az_dev", "<b>Equipo del desarrollador</b><br>docker build -f Dockerfile.azure<br>docker push · az CLI<br>(scripts de la carpeta azure/)",
     1590, 650, 270, 120, EXTERNO + "fillColor=#B3B3B3;fontColor=#1a1a1a;")
nodo("az_gemini", "<b>Google Gemini API</b><br>[Sistema externo]<br>Metadatos de archivos nuevos<br>(ingesta fuera de línea)", 1590, 900, 270, 100, EXTERNO)

# ---------- flechas ----------
flecha("az_e1", "az_nav", "az_ingress", "HTTPS :443")
flecha("az_e2", "az_nav", "az_dns", "resuelve el nombre", FLECHA_PUNT)
flecha("az_e3", "az_ingress", "az_api", "HTTP :8000<br>(dentro del entorno)")
flecha("az_e4", "az_api", "az_modelo", "llamada en proceso", FLECHA_PUNT)
flecha("az_e5", "az_modelo", "az_chroma", "vector", FLECHA_PUNT)
flecha("az_e6", "az_api", "az_psql", "SQL · TCP :5432<br>TLS (sslmode=require)")
flecha("az_e7", "az_acr", "az_app", "pull de la imagen", FLECHA_PUNT)
flecha("az_e8", "az_app", "az_logs", "logs", FLECHA_PUNT, puntos=[(530, 760)])
flecha("az_e9", "az_dev", "az_acr", "HTTPS · docker push")
flecha("az_e10", "az_dev", "az_hf", "HTTPS<br>(al construir la imagen)", FLECHA_PUNT)
flecha("az_e11", "az_dev", "az_gemini", "HTTPS · JSON", FLECHA_PUNT)
flecha("az_e12", "az_dev", "az_app", "az containerapp update<br>(Azure Resource Manager)", FLECHA_PUNT, puntos=[(1540, 790), (1540, 250), (1100, 250)])

# ---------- notas ----------
nodo("az_notas",
     "<b>Notas</b><br>"
     "· Único punto de entrada: el ingress HTTPS del Container App (certificado administrado). PostgreSQL no acepta conexiones de internet salvo la IP del administrador.<br>"
     "· Secretos fuera de la imagen y del repositorio: <i>secret-key</i>, <i>admin-password</i> y <i>database-url</i> como secretos del Container App.<br>"
     "· Escala de 0 a 1 réplica: se apaga sin tráfico (la primera visita espera la carga del modelo) y una sola réplica mantiene consistentes ChromaDB y el límite de peticiones.<br>"
     "· ChromaDB y los CSV viajan en la imagen: lo publicado desde el panel se pierde al reiniciar; los datos relacionales persisten en PostgreSQL.<br>"
     "· URLs públicas: https://buscador.frankmarincas.dev (portal) y https://buscador.frankmarincas.dev/docs (documentación de la API).",
     40, 1100, 1820, 120, TEXTO)

pagina = (
    '<diagram id="DAR Despliegue Azure" name="Despliegue en Azure"><mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" '
    'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1900" pageHeight="1240" '
    'math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(celdas) + "</root></mxGraphModel></diagram>"
)

contenido = ARCHIVO.read_text(encoding="utf-8")
contenido = re.sub(r'<diagram id="DAR Despliegue Azure".*?</diagram>', "", contenido, flags=re.S)
contenido = contenido.replace(
    "Azure (demo pública): un solo contenedor con API + frontend y SQLite; el navegador entra por HTTPS y el ingress de Azure lo termina.",
    "Azure (demo pública): ver la página «Despliegue en Azure» de este archivo (DAR_Despliegue_Azure.png).",
)
contenido = contenido.replace("</mxfile>", pagina + "</mxfile>")
ARCHIVO.write_text(contenido, encoding="utf-8")
print("Página «Despliegue en Azure» escrita en", ARCHIVO.name)
