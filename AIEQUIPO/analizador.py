"""Punto de entrada CLI del analizador de anomalías (ventas / balances).

Uso (Windows):
    python analizador.py datos_ejemplo\\
    python analizador.py archivo.xlsx --tipo balance

Códigos de salida: 0 éxito · 1 error de datos en algún archivo · 2 error de uso.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from analizador import analizar
from analizador.config import EXTENSIONES

EXITO, ERROR_DATOS, ERROR_USO = 0, 1, 2
log = logging.getLogger("analizador")


def listar_archivos(ruta: Path) -> list[Path]:
    """Archivos soportados de una carpeta (sin recorrer `reportes/`) o el archivo dado."""
    if ruta.is_dir():
        return [
            f for f in sorted(ruta.iterdir()) if f.is_file() and f.suffix.lower() in EXTENSIONES
        ]
    return [ruta]


def procesar_lote(archivos: list[Path], tipo: str) -> dict[str, list[str]]:
    """Procesa cada archivo aislado: un fallo no detiene el lote (13.3.1)."""
    estados: dict[str, list[str]] = {"ok": [], "advertencias": [], "error": []}
    for archivo in archivos:
        try:
            r = analizar(archivo, tipo)
        except Exception:  # noqa: BLE001 - último resguardo; se registra con traza
            log.exception("Fallo no controlado procesando %s", archivo.name)
            estados["error"].append(archivo.name)
            continue
        estados[_clasificar(r)].append(archivo.name)
        print(f"[{archivo.name}] {_linea(r)}\n   -> {r.get('salida', 'sin reporte')}")
    return estados


def _clasificar(r: dict) -> str:
    if r.get("error"):
        return "error"
    no_reconocidas = [x for x in r.get("resultados", []) if x.tipo == "no_reconocido"]
    return "advertencias" if no_reconocidas else "ok"


def _linea(r: dict) -> str:
    if r.get("error"):
        return f"ERROR: {r['error']}"
    partes = [f"{x.hoja or 'datos'}={x.tipo}({len(x.hallazgos)})" for x in r.get("resultados", [])]
    return "hallazgos por hoja: " + ", ".join(partes)


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el CLI y devuelve el código de salida."""
    p = argparse.ArgumentParser(description="Analizador de anomalías (ventas / balances)")
    p.add_argument("ruta", help="Archivo o carpeta")
    p.add_argument("--tipo", choices=["auto", "ventas", "balance"], default="auto")
    p.add_argument("-v", "--verbose", action="store_true", help="Log detallado")
    a = p.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if a.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    ruta = Path(a.ruta)
    if not ruta.exists():
        log.error("La ruta '%s' no existe.", ruta)
        return ERROR_USO
    archivos = listar_archivos(ruta)
    if not archivos:
        log.error("No hay archivos CSV/XLSX/XLS/JSON en '%s'.", ruta)
        return ERROR_USO
    estados = procesar_lote(archivos, a.tipo)
    print(
        f"\nResumen: OK={len(estados['ok'])} · con advertencias={len(estados['advertencias'])}"
        f" · con error={len(estados['error'])}"
    )
    return ERROR_DATOS if estados["error"] else EXITO


if __name__ == "__main__":
    sys.exit(main())
