"""Manejo de errores: siempre `{"error": {"mensaje", "se_movio_plata", "accion"}}`."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from kairo.application.errores import ErrorKairo
from kairo.domain.errores import ErrorDominio, TransicionInvalida

log = logging.getLogger(__name__)

CAMPOS = {
    "monto": "el monto",
    "moneda": "la moneda",
    "fecha": "la fecha",
    "nombre": "el nombre",
    "tipo": "el tipo",
    "texto": "el texto",
    "repeticion": "la repetición",
    "reserva": "la reserva",
    "frecuencia_minutos": "la frecuencia",
    "parametros": "los parámetros",
}


def respuesta_error(codigo: int, mensaje: str, accion: str | None = None, se_movio_plata: bool = False) -> JSONResponse:
    return JSONResponse(
        status_code=codigo,
        content={"error": {"mensaje": mensaje, "se_movio_plata": se_movio_plata, "accion": accion}},
    )


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorKairo)
    async def _kairo(_: Request, error: ErrorKairo) -> JSONResponse:
        return respuesta_error(error.codigo_http, error.mensaje, error.accion, error.se_movio_plata)

    @app.exception_handler(ErrorDominio)
    async def _dominio(_: Request, error: ErrorDominio) -> JSONResponse:
        codigo = 409 if isinstance(error, TransicionInvalida) else 422
        return respuesta_error(codigo, error.mensaje, error.accion)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, error: RequestValidationError) -> JSONResponse:
        campos = []
        for detalle in error.errors():
            ubicacion = [str(p) for p in detalle.get("loc", ()) if p not in ("body", "query", "path")]
            if ubicacion:
                campos.append(CAMPOS.get(ubicacion[-1], ubicacion[-1]))
        lista = ", ".join(dict.fromkeys(campos)) or "los datos"
        return respuesta_error(422, f"Revisa {lista}.", 'Los montos van como texto decimal, por ejemplo "9800000".')

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, error: StarletteHTTPException) -> JSONResponse:
        mensaje = "No encontramos lo que buscas." if error.status_code == 404 else str(error.detail)
        return respuesta_error(error.status_code, mensaje)

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, error: Exception) -> JSONResponse:
        log.exception("Error inesperado", exc_info=error)
        return respuesta_error(500, "Algo falló de nuestro lado. No se movió plata.", "Intenta de nuevo en un momento.")
