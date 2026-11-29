"""Errores de aplicación con el formato que la API devuelve a la persona."""

from __future__ import annotations


class ErrorKairo(Exception):
    """Error para la persona: mensaje en español, si se movió plata y qué hacer."""

    codigo_http = 400

    def __init__(self, mensaje: str, accion: str | None = None, se_movio_plata: bool = False) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.accion = accion
        self.se_movio_plata = se_movio_plata


class NoEncontrado(ErrorKairo):
    codigo_http = 404


class DatosInvalidos(ErrorKairo):
    codigo_http = 422


class Conflicto(ErrorKairo):
    codigo_http = 409


class BeloNoDisponible(ErrorKairo):
    """Belo no respondió o rechazó la operación."""

    codigo_http = 502


class AutorizacionInvalida(ErrorKairo):
    """La vuelta de Belo no se pudo validar (state desconocido o vencido, código rechazado)."""

    codigo_http = 400


class IANoDisponible(ErrorKairo):
    """La IA conectada no respondió o no está instalada. No se movió plata."""

    codigo_http = 503
