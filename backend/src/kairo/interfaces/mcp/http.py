"""Transporte streamable HTTP del MCP de Kairo, montado en la app FastAPI en `/mcp`.

Protección: token de acceso simple generado por Kairo (`POST /api/mcp/token`) o fijado con
`KAIRO_MCP_TOKEN`, enviado como `Authorization: Bearer <token>`. En producción esto sería OAuth 2.1
(el SDK trae `AuthSettings` + `TokenVerifier` para hacerlo como recurso protegido).
"""

from __future__ import annotations

import json
from collections.abc import Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPASGIApp
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send


def app_http(servidor: MCPServer) -> ASGIApp:
    """ASGI del transporte streamable HTTP (sin estado, respuestas JSON).

    La protección contra DNS rebinding se apaga porque una IA remota llega con su propio Host; la
    autenticación la da el token.
    """
    servidor.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return StreamableHTTPASGIApp(servidor.session_manager)


class ConToken:
    """Exige `Authorization: Bearer <token>` válido antes de dejar pasar al MCP."""

    def __init__(self, app: ASGIApp, valido: Callable[[str | None], bool]) -> None:
        self.app = app
        self.valido = valido

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        cabeceras = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        autorizacion = cabeceras.get("authorization", "")
        token = autorizacion[7:].strip() if autorizacion.lower().startswith("bearer ") else None
        if not self.valido(token):
            cuerpo = json.dumps(
                {
                    "error": {
                        "mensaje": "Falta el token de Kairo o no es válido.",
                        "se_movio_plata": False,
                        "accion": "Genera uno en Kairo → Enlaza tu IA y envíalo como Authorization: Bearer.",
                    }
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json; charset=utf-8"),
                        (b"www-authenticate", b'Bearer realm="kairo-mcp"'),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": cuerpo})
            return
        await self.app(scope, receive, send)
