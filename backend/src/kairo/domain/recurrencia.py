"""Pagos recurrentes detectados en el historial: salidas de monto parecido cada ~15 o ~30 días."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from statistics import median

from kairo.domain.calendario import Repeticion, _dia_en_mes, _siguiente_mes
from kairo.domain.dinero import Moneda

#: Días entre salidas que cuentan como cada repetición.
VENTANAS: dict[Repeticion, tuple[int, int]] = {
    Repeticion.QUINCENAL: (12, 18),
    Repeticion.MENSUAL: (26, 35),
}
#: Cuánto puede alejarse un monto de la mediana del grupo para contar como «parecido».
TOLERANCIA_MONTO = Decimal("0.10")
#: Diferencia máxima (sobre la mediana) para que la confianza sea alta.
TOLERANCIA_ALTA = Decimal("0.02")


class Confianza(StrEnum):
    ALTA = "alta"  # 3 o más veces, montos casi iguales y a ritmo constante
    MEDIA = "media"  # pocas veces o montos que varían


@dataclass(frozen=True)
class Salida:
    """Plata que salió de la cuenta (ya en positivo)."""

    nombre: str
    monto: Decimal
    moneda: Moneda
    fecha: date


@dataclass(frozen=True)
class PagoSugerido:
    nombre: str
    monto: Decimal
    moneda: Moneda
    repeticion: Repeticion
    fecha_proxima: date
    confianza: Confianza
    veces: int


def clave_nombre(nombre: str) -> str:
    """Agrupa descripciones que solo cambian en fechas, números o tildes («Nómina 15/10» = «nomina»)."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z]+", " ", sin_tildes).split())


def _repeticion(intervalos: list[int]) -> Repeticion | None:
    for repeticion, (minimo, maximo) in VENTANAS.items():
        if all(minimo <= i <= maximo for i in intervalos):
            return repeticion
    return None


def _dia_habitual(fechas: list[date], repeticion: Repeticion) -> int:
    """El día del mes en que suele caer (la primera quincena en los quincenales; 30 en vez de 28)."""
    dias = [f.day - 15 if repeticion == Repeticion.QUINCENAL and f.day > 15 else f.day for f in fechas]
    return max(sorted(set(dias), reverse=True), key=dias.count)


def proxima_fecha(dia: int, repeticion: Repeticion, desde: date) -> date:
    """La primera fecha ≥ `desde` con la misma regla de `Pago.ocurrencias`.

    Mensual: el día `dia` de cada mes. Quincenal: `dia` y `dia` + 15 (15 y 30 → 15 y 28 en febrero).
    Si el mes es más corto, el último día del mes.
    """
    anio, mes = desde.year, desde.month
    while True:
        dias = [dia] if repeticion == Repeticion.MENSUAL else [dia, dia + 15]
        for d in dias:
            fecha = _dia_en_mes(anio, mes, d)
            if fecha >= desde:
                return fecha
        anio, mes = _siguiente_mes(anio, mes)


def detectar_pagos_recurrentes(salidas: list[Salida], hoy: date) -> list[PagoSugerido]:
    """Salidas con el mismo nombre y moneda, monto parecido (±10 %) y ritmo de ~15 o ~30 días.

    Se necesitan al menos dos salidas y que la última no sea vieja (a lo sumo dos periodos atrás).
    El monto sugerido es el de la última salida; la próxima fecha, la siguiente desde hoy.
    Ordena por monto de mayor a menor.
    """
    grupos: dict[tuple[str, Moneda], list[Salida]] = {}
    for s in salidas:
        if s.monto > 0 and clave_nombre(s.nombre):
            grupos.setdefault((clave_nombre(s.nombre), s.moneda), []).append(s)

    sugeridos: list[PagoSugerido] = []
    for grupo in grupos.values():
        grupo.sort(key=lambda s: s.fecha)
        mediana = Decimal(median(s.monto for s in grupo))
        parecidas = [s for s in grupo if abs(s.monto - mediana) <= mediana * TOLERANCIA_MONTO]
        if len(parecidas) < 2:
            continue
        fechas = [s.fecha for s in parecidas]
        intervalos = [(b - a).days for a, b in zip(fechas, fechas[1:], strict=False)]
        repeticion = _repeticion(intervalos)
        if repeticion is None:
            continue
        if (hoy - fechas[-1]).days > 2 * VENTANAS[repeticion][1]:
            continue  # ya no se repite
        proxima = proxima_fecha(_dia_habitual(fechas, repeticion), repeticion, max(hoy, fechas[-1] + timedelta(days=1)))
        dispersion = max(abs(s.monto - mediana) for s in parecidas) / mediana
        confianza = Confianza.ALTA if len(parecidas) >= 3 and dispersion <= TOLERANCIA_ALTA else Confianza.MEDIA
        ultima = parecidas[-1]
        sugeridos.append(
            PagoSugerido(ultima.nombre, ultima.monto, ultima.moneda, repeticion, proxima, confianza, len(parecidas))
        )
    return sorted(sugeridos, key=lambda p: (-p.monto, p.nombre))


def ventana_historial(hoy: date, dias: int = 120) -> date:
    """Desde cuándo leer movimientos para detectar recurrencias (≈ 4 meses)."""
    return hoy - timedelta(days=dias)
