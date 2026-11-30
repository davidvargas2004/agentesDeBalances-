"""CLI del juez (LLM-as-a-Judge) para los reportes narrativos de Laura y Juan.

Uso (Windows):
    python juez.py datos_ejemplo\\reportes\\reportes financista\\finalizacion_analisis_... .md
    python juez.py reporte.md --agente Laura --modelo gemma4:12b
    python juez.py reporte.md --sin-jurado          # solo verificación determinista
    python juez.py carpeta\\                          # evalúa todos los .md/.txt de la carpeta

Guarda el veredicto en `<carpeta del archivo>/veredictos/veredicto_<archivo>_<fecha>.md`
(o en `--salida`). Códigos de salida: 0 sin riesgo alto · 1 con riesgo alto o error de
datos en algún archivo · 2 error de uso.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from juez.modelos import ErrorJuez
from juez.reporte import guardar
from juez.servicio import EXTENSIONES_SOPORTADAS, evaluar_archivo

EXITO, RIESGO_O_ERROR, ERROR_USO = 0, 1, 2
log = logging.getLogger("juez")


def _archivos(ruta: Path) -> list[Path]:
    if ruta.is_dir():
        return sorted(
            f for f in ruta.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONES_SOPORTADAS
        )
    return [ruta]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Juez (LLM-as-a-Judge) de reportes de agentes")
    p.add_argument("ruta", help="Archivo .md/.txt o carpeta")
    p.add_argument("--agente", default="", help="Quién escribió el reporte (ej. Laura, Juan)")
    p.add_argument(
        "--modelo", default="", help="Modelo de Ollama para el jurado (por defecto gemma4:12b)"
    )
    p.add_argument(
        "--sin-jurado", action="store_true", help="Solo verificación determinista, sin Ollama"
    )
    p.add_argument("--salida", help="Carpeta donde guardar los veredictos")
    p.add_argument("-v", "--verbose", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if a.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    ruta = Path(a.ruta)
    if not ruta.exists():
        log.error("La ruta '%s' no existe.", ruta)
        return ERROR_USO
    archivos = _archivos(ruta)
    if not archivos:
        log.error("No hay archivos %s en '%s'.", "/".join(EXTENSIONES_SOPORTADAS), ruta)
        return ERROR_USO
    hubo_riesgo_o_error = False
    for archivo in archivos:
        try:
            v = evaluar_archivo(archivo, a.agente, a.modelo, con_jurado=not a.sin_jurado)
        except ErrorJuez as exc:
            log.error("[%s] %s", archivo.name, exc)
            hubo_riesgo_o_error = True
            continue
        dir_salida = Path(a.salida) if a.salida else archivo.parent / "veredictos"
        destino = guardar(dir_salida, v)
        estado = "OK" if v.aprobado() else "RIESGO ALTO"
        print(f"[{archivo.name}] {estado} · {len(v.hallazgos)} hallazgos -> {destino}")
        hubo_riesgo_o_error = hubo_riesgo_o_error or not v.aprobado()
    return RIESGO_O_ERROR if hubo_riesgo_o_error else EXITO


if __name__ == "__main__":
    sys.exit(main())
