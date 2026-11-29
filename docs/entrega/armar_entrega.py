# Arma la carpeta de entrega del examen final con la estructura que piden los criterios (secciones 00 a 11).
#
# El código (05_Codigo) sale de "git archive": solo lo versionado en el último commit. Así nunca se copian el .env real,
# api/data (con la base de usuarios), api/logs, env/ ni __pycache__, aunque existan en la carpeta de trabajo.
#
# Uso (desde la raíz del repositorio, con la app levantada para exportar openapi.json):
#   docker compose up -d
#   python3 docs/entrega/armar_entrega.py
#   python3 docs/entrega/armar_entrega.py --destino /mnt/c/Users/<usuario>/OneDrive/...   # Directo a OneDrive
#
# Lo que no se versiona porque puede tener datos personales se toma de su carpeta local si existe y, si no, se deja un
# aviso PENDIENTE: el plan de proyecto (curso/primer_parcial/), las capturas del portal de Azure
# (docs/entrega/08_Nube/capturas/) y la presentación (docs/entrega/11_Presentacion/).

import argparse
import io
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ENTREGA = RAIZ / "docs" / "entrega"

MATRICULA = "192405-1"
NOMBRE_COMPLETO = "Francisco Marín Castillo"
NOMBRE_CARPETA = f"{MATRICULA}_MarinCastillo_Francisco_Final"
PROYECTO = "Motor de búsqueda semántica para datos abiertos del Municipio de León"
REPOSITORIO = "https://github.com/FMarin2401/buscador_semantico_datasets_gubernamental"
URL_PORTAL = "https://buscador.frankmarincas.dev"
URL_PROTOTIPO = "https://leon-data-buddy.lovable.app/"

PROHIBIDOS = {".env", "node_modules", "venv", "env", "__pycache__", ".git"}
EXTENSIONES_PROHIBIDAS = {".db", ".sqlite3", ".pyc", ".log"}

PENDIENTES = {
    "01_Plan_y_Prototipo/PENDIENTE_prompt_prototipo.md": "# Pendiente: prompt del prototipo\n\nCopia aquí el prompt con el que se generó el prototipo en Lovable (`docs/entrega/01_Plan_y_Prototipo/prompt_prototipo.md`) y vuelve a ejecutar `armar_entrega.py`.\n",
    "01_Plan_y_Prototipo/PENDIENTE_plan.md": "# Pendiente: plan de proyecto\n\nNo se encontró `curso/primer_parcial/Plan_de_proyecto_v2.docx`.\n",
    "08_Nube/capturas/PENDIENTE_capturas.md": "# Pendiente: capturas del portal de Azure\n\nColoca en `docs/entrega/08_Nube/capturas/` y vuelve a ejecutar `armar_entrega.py`:\n\n- [ ] Grupo de recursos `rg-portal-datos` con la lista de recursos\n- [ ] Etiquetas del grupo (alumno, curso, ambiente, proyecto)\n- [ ] Control de acceso (IAM): el profesor con rol Lector\n- [ ] Cost Management: presupuesto `presupuesto-buscador-mensual` con sus alertas al 50, 75 y 90 %\n",
    "11_Presentacion/PENDIENTE_presentacion.md": "# Pendiente: presentación ante el comité\n\nColoca el archivo de la presentación en `docs/entrega/11_Presentacion/` y vuelve a ejecutar `armar_entrega.py`.\n",
}

