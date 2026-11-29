"""Ajustes del agente."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from kairo.domain.dinero import Moneda, decimal_de
from kairo.domain.errores import DatoInvalido


@dataclass
class Ajustes:
    frecuencia_minutos: int = 15  # cada cuánto cotiza y revisa las reglas
    reserva: Decimal = Decimal("17000000")  # si no hay regla `proteger_pagos` activa
    avisos: bool = True  # derivado: hay algún canal de avisos prendido (push o correo)
    horizonte_dias: int = 15  # días para el rendimiento que se deja de ganar
    avisos_push: bool | None = None  # None: toma el valor de `avisos`
    avisos_correo: bool | None = None
    moneda_reporte: Moneda = Moneda.COP

    def __post_init__(self) -> None:
        self.reserva = decimal_de(self.reserva)
        if self.avisos_push is None:
            self.avisos_push = bool(self.avisos)
        if self.avisos_correo is None:
            self.avisos_correo = bool(self.avisos)
        self.avisos = bool(self.avisos_push or self.avisos_correo)
        try:
            self.moneda_reporte = Moneda(self.moneda_reporte)
        except ValueError as error:
            raise DatoInvalido("La moneda de reporte debe ser COP o USD.") from error
        if self.moneda_reporte not in (Moneda.COP, Moneda.USD):
            raise DatoInvalido("La moneda de reporte debe ser COP o USD.")
        if not 1 <= int(self.frecuencia_minutos) <= 1440:
            raise DatoInvalido("La frecuencia debe estar entre 1 y 1.440 minutos.")
        if self.reserva < 0:
            raise DatoInvalido("La reserva no puede ser negativa.")
        if not 1 <= int(self.horizonte_dias) <= 365:
            raise DatoInvalido("El horizonte debe estar entre 1 y 365 días.")
