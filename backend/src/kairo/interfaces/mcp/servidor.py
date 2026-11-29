"""Servidor MCP de Kairo sobre el SDK `mcp` (MCPServer, antes FastMCP).

Registra las herramientas de `interfaces/herramientas.py` (las mismas que usa Claude por API).
No hay lógica nueva aquí: cada herramienta llama a un caso de uso existente.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from kairo.interfaces.herramientas import crear_herramientas

INSTRUCCIONES = (
    "Kairo es la tesorería multimoneda (COP/USD) de una empresa conectada a Belo. Estas herramientas solo leen "
    "y simulan: no cotizan, no aprueban, no confirman ni guardan nada. Las cifras salen del código de Kairo; "
    "cítalas tal cual (los montos vienen como cadenas decimales). Mover plata o guardar reglas lo hace la "
    "persona en la app de Kairo, y la confirmación final siempre es en Belo."
)

SOLO_LECTURA = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


def crear_servidor_mcp(obtener_contenedor: Callable[[], Any]) -> MCPServer:
    """MCPServer con las herramientas de Kairo sobre el contenedor que devuelve `obtener_contenedor()`."""
    servidor = MCPServer(name="kairo", title="Kairo", instructions=INSTRUCCIONES, version="0.1.0", log_level="WARNING")
    for herramienta in crear_herramientas(obtener_contenedor):
        servidor.add_tool(herramienta, annotations=SOLO_LECTURA, structured_output=False)
    return servidor


async def _correr_stdio() -> None:
    from kairo.composicion import construir

    contenedor = construir()
    try:
        await contenedor.arrancar()
        await crear_servidor_mcp(lambda: contenedor).run_stdio_async()
    finally:
        contenedor.cerrar()


def main() -> None:
    """Entry point `kairo-mcp`: el MCP de Kairo por stdio (los logs van a stderr, nunca a stdout)."""
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    asyncio.run(_correr_stdio())