OBSERVACIONES = [
    # (parcial y criterio, observación recibida, qué se cambió, dónde está)
    ("1P · A3 Solución y alcance", "Muy detallado, a nivel de código", "Se quitó la sección «Desarrollo» (rutas de archivos y funciones) y se sustituyó por «Módulos, entregables y criterios de aceptación»; el cronograma ya no menciona archivos", "`01_Plan_y_Prototipo/Plan_de_proyecto.docx` §7 y §13"),
    ("1P · A4 Indicadores", "Sin sección de indicadores; solo Top-5", "Nueva sección con 16 indicadores (calidad del modelo, operación del servicio y gestión del proyecto), cada uno con fórmula, línea base, meta y resultado", "`Plan_de_proyecto.docx` §8"),
    ("1P · A5 Justificación técnica IA", "Sin justificación técnica del modelo, solo descripción", "Nueva sección: por qué búsqueda semántica, criterios de selección, comparación de 4 modelos con Recall@k y MRR, decisión (e5-small), calibración del umbral y limitaciones", "`Plan_de_proyecto.docx` §5"),
    ("1P · A6 Stack e infraestructura", "Azure sin estimación de costo", "Estimación mensual en dos escenarios (demostración académica y producción municipal) en USD y MXN, con palancas de ahorro", "`Plan_de_proyecto.docx` §10.2"),
    ("1P · A9 Gestión de riesgos", "Solo riesgos técnicos, ninguno de gestión", "Ocho riesgos de gestión nuevos (cronograma, cambios de alcance, disponibilidad del enlace, calidad de datos, personas clave, presupuesto, adopción, cambio de administración) y columna de probabilidad", "`Plan_de_proyecto.docx` §14.2"),
    ("1P · A10 Supuestos y exclusiones", "Supuestos y exclusiones escuetos", "Siete supuestos y nueve exclusiones concretos", "`Plan_de_proyecto.docx` §15"),
    ("1P · C2 Heurísticas de Nielsen", "Mejorable: prevención y recuperación de errores", "El prototipo de Lovable no se modificó. Se documentó con evidencia cómo la aplicación funcional (que la retroalimentación evaluó junto con el prototipo) previene y recupera errores: confirmación antes de cada borrado, validación de formularios antes de enviar con mensajes que dicen qué corregir, botón «Limpiar filtros y recargar» en el estado vacío y mensajes claros ante 409, 422 y 429", "`10_Pruebas/evidencias/` CP-04, CP-09, CP-11, CP-19, CP-20 y CP-26"),
    ("2P · B4 Swagger / OpenAPI", "Algunos GET públicos sin ejemplo", "Ejemplo completo de respuesta en `/api/status`, `/api/health/live` y en los listados de reportes, y el mensaje real de cada endpoint que responde un mensaje (login, logout, contacto, altas y bajas). Prueba que falla si una respuesta JSON queda sin ejemplo", "`05_Codigo/api/app/` (`main.py`, `api/esquemas.py`, routers) y `api/tests/test_documentacion.py`; `04_API/openapi.json`"),
    ("2P · Búsqueda semántica", "Afinar el umbral de similitud para no mostrar resultados poco relacionados en el top 5", "Se midieron con las 100 consultas varios umbrales y un margen relativo al mejor resultado. Se agregó un margen de 0.025: conserva el 89 % de aciertos visibles y baja de 7.8 a 4.6 los resultados mostrados por consulta (bajar el umbral a 0.17 hacía caer el acierto a 74 %). Con pruebas, incluida la negativa", "`05_Codigo/api/app/nlp_model.py`, `api/app/api/search.py`, `api/tests/test_datasets.py`, `api/eval/experimentos/2026-11-29_margen_relativo.md`"),
]


def ejecutar(*comando, **opciones):
    return subprocess.run(comando, cwd=RAIZ, check=True, capture_output=True, **opciones)


def copiar(origen: Path, destino: Path, nombre: str | None = None):
    destino.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origen, destino / (nombre or origen.name))


def copiar_carpeta(origen: Path, destino: Path, patron: str = "*") -> int:
    destino.mkdir(parents=True, exist_ok=True)
    archivos = [a for a in origen.glob(patron) if a.is_file() and not a.name.startswith("PENDIENTE")] if origen.exists() else []
    for archivo in archivos:
        shutil.copy2(archivo, destino / archivo.name)
    return len(archivos)


