"""Aplicación FastAPI de Kairo (prefijo `/api`, CORS para el frontend en localhost:5173)."""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.routing import Route

from kairo.composicion import Contenedor, construir
from kairo.interfaces.api.errores import registrar_manejadores
from kairo.interfaces.api.routers import conexion, entradas, ia, otros, pagos, propuestas, reglas, tablero
from kairo.interfaces.api.seguridad import exigir_clave
from kairo.interfaces.mcp.http import ConToken, app_http
from kairo.interfaces.mcp.servidor import crear_servidor_mcp
from kairo.interfaces.vigilante import Vigilante

ORIGENES = ["http://localhost:5173", "http://127.0.0.1:5173"]
# Publicado, el frontend vive en otro dominio: KAIRO_ORIGENES los agrega.
# El CORS no es una defensa — solo rige en navegadores —; la defensa es KAIRO_CLAVE.
ORIGENES += [o.strip() for o in os.environ.get("KAIRO_ORIGENES", "").split(",") if o.strip()]


def crear_app(contenedor: Contenedor | None = None, vigilar: bool | None = None) -> FastAPI:
    """Crea la app. Sin contenedor, lo arma desde las variables de entorno al arrancar.

    El MCP de Kairo (streamable HTTP) queda en `/mcp`, protegido con el token de Kairo.
    """
    servidor_mcp = crear_servidor_mcp(lambda: app.state.contenedor)
    asgi_mcp = app_http(servidor_mcp)

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        propio = contenedor is None
        c = contenedor or construir()
        await c.arrancar()
        app.state.contenedor = c
        vigilante = None
        if vigilar if vigilar is not None else c.config.vigilar:
            vigilante = Vigilante(c.vigilancia, c.deps.ajustes)
            vigilante.iniciar()
        try:
            async with servidor_mcp.session_manager.run():
                yield
        finally:
            if vigilante:
                await vigilante.detener()
            if propio:
                c.cerrar()

    app = FastAPI(
        title="Kairo",
        description="Tesorería multimoneda conectada a Belo. El agente propone; tú apruebas.",
        version="0.1.0",
        lifespan=ciclo_de_vida,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ORIGENES,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    registrar_manejadores(app)
    for modulo in (tablero, conexion, pagos, entradas, reglas, propuestas, otros, ia):
        app.include_router(modulo.router, prefix="/api", dependencies=[Depends(exigir_clave)])
    protegido = ConToken(asgi_mcp, lambda token: app.state.contenedor.ia.token_valido(token))
    app.router.routes.append(Route("/mcp", endpoint=protegido, methods=["GET", "POST", "DELETE"]))
    app.router.routes.append(Route("/mcp/", endpoint=protegido, methods=["GET", "POST", "DELETE"]))
    return app


logging.basicConfig(level=logging.INFO)
app = crear_app()
