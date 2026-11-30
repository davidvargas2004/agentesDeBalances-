"""Abre el visor web del historial (SQLite) en el navegador.

Uso (Windows):
    python visor.py                       # abre http://127.0.0.1:8000 con historial.db
    python visor.py --puerto 8080
    python visor.py --db otra_base.db --sin-navegador
    python visor.py --qdrant http://127.0.0.1:6333  # por defecto QDRANT_URL o ese valor
    python visor.py --sin-qdrant                    # sin nodos de Qdrant

Detener: Ctrl + C. Códigos de salida: 0 normal · 1 base inexistente · 2 puerto ocupado.
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import webbrowser
from pathlib import Path

from historial.nodos_qdrant import QdrantHTTP
from historial.servidor import crear_servidor

RAIZ = Path(__file__).resolve().parent
RUTA_DB = RAIZ / "historial.db"
log = logging.getLogger("visor")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Visor web del historial (solo lectura)")
    p.add_argument("--db", default=str(RUTA_DB))
    p.add_argument("--puerto", type=int, default=8000)
    p.add_argument("--sin-navegador", action="store_true", help="No abrir el navegador")
    p.add_argument("-v", "--verbose", action="store_true", help="Registrar cada petición")
    p.add_argument("--qdrant", help="URL del servidor Qdrant (por defecto QDRANT_URL o :6333)")
    p.add_argument("--sin-qdrant", action="store_true", help="No leer nodos de Qdrant")
    a = p.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if a.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        fuente = None if a.sin_qdrant else QdrantHTTP.desde_entorno(a.qdrant)
    except ValueError as exc:
        log.error("%s", exc)
        return 2
    try:
        servidor = crear_servidor(Path(a.db), a.puerto, raiz_equipo=RAIZ, fuente_qdrant=fuente)
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 1
    except OSError as exc:
        log.error("No se pudo usar el puerto %d (%s). Pruebe --puerto 8080.", a.puerto, exc)
        return 2
    url = f"http://127.0.0.1:{a.puerto}/"
    qdrant = "desactivado" if fuente is None else f"{fuente.url} ({fuente.coleccion})"
    print(f"Torre de Control en {url}\n  base: {a.db}\n  Qdrant: {qdrant}\nCtrl + C para detener.")
    if not a.sin_navegador:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nVisor detenido.")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
