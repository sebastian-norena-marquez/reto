"""Monedas y montos. Todo es `Decimal`; nunca `float`."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum

from kairo.domain.errores import MontoInvalido


class Moneda(StrEnum):
    """Monedas que maneja Kairo."""

    COP = "COP"
    USD = "USD"
    MXN = "MXN"


#: Código del activo en Belo para cada moneda.
CODIGO_BELO: dict[Moneda, str] = {Moneda.COP: "COLt", Moneda.USD: "USDT", Moneda.MXN: "MEXt"}
MONEDA_DE_BELO: dict[str, Moneda] = {v: k for k, v in CODIGO_BELO.items()}

#: Decimales con que se muestra y redondea cada moneda.
DECIMALES: dict[Moneda, int] = {Moneda.COP: 0, Moneda.USD: 2, Moneda.MXN: 2}

CERO = Decimal("0")
CIEN = Decimal("100")


def decimal_de(valor: object) -> Decimal:
    """Convierte una cadena, un entero o un `Decimal` en `Decimal` exacto.

    Rechaza `float` (y `bool`) para que ningún monto pierda precisión.
    """
    if isinstance(valor, Decimal):
        resultado = valor
    elif isinstance(valor, bool) or isinstance(valor, float):
        raise MontoInvalido("Los montos se escriben como texto decimal, no como número con coma flotante.")
    elif isinstance(valor, int):
        resultado = Decimal(valor)
    elif isinstance(valor, str):
        try:
            resultado = Decimal(valor.strip())
        except InvalidOperation as error:
            raise MontoInvalido(f"«{valor}» no es un monto válido.") from error
    else:
        raise MontoInvalido(f"«{valor!r}» no es un monto válido.")
    if not resultado.is_finite():
        raise MontoInvalido("El monto debe ser un número finito.")
    return resultado


def cadena(valor: Decimal) -> str:
    """Representa un `Decimal` como cadena sin notación científica ni ceros sobrantes."""
    if valor == 0:
        return "0"
    texto = format(valor.normalize(), "f")
    return texto


def redondear(valor: Decimal, moneda: Moneda) -> Decimal:
    """Redondea al número de decimales de la moneda (mitad hacia arriba)."""
    return valor.quantize(Decimal(1).scaleb(-DECIMALES[moneda]), rounding=ROUND_HALF_UP)


def redondear_tasa(valor: Decimal) -> Decimal:
    """Las tasas de cambio se muestran con dos decimales."""
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def truncar_a(valor: Decimal, paso: Decimal) -> Decimal:
    """Baja el valor al múltiplo de `paso` inmediatamente inferior (o igual)."""
    if paso <= 0:
        return valor
    return (valor / paso).to_integral_value(rounding=ROUND_DOWN) * paso


def redondear_a(valor: Decimal, paso: Decimal) -> Decimal:
    """Lleva el valor al múltiplo de `paso` más cercano."""
    return (valor / paso).to_integral_value(rounding=ROUND_HALF_UP) * paso


@dataclass(frozen=True)
class Monto:
    """Una cantidad de dinero en una moneda."""

    valor: Decimal
    moneda: Moneda

    def __post_init__(self) -> None:
        object.__setattr__(self, "valor", decimal_de(self.valor))
        object.__setattr__(self, "moneda", Moneda(self.moneda))

    @classmethod
    def de(cls, valor: object, moneda: Moneda | str) -> Monto:
        return cls(decimal_de(valor), Moneda(moneda))

    def _misma_moneda(self, otro: Monto) -> None:
        if self.moneda != otro.moneda:
            raise MontoInvalido(f"No se pueden combinar {self.moneda} y {otro.moneda} sin convertir.")

    def __add__(self, otro: Monto) -> Monto:
        self._misma_moneda(otro)
        return Monto(self.valor + otro.valor, self.moneda)

    def __sub__(self, otro: Monto) -> Monto:
        self._misma_moneda(otro)
        return Monto(self.valor - otro.valor, self.moneda)

    def redondeado(self) -> Monto:
        return Monto(redondear(self.valor, self.moneda), self.moneda)

    @property
    def texto(self) -> str:
        return cadena(self.valor)
