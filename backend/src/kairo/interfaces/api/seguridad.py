"""Clave compartida para cuando la API no corre en la máquina de uno.

Kairo está pensado para correr en local: el backend en 127.0.0.1 y el frontend
en localhost. Ahí no hace falta login, y el CORS limitado a localhost alcanza.

Publicado, no alcanza: el CORS solo rige en navegadores y cualquier cliente lo
ignora. Y entre las rutas hay una que entrega un token del MCP de Kairo, con el
que se opera la cuenta de Belo conectada. Por eso, al definir `KAIRO_CLAVE`,
toda `/api` la exige.

Sin `KAIRO_CLAVE` nada cambia: en local se sigue trabajando sin credenciales.
"""

from __future__ import annotations

import hmac

from fastapi import HTTPException, Request


def clave_configurada(request: Request) -> str | None:
    contenedor = getattr(request.app.state, "contenedor", None)
    return getattr(getattr(contenedor, "config", None), "clave", None) or None


def _presentada(request: Request) -> str:
    cabecera = request.headers.get("X-Kairo-Clave")
    if cabecera:
        return cabecera.strip()
    autorizacion = request.headers.get("Authorization") or ""
    if autorizacion.lower().startswith("bearer "):
        return autorizacion[7:].strip()
    return ""


async def exigir_clave(request: Request) -> None:
    """Deja pasar si no hay clave configurada; si la hay, la exige."""
    esperada = clave_configurada(request)
    if not esperada:
        return
    # compare_digest para no filtrar la clave por el tiempo que tarda en fallar
    if not hmac.compare_digest(_presentada(request), esperada):
        raise HTTPException(
            status_code=401,
            detail="Esta instalación de Kairo pide una clave para operar.",
        )
