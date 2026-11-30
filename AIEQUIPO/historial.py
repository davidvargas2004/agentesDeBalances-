"""CLI del historial del equipo de agentes (SQLite).

Ejemplos (Windows):
    python historial.py nueva-sesion "Revisión balance FTX"
    python historial.py mensaje 1 "Analiza el balance" --autor usuario
    python historial.py mensaje 1 "Cuadra pero hay hueco de 8.000" --agente "Analista Financiero"
    python historial.py adjuntar 2 datos_ejemplo\\balance_plano\\balance_contable.csv
    python historial.py dato 1 hueco_usd_mm -8000 --agente Finanzas --fuente balance_ajustado.csv
    python historial.py importar datos_ejemplo\\reportes 1 --agente "Analista Financiero"
    python historial.py ver 1                 # transcripción en pantalla
    python historial.py exportar 1            # transcripción a .md
    python historial.py buscar "hueco balance"
    python historial.py extraer 3 restaurados\\
    python historial.py sesiones | archivos | agentes | estado

Códigos de salida: 0 éxito · 1 error de datos · 2 error de uso.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from historial import ErrorHistorial, Historial

RUTA_DB = Path(__file__).resolve().parent / "historial.db"
EXITO, ERROR_DATOS, ERROR_USO = 0, 1, 2
log = logging.getLogger("historial")


def _valor(texto: str) -> Any:
    """Interpreta el valor como JSON si se puede (números, listas); si no, texto."""
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return texto


def cmd_nueva_sesion(h: Historial, a: argparse.Namespace) -> None:
    print(f"Sesión creada: {h.crear_sesion(a.titulo, a.notas)}")


def cmd_cerrar(h: Historial, a: argparse.Namespace) -> None:
    h.cerrar_sesion(a.sesion)
    print(f"Sesión {a.sesion} cerrada.")


def cmd_mensaje(h: Historial, a: argparse.Namespace) -> None:
    contenido = Path(a.desde_archivo).read_text(encoding="utf-8") if a.desde_archivo else a.texto
    if not contenido:
        raise ErrorHistorial("Indique el texto o --desde-archivo.")
    mid = h.agregar_mensaje(a.sesion, contenido, agente=a.agente, autor=a.autor)
    for adjunto in a.adjunto or []:
        h.adjuntar(mid, adjunto)
    print(f"Mensaje guardado: {mid}")


def cmd_adjuntar(h: Historial, a: argparse.Namespace) -> None:
    for ruta in a.archivos:
        print(f"{ruta} -> archivo {h.adjuntar(a.mensaje, ruta)}")


def cmd_dato(h: Historial, a: argparse.Namespace) -> None:
    did = h.guardar_dato(a.clave, _valor(a.valor), a.sesion, a.agente, a.etiqueta, a.fuente)
    print(f"Dato guardado: {did}")


def cmd_importar(h: Historial, a: argparse.Namespace) -> None:
    creados = h.importar_carpeta(a.carpeta, a.sesion, a.agente)
    print(f"{len(creados)} archivos importados en la sesión {a.sesion}.")


def cmd_ver(h: Historial, a: argparse.Namespace) -> None:
    print(h.exportar_markdown(a.sesion))


def cmd_exportar(h: Historial, a: argparse.Namespace) -> None:
    destino = Path(a.salida or f"sesion_{a.sesion}.md")
    n = 2
    base = destino
    while destino.exists():
        destino = base.with_name(f"{base.stem}_v{n}{base.suffix}")
        n += 1
    destino.write_text(h.exportar_markdown(a.sesion), encoding="utf-8")
    print(f"Exportado: {destino}")


def cmd_buscar(h: Historial, a: argparse.Namespace) -> None:
    resultados = h.buscar(a.texto)
    for m in resultados:
        quien = m.agente or m.autor
        resumen = " ".join(m.contenido.split())[:120]
        print(f"[sesión {m.sesion_id} · msg {m.id}] {quien}: {resumen}")
    print(f"{len(resultados)} resultado(s).")


def cmd_extraer(h: Historial, a: argparse.Namespace) -> None:
    print(f"Restaurado: {h.extraer(a.archivo, a.carpeta)}")


def cmd_sesiones(h: Historial, _: argparse.Namespace) -> None:
    for s in h.sesiones():
        estado = "cerrada" if s.cerrada_en else "abierta"
        print(f"{s.id:>4} | {s.creada_en} | {estado:<7} | {s.mensajes:>4} msgs | {s.titulo}")


def cmd_archivos(h: Historial, _: argparse.Namespace) -> None:
    for f in h.archivos():
        print(f"{f.id:>4} | {f.tamano:>10,} B | {f.sha256[:12]} | {f.nombre}")


def cmd_agentes(h: Historial, a: argparse.Namespace) -> None:
    if a.nuevo:
        h.registrar_agente(a.nuevo, a.rol)
    print("\n".join(h.agentes()))


def cmd_estado(h: Historial, _: argparse.Namespace) -> None:
    print(f"Base: {h.ruta}")
    for clave, valor in h.estadisticas().items():
        print(f"- {clave}: {valor:,}")


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Historial del equipo de agentes (SQLite)")
    p.add_argument("--db", default=str(RUTA_DB), help="Ruta de la base (por defecto historial.db)")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="comando", required=True)

    def nuevo(nombre: str, fn: Callable[[Historial, argparse.Namespace], None]) -> Any:
        sp = sub.add_parser(nombre)
        sp.set_defaults(fn=fn)
        return sp

    sp = nuevo("nueva-sesion", cmd_nueva_sesion)
    sp.add_argument("titulo")
    sp.add_argument("--notas", default="")
    nuevo("cerrar", cmd_cerrar).add_argument("sesion", type=int)
    sp = nuevo("mensaje", cmd_mensaje)
    sp.add_argument("sesion", type=int)
    sp.add_argument("texto", nargs="?", default="")
    sp.add_argument("--agente")
    sp.add_argument("--autor", choices=["usuario", "agente", "sistema"])
    sp.add_argument("--desde-archivo", help="Toma el texto de un archivo .md/.txt")
    sp.add_argument("--adjunto", action="append", help="Archivo a adjuntar (repetible)")
    sp = nuevo("adjuntar", cmd_adjuntar)
    sp.add_argument("mensaje", type=int)
    sp.add_argument("archivos", nargs="+")
    sp = nuevo("dato", cmd_dato)
    sp.add_argument("sesion", type=int)
    sp.add_argument("clave")
    sp.add_argument("valor", help="Número, texto o JSON")
    sp.add_argument("--agente")
    sp.add_argument(
        "--etiqueta",
        default="Dato confirmado",
        choices=["Dato confirmado", "Estimación", "Supuesto"],
    )
    sp.add_argument("--fuente", default="")
    sp = nuevo("importar", cmd_importar)
    sp.add_argument("carpeta")
    sp.add_argument("sesion", type=int)
    sp.add_argument("--agente")
    nuevo("ver", cmd_ver).add_argument("sesion", type=int)
    sp = nuevo("exportar", cmd_exportar)
    sp.add_argument("sesion", type=int)
    sp.add_argument("--salida")
    nuevo("buscar", cmd_buscar).add_argument("texto")
    sp = nuevo("extraer", cmd_extraer)
    sp.add_argument("archivo", type=int)
    sp.add_argument("carpeta")
    nuevo("sesiones", cmd_sesiones)
    nuevo("archivos", cmd_archivos)
    sp = nuevo("agentes", cmd_agentes)
    sp.add_argument("--nuevo", help="Registrar un agente nuevo")
    sp.add_argument("--rol", default="")
    nuevo("estado", cmd_estado)
    return p


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el CLI y devuelve el código de salida."""
    a = construir_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if a.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        with Historial(a.db) as h:
            a.fn(h, a)
    except ErrorHistorial as exc:
        log.error("%s", exc)
        return ERROR_DATOS
    except OSError as exc:
        log.error("Error de archivo: %s", exc)
        return ERROR_DATOS
    return EXITO


if __name__ == "__main__":
    sys.exit(main())
