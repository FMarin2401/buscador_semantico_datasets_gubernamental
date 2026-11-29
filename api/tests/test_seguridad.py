# Pruebas de las correcciones de seguridad (docs/seguridad.md): cabeceras y CORS (SC-004), registro de eventos de
# seguridad (SC-005) y documentación pública sin credenciales (SC-006)

import logging
import os

import pytest

ORIGEN_PERMITIDO = os.getenv("ALLOWED_ORIGINS", "http://localhost:8000").split(",")[0]
DIRECTIVAS_SIN_HERENCIA = ["frame-ancestors 'none'", "form-action 'self'", "base-uri 'self'", "object-src 'none'"]


# --- SC-004: cabeceras de seguridad ---

@pytest.mark.parametrize("ruta", ["/api/status", "/docs"])
def test_cabeceras_de_aislamiento_y_permisos(sin_sesion, ruta):
    h = sin_sesion.get(ruta).headers
    assert h["Permissions-Policy"] == "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    assert h["Cross-Origin-Opener-Policy"] == "same-origin"
    assert h["Cross-Origin-Resource-Policy"] == "same-origin"
    assert h["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize("ruta", ["/api/status", "/docs"])
def test_csp_define_las_directivas_que_no_heredan_de_default_src(sin_sesion, ruta):
    csp = sin_sesion.get(ruta).headers["Content-Security-Policy"]
    for directiva in DIRECTIVAS_SIN_HERENCIA:
        assert directiva in csp


def test_csp_de_las_paginas_no_permite_scripts_en_linea(sin_sesion):
    csp = sin_sesion.get("/api/status").headers["Content-Security-Policy"]
    script_src = next(d for d in csp.split(";") if d.strip().startswith("script-src"))
    assert "'unsafe-inline'" not in script_src


# --- SC-004: CORS solo con los métodos y cabeceras que usa el frontend ---

def test_cors_permite_al_origen_configurado(sin_sesion):
    r = sin_sesion.options("/api/login", headers={
        "Origin": ORIGEN_PERMITIDO, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ORIGEN_PERMITIDO


def test_cors_rechaza_un_origen_ajeno(sin_sesion):
    r = sin_sesion.options("/api/login", headers={"Origin": "https://sitio-ajeno.example", "Access-Control-Request-Method": "POST"})
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


def test_cors_rechaza_cabeceras_que_el_frontend_no_usa(sin_sesion):
    r = sin_sesion.options("/api/login", headers={
        "Origin": ORIGEN_PERMITIDO, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "x-cabecera-inventada",
    })
    assert r.status_code == 400


def test_cors_rechaza_metodos_no_usados(sin_sesion):
    r = sin_sesion.options("/api/login", headers={"Origin": ORIGEN_PERMITIDO, "Access-Control-Request-Method": "TRACE"})
    assert r.status_code == 400


# --- SC-005: eventos de seguridad en el log (OWASP A09) ---

def eventos(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "seguridad"]


def test_login_fallido_queda_registrado_sin_la_contrasena(sin_sesion, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    r = sin_sesion.post("/api/login", json={"usuario": "intruso", "password": "Clave_Que_No_Debe_Aparecer"})
    assert r.status_code == 401
    mensajes = eventos(caplog)
    assert any("evento=login_fallido usuario=intruso" in m for m in mensajes)
    assert not any("Clave_Que_No_Debe_Aparecer" in m for m in mensajes)


def test_login_exitoso_queda_registrado(sin_sesion, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    sin_sesion.post("/api/login", json={"usuario": os.environ["ADMIN_USER"], "password": os.environ["ADMIN_PASSWORD"]})
    assert any(f"evento=login_exitoso usuario={os.environ['ADMIN_USER']}" in m for m in eventos(caplog))


def test_peticion_sin_sesion_da_401_y_queda_registrada(sin_sesion, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    assert sin_sesion.get("/api/admin/usuarios").status_code == 401
    assert any("evento=acceso_sin_sesion" in m and "ruta=/api/admin/usuarios" in m for m in eventos(caplog))


def test_token_alterado_da_401_y_queda_registrado(sin_sesion, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    sin_sesion.cookies.set("access_token", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhZG1pbiJ9.firma-falsa")
    assert sin_sesion.get("/api/admin/usuarios").status_code == 401
    assert any("evento=token_invalido" in m for m in eventos(caplog))
    # El token nunca se escribe en el log
    assert not any("firma-falsa" in m for m in eventos(caplog))


def test_editor_en_ruta_de_administrador_da_403_y_queda_registrado(como_editor, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    assert como_editor.get("/api/admin/usuarios").status_code == 403
    assert any("evento=acceso_denegado_rol usuario=editor_pruebas" in m for m in eventos(caplog))


def test_un_usuario_con_salto_de_linea_no_inventa_lineas_en_el_log(sin_sesion, caplog):
    caplog.set_level(logging.INFO, logger="seguridad")
    sin_sesion.post("/api/login", json={"usuario": "x\nevento=login_exitoso usuario=admin", "password": "incorrecta"})
    assert all("\n" not in m for m in eventos(caplog))


# --- SC-006: la documentación pública no muestra credenciales ---

def test_openapi_no_expone_usuario_ni_contrasena_de_ejemplo(sin_sesion):
    especificacion = sin_sesion.get("/openapi.json").text
    for credencial in ["admin_leon", "Admin_Leon_2026", os.environ["ADMIN_PASSWORD"]]:
        assert credencial not in especificacion
