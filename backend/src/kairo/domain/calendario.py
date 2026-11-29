"""Pagos y entradas esperadas, con repeticiones que se expanden en ocurrencias."""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from kairo.domain.dinero import Moneda, decimal_de
from kairo.domain.errores import DatoInvalido


class Repeticion(StrEnum):
    NO = "no"
    QUINCENAL = "quincenal"
    MENSUAL = "mensual"


def _dia_en_mes(anio: int, mes: int, dia: int) -> date:
    """La fecha con ese día, o el último día del mes si el mes es más corto."""
    ultimo = calendar.monthrange(anio, mes)[1]
    return date(anio, mes, min(dia, ultimo))


def _siguiente_mes(anio: int, mes: int) -> tuple[int, int]:
    return (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def _validar_basicos(nombre: str, monto: Decimal) -> None:
    if not nombre or not nombre.strip():
        raise DatoInvalido("Ponle un nombre.", accion="Escribe para qué es.")
    if monto <= 0:
        raise DatoInvalido("El monto debe ser mayor que cero.", accion="Revisa el monto.")


@dataclass
class Pago:
    """Lo que la empresa debe pagar."""

    nombre: str
    monto: Decimal
    moneda: Moneda
    fecha: date
    repeticion: Repeticion = Repeticion.NO
    id: str | None = None

    def __post_init__(self) -> None:
        self.monto = decimal_de(self.monto)
        self.moneda = Moneda(self.moneda)
        self.repeticion = Repeticion(self.repeticion)
        _validar_basicos(self.nombre, self.monto)

    def ocurrencias(self, desde: date, hasta: date) -> list[date]:
        """Fechas en que toca pagar dentro de `[desde, hasta]` (ambas incluidas).

        - `mensual`: el mismo día de cada mes (o el último si el mes es más corto).
        - `quincenal`: dos veces al mes, separadas 15 días: si el día es 15 o menos,
          ese día y el día + 15; si no, el día − 15 y ese día (15 y 30 → 15 y 28 en febrero).
        """
        if hasta < desde:
            return []
        if self.repeticion == Repeticion.NO:
            return [self.fecha] if desde <= self.fecha <= hasta else []

        if self.repeticion == Repeticion.MENSUAL:
            dias_del_mes = [self.fecha.day]
        else:
            d = self.fecha.day
            dias_del_mes = [d, d + 15] if d <= 15 else [d - 15, d]

        fechas: list[date] = []
        anio, mes = self.fecha.year, self.fecha.month
        while True:
            for dia in dias_del_mes:
                f = _dia_en_mes(anio, mes, dia)
                if f < self.fecha or f < desde:
                    continue
                if f > hasta:
                    return fechas
                fechas.append(f)
            anio, mes = _siguiente_mes(anio, mes)
            if date(anio, mes, 1) > hasta:
                return fechas


@dataclass
class Entrada:
    """Plata que se espera recibir."""

    nombre: str
    monto: Decimal
    moneda: Moneda
    fecha: date
    id: str | None = None

    def __post_init__(self) -> None:
        self.monto = decimal_de(self.monto)
        self.moneda = Moneda(self.moneda)
        _validar_basicos(self.nombre, self.monto)


@dataclass(frozen=True)
class Ocurrencia:
    """Un pago concreto en una fecha (ya expandida la repetición)."""

    pago_id: str | None
    nombre: str
    monto: Decimal
    moneda: Moneda
    fecha: date
    datos: dict = field(default_factory=dict, compare=False)
    repeticion: Repeticion = Repeticion.NO


def expandir_pagos(pagos: list[Pago], desde: date, hasta: date) -> list[Ocurrencia]:
    """Todas las ocurrencias de los pagos en el rango, ordenadas por fecha."""
    ocurrencias = [
        Ocurrencia(p.id, p.nombre, p.monto, p.moneda, f, repeticion=p.repeticion)
        for p in pagos
        for f in p.ocurrencias(desde, hasta)
    ]
    return sorted(ocurrencias, key=lambda o: (o.fecha, o.nombre))
