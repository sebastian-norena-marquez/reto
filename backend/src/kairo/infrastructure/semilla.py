"""Datos de ejemplo del brief (Talleres Quimbaya SAS) para arrancar con la base vacía."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from kairo.application.casos_uso.contexto import Dependencias
from kairo.domain.calendario import Entrada, Pago, Repeticion
from kairo.domain.dinero import Moneda
from kairo.domain.reglas import Regla, TipoRegla


def _fecha_proxima(hoy: date, mes: int, dia: int) -> date:
    """La fecha (mes, día) en el año de `hoy`, o del siguiente si ya pasó hace rato."""
    candidata = date(hoy.year, mes, dia)
    return candidata if (candidata - hoy).days > -60 else date(hoy.year + 1, mes, dia)


def pagos_del_brief(hoy: date) -> list[Pago]:
    f = lambda mes, dia: _fecha_proxima(hoy, mes, dia)  # noqa: E731
    return [
        Pago("Arriendo bodega", Decimal("9800000"), Moneda.COP, f(12, 1), Repeticion.MENSUAL),
        Pago("Herrajes Dongguan (proveedor)", Decimal("8200"), Moneda.USD, f(12, 4)),
        Pago("Nómina quincena", Decimal("61300000"), Moneda.COP, f(12, 15)),
        Pago("Madera Risaralda (proveedor)", Decimal("27450000"), Moneda.COP, f(12, 20)),
        Pago("Nómina quincena + prima", Decimal("118900000"), Moneda.COP, f(12, 30)),
    ]


def entradas_del_brief(hoy: date) -> list[Entrada]:
    f = lambda mes, dia: _fecha_proxima(hoy, mes, dia)  # noqa: E731
    return [
        Entrada("Cobro distribuidor CDMX", Decimal("15000"), Moneda.USD, f(12, 4)),
        Entrada("Cliente Bogotá", Decimal("52000000"), Moneda.COP, f(12, 10)),
    ]


def reglas_del_brief() -> list[Regla]:
    return [
        Regla(TipoRegla.PROTEGER_PAGOS, {"dias": 30, "reserva": "17000000"}),
        Regla(TipoRegla.COMPRAR_BAJO_PROMEDIO, {"pct": "2", "dias": 7}),
        Regla(TipoRegla.VENDER_SOBRE_PROMEDIO, {"pct": "2", "dias": 7}),
        Regla(TipoRegla.GANANCIA_SOBRE_COSTO, {}),
        Regla(TipoRegla.POR_PARTES, {"fraccion": "1/3"}),
        Regla(TipoRegla.PERDIDA_MAXIMA, {"pct": "3"}),
    ]


async def sembrar(deps: Dependencias) -> bool:
    """Siembra pagos, entradas, reglas, ajustes y la serie inicial si la base está vacía.

    Devuelve `True` si sembró.
    """
    if deps.pagos.listar() or deps.reglas.listar() or deps.entradas.listar():
        return False
    hoy = deps.reloj.hoy()
    for pago in pagos_del_brief(hoy):
        deps.pagos.guardar(pago)
    for entrada in entradas_del_brief(hoy):
        deps.entradas.guardar(entrada)
    for regla in reglas_del_brief():
        deps.reglas.guardar(regla)
    deps.ajustes.guardar(deps.ajustes.obtener())
    if deps.cotizaciones.contar() == 0:
        deps.cotizaciones.agregar(await deps.cotizador.historial_inicial())
    return True