def exportar_openapi(url: str) -> dict:
    """La especificación de la app en ejecución; si no responde, la genera dentro del contenedor de la API."""
    try:
        with urllib.request.urlopen(url, timeout=10) as respuesta:
            return json.load(respuesta)
    except OSError:
        print(f"  {url} no respondió; genero openapi.json dentro del contenedor api")
    try:
        salida = ejecutar("docker", "compose", "exec", "-T", "api", "python", "-c",
                          "import json; from app.main import app; print(json.dumps(app.openapi()))", text=True)
        return json.loads(salida.stdout)
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        sys.exit("ERROR: no pude obtener openapi.json. Levanta la app con 'docker compose up -d' y vuelve a intentar.")


def extraer_codigo(destino: Path) -> str:
    commit = ejecutar("git", "rev-parse", "--short", "HEAD", text=True).stdout.strip()
    archivo = ejecutar("git", "archive", "--format=tar", "HEAD").stdout
    destino.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(archivo)) as tar:
        tar.extractall(destino, filter="data")
    return commit


def urls_md() -> str:
    return f"""# URLs públicas

| | URL |
|---|---|
| Portal (front end) | {URL_PORTAL} |
| Documentación de la API (Swagger) | {URL_PORTAL}/docs |
| Documentación de la API (ReDoc) | {URL_PORTAL}/redoc |
| Especificación OpenAPI | {URL_PORTAL}/openapi.json |
| Estado del servicio | {URL_PORTAL}/api/health/ready |

**Proveedor:** Microsoft Azure (suscripción Azure for Students, región Mexico Central): Azure Container Apps, Azure Database for PostgreSQL Flexible Server, Azure Container Registry, Log Analytics y Cost Management. Recursos, convención de nombres, etiquetas, costos y scripts: `05_Codigo/azure/README.md`. Diagrama: `02_Arquitectura/DAR_Despliegue_Azure.png`.

El contenedor escala a cero cuando nadie lo usa: la primera visita después de un rato tarda alrededor de un minuto mientras carga el modelo. El usuario de prueba para la revisión va en el correo de entrega.
"""


