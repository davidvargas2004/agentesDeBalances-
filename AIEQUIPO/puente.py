"""CLI del puente entre agentes (orquestador de subtareas sobre Qdrant).

Ejemplos (Windows, desde la carpeta AIEQUIPO):
    python puente.py decidir respuesta_david.md                   # plan [PLAN] de David (CEO)
    python puente.py plan puente\\planes\\revision_balance.json     # crea objetivo y asigna
    python puente.py estado                                        # árbol con estados
    python puente.py bandeja Laura --salida bandeja_laura.md       # paquete para su chat
    python puente.py importar Laura respuesta_laura.md              # lee sus bloques [PUENTE]
    python puente.py iniciar Laura A
    python puente.py enviar Laura Juan "¿Aceptas tolerancia 0,01?" --subtarea A --tipo pregunta
    python puente.py entregar Laura A --desde-archivo resultado_A.md
    python puente.py devolver Juan A "Falta la fuente de la cifra de caja"
    python puente.py chat [--subtarea A]                           # conversación completa
    python puente.py buscar "descuadre de activos"                 # búsqueda por significado
    python puente.py bandeja David --salida bandeja_david.md       # tablero del CEO
    python puente.py objetivos | agentes
    python puente.py copiar-local                                  # base local → servidor

Sin --objetivo se usa el objetivo más reciente. Conexión: --url / QDRANT_URL (servidor),
--ruta / PUENTE_RUTA_LOCAL (local) o, sin nada, el servidor del equipo (127.0.0.1:6333) si
está encendido y, si no, la base local qdrant\\puente_db.
Códigos de salida: 0 éxito · 1 error de datos o conexión · 2 error de uso.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from puente import ErrorPuente, Puente, Tipo, abrir
from puente.almacen import Almacen
from puente.config import (
    AGENTES,
    DIRECTOR,
    RUTA_LOCAL_POR_DEFECTO,
    Conexion,
    conexion_desde_entorno,
)
from puente.embebido import EmbebedorPrueba
from puente.formato import (
    arbol,
    conversacion,
    leer_bloques,
    leer_plan,
    linea_mensaje,
    paquete_bandeja,
)
from puente.modelos import TIPOS_QUE_ESCRIBE_UN_AGENTE

EXITO, ERROR_DATOS, ERROR_USO = 0, 1, 2


def _texto(a: argparse.Namespace) -> str:
    if getattr(a, "desde_archivo", None):
        return Path(a.desde_archivo).read_text(encoding="utf-8-sig")
    if getattr(a, "texto", None):
        return str(a.texto)
    raise ErrorPuente("Indique el texto o --desde-archivo.")


def _escribir(texto: str, salida: str | None) -> None:
    if salida:
        Path(salida).write_text(texto + "\n", encoding="utf-8")
        print(f"Guardado en {salida}")
    else:
        print(texto)


def cmd_plan(p: Puente, a: argparse.Namespace) -> None:
    datos = json.loads(Path(a.archivo).read_text(encoding="utf-8-sig"))
    plan = p.crear_plan(datos)
    print(f"Objetivo creado: {plan.id}\n")
    print(arbol(plan))


def cmd_decidir(p: Puente, a: argparse.Namespace) -> None:
    datos = leer_plan(Path(a.archivo).read_text(encoding="utf-8-sig"))
    plan = p.crear_plan(datos, de=DIRECTOR.clave)
    print(f"Objetivo creado por {DIRECTOR.nombre} ({DIRECTOR.rol}): {plan.id}\n")
    print(arbol(plan))
    responsables = sorted({AGENTES[s.responsable].nombre for s in plan.subtareas()})
    print(f"\nAsignaciones enviadas a: {', '.join(responsables)}.")


def cmd_estado(p: Puente, a: argparse.Namespace) -> None:
    print(arbol(p.cargar_plan(p.resolver_objetivo(a.objetivo))))


def cmd_objetivos(p: Puente, a: argparse.Namespace) -> None:
    filas = p.objetivos()
    for m in filas:
        print(
            f"{m['objetivo']}  {m.get('fecha', '')[:16].replace('T', ' ')}  {m.get('titulo', '')}"
        )
    if not filas:
        print("(sin objetivos)")


def cmd_agentes(p: Puente, a: argparse.Namespace) -> None:
    for ag in (DIRECTOR, *AGENTES.values()):
        print(f"{ag.nombre:<6} {ag.rol:<22} reglas: {ag.carpeta_reglas}")


def cmd_bandeja(p: Puente, a: argparse.Namespace) -> None:
    obj = p.resolver_objetivo(a.objetivo)
    _escribir(paquete_bandeja(p.bandeja(obj, a.agente, solo_nuevos=not a.todo)), a.salida)


def cmd_importar(p: Puente, a: argparse.Namespace) -> None:
    obj = p.resolver_objetivo(a.objetivo)
    bloques = leer_bloques(Path(a.archivo).read_text(encoding="utf-8-sig"))
    for hecho in p.importar(obj, a.agente, bloques):
        print(f"✔ {hecho}")


def cmd_enviar(p: Puente, a: argparse.Namespace) -> None:
    obj = p.resolver_objetivo(a.objetivo)
    m = p.enviar(obj, a.de, a.para, _texto(a), Tipo(a.tipo), a.subtarea or "")
    print("Enviado:\n" + linea_mensaje(m))


def cmd_iniciar(p: Puente, a: argparse.Namespace) -> None:
    s = p.iniciar(p.resolver_objetivo(a.objetivo), a.subtarea, a.agente)
    print(f"Subtarea {s.clave} en curso ({s.titulo}).")


def cmd_entregar(p: Puente, a: argparse.Namespace) -> None:
    liberadas = p.entregar(p.resolver_objetivo(a.objetivo), a.subtarea, a.agente, _texto(a))
    print(f"Subtarea {a.subtarea.upper()} entregada.")
    for s in liberadas:
        print(f"→ Desbloqueada {s.clave} ({s.titulo}); se avisó a {AGENTES[s.responsable].nombre}.")


def cmd_devolver(p: Puente, a: argparse.Namespace) -> None:
    s = p.devolver(p.resolver_objetivo(a.objetivo), a.subtarea, a.de, _texto(a))
    print(f"Subtarea {s.clave} devuelta a {AGENTES[s.responsable].nombre}.")


def cmd_chat(p: Puente, a: argparse.Namespace) -> None:
    obj = p.resolver_objetivo(a.objetivo)
    _escribir(conversacion(p.conversacion(obj, a.subtarea or "")), a.salida)


def cmd_buscar(p: Puente, a: argparse.Namespace) -> None:
    obj = "" if a.todos_los_objetivos else p.resolver_objetivo(a.objetivo)
    hallados = p.buscar(a.consulta, obj, a.de or "", a.limite)
    print("\n".join(linea_mensaje(m) for m in hallados) or "(sin resultados)")


def cmd_copiar_local(p: Puente, a: argparse.Namespace) -> None:
    """Copia los registros del puente de la base local al servidor (no borra el origen)."""
    destino = p.almacen.conexion
    if not destino.url:
        raise ErrorPuente(
            "El destino es una base local. Encienda el servidor con "
            "scripts\\qdrant\\INICIAR_QDRANT.bat (o use --url) y repita."
        )
    # Los vectores ya vienen calculados: el embebedor de prueba evita cargar el modelo.
    origen = Almacen(Conexion(ruta=a.desde, coleccion=destino.coleccion), EmbebedorPrueba())
    try:
        puntos = origen.exportar()
    finally:
        origen.cerrar()
    copiados = p.almacen.importar(puntos)
    print(f"Copiados {copiados} registros del puente de {a.desde} a {destino.describir()}.")
    print("La base local queda intacta como respaldo.")


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Puente entre agentes (Qdrant).", formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--url", help="Qdrant en servidor (o variable QDRANT_URL)")
    ap.add_argument("--ruta", help="carpeta de Qdrant local (por defecto qdrant\\puente_db)")
    ap.add_argument("--coleccion", help="colección (por defecto aiequipo)")
    ap.add_argument("--objetivo", help="id del objetivo (por defecto el más reciente)")
    sub = ap.add_subparsers(dest="comando", required=True)
    tipos = [t.value for t in TIPOS_QUE_ESCRIBE_UN_AGENTE]

    def comando(nombre: str, funcion: Callable[[Puente, argparse.Namespace], None], ayuda: str):
        s = sub.add_parser(nombre, help=ayuda)
        s.set_defaults(funcion=funcion)
        return s

    comando("plan", cmd_plan, "crea un objetivo desde un JSON").add_argument("archivo")
    s = comando("decidir", cmd_decidir, "crea el objetivo desde el bloque [PLAN] de David (CEO)")
    s.add_argument("archivo")
    comando("estado", cmd_estado, "árbol del objetivo con estados")
    comando("objetivos", cmd_objetivos, "lista los objetivos")
    comando("agentes", cmd_agentes, "lista los agentes")
    s = comando("bandeja", cmd_bandeja, "paquete de contexto para el chat de un agente")
    s.add_argument("agente")
    s.add_argument("--todo", action="store_true", help="incluye mensajes ya leídos")
    s.add_argument("--salida", help="guarda el paquete en un .md")
    s = comando("importar", cmd_importar, "lee los bloques [PUENTE] de la respuesta de un agente")
    s.add_argument("agente")
    s.add_argument("archivo")
    s = comando("enviar", cmd_enviar, "mensaje de un agente a otro (o a 'todos')")
    s.add_argument("de")
    s.add_argument("para")
    s.add_argument("texto", nargs="?")
    s.add_argument("--desde-archivo")
    s.add_argument("--subtarea")
    s.add_argument("--tipo", choices=tipos, default="mensaje")
    s = comando("iniciar", cmd_iniciar, "el responsable empieza una subtarea")
    s.add_argument("agente")
    s.add_argument("subtarea")
    s = comando("entregar", cmd_entregar, "entrega el resultado de una subtarea")
    s.add_argument("agente")
    s.add_argument("subtarea")
    s.add_argument("texto", nargs="?")
    s.add_argument("--desde-archivo")
    s = comando("devolver", cmd_devolver, "devuelve una entrega para corregir")
    s.add_argument("de")
    s.add_argument("subtarea")
    s.add_argument("texto", nargs="?")
    s.add_argument("--desde-archivo")
    s = comando("chat", cmd_chat, "conversación completa del objetivo")
    s.add_argument("--subtarea")
    s.add_argument("--salida")
    s = comando("buscar", cmd_buscar, "busca mensajes por significado")
    s.add_argument("consulta")
    s.add_argument("--de")
    s.add_argument("--limite", type=int, default=6)
    s.add_argument("--todos-los-objetivos", action="store_true")
    s = comando("copiar-local", cmd_copiar_local, "copia la base local del puente al servidor")
    s.add_argument("--desde", default=str(RUTA_LOCAL_POR_DEFECTO), help="carpeta local de origen")
    return ap


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        conexion = conexion_desde_entorno(args.url, args.ruta, args.coleccion)
        with abrir(conexion) as p:
            args.funcion(p, args)
    except (ErrorPuente, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return ERROR_DATOS
    return EXITO


if __name__ == "__main__":
    sys.exit(main())
