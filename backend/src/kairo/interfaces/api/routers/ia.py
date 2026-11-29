"""IA conectable, «Pregúntale a Kairo» y cómo enlazar una IA externa al MCP de Kairo."""

from pathlib import Path

from fastapi import APIRouter, Request

import kairo
from kairo.application.puertos import Turno
from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api.dependencias import ContenedorDep
from kairo.interfaces.herramientas import NOMBRES

router = APIRouter(tags=["ia"])

CARPETA_BACKEND = Path(kairo.__file__).resolve().parents[2]
SIN_TOKEN = "<TOKEN_DE_KAIRO>"


def _estado(c) -> e.IAEstadoSalida:  # noqa: ANN001
    x = c.ia.estado()
    return e.IAEstadoSalida(
        proveedor=x.proveedor.value, conectado=x.conectado, modelo=x.modelo, disponible_local=x.disponible_local
    )


@router.get("/ia", response_model=e.IAEstadoSalida)
async def estado(c: ContenedorDep) -> e.IAEstadoSalida:
    return _estado(c)


@router.put("/ia", response_model=e.IAEstadoSalida)
async def conectar(datos: e.IAConectarEntrada, c: ContenedorDep) -> e.IAEstadoSalida:
    """Elige la IA. Con `claude_api` valida la key con una llamada mínima y la guarda cifrada (nunca se devuelve)."""
    await c.ia.conectar(datos.proveedor, datos.api_key)
    return _estado(c)


@router.delete("/ia", response_model=e.IAEstadoSalida)
async def desconectar(c: ContenedorDep) -> e.IAEstadoSalida:
    c.ia.desconectar()
    return _estado(c)


@router.post("/ia/preguntar", response_model=e.RespuestaIASalida)
async def preguntar(datos: e.PreguntaEntrada, c: ContenedorDep) -> e.RespuestaIASalida:
    """«Pregúntale a Kairo»: la IA responde con las herramientas de lectura y simulación de Kairo."""
    historial = [Turno(t.rol, t.texto) for t in datos.historial]
    respuesta = await c.ia.preguntar(datos.pregunta, historial)
    return e.RespuestaIASalida(
        respuesta=respuesta.texto,
        herramientas_usadas=respuesta.herramientas_usadas,
        proveedor=c.ia.asistente().proveedor.value,
    )


def _conexion(request: Request, c, token: str | None) -> e.McpConexionSalida:  # noqa: ANN001
    url = str(request.base_url).rstrip("/") + "/mcp"
    valor = token or SIN_TOKEN
    entorno = {k: v for k, v in c.config.entorno_mcp().items() if k in ("KAIRO_DB", "KAIRO_BELO")}
    return e.McpConexionSalida(
        url=url,
        token=token,
        token_configurado=c.ia.token_configurado(),
        herramientas=list(NOMBRES),
        config_http={
            "mcpServers": {"kairo": {"type": "http", "url": url, "headers": {"Authorization": f"Bearer {valor}"}}}
        },
        config_stdio={
            "mcpServers": {
                "kairo": {
                    "command": "uv",
                    "args": ["run", "--directory", str(CARPETA_BACKEND), "kairo-mcp"],
                    "env": entorno,
                }
            }
        },
        nota=(
            "Solo lectura y simulación: ninguna IA puede cotizar, aprobar ni confirmar movimientos desde aquí. "
            "El token se muestra una sola vez; si lo pierdes, genera otro (el anterior deja de servir). "
            "En producción el acceso sería con OAuth."
        ),
    )


@router.get("/mcp/conexion", response_model=e.McpConexionSalida)
async def conexion_mcp(request: Request, c: ContenedorDep) -> e.McpConexionSalida:
    """URL del MCP, herramientas y configuración lista para pegar (el token no se vuelve a mostrar)."""
    return _conexion(request, c, None)


@router.post("/mcp/token", response_model=e.McpConexionSalida)
async def generar_token(request: Request, c: ContenedorDep) -> e.McpConexionSalida:
    """Genera un token nuevo (invalida el anterior) y lo devuelve esta única vez dentro de la configuración."""
    return _conexion(request, c, c.ia.generar_token())
