# Plan B: video de la demostración pública en la nube (sin iniciar sesión ni escribir en la base)
from playwright.sync_api import sync_playwright
URL = "https://buscador.frankmarincas.dev"
def escribir(pg, sel, texto):
    pg.click(sel); pg.fill(sel, ""); pg.type(sel, texto, delay=55)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--lang=es-MX"])
    # Calentar el servidor fuera de la grabación (escala a cero)
    w = b.new_page(); w.goto(URL + "/api/health/ready", timeout=180000); w.close()
    c = b.new_context(viewport={"width": 1280, "height": 720}, locale="es-MX", record_video_dir=".", record_video_size={"width": 1280, "height": 720})
    pg = c.new_page()
    pg.goto(URL, wait_until="networkidle"); pg.wait_for_timeout(2500)
    pg.goto(URL + "/explorar_datos.html", wait_until="networkidle"); pg.wait_for_timeout(1500)
    escribir(pg, "#searchInputResultados", "¿Dónde tiro las llantas viejas de mi carro?"); pg.wait_for_timeout(600)
    pg.press("#searchInputResultados", "Enter"); pg.wait_for_timeout(3500)
    pg.locator("article.card-resultado-v2 .btn-ficha").first.click(); pg.wait_for_timeout(3500)
    pg.mouse.wheel(0, 400); pg.wait_for_timeout(2500)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(800)
    if pg.is_visible("#modalFicha"): pg.locator("#modalFicha button", has_text="Cerrar").first.click()
    pg.wait_for_timeout(1000)
    escribir(pg, "#searchInputResultados", "Se fundió el foco de la calle, está todo oscuro."); pg.press("#searchInputResultados", "Enter"); pg.wait_for_timeout(3500)
    escribir(pg, "#searchInputResultados", "receta de pastel de chocolate"); pg.press("#searchInputResultados", "Enter"); pg.wait_for_timeout(4000)
    ruta = pg.video.path(); c.close(); b.close()
    print(ruta)
