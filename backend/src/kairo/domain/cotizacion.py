"""Cotizaciones USDT/COP y estadísticas sobre su serie (promedio móvil, pico, mínimo)."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

from kairo.domain.dinero import CIEN, decimal_de

Campo = Literal["compra", "venta"]


@dataclass(frozen=True)
class Cotizacion:
    """Tasa de compra y de venta de 1 USDT en pesos en un instante. No mueve plata.

    `venta` es la mejor vía para volver a pesos (retiro vía proveedor); `venta_directo`
    es la vía de retiro directo a banco, cuando se conoce.
    """

    instante: datetime
    compra: Decimal
    venta: Decimal
    venta_directo: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "compra", decimal_de(self.compra))
        object.__setattr__(self, "venta", decimal_de(self.venta))
        if self.venta_directo is not None:
            object.__setattr__(self, "venta_directo", decimal_de(self.venta_directo))

    def valor(self, campo: Campo) -> Decimal:
        return self.compra if campo == "compra" else self.venta

    @property
    def costo_ida_vuelta_pct(self) -> Decimal:
        """Lo que se pierde al comprar y vender de inmediato, en porcentaje."""
        return (1 - self.venta / self.compra) * CIEN


class Serie:
    """Serie de cotizaciones ordenada por instante, con búsquedas por tiempo."""

    def __init__(self, cotizaciones: Sequence[Cotizacion]) -> None:
        self.puntos: list[Cotizacion] = sorted(cotizaciones, key=lambda c: c.instante)
        self._instantes = [c.instante for c in self.puntos]

    def __len__(self) -> int:
        return len(self.puntos)

    def __getitem__(self, i: int) -> Cotizacion:
        return self.puntos[i]

    @property
    def ultima(self) -> Cotizacion | None:
        return self.puntos[-1] if self.puntos else None

    def indice_desde(self, instante: datetime) -> int:
        """Primer índice con instante >= `instante`."""
        return bisect_left(self._instantes, instante)

    def desde(self, instante: datetime) -> list[Cotizacion]:
        return self.puntos[self.indice_desde(instante) :]

    def ventana(self, hasta: datetime, duracion: timedelta) -> list[Cotizacion]:
        """Puntos con `hasta − duracion <= instante < hasta`."""
        return self.puntos[self.indice_desde(hasta - duracion) : self.indice_desde(hasta)]

    def cubre(self, hasta: datetime, duracion: timedelta) -> bool:
        """Hay historia suficiente para una ventana completa que termina en `hasta`."""
        return bool(self.puntos) and self.puntos[0].instante <= hasta - duracion

    def promedio(self, hasta: datetime, dias: int, campo: Campo = "compra") -> Decimal | None:
        """Promedio móvil de los `dias` anteriores a `hasta` (sin incluirlo).

        Devuelve `None` si la serie no cubre la ventana completa.
        """
        duracion = timedelta(days=dias)
        if not self.cubre(hasta, duracion):
            return None
        puntos = self.ventana(hasta, duracion)
        if not puntos:
            return None
        return sum((p.valor(campo) for p in puntos), Decimal(0)) / len(puntos)

    def maximo(self, hasta: datetime, dias: int, campo: Campo = "compra") -> Decimal | None:
        puntos = self.ventana(hasta, timedelta(days=dias))
        return max((p.valor(campo) for p in puntos), default=None)

    def anterior_a(self, instante: datetime) -> Cotizacion | None:
        """El último punto con instante <= `instante`."""
        i = bisect_left(self._instantes, instante)
        if i < len(self.puntos) and self._instantes[i] == instante:
            return self.puntos[i]
        return self.puntos[i - 1] if i > 0 else None


@dataclass(frozen=True)
class PuntoLinea:
    """Un valor calculado en un instante de la serie (promedio móvil, umbral de una regla)."""

    instante: datetime
    valor: Decimal | None


def muestrear(cotizaciones: Sequence[Cotizacion], intervalo: timedelta) -> list[Cotizacion]:
    """Como mucho un punto por `intervalo` (el último de cada tramo), para gráficas cortas.

    Los tramos se cuentan desde el primer punto; el último punto de la serie siempre queda.
    """
    puntos = sorted(cotizaciones, key=lambda c: c.instante)
    if not puntos:
        return []
    inicio = puntos[0].instante
    por_tramo: dict[int, Cotizacion] = {}
    for c in puntos:
        por_tramo[int((c.instante - inicio) / intervalo)] = c
    return list(por_tramo.values())


def promedios_moviles(
    serie: Serie, instantes: Sequence[datetime], dias: int, campo: Campo = "compra"
) -> list[Decimal | None]:
    """`Serie.promedio` en cada instante, con sumas acumuladas (sin recorrer cada ventana).

    Da exactamente lo mismo que `serie.promedio(instante, dias, campo)`.
    """
    acumulado = [Decimal(0)]
    for p in serie.puntos:
        acumulado.append(acumulado[-1] + p.valor(campo))
    duracion = timedelta(days=dias)
    resultado: list[Decimal | None] = []
    for instante in instantes:
        if not serie.cubre(instante, duracion):
            resultado.append(None)
            continue
        i, j = serie.indice_desde(instante - duracion), serie.indice_desde(instante)
        resultado.append((acumulado[j] - acumulado[i]) / (j - i) if j > i else None)
    return resultado


def pico(cotizaciones: Sequence[Cotizacion], campo: Campo = "compra") -> Cotizacion | None:
    """El punto más alto de la serie (el primero si hay empate)."""
    return max(cotizaciones, key=lambda c: c.valor(campo), default=None)


def minimo(cotizaciones: Sequence[Cotizacion], campo: Campo = "compra") -> Cotizacion | None:
    return min(cotizaciones, key=lambda c: c.valor(campo), default=None)
