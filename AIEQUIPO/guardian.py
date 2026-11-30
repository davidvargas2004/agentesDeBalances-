"""CLI del guardián: revisa archivos nuevos antes de dárselos a los agentes.

Uso (Windows):
    python guardian.py nuevo_balance.xlsx
    python guardian.py datos_ejemplo\\               # todos los archivos de la carpeta
    python guardian.py informe.pdf --sin-aptitud     # solo seguridad

Estados: ACEPTADO (sigue el flujo) · CUARENTENA (no está preparado o tiene algo que un humano
debe mirar) · RECHAZADO (riesgo de seguridad; el analizador no lo lee).
Códigos de salida: 0 todos aceptados · 1 alguno en cuarentena o rechazado · 2 error de uso.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from guardian.archivos import inspeccionar
from guardian.modelos import Estado

EXITO, REVISAR, ERROR_USO = 0, 1, 2
_ICONO = {Estado.ACEPTADO: "OK ", Estado.CUARENTENA: "CUARENTENA", Estado.RECHAZADO: "RECHAZADO"}
_IGNORAR = {"reportes", "veredictos", "__pycache__", ".venv"}


def _archivos(ruta: Path) -> list[Path]:
    if ruta.is_dir():
        return sorted(f for f in ruta.rglob("*") if f.is_file() and not (_IGNORAR & set(f.parts)))
    return [ruta]


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Guardián de archivos de AIEQUIPO")
    p.add_argument("ruta", help="Archivo o carpeta")
    p.add_argument("--sin-aptitud", action="store_true", help="Solo seguridad (más rápido)")
    a = p.parse_args(argv)
    ruta = Path(a.ruta)
    if not ruta.exists():
        print(f"Error: la ruta '{ruta}' no existe.", file=sys.stderr)
        return ERROR_USO
    archivos = _archivos(ruta)
    if not archivos:
        print(f"Error: no hay archivos en '{ruta}'.", file=sys.stderr)
        return ERROR_USO
    peor = EXITO
    for archivo in archivos:
        r = inspeccionar(archivo, con_aptitud=not a.sin_aptitud)
        print(f"[{_ICONO[r.estado]}] {archivo}")
        for h in r.hallazgos:
            donde = f" ({h.ubicacion})" if h.ubicacion else ""
            print(f"    {h.severidad.value.upper()}{donde}: {h.detalle}")
            if h.evidencia:
                print(f"      → {h.evidencia}")
        if r.estado is not Estado.ACEPTADO:
            peor = REVISAR
    return peor


if __name__ == "__main__":
    sys.exit(main())
