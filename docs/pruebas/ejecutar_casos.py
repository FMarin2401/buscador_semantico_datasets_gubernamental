"""Ejecuta la matriz de casos (casos.json) contra la app levantada con docker compose, en Chromium con Playwright.

Para cada caso sigue los pasos, guarda lo observado en resultados_ejecucion.json y una captura en
evidencias/<id>.png. El estado que propone (Aprobado/Fallido) se revisa a mano antes de pasarlo a la matriz:
lo decide el requisito, no el script.

Uso (desde la raíz del repositorio, con la app en http://localhost:8080):
    python docs/pruebas/ejecutar_casos.py
Requiere: pip install playwright && playwright install chromium

Contraseñas: la del administrador se lee de .env (ADMIN_USER/ADMIN_PASSWORD) y la del editor de prueba se genera
al azar en cada ejecución; ninguna se escribe en archivos, capturas ni en la salida.
"""
import csv
import io
import json
import re
import secrets
import subprocess
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080"
RAIZ = Path(__file__).resolve().parents[2]
CARPETA = Path(__file__).resolve().parent
EVIDENCIAS = CARPETA / "evidencias"
EVIDENCIAS.mkdir(exist_ok=True)
ENV = dict(l.strip().split("=", 1) for l in (RAIZ / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
ADMIN, ADMIN_PASS = ENV["ADMIN_USER"], ENV["ADMIN_PASSWORD"]
EDITOR, EDITOR_PASS = "editor_qa", "Qa_" + secrets.token_urlsafe(12)
JWT_FALSO = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhZG1pbiJ9.firma-falsa"
TITULO_QA = "Parques de bolsillo QA"
CONSULTA_QA = "parques pequeños en terrenos vacíos"

resultados = {}
estado = {}  # Datos que se pasan entre casos (folios, ids)
marcas = {"busqueda": [], "login": []}  # Peticiones recientes, para no chocar con el límite por minuto


def respetar_limite(tipo, limite):
    """Espera lo necesario para que haya menos de `limite` peticiones de este tipo en el último minuto."""
    ahora = time.time()
    marcas[tipo] = [t for t in marcas[tipo] if ahora - t < 61]
    if len(marcas[tipo]) >= limite:
        espera = 61 - (ahora - marcas[tipo][0])
        print(f"   (esperando {espera:.0f} s por el límite de {tipo})")
        time.sleep(espera)
        marcas[tipo] = []
    marcas[tipo].append(time.time())


def anotar(pagina, texto):
    """Muestra lo observado en un recuadro sobre la página, para que la captura lo incluya."""
    pagina.evaluate("""t => {
        let d = document.getElementById('qa-observado');
        if (!d) { d = document.createElement('pre'); d.id = 'qa-observado'; document.body.appendChild(d); }
        d.textContent = t;
        Object.assign(d.style, {position:'fixed', right:'12px', bottom:'12px', maxWidth:'60%', maxHeight:'45%',
          overflow:'auto', zIndex: 99999, background:'#111827', color:'#f9fafb', font:'12px/1.4 monospace',
          padding:'10px 12px', borderRadius:'8px', whiteSpace:'pre-wrap', boxShadow:'0 4px 16px rgba(0,0,0,.4)'});
    }""", texto)


def captura(pagina, nombre):
    # El recuadro de lo observado solo se queda si es de este caso (no el de un caso anterior en la misma página)
    caso = "-".join(nombre.split("-")[:2])
    pagina.evaluate("""c => { const d = document.getElementById('qa-observado');
        if (d && !d.textContent.startsWith(c)) d.remove(); }""", caso)
    pagina.screenshot(path=str(EVIDENCIAS / f"{nombre}.png"))
    return f"evidencias/{nombre}.png"


def registrar(id_caso, obtenido, aprobado, evidencia, nota=""):
    resultados[id_caso] = {"obtenido": obtenido, "propuesto": "Aprobado" if aprobado else "Fallido",
                           "evidencia": evidencia, "nota": nota, "hora": datetime.now().strftime("%H:%M:%S")}
    print(f"{id_caso}: {'OK' if aprobado else 'NO COINCIDE'} — {obtenido[:150]}")


def api(pagina, metodo, ruta, cuerpo=None):
    """Petición desde la página (mismo origen, con la cookie de sesión del navegador)."""
    return pagina.evaluate("""async ([m, r, c]) => {
        const op = {method: m, headers: {'Content-Type': 'application/json'}};
        if (c !== null) op.body = JSON.stringify(c);
        const resp = await fetch(r, op);
        let cuerpo = await resp.text();
        try { cuerpo = JSON.parse(cuerpo); } catch (e) {}
        return {status: resp.status, cuerpo};
    }""", [metodo, ruta, cuerpo])


def buscar(pagina, consulta):
    respetar_limite("busqueda", 14)
    pagina.goto(f"{BASE}/explorar_datos.html", wait_until="networkidle")
    pagina.fill("#searchInputResultados", consulta)
    pagina.press("#searchInputResultados", "Enter")
    pagina.wait_for_function("""() => {
        const e = document.getElementById('emptyState');
        const h = [...document.querySelectorAll('#contenedor-tarjetas article.card-resultado-v2 h3')];
        return (e && e.style.display !== 'none') || (h.length && !h[0].textContent.includes('Analizando'));
    }""", timeout=20000)
    pagina.wait_for_timeout(500)
    return pagina.eval_on_selector_all("#contenedor-tarjetas article.card-resultado-v2 h3", "hs => hs.map(h => h.textContent.trim())")


def iniciar_sesion(pagina, usuario, clave):
    respetar_limite("login", 5)
    pagina.goto(f"{BASE}/login.html", wait_until="networkidle")
    pagina.fill("#inputUsuario", usuario)
    pagina.fill("#inputPassword", clave)
    with pagina.expect_response(lambda r: "/api/login" in r.url) as info:
        pagina.click("#formLogin button[type=submit]")
    return info.value.status


def abrir_pestana(pagina, destino):
    pagina.click(f"button.admin-tab-btn[data-target='{destino}']")
    pagina.wait_for_timeout(1200)


def csv_qa():
    filas = [["Parque", "Colonia", "Latitud", "Longitud", "Superficie_m2"]]
    marca = datetime.now().strftime("%Y%m%d%H%M%S")  # Contenido único: no choca con la detección de duplicados
    for i, colonia in enumerate(["Centro", "San Juan de Dios", "Obregón"], 1):
        filas.append([f"PB-{marca}-{i}", colonia, f"21.12{i}", f"-101.68{i}", str(150 * i)])
    salida = io.StringIO(); csv.writer(salida).writerows(filas)
    return salida.getvalue().encode("utf-8")


def main():
    with sync_playwright() as p:
        nav = p.chromium.launch(args=["--lang=es-MX"])  # Avisos de validación del navegador en español
        anonimo = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX", accept_downloads=True)
        pg = anonimo.new_page()

        # CP-01 Humo
        ps = subprocess.run(["docker", "compose", "ps", "--format", "{{.Service}}: {{.State}} {{.Health}}"],
                            capture_output=True, text=True, cwd=RAIZ).stdout.strip()
        r = pg.goto(f"{BASE}/api/health/ready"); listo = r.json()
        inicio = anonimo.new_page(); inicio.goto(BASE, wait_until="networkidle")
        barra = inicio.locator("input[type=search], input[type=text]").count() > 0; inicio.close()
        ok = (all(s in ps for s in ["db: running healthy", "api: running healthy", "frontend: running healthy"])
              and r.status == 200 and listo.get("status") == "ready" and set(listo["components"].values()) == {"ok"} and barra)
        obt = f"docker compose ps → {ps.replace(chr(10), '; ')}. /api/health/ready → {r.status} {json.dumps(listo, ensure_ascii=False)}. Inicio con barra de búsqueda: {'sí' if barra else 'no'}."
        anotar(pg, "CP-01\n" + obt); registrar("CP-01", obt, ok, captura(pg, "CP-01"))

        # CP-02 y CP-03 Búsqueda coloquial
        for id_caso, consulta, esperado in [("CP-02", "¿Dónde tiro las llantas viejas de mi carro?", "Centros de Acopio de Neumáticos"),
                                            ("CP-03", "Se fundió el foco de la calle, está todo oscuro.", "Reportes de Fallas en Alumbrado Público")]:
            titulos = buscar(pg, consulta); top5 = titulos[:5]
            pos = top5.index(esperado) + 1 if esperado in top5 else None
            obt = f"Primeras 5 tarjetas: {top5}. «{esperado}» en la posición {pos}." if pos else f"Primeras 5 tarjetas: {top5}. «{esperado}» no aparece."
            anotar(pg, f"{id_caso}\n{obt}"); registrar(id_caso, obt, pos is not None, captura(pg, id_caso))

        # CP-04 Fuera de tema
        titulos = buscar(pg, "receta de pastel de chocolate")
        vacio = pg.is_visible("#emptyState"); texto = pg.inner_text("#emptyState .empty-state-title") if vacio else ""
        obt = f"Tarjetas: {len(titulos)}. Estado vacío visible: {'sí' if vacio else 'no'}. Texto: «{texto}» con sugerencias." if vacio else f"Tarjetas mostradas: {titulos[:5]}"
        anotar(pg, "CP-04\n" + obt)
        registrar("CP-04", obt, vacio and not titulos, captura(pg, "CP-04"))

        # CP-05 Valores límite de la consulta
        codigos = {}
        for n in [1, 2, 300, 301]:
            respetar_limite("busqueda", 14)
            codigos[n] = pg.goto(f"{BASE}/api/buscar?prompt={'a' * n if n != 2 else 'ab'}").status
        obt = f"1 carácter → {codigos[1]}; 2 → {codigos[2]}; 300 → {codigos[300]}; 301 → {codigos[301]}."
        anotar(pg, "CP-05 (respuesta de 301 caracteres arriba)\n" + obt)
        registrar("CP-05", obt, codigos == {1: 422, 2: 200, 300: 200, 301: 422}, captura(pg, "CP-05"))

        # CP-06 Filtro por categoría y orden alfabético
        pg.goto(f"{BASE}/explorar_datos.html", wait_until="networkidle"); pg.wait_for_timeout(800)
        pg.check(".filtro-cat[value='Medio Ambiente']"); pg.select_option("#selectOrdenar", "alfabetico"); pg.wait_for_timeout(800)
        texto_res = pg.inner_text("#texto-resultados")
        titulos = []
        while True:
            titulos += pg.eval_on_selector_all("#contenedor-tarjetas article.card-resultado-v2 h3", "hs => hs.map(h => h.textContent.trim())")
            sig = pg.locator("#btnPagSiguiente")
            if sig.is_visible() and sig.is_enabled():
                antes = titulos[-1]; sig.click(); pg.wait_for_timeout(500)
                if pg.eval_on_selector_all("#contenedor-tarjetas article.card-resultado-v2 h3", "hs => hs.map(h => h.textContent.trim())")[-1] == antes:
                    break
            else:
                break
        cats = pg.request.get(f"{BASE}/api/catalogos").json()
        lista = cats if isinstance(cats, list) else cats.get("resultados", [])
        cat_de = {d.get("titulo") or d.get("dataset_recomendado"): d.get("categoria") for d in lista}
        ajenos = [t for t in titulos if cat_de.get(t) != "Medio Ambiente"]
        # Orden alfabético en español: «Árboles» va con la A (sin acentos para comparar)
        sin_acentos = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
        ordenados = titulos == sorted(titulos, key=sin_acentos)
        pg.goto(f"{BASE}/explorar_datos.html", wait_until="networkidle"); pg.wait_for_timeout(800)
        pg.check(".filtro-cat[value='Medio Ambiente']"); pg.select_option("#selectOrdenar", "alfabetico"); pg.wait_for_timeout(800)
        obt = f"Texto: «{texto_res}». {len(titulos)} tarjetas, de otra categoría: {len(ajenos)}. Orden alfabético: {'sí' if ordenados else 'no'} (de «{titulos[0]}» a «{titulos[-1]}»)."
        anotar(pg, "CP-06\n" + obt); registrar("CP-06", obt, len(titulos) == 13 and not ajenos and ordenados, captura(pg, "CP-06"))
        estado["catalogo"] = lista

        # CP-07 Descargas en los 4 formatos
        def contador(titulo):
            datos = pg.request.get(f"{BASE}/api/catalogos").json()
            datos = datos if isinstance(datos, list) else datos.get("resultados", [])
            d = next(x for x in datos if (x.get("titulo") or x.get("dataset_recomendado")) == titulo)
            return d.get("descargas", 0)
        titulo = "Centros de Acopio de Neumáticos"
        antes = contador(titulo)
        buscar(pg, titulo)
        pg.locator("article.card-resultado-v2", has_text=titulo).first.locator(".btn-ficha").click()
        pg.wait_for_selector("#modalDownloadLinks a", timeout=10000)
        revisados = []
        for enlace in pg.locator("#modalDownloadLinks a").all():
            with pg.expect_download() as d:
                enlace.click()
            ruta = d.value.path(); contenido = Path(ruta).read_text(encoding="utf-8", errors="replace")
            nombre = d.value.suggested_filename; ext = nombre.rsplit(".", 1)[-1].lower()
            valido = {"csv": lambda c: "Latitud" in c.splitlines()[0],
                      "json": lambda c: isinstance(json.loads(c), (list, dict)),
                      "xml": lambda c: c.lstrip().startswith("<"),
                      "geojson": lambda c: json.loads(c).get("type") == "FeatureCollection" and json.loads(c)["features"][0]["geometry"]["type"] == "Point"}
            revisados.append((nombre, valido.get(ext, lambda c: False)(contenido)))
        despues = contador(titulo)
        obt = f"Archivos: {', '.join(f'{n} ({'válido' if v else 'inválido'})' for n, v in revisados)}. Contador: {antes} → {despues}."
        anotar(pg, "CP-07\n" + obt)
        formatos = {n.rsplit('.', 1)[-1].lower() for n, _ in revisados}
        registrar("CP-07", obt, formatos >= {"csv", "json", "xml", "geojson"} and all(v for _, v in revisados) and despues - antes == len(revisados), captura(pg, "CP-07"))

        # CP-08 Reporte ciudadano
        def abrir_reporte(titulo_ds, consulta):
            buscar(pg, consulta)
            pg.locator("article.card-resultado-v2", has_text=titulo_ds).first.locator(".btn-ficha").click()
            pg.wait_for_selector("#btnMostrarReporte", state="visible"); pg.click("#btnMostrarReporte")
            pg.wait_for_selector("#formReporte", state="visible")
        abrir_reporte("Reportes de Fallas en Alumbrado Público", "alumbrado público")
        pg.select_option("#tipoReporte", "desactualizado")
        pg.fill("#descripcionReporte", "Prueba QA: faltan los reportes de la colonia Centro de noviembre.")
        with pg.expect_response(lambda r: "/reportes" in r.url and r.request.method == "POST") as info:
            pg.click("#btnEnviarReporte")
        pg.wait_for_function("() => /folio|Error|Revisa/.test(document.getElementById('msgReporte').textContent)")
        msg = pg.inner_text("#msgReporte"); resp = info.value; cuerpo = resp.json()
        estado["folio"] = cuerpo.get("id")
        obt = f"Mensaje: «{msg}». API: {resp.status}, estado «{cuerpo.get('estado')}», folio {cuerpo.get('id')}."
        anotar(pg, "CP-08\n" + obt)
        registrar("CP-08", obt, resp.status == 201 and cuerpo.get("estado") == "abierto" and str(cuerpo.get("id")) in msg, captura(pg, "CP-08"))

        # CP-09 Descripción de 9 y 10 caracteres
        abrir_reporte("Reportes de Fallas en Alumbrado Público", "alumbrado público")
        pg.select_option("#tipoReporte", "otro"); pg.fill("#descripcionReporte", "123456789")
        enviados = []
        pg.on("request", lambda rq: enviados.append(rq.url) if "/reportes" in rq.url and rq.method == "POST" else None)
        pg.click("#btnEnviarReporte"); pg.wait_for_timeout(1500)
        valido9 = pg.eval_on_selector("#descripcionReporte", "e => e.validity.valid")
        aviso9 = pg.eval_on_selector("#descripcionReporte", "e => e.validationMessage") or pg.inner_text("#msgReporte")
        envio9 = len(enviados)
        anotar(pg, f"CP-09 · 9 caracteres\nEnviado al servidor: {'sí' if envio9 else 'no'}\nAviso: {aviso9}")
        ev_a = captura(pg, "CP-09-9caracteres")
        pg.fill("#descripcionReporte", "1234567890")
        with pg.expect_response(lambda r: "/reportes" in r.url and r.request.method == "POST") as info:
            pg.click("#btnEnviarReporte")
        pg.wait_for_function("() => /folio|Error|Revisa/.test(document.getElementById('msgReporte').textContent)")
        msg10 = pg.inner_text("#msgReporte"); r10 = info.value
        obt = f"9 caracteres: {'se envió' if envio9 else 'no se envió'}, aviso «{aviso9}». 10 caracteres: {r10.status}, «{msg10}»."
        registrar("CP-09", obt, (not envio9 or not valido9) and r10.status == 201 and "folio" in msg10, ev_a + "; " + captura(pg, "CP-09"))

        # CP-10 Contacto válido
        pg.goto(f"{BASE}/contacto.html", wait_until="networkidle")
        pg.fill("#nombreContacto", "Ciudadana QA"); pg.fill("#emailContacto", "ciudadana.qa@ejemplo.com")
        pg.fill("#mensajeContacto", "Prueba QA: ¿cada cuánto se actualizan los datos de bacheo?")
        with pg.expect_response(lambda r: "/api/contacto" in r.url) as info:
            pg.click("#btnEnviarContacto")
        pg.wait_for_timeout(800); msg = pg.inner_text("#msgContactoEstado")
        obt = f"API: {info.value.status}. Mensaje en pantalla: «{msg}». URL sin recargar: {pg.url}."
        anotar(pg, "CP-10\n" + obt)
        registrar("CP-10", obt, info.value.status == 201 and msg.strip() != "", captura(pg, "CP-10"))

        # CP-11 Contacto inválido
        pg.goto(f"{BASE}/contacto.html", wait_until="networkidle")
        enviados = []; pg.on("request", lambda rq: enviados.append(1) if "/api/contacto" in rq.url else None)
        pg.fill("#nombreContacto", "Al"); pg.fill("#emailContacto", "ciudadana.qa@"); pg.fill("#mensajeContacto", "123456789")
        pg.click("#btnEnviarContacto"); pg.wait_for_timeout(1500)
        avisos = {c: pg.eval_on_selector(c, "e => e.validationMessage") for c in ["#nombreContacto", "#emailContacto", "#mensajeContacto"]}
        enviados_1 = len(enviados)
        anotar(pg, f"CP-11 · paso 3 (los tres campos inválidos)\nEnviado: {'sí' if enviados_1 else 'no'}\nAvisos: {avisos}"); ev_a = captura(pg, "CP-11-paso3")
        # Paso 4: correo válido, nombre de 2 y mensaje de 9 caracteres
        pg.fill("#emailContacto", "ciudadana.qa@ejemplo.com")
        respuestas = []; pg.on("response", lambda r: respuestas.append(r.status) if "/api/contacto" in r.url else None)
        pg.click("#btnEnviarContacto"); pg.wait_for_timeout(2500)
        msg = pg.inner_text("#msgContactoEstado").strip()
        avisos4 = {c: pg.eval_on_selector(c, "e => e.validationMessage") for c in ["#nombreContacto", "#mensajeContacto"]}
        obt = (f"Paso 3: enviado al servidor: {'sí' if enviados_1 else 'no'}; avisos del navegador: nombre «{avisos['#nombreContacto']}», "
               f"correo «{avisos['#emailContacto']}», mensaje «{avisos['#mensajeContacto']}». "
               f"Paso 4 (correo válido, nombre de 2 y mensaje de 9): respuesta del servidor {respuestas or 'ninguna (no se envió)'}, "
               f"avisos del navegador {avisos4}, mensaje en pantalla «{msg}».")
        anotar(pg, "CP-11\n" + obt)
        no_enviado = (not respuestas) or respuestas == [422]
        avisado = bool(msg and "éxito" not in msg.lower()) or any(avisos4.values())
        registrar("CP-11", obt, enviados_1 == 0 and no_enviado and avisado, ev_a + "; " + captura(pg, "CP-11"))

        # CP-12 Sin sesión
        sin = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX"); ps_ = sin.new_page()
        ps_.goto(f"{BASE}/admin.html"); ps_.wait_for_timeout(2500)
        url_final = ps_.url; datos_panel = ps_.locator("#kpi-total").count() and ps_.is_visible("#kpi-total") and ps_.inner_text("#kpi-total").strip() not in ("", "0", "-", "--")
        anotar(ps_, f"CP-12 · admin.html sin sesión\nURL final: {url_final}"); ev_a = captura(ps_, "CP-12-panel")
        r = ps_.goto(f"{BASE}/api/admin/reportes")
        obt = f"admin.html sin sesión → termina en {url_final}; datos del panel visibles: {'sí' if datos_panel else 'no'}. /api/admin/reportes → {r.status} {r.text()}."
        anotar(ps_, "CP-12\n" + obt)
        registrar("CP-12", obt, "login" in url_final and not datos_panel and r.status == 401 and "No se encontró la sesión activa" in r.text(), ev_a + "; " + captura(ps_, "CP-12"))
        sin.close()

        # CP-13 Credenciales incorrectas
        msgs = []
        for usuario in [ADMIN, "no_existe_qa"]:
            codigo = iniciar_sesion(pg, usuario, "contrasena-equivocada"); pg.wait_for_timeout(800)
            msgs.append((usuario if usuario != ADMIN else "usuario real", codigo, pg.inner_text("#mensajeErrorLogin").strip(), pg.url))
        obt = "; ".join(f"{u}: {c}, «{m}»" for u, c, m, _ in msgs) + f". Sigue en {msgs[-1][3]}."
        anotar(pg, "CP-13\n" + obt)
        registrar("CP-13", obt, all(c == 401 and m == "Usuario o contraseña incorrectos" for _, c, m, _ in msgs) and msgs[0][2] == msgs[1][2], captura(pg, "CP-13"))

        # CP-14 Login de administrador
        admin = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX", accept_downloads=True); pa = admin.new_page()
        pa.on("dialog", lambda d: d.accept())
        codigo = iniciar_sesion(pa, ADMIN, ADMIN_PASS)
        pa.wait_for_url("**/admin.html", timeout=15000); pa.wait_for_timeout(2000)
        kpi = pa.inner_text("#kpi-total")
        obt = f"Login → {codigo}. Panel en {pa.url.split('/')[-1]}, pestaña Resumen, total publicados «{kpi}»."
        anotar(pa, "CP-14\n" + obt)
        registrar("CP-14", obt, codigo == 200 and "admin.html" in pa.url and kpi.strip().isdigit(), captura(pa, "CP-14"))

        # CP-15 Buzón
        abrir_pestana(pa, "tab-mensajes")
        fila = pa.locator("#tablaCuerpoMensajes tr", has_text="Ciudadana QA").first
        visto = fila.count() > 0 and "ciudadana.qa@ejemplo.com" in fila.inner_text() and "bacheo" in fila.inner_text()
        if visto: fila.scroll_into_view_if_needed()
        obt = f"Fila en el buzón: «{fila.inner_text().replace(chr(10), ' | ')[:200]}»." if fila.count() else "No aparece el mensaje de Ciudadana QA."
        anotar(pa, "CP-15\n" + obt)
        registrar("CP-15", obt, visto, captura(pa, "CP-15"))

        # CP-16 Transiciones del reporte
        abrir_pestana(pa, "tab-reportes")
        pa.select_option("#filtroEstadoReporte", "")  # «Todos»: con el filtro «Abiertos» el reporte sale de la lista al avanzar
        pa.wait_for_timeout(1200)
        folio = estado.get("folio")
        def fila_reporte():
            return pa.locator("#tablaCuerpoReportes tr").filter(has=pa.locator("td:first-child", has_text=re.compile(rf"^#{folio}$"))).first
        pasos = []
        for boton, esperado_txt in [("Revisar", "En revisión"), ("Resolver", "Resuelto")]:
            fila_reporte().get_by_role("button", name=boton).click(); pa.wait_for_timeout(1500)
            pasos.append(f"«{boton}» → {fila_reporte().locator('.estado-reporte').inner_text()}")
        botones = fila_reporte().locator("button[data-estado]").count()
        r = api(pa, "PATCH", f"/api/admin/reportes/{folio}", {"estado": "abierto"})
        obt = f"Reporte #{folio}: {'; '.join(pasos)}; botones de estado restantes: {botones}. PATCH a «abierto» → {r['status']} {json.dumps(r['cuerpo'], ensure_ascii=False)}."
        fila_reporte().scroll_into_view_if_needed(); anotar(pa, "CP-16\n" + obt)
        registrar("CP-16", obt, pasos == ["«Revisar» → En revisión", "«Resolver» → Resuelto"] and botones == 0 and r["status"] == 409, captura(pa, "CP-16"))

        # CP-17 Alta de editor, duplicado y auto-baja
        # Precondición: editor_qa no existe. Si quedó de una ejecución anterior, se da de baja desde la API del panel
        previos = api(pa, "GET", "/api/admin/usuarios")["cuerpo"]
        previos = previos if isinstance(previos, list) else previos.get("usuarios", [])
        for u in previos:
            if u["username"] == EDITOR:
                baja = api(pa, "DELETE", "/api/admin/usuarios/" + str(u["id"]))
                print(f"   (precondición CP-17: se da de baja {EDITOR} de una ejecución anterior → {baja['status']})")
        abrir_pestana(pa, "tab-usuarios")
        def alta():
            pa.fill("#inputNuevoUsuario", EDITOR); pa.fill("#inputNuevoPassword", EDITOR_PASS); pa.select_option("#selectNuevoRol", "editor")
            with pa.expect_response(lambda r: "/api/admin/usuarios" in r.url and r.request.method == "POST") as info:
                pa.click("#formCrearUsuario button[type=submit]")
            pa.wait_for_timeout(1200)
            return info.value.status, pa.inner_text("#msgUsuarioEstado").strip()
        c1, m1 = alta()
        fila = pa.locator("#tablaCuerpoUsuarios tr", has_text=EDITOR).first
        rol = fila.inner_text() if fila.count() else ""
        c2, m2 = alta()
        usuarios = api(pa, "GET", "/api/admin/usuarios")["cuerpo"]
        lista_u = usuarios if isinstance(usuarios, list) else usuarios.get("usuarios", [])
        mi_id = next(u["id"] for u in lista_u if u["username"] == ADMIN)
        r = api(pa, "DELETE", f"/api/admin/usuarios/{mi_id}")
        obt = f"Alta editor_qa → {c1} «{m1}», en la tabla con rol {'EDITOR' if 'EDITOR' in rol else rol!r}. Alta repetida → {c2} «{m2}». Auto-baja del administrador → {r['status']} {json.dumps(r['cuerpo'], ensure_ascii=False)}."
        anotar(pa, "CP-17\n" + obt)
        registrar("CP-17", obt, c1 == 201 and "EDITOR" in rol and c2 == 409 and r["status"] == 400, captura(pa, "CP-17"))

        # CP-18 Publicar dataset
        abrir_pestana(pa, "tab-subir")
        contenido = csv_qa(); estado["csv"] = contenido
        def publicar(titulo, archivo, nombre, tipo="text/csv"):
            pa.fill("#inputTitulo", titulo)
            pa.fill("#inputDescripcion", "Ubicación de los pequeños parques vecinales habilitados en lotes baldíos.")
            pa.select_option("#selectDependencia", label="Dirección General de Obra Pública")
            pa.select_option("#inputCategoria", label="Infraestructura y Obras")
            pa.set_input_files("#inputArchivo", files=[{"name": nombre, "mimeType": tipo, "buffer": archivo}])
            with pa.expect_response(lambda r: "/api/admin/subir" in r.url, timeout=120000) as info:
                pa.click("#formSubirDataset button[type=submit]")
            pa.wait_for_timeout(1000)
            return info.value.status, info.value.json(), pa.inner_text("#mensajeEstado").strip()
        c, cuerpo, msg = publicar(TITULO_QA, contenido, "parques_bolsillo_qa.csv")
        estado["id_qa"] = cuerpo.get("id")
        anotar(pa, f"CP-18 · publicar\nRespuesta {c}: {msg}"); ev_a = captura(pa, "CP-18")
        abrir_pestana(pa, "tab-gestionar"); pa.fill("#inputBuscarAdmin", "Parques de bolsillo"); pa.wait_for_timeout(800)
        en_tabla = pa.locator("#tablaCuerpoDatasets tr", has_text=TITULO_QA).count() > 0
        pb = admin.new_page(); top5 = buscar(pb, CONSULTA_QA)[:5]
        anotar(pb, f"CP-18 · búsqueda «{CONSULTA_QA}»\nPrimeras 5: {top5}"); ev_b = captura(pb, "CP-18-busqueda"); pb.close()
        obt = f"Publicar → {c}, «{msg}». En Gestionar Catálogo: {'sí' if en_tabla else 'no'}. Búsqueda «{CONSULTA_QA}» → primeras 5: {top5}."
        registrar("CP-18", obt, c == 201 and en_tabla and TITULO_QA in top5, ev_a + "; " + ev_b)

        # CP-19 Mismo archivo otra vez
        abrir_pestana(pa, "tab-subir")
        c, cuerpo, msg = publicar(TITULO_QA + " copia", contenido, "parques_bolsillo_qa_copia.csv")
        obt = f"Publicar el mismo archivo → {c}, «{msg}»."
        anotar(pa, "CP-19\n" + obt)
        registrar("CP-19", obt, c == 409, captura(pa, "CP-19"))

        # CP-20 Binario renombrado a .csv
        png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
               b"\x00\x00\x00\x0bIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")
        c, cuerpo, msg = publicar("Imagen renombrada QA", png, "imagen_renombrada.csv")
        obt = f"Publicar un PNG renombrado a .csv → {c}, «{msg}»."
        anotar(pa, "CP-20\n" + obt)
        registrar("CP-20", obt, c == 400, captura(pa, "CP-20"))

        # CP-21 Cookie alterada
        alterada = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX")
        alterada.add_cookies([{"name": "access_token", "value": JWT_FALSO, "url": BASE}])
        pc = alterada.new_page(); pc.goto(f"{BASE}/admin.html"); pc.wait_for_timeout(2500)
        url_final = pc.url; anotar(pc, f"CP-21 · admin.html con la cookie alterada\nURL final: {url_final}"); ev_a = captura(pc, "CP-21-panel")
        r = pc.goto(f"{BASE}/api/auth/me")
        obt = f"admin.html con la cookie alterada → termina en {url_final}. /api/auth/me → {r.status} {r.text()}."
        anotar(pc, "CP-21\n" + obt)
        registrar("CP-21", obt, "login" in url_final and r.status == 401 and "Token expirado o inválido" in r.text(), ev_a + "; " + captura(pc, "CP-21"))
        alterada.close()

        # CP-22 Tabla de decisión del editor
        ed = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX"); pe = ed.new_page()
        codigo = iniciar_sesion(pe, EDITOR, EDITOR_PASS); pe.wait_for_url("**/admin.html", timeout=15000); pe.wait_for_timeout(2000)
        abrir_pestana(pe, "tab-reportes")
        borrar = pe.locator("#tablaCuerpoReportes .btn-borrar-reporte").count()
        atender = pe.locator("#tablaCuerpoReportes button[data-estado]").count()
        r_ds = api(pe, "DELETE", f"/api/admin/datasets/{estado['id_qa']}")
        r_us = api(pe, "GET", "/api/admin/usuarios")
        abrir_pestana(pe, "tab-subir"); publicar_ok = pe.is_visible("#formSubirDataset")
        abrir_pestana(pe, "tab-reportes")
        obt = (f"Login editor → {codigo}. Reportes: botones para atender {atender}, botones «Borrar» {borrar}. "
               f"DELETE dataset → {r_ds['status']} {json.dumps(r_ds['cuerpo'], ensure_ascii=False)}. "
               f"GET usuarios → {r_us['status']} {json.dumps(r_us['cuerpo'], ensure_ascii=False)}. Formulario de publicar disponible: {'sí' if publicar_ok else 'no'}.")
        anotar(pe, "CP-22\n" + obt)
        registrar("CP-22", obt, codigo == 200 and atender > 0 and borrar == 0 and r_ds["status"] == 403 and r_us["status"] == 403 and publicar_ok, captura(pe, "CP-22"))
        ed.close()

        # CP-23 Eliminar el dataset
        abrir_pestana(pa, "tab-gestionar"); pa.fill("#inputBuscarAdmin", "Parques de bolsillo"); pa.wait_for_timeout(800)
        with pa.expect_response(lambda r: "/api/admin/datasets/" in r.url and r.request.method == "DELETE") as info:
            pa.locator("#tablaCuerpoDatasets tr", has_text=TITULO_QA).first.locator(".btn-borrar-dataset").click()
        pa.wait_for_timeout(1500); pa.fill("#inputBuscarAdmin", "Parques de bolsillo"); pa.wait_for_timeout(800)
        sigue = pa.locator("#tablaCuerpoDatasets tr", has_text=TITULO_QA).count()
        anotar(pa, f"CP-23 · eliminar\nDELETE → {info.value.status}; filas con el dataset: {sigue}"); ev_a = captura(pa, "CP-23")
        pb = admin.new_page(); top = buscar(pb, CONSULTA_QA)
        anotar(pb, f"CP-23 · búsqueda «{CONSULTA_QA}» después de eliminar\nResultados: {top[:5] or 'ninguno (estado vacío)'}"); ev_b = captura(pb, "CP-23-busqueda"); pb.close()
        obt = f"DELETE → {info.value.status}. Filas con el dataset en Gestionar Catálogo: {sigue}. Búsqueda «{CONSULTA_QA}» → {top[:5] or 'sin resultados'}."
        registrar("CP-23", obt, info.value.status == 200 and sigue == 0 and TITULO_QA not in top, ev_a + "; " + ev_b)

        # CP-24 Bitácora
        abrir_pestana(pa, "tab-dashboard")
        ultimas = pa.inner_text("#listaAuditoria")
        with pa.expect_download() as d:
            pa.click("#btnExportarAuditoria")
        filas = list(csv.reader(io.StringIO(Path(d.value.path()).read_text(encoding="utf-8-sig"))))
        de_qa = [f for f in filas if any(TITULO_QA in c for c in f) and not any("copia" in c for c in f)]
        acciones = sorted({f[2] for f in de_qa}) if de_qa and len(de_qa[0]) > 2 else []
        obt = f"Encabezado del CSV: {filas[0] if filas else []}. Filas con «{TITULO_QA}»: {len(de_qa)} → {de_qa}. En «Últimas Acciones»: {'sí' if TITULO_QA in ultimas else 'no'}."
        anotar(pa, "CP-24\n" + obt)
        registrar("CP-24", obt, len(de_qa) >= 2 and all(ADMIN in ",".join(f) for f in de_qa), captura(pa, "CP-24"))

        # CP-25 Cabeceras y documentación sin credenciales
        # Contexto limpio: si la página ya está en caché, Chromium no reporta Strict-Transport-Security al revalidar
        # por HTTP (el servidor sí la manda, también en el 304). Equivale a «Disable cache» en DevTools.
        limpio = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX"); pg = limpio.new_page()
        cab = {}
        for ruta in ["/", "/api/status"]:
            h = pg.goto(f"{BASE}{ruta}").headers
            cab[ruta] = {k: h.get(k) for k in ["content-security-policy", "x-frame-options", "x-content-type-options", "strict-transport-security",
                                                "permissions-policy", "cross-origin-opener-policy", "cross-origin-resource-policy", "server"]}
        espec = pg.request.get(f"{BASE}/openapi.json").text()
        credenciales = {"usuario administrador real": ADMIN in espec, "contraseña del administrador": ADMIN_PASS in espec, "contraseña de ejemplo anterior": "Admin_Leon_2026" in espec}
        pg.goto(f"{BASE}/docs", wait_until="networkidle"); pg.wait_for_timeout(1500)
        def bien(c):
            return ("frame-ancestors 'none'" in (c["content-security-policy"] or "") and c["x-frame-options"] == "DENY" and c["x-content-type-options"] == "nosniff"
                    and c["strict-transport-security"] and c["permissions-policy"] and c["cross-origin-opener-policy"] == "same-origin"
                    and c["cross-origin-resource-policy"] == "same-origin" and not any(ch.isdigit() for ch in (c["server"] or "")))
        resumen = "; ".join(f"{ruta}: Server «{c['server']}», X-Frame-Options {c['x-frame-options']}, nosniff {c['x-content-type-options']}, HSTS {'sí' if c['strict-transport-security'] else 'no'}, Permissions-Policy {'sí' if c['permissions-policy'] else 'no'}, COOP {c['cross-origin-opener-policy']}, CORP {c['cross-origin-resource-policy']}, frame-ancestors {'sí' if 'frame-ancestors' in (c['content-security-policy'] or '') else 'no'}" for ruta, c in cab.items())
        obt = f"{resumen}. En /openapi.json: " + ", ".join(f"{k} {'aparece' if v else 'no aparece'}" for k, v in credenciales.items()) + "."
        anotar(pg, "CP-25\n" + obt.replace("; ", "\n"))
        registrar("CP-25", obt, all(bien(c) for c in cab.values()) and not any(credenciales.values()), captura(pg, "CP-25"))
        limpio.close(); pg = anonimo.new_page()

        # CP-26 Límite de intentos de login
        print("   (esperando 61 s sin intentos de login para CP-26)"); time.sleep(61); marcas["login"] = []
        intento = nav.new_context(viewport={"width": 1366, "height": 900}, locale="es-MX"); pl = intento.new_page()
        pl.goto(f"{BASE}/login.html", wait_until="networkidle")
        vistos = []
        for i in range(6):
            pl.fill("#inputUsuario", "no_existe_qa"); pl.fill("#inputPassword", "contrasena-equivocada")
            with pl.expect_response(lambda r: "/api/login" in r.url) as info:
                pl.click("#formLogin button[type=submit]")
            pl.wait_for_timeout(700); vistos.append((info.value.status, pl.inner_text("#mensajeErrorLogin").strip()))
        obt = "; ".join(f"intento {i}: {c} «{m}»" for i, (c, m) in enumerate(vistos, 1)) + "."
        anotar(pl, "CP-26\n" + obt.replace("; ", "\n"))
        codigos_ok = [c for c, _ in vistos] == [401] * 5 + [429]
        aviso_distinto = vistos[5][1] != "Usuario o contraseña incorrectos" and vistos[5][1] != ""
        registrar("CP-26", obt, codigos_ok and aviso_distinto, captura(pl, "CP-26"),
                  nota="Códigos correctos" if codigos_ok else "")
        intento.close()

        # CP-27 Tiempo de respuesta
        print("   (esperando 61 s sin búsquedas para CP-27)"); time.sleep(61); marcas["busqueda"] = []
        gt = json.loads((RAIZ / "api/eval/ground_truth.json").read_text(encoding="utf-8"))
        consultas = [x["consulta"] for x in gt if x["id"] in (2, 9, 19, 33, 47, 5, 12, 25, 60, 88)]
        pg.goto(f"{BASE}/api/status")
        tiempos = pg.evaluate("""async qs => { const r = [];
            for (const q of qs) { const t0 = performance.now(); const resp = await fetch('/api/buscar?prompt=' + encodeURIComponent(q));
                await resp.json(); r.push([q, resp.status, Math.round(performance.now() - t0)]); } return r; }""", consultas)
        maximo = max(t for _, _, t in tiempos); prom = round(sum(t for _, _, t in tiempos) / len(tiempos))
        obt = f"10 búsquedas: códigos {sorted({c for _, c, _ in tiempos})}; tiempos (ms) {[t for _, _, t in tiempos]}; promedio {prom} ms; máximo {maximo} ms."
        anotar(pg, "CP-27\n" + "\n".join(f"{t:>5} ms  {c}  {q[:60]}" for q, c, t in tiempos) + f"\nPromedio {prom} ms · máximo {maximo} ms")
        registrar("CP-27", obt, all(c == 200 for _, c, _ in tiempos) and maximo < 1500, captura(pg, "CP-27"))

        # CP-28 Accesibilidad
        pg.goto(BASE, wait_until="networkidle")
        tam = lambda: pg.evaluate("() => parseFloat(getComputedStyle(document.documentElement).fontSize)")
        antes = tam(); pg.click("#btnAumentar"); pg.click("#btnAumentar"); pg.wait_for_timeout(400); despues = tam()
        anotar(pg, f"CP-28 · tamaño de letra\nAntes: {antes}px · después de 2 clics: {despues}px"); ev_a = captura(pg, "CP-28-letra")
        movil = nav.new_context(viewport={"width": 375, "height": 812}, locale="es-MX", is_mobile=True, has_touch=True); pm = movil.new_page()
        pm.goto(f"{BASE}/explorar_datos.html", wait_until="networkidle"); pm.wait_for_timeout(1000)
        anchos = pm.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        obt = f"Letra: {antes}px → {despues}px tras 2 clics en «Aumentar tamaño de fuente». A 375 px: ancho del contenido {anchos[0]} px, ventana {anchos[1]} px."
        registrar("CP-28", obt, despues > antes and anchos[0] <= anchos[1], ev_a + "; " + captura(pm, "CP-28"))
        movil.close()

        nav.close()

    salida = {"fecha": datetime.now().strftime("%d/%m/%Y"), "resultados": resultados}
    (CARPETA / "resultados_ejecucion.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{sum(r['propuesto'] == 'Aprobado' for r in resultados.values())} de {len(resultados)} coinciden con lo esperado.")


if __name__ == "__main__":
    main()