def leeme(commit: str, conteos: dict) -> str:
    filas = "\n".join(f"| {c} | {o} | {q} | {d} |" for c, o, q, d in OBSERVACIONES)
    return f"""# {NOMBRE_COMPLETO} · Examen final de Ingeniería de Software

| | |
|---|---|
| **Nombre** | {NOMBRE_COMPLETO} |
| **Matrícula** | {MATRICULA} |
| **Proyecto** | {PROYECTO} |
| **Portal (Azure)** | {URL_PORTAL} |
| **Documentación de la API** | {URL_PORTAL}/docs |
| **Proveedor de nube** | Microsoft Azure (Azure for Students): Container Apps, PostgreSQL Flexible Server, Container Registry |
| **Prototipo (1.er parcial)** | {URL_PROTOTIPO} |
| **Repositorio** | {REPOSITORIO} (commit `{commit}`) |

Plataforma de datos abiertos del Municipio de León con **búsqueda semántica**: el ciudadano escribe con sus propias palabras («dónde tiro mis llantas viejas») y el sistema encuentra el conjunto de datos por su significado. Incluye descarga en CSV, JSON, XML y GeoJSON, buzón ciudadano, reportes de problemas en datasets (SC-001) y un panel de administración con roles.

## Cómo ejecutarlo en local

Requisito: Docker Desktop abierto. Dentro de `05_Codigo/`:

```bash
cp .env.example .env
docker compose up --build
```

La aplicación queda en http://localhost:8080 (Swagger en `/docs`). Detalles, usuarios y problemas comunes: `05_Codigo/README.md`.

## Contenido

| Carpeta | Contenido | Criterio |
|---|---|---|
| `01_Plan_y_Prototipo/` | Plan de proyecto v2.0 (corregido con la retroalimentación), prompt del prototipo y enlace al prototipo ({conteos['plan']} archivos) | D1 |
| `02_Arquitectura/` | C4 nivel 1 y DAR (.drawio + .png), con la página «Despliegue en Azure» (`DAR_Despliegue_Azure.png`) | A3, D2 |
| `03_Datos/` | DER, diccionario de datos (`DDA.md`) y `objetos_bd.sql` | D2 |
| `04_API/` | `Diseno_API.md` y `openapi.json` exportado de la aplicación | D2 |
| `05_Codigo/` | Proyecto completo (`docker compose up --build`), con `azure/` (scripts y pasos del despliegue), `docker-compose.yml`, `.env.example`, `CLAUDE.md` y `README.md` | A3, D2 |
| `06_Cambios/` | `solicitudes_cambio.md`: SC-001 y las correcciones de seguridad SC-002 a SC-007 | B3, D2 |
| `07_IA/` | `bitacora_prompts.md` | D2 |
| `08_Nube/` | `urls.md` y `capturas/` (recursos, etiquetas, rol de Lector, presupuesto y alertas; {conteos['capturas']} archivos) | A1, A4 |
| `09_Seguridad/` | `seguridad.md` (matriz de hallazgos con OWASP Top 10:2025, antes y después, cómo se comprueba) y `evidencias/antes/` y `evidencias/despues/` ({conteos['seguridad']} reportes) | B1–B3 |
| `10_Pruebas/` | `prompt_contexto.md`, `contexto_pruebas.md`, `matriz_pruebas.xlsx` (plan, casos, trazabilidad, defectos y métricas), `LEEME.md` con el resumen de la ejecución y `evidencias/` ({conteos['pruebas']} capturas). `evidencias_2do_parcial/` conserva las capturas del 2.º parcial | C1–C3 |
| `11_Presentacion/` | Presentación ante el comité ({conteos['presentacion']} archivos) | E |

## Observaciones atendidas

| Criterio | Observación recibida | Qué se cambió | Dónde está |
|---|---|---|---|
{filas}

## Dónde verificar cada sección

| Sección | Cómo verificarla |
|---|---|
| A. Nube | Abrir {URL_PORTAL}, buscar «dónde tiro mis llantas viejas» y entrar al panel con el usuario del correo. `05_Codigo/azure/verificar.sh` comprueba el despliegue desde fuera |
| B. Seguridad | `09_Seguridad/seguridad.md`; los reportes de cada herramienta están en `evidencias/` |
| C. Pruebas | `10_Pruebas/matriz_pruebas.xlsx`, hoja «Métricas»; cada caso tiene su captura `CP-xx.png` |
| D. Expediente | Tabla «Observaciones atendidas» de arriba |
"""


def verificar(carpeta: Path):
    problemas = [
        str(p.relative_to(carpeta)) for p in carpeta.rglob("*")
        if p.name in PROHIBIDOS or p.suffix in EXTENSIONES_PROHIBIDAS
    ]
    if problemas:
        sys.exit(f"ERROR: la entrega contiene archivos que no deben subirse: {problemas}")


