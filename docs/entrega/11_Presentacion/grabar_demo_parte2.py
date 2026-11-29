# Plan B, parte 2: reporte ciudadano desde la ficha y su atención en el panel con el usuario de revisión
import os, re
from pathlib import Path
from playwright.sync_api import sync_playwright
URL = "https://buscador.frankmarincas.dev"
cred = dict(l.split("=", 1) for l in Path(os.path.expanduser("~/.config/buscador/revisor")).read_text().split() if "=" in l)
def escribir(pg, sel, texto, delay=45):
    pg.click(sel); pg.fill(sel, ""); pg.type(sel, texto, delay=delay)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--lang=es-MX"])
    w = b.new_page(); w.goto(URL + "/api/health/ready", timeout=180000); w.close()
    c = b.new_context(viewport={"width": 1280, "height": 720}, locale="es-MX", record_video_dir=".", record_video_size={"width": 1280, "height": 720})
    pg = c.new_page()
    pg.goto(URL + "/explorar_datos.html", wait_until="networkidle"); pg.wait_for_timeout(1200)
    escribir(pg, "#searchInputResultados", "¿Dónde tiro las llantas viejas de mi carro?"); pg.press("#searchInputResultados", "Enter"); pg.wait_for_timeout(2500)
    pg.locator("article.card-resultado-v2 .btn-ficha").first.click(); pg.wait_for_timeout(1500)
    pg.click("#btnMostrarReporte"); pg.wait_for_timeout(800)
    pg.locator("#formReporte").scroll_into_view_if_needed()
    pg.select_option("#tipoReporte", "desactualizado"); pg.wait_for_timeout(500)
    escribir(pg, "#descripcionReporte", "Demostración: falta el nuevo centro de acopio de la zona sur.", delay=35)
    pg.click("#btnEnviarReporte"); pg.wait_for_function("() => /folio/.test(document.getElementById('msgReporte').textContent)")
    folio = re.search(r"#(\d+)", pg.inner_text("#msgReporte")).group(1); pg.wait_for_timeout(3000)
    pg.goto(URL + "/login.html", wait_until="networkidle"); pg.wait_for_timeout(800)
    escribir(pg, "#inputUsuario", cred["usuario"]); escribir(pg, "#inputPassword", cred["password"], delay=20)
    pg.click("#formLogin button[type=submit]"); pg.wait_for_url("**/admin.html", timeout=20000); pg.wait_for_timeout(2500)
    pg.click("button.admin-tab-btn[data-target='tab-reportes']"); pg.wait_for_timeout(2000)
    fila = lambda: pg.locator("#tablaCuerpoReportes tr").filter(has=pg.locator("td:first-child", has_text=re.compile(rf"^#{folio}$"))).first
    fila().scroll_into_view_if_needed(); pg.wait_for_timeout(1500)
    fila().get_by_role("button", name="Revisar").click(); pg.wait_for_timeout(2000)
    pg.select_option("#filtroEstadoReporte", ""); pg.wait_for_timeout(1500)
    fila().scroll_into_view_if_needed(); fila().get_by_role("button", name="Resolver").click(); pg.wait_for_timeout(3000)
    estado = fila().locator(".estado-reporte").inner_text(); pg.wait_for_timeout(1500)
    ruta = pg.video.path(); c.close(); b.close()
    print("folio", folio, "estado final", estado, ruta)
