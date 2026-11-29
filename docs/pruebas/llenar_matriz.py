"""Genera matriz_pruebas.xlsx a partir de la plantilla del Tema 10 y de casos.json.

Reemplaza todo el ejemplo de LabPresta (plan, casos, trazabilidad y defectos) y conserva las fórmulas de las hojas
Trazabilidad y Métricas y las listas desplegables de la plantilla. Edita casos.json, no el Excel.

Uso: python docs/pruebas/llenar_matriz.py [ruta de la plantilla]
"""
import json
import sys
from pathlib import Path

import openpyxl

CARPETA = Path(__file__).resolve().parent
PLANTILLA = Path(sys.argv[1]) if len(sys.argv) > 1 else CARPETA.parents[1] / "curso/plantillas/plantilla_matriz_pruebas.xlsx"
datos = json.loads((CARPETA / "casos.json").read_text(encoding="utf-8"))
wb = openpyxl.load_workbook(PLANTILLA)

# --- Plan de pruebas: columna C («Tu proyecto») ---
plan = wb["Plan de pruebas"]
for fila, texto in enumerate(datos["plan"], start=6):
    plan.cell(fila, 3).value = texto

# --- Matriz de casos (filas 6 a 35) ---
matriz = wb["Matriz de casos"]
matriz["A2"] = datos["subtitulo"]
matriz["A4"] = "Generada desde docs/pruebas/casos.json con llenar_matriz.py. Edita el JSON, no esta hoja."
columnas = ["id", "requisito", "modulo", "tipo", "tecnica", "prioridad", "titulo", "precondiciones", "datos", "pasos",
            "esperado", "obtenido", "estado", "automatizado", "evidencia", "defecto", "ejecuto", "fecha"]
assert len(datos["casos"]) <= 30, "La plantilla admite 30 casos (filas 6 a 35)"
for fila in range(6, 36):
    for col in range(1, 19):
        matriz.cell(fila, col).value = None
for fila, caso in enumerate(datos["casos"], start=6):
    for col, campo in enumerate(columnas, start=1):
        matriz.cell(fila, col).value = caso.get(campo) or None

# --- Trazabilidad (filas 6 a 29): las fórmulas de C a F se quedan ---
traza = wb["Trazabilidad"]
assert len(datos["requisitos"]) <= 24, "La plantilla admite 24 requisitos (filas 6 a 29)"
for fila in range(6, 30):
    traza.cell(fila, 1).value = None
    traza.cell(fila, 2).value = None
for fila, (clave, descripcion) in enumerate(datos["requisitos"], start=6):
    traza.cell(fila, 1).value = clave
    traza.cell(fila, 2).value = descripcion

# --- Defectos (filas 6 a 26) ---
defectos = wb["Defectos"]
campos_def = ["id", "caso", "titulo", "severidad", "prioridad", "pasos", "esperado", "obtenido", "estado", "reporto", "fecha", "evidencia"]
for fila in range(6, 27):
    for col in range(1, 13):
        defectos.cell(fila, col).value = None
for fila, d in enumerate(datos.get("defectos", []), start=6):
    for col, campo in enumerate(campos_def, start=1):
        defectos.cell(fila, col).value = d.get(campo) or None

# --- Métricas: solo la nota de abajo; todo lo demás son fórmulas de la plantilla ---
wb["Métricas"]["A28"] = datos["nota_metricas"]

salida = CARPETA / "matriz_pruebas.xlsx"
wb.save(salida)
print(f"{salida.name}: {len(datos['casos'])} casos, {len(datos['requisitos'])} requisitos, {len(datos.get('defectos', []))} defectos")