def main():
    parser = argparse.ArgumentParser(description="Arma la carpeta de entrega del examen final (00 a 11).")
    parser.add_argument("--destino", type=Path, default=RAIZ / "salida_entrega", help="Carpeta donde se crea la entrega")
    parser.add_argument("--openapi-url", default="http://localhost:8080/openapi.json")
    args = parser.parse_args()

    pendientes = ejecutar("git", "status", "--porcelain", "--untracked-files=no", text=True).stdout.strip()
    if pendientes:
        print("AVISO: hay cambios sin commit; 05_Codigo se arma con el último commit y no los incluye:\n" + pendientes)

    s = args.destino / NOMBRE_CARPETA
    if s.exists():
        shutil.rmtree(s)
    print(f"Armando {s}")
    faltan = []

    # 01 Plan y prototipo
    plan = RAIZ / "curso" / "primer_parcial" / "Plan_de_proyecto_v2.docx"
    if plan.exists():
        copiar(plan, s / "01_Plan_y_Prototipo", "Plan_de_proyecto.docx")
    else:
        faltan.append("01_Plan_y_Prototipo/PENDIENTE_plan.md")
    prompt = ENTREGA / "01_Plan_y_Prototipo" / "prompt_prototipo.md"
    if prompt.exists():
        copiar(prompt, s / "01_Plan_y_Prototipo")
    else:
        faltan.append("01_Plan_y_Prototipo/PENDIENTE_prompt_prototipo.md")
    (s / "01_Plan_y_Prototipo" / "prototipo").mkdir(parents=True, exist_ok=True)
    (s / "01_Plan_y_Prototipo" / "prototipo" / "enlace.md").write_text(
        f"# Prototipo\n\nPrototipo navegable hecho en Lovable: {URL_PROTOTIPO}\n\nLa aplicación funcional que lo implementa está publicada en {URL_PORTAL}.\n", encoding="utf-8")

    # 02 a 07
    copiar_carpeta(ENTREGA / "01_Arquitectura", s / "02_Arquitectura")
    copiar_carpeta(ENTREGA / "02_Datos", s / "03_Datos")
    copiar(RAIZ / "db" / "objetos_bd.sql", s / "03_Datos")
    copiar(ENTREGA / "03_API" / "Diseno_API.md", s / "04_API")
    especificacion = exportar_openapi(args.openapi_url)
    (s / "04_API" / "openapi.json").write_text(json.dumps(especificacion, ensure_ascii=False, indent=2), encoding="utf-8")
    commit = extraer_codigo(s / "05_Codigo")
    copiar(RAIZ / "docs" / "solicitudes_cambio.md", s / "06_Cambios")
    copiar(ENTREGA / "06_IA" / "bitacora_prompts.md", s / "07_IA")

    # 08 Nube
    (s / "08_Nube").mkdir(parents=True, exist_ok=True)
    (s / "08_Nube" / "urls.md").write_text(urls_md(), encoding="utf-8")
    n_capturas = copiar_carpeta(ENTREGA / "08_Nube" / "capturas", s / "08_Nube" / "capturas")
    if n_capturas == 0:
        faltan.append("08_Nube/capturas/PENDIENTE_capturas.md")

    # 09 Seguridad
    copiar(RAIZ / "docs" / "seguridad.md", s / "09_Seguridad")
    n_seg = sum(copiar_carpeta(RAIZ / "docs" / "evidencias" / sub, s / "09_Seguridad" / "evidencias" / sub) for sub in ("antes", "despues"))
    copiar(RAIZ / "docs" / "evidencias" / "escanear.sh", s / "09_Seguridad" / "evidencias")

    # 10 Pruebas
    for nombre in ("prompt_contexto.md", "contexto_pruebas.md", "matriz_pruebas.xlsx", "LEEME.md"):
        copiar(RAIZ / "docs" / "pruebas" / nombre, s / "10_Pruebas")
    n_pruebas = copiar_carpeta(RAIZ / "docs" / "pruebas" / "evidencias", s / "10_Pruebas" / "evidencias")
    copiar_carpeta(ENTREGA / "07_Evidencias", s / "10_Pruebas" / "evidencias_2do_parcial")

    # 11 Presentación
    n_presentacion = copiar_carpeta(ENTREGA / "11_Presentacion", s / "11_Presentacion")
    if n_presentacion == 0:
        faltan.append("11_Presentacion/PENDIENTE_presentacion.md")

    for ruta in faltan:
        destino = s / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(PENDIENTES[ruta], encoding="utf-8")

    n_plan = sum(1 for p in (s / "01_Plan_y_Prototipo").rglob("*") if p.is_file() and not p.name.startswith("PENDIENTE"))
    conteos = {"plan": n_plan, "capturas": n_capturas, "seguridad": n_seg, "pruebas": n_pruebas, "presentacion": n_presentacion}
    (s / "00_LEEME.md").write_text(leeme(commit, conteos), encoding="utf-8")
    verificar(s)

    print(f"Listo (código del commit {commit}, {len(especificacion['paths'])} rutas en openapi.json)")
    for seccion in sorted(s.iterdir()):
        cantidad = sum(1 for p in seccion.rglob("*") if p.is_file()) if seccion.is_dir() else 1
        print(f"  {seccion.name:<22} {cantidad} archivo(s)")
    for ruta in faltan:
        print(f"  PENDIENTE: {ruta}")


if __name__ == "__main__":
    main()
