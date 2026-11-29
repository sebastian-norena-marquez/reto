"""Formato de cifras en español de Colombia para los textos que arma el dominio."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from kairo.domain.dinero import Moneda


def _miles(entero: str) -> str:
    grupos = []
    while len(entero) > 3:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    grupos.insert(0, entero)
    return ".".join(grupos)


def numero(valor: Decimal, decimales: int = 0) -> str:
    """`Decimal("3519.54")` → `"3.519,54"`; `Decimal("184600000")` → `"184.600.000"`."""
    cuantizado = valor.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    signo = "−" if cuantizado < 0 else ""
    texto = format(abs(cuantizado), "f")
    entero, _, fraccion = texto.partition(".")
    resultado = _miles(entero)
    if decimales:
        resultado += "," + fraccion
    return signo + resultado


def pesos(valor: Decimal) -> str:
    """`$184.600.000`."""
    texto = numero(valor, 0)
    if texto.startswith("−"):
        return "−$" + texto[1:]
    return "$" + texto


def dolares(valor: Decimal) -> str:
    """`US$ 12.480` (sin decimales si son cero)."""
    decimales = 0 if valor == valor.to_integral_value() else 2
    return "US$ " + numero(valor, decimales)


def monto(valor: Decimal, moneda: Moneda) -> str:
    if moneda == Moneda.COP:
        return pesos(valor)
    if moneda == Moneda.USD:
        return dolares(valor)
    return "MX$ " + numero(valor, 0 if valor == valor.to_integral_value() else 2)


def tasa(valor: Decimal) -> str:
    """`3.519,54`."""
    return numero(valor, 2)


def porcentaje(valor: Decimal, decimales: int = 1) -> str:
    """`2,4 %` (sin decimales si es entero)."""
    if valor == valor.to_integral_value():
        decimales = 0
    return numero(valor, decimales) + " %"


def fecha_corta(valor: date) -> str:
    """`date(2026, 12, 10)` → `"10/12"`."""
    return f"{valor.day}/{valor.month}"
