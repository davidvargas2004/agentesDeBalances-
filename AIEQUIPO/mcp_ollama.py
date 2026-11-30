"""Punto de entrada del servidor MCP de Ollama (lo lanza Claude Desktop por stdio).

Uso normal: lo arranca Claude a partir de su entrada en ``claude_desktop_config.json``; no se
ejecuta a mano. Para una prueba rápida desde la terminal (Windows), enviándole mensajes
JSON-RPC por la entrada estándar:

    echo {"jsonrpc":"2.0","id":1,"method":"tools/list"} | .venv\\Scripts\\python.exe mcp_ollama.py

Variables de entorno (bloque ``env`` del conector): ``OLLAMA_HOST`` (por defecto
http://127.0.0.1:11434), ``OLLAMA_MODELO_DEFECTO``, ``OLLAMA_TIMEOUT_GENERAR``,
``OLLAMA_TIMEOUT_LISTAR``.

Códigos de salida: 0 al cerrarse normalmente (Claude cierra la entrada).
"""

from __future__ import annotations

import logging
import sys

from mcp_ollama import config
from mcp_ollama.cliente import ClienteOllama
from mcp_ollama.servidor import servir

log = logging.getLogger("mcp_ollama")


def main() -> int:
    """Configura los flujos y atiende mensajes MCP hasta que se cierre la entrada."""
    # Los diagnósticos van a stderr: stdout es exclusivamente el canal JSON-RPC.
    logging.basicConfig(
        level=logging.INFO, stream=sys.stderr, format="%(levelname)s mcp_ollama: %(message)s"
    )
    # UTF-8 y saltos de línea sin traducir, para que el formato por líneas no se rompa en Windows.
    for flujo in (sys.stdin, sys.stdout):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    cliente = ClienteOllama(config.host_ollama(), config.timeout_generar(), config.timeout_listar())
    log.info("Servidor MCP de Ollama listo (%s).", config.host_ollama())
    servir(sys.stdin, sys.stdout, cliente)
    return 0


if __name__ == "__main__":
    sys.exit(main())
