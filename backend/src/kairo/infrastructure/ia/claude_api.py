"""Claude por API (SDK oficial `anthropic`) con la API key de la empresa.

- Modelo `claude-opus-5-5`, thinking adaptativo (se omite `thinking`: en este modelo siempre está activo).
- `effort`: `medium` para responder, `low` para interpretar y explicar.
- Interpretar usa structured outputs (`output_config.format`) y el dominio valida la regla.
- Responder usa el Tool Runner con las mismas funciones que expone el MCP de Kairo (solo lectura y simulación).
- Fallback de rechazo del servidor activado por defecto y revisión de `stop_reason` antes de usar el contenido.
"""

from __future__ import annotations

import logging
from typing import Any

import anthropic
from anthropic import beta_async_tool
from pydantic import ValidationError

from kairo.application.errores import DatosInvalidos, IANoDisponible
from kairo.application.puertos import Herramienta, Interpretacion, ProveedorIA, Respuesta, Turno
from kairo.infrastructure.ia.comun import (
    MODELO_CLAUDE,
    SISTEMA_EXPLICAR,
    SISTEMA_INTERPRETAR,
    SISTEMA_RESPONDER,
    ReglaIA,
    a_interpretacion,
    contexto_en_texto,
    esquema_regla,
)

log = logging.getLogger(__name__)

BETAS = ["server-side-fallback-2026-07-01"]
FALLBACKS = "default"
MAX_ITERACIONES = 8


def _traducir(error: Exception) -> Exception:
    """Errores tipados del SDK → errores para la persona (nunca se movió plata)."""
    match error:
        case anthropic.AuthenticationError():
            return DatosInvalidos("La API key de Claude no es válida.", accion="Revísala en Ajustes → Conecta tu IA.")
        case anthropic.PermissionDeniedError():
            return DatosInvalidos(
                "La API key no tiene permiso para usar este modelo.", accion="Revisa los permisos de la key."
            )
        case anthropic.NotFoundError():
            return IANoDisponible("Claude no encontró el modelo pedido.", accion="Intenta más tarde.")
        case anthropic.RateLimitError():
            return IANoDisponible("Claude está recibiendo demasiadas consultas.", accion="Intenta en un minuto.")
        case anthropic.BadRequestError():
            return IANoDisponible("Claude rechazó la consulta.", accion="Reformula la pregunta.")
        case anthropic.APIStatusError():
            return IANoDisponible("Claude no está disponible ahora.", accion="Intenta en un momento.")
        case anthropic.APIConnectionError():
            return IANoDisponible("No pudimos hablar con Claude.", accion="Revisa la conexión a internet.")
    return IANoDisponible("Claude no respondió.", accion="Intenta en un momento.")


def _texto(mensaje: Any) -> str:
    """Texto final del mensaje, revisando antes `stop_reason`."""
    if mensaje.stop_reason == "refusal":
        raise IANoDisponible("Claude no quiso responder esa consulta.", accion="Reformula la pregunta.")
    if mensaje.stop_reason == "max_tokens":
        raise IANoDisponible("La respuesta de Claude quedó cortada.", accion="Haz una pregunta más concreta.")
    return "".join(b.text for b in mensaje.content if b.type == "text").strip()


class AsistenteClaudeApi:
    """Implementación de `AsistenteIA` con el SDK de Anthropic."""

    proveedor = ProveedorIA.CLAUDE_API

    def __init__(self, api_key: str, cliente: Any | None = None, modelo: str = MODELO_CLAUDE) -> None:
        self.modelo = modelo
        self.cliente = cliente or anthropic.AsyncAnthropic(api_key=api_key, timeout=60.0, max_retries=2)

    async def interpretar_regla(self, texto: str) -> Interpretacion:
        try:
            mensaje = await self.cliente.beta.messages.create(
                model=self.modelo,
                max_tokens=2000,
                system=SISTEMA_INTERPRETAR,
                messages=[{"role": "user", "content": texto}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": esquema_regla()}},
                betas=BETAS,
                fallbacks=FALLBACKS,
            )
        except anthropic.APIError as error:
            raise _traducir(error) from error
        try:
            salida = ReglaIA.model_validate_json(_texto(mensaje))
        except ValidationError as error:
            raise IANoDisponible("Claude devolvió una regla ilegible.") from error
        return a_interpretacion(salida)

    async def explicar_propuesta(self, contexto: dict[str, str]) -> str:
        try:
            mensaje = await self.cliente.beta.messages.create(
                model=self.modelo,
                max_tokens=1000,
                system=SISTEMA_EXPLICAR,
                messages=[{"role": "user", "content": "Contexto de la propuesta:\n" + contexto_en_texto(contexto)}],
                output_config={"effort": "low"},
                betas=BETAS,
                fallbacks=FALLBACKS,
            )
        except anthropic.APIError as error:
            raise _traducir(error) from error
        return _texto(mensaje)

    async def responder(self, pregunta: str, historial: list[Turno], herramientas: list[Herramienta]) -> Respuesta:
        mensajes: list[dict[str, Any]] = [
            {"role": "user" if t.rol == "usuario" else "assistant", "content": t.texto} for t in historial[-10:]
        ]
        mensajes.append({"role": "user", "content": pregunta})
        usadas: list[str] = []
        final = None
        try:
            runner = self.cliente.beta.messages.tool_runner(
                model=self.modelo,
                max_tokens=8000,
                system=SISTEMA_RESPONDER,
                tools=[beta_async_tool(h) for h in herramientas],
                messages=mensajes,
                output_config={"effort": "medium"},
                betas=BETAS,
                fallbacks=FALLBACKS,
                max_iterations=MAX_ITERACIONES,
            )
            async for mensaje in runner:
                if mensaje.stop_reason == "refusal":
                    final = mensaje
                    break  # nunca se ejecutan las herramientas de un turno rechazado
                for bloque in mensaje.content:
                    if bloque.type == "tool_use" and bloque.name not in usadas:
                        usadas.append(bloque.name)
                final = mensaje
        except anthropic.APIError as error:
            raise _traducir(error) from error
        if final is None:
            raise IANoDisponible("Claude no respondió.")
        return Respuesta(_texto(final), usadas)


async def validar_api_key(api_key: str, cliente: Any | None = None) -> None:
    """Llamada mínima (leer el modelo) para comprobar la key antes de guardarla."""
    cliente = cliente or anthropic.AsyncAnthropic(api_key=api_key, timeout=15.0, max_retries=1)
    try:
        await cliente.models.retrieve(MODELO_CLAUDE)
    except anthropic.APIError as error:
        raise _traducir(error) from error
