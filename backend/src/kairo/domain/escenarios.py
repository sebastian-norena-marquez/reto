"""Escenarios de una propuesta: qué pasa si el dólar sube, se queda o baja."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from kairo.domain.dinero import CIEN, Moneda, redondear, redondear_a, redondear_tasa

PASO_ESCENARIO = Decimal("50")
SUBE_PCT = Decimal("6")  # escenario favorable por defecto: +6 % (redondeado a 50)
BAJA_PCT = Decimal("2.5")  # escenario adverso por defecto: −2,5 % (redondeado a 50)
DIAS_ANIO = Decimal("365")


class Operacion(StrEnum):
    COMPRAR_USD = "comprar_usd"  # pesos → dólares
    VENDER_USD = "vender_usd"  # dólares → pesos


def moneda_origen(operacion: Operacion) -> Moneda:
    return Moneda.COP if operacion == Operacion.COMPRAR_USD else Moneda.USD


def moneda_destino(operacion: Operacion) -> Moneda:
    return Moneda.USD if operacion == Operacion.COMPRAR_USD else Moneda.COP


@dataclass(frozen=True)
class Escenario:
    nombre: str  # "sube" | "igual" | "baja"
    tasa: Decimal  # tasa a la que se desharía la operación
    vuelves: Decimal  # lo que vuelve a la moneda de origen
    diferencia: Decimal  # vuelves − monto (en la moneda de origen)


@dataclass(frozen=True)
class Escenarios:
    operacion: Operacion
    monto: Decimal  # en la moneda de origen
    precio: Decimal  # tasa a la que se convierte hoy
    recibes: Decimal  # en la moneda de destino, redondeado a sus decimales
    sube: Escenario
    igual: Escenario
    baja: Escenario
    costo_ida_vuelta: Decimal  # en la moneda de origen (positivo = se pierde)
    costo_ida_vuelta_pct: Decimal
    rendimiento_perdido: Decimal  # en pesos; negativo = se gana rendimiento
    dias: int
    aviso_en: Decimal | None  # tasa de venta en que avisaría la regla de pérdida máxima

    @property
    def moneda_origen(self) -> Moneda:
        return moneda_origen(self.operacion)

    @property
    def moneda_destino(self) -> Moneda:
        return moneda_destino(self.operacion)

    @property
    def lista(self) -> list[Escenario]:
        return [self.sube, self.igual, self.baja]


def tasa_escenario(base: Decimal, pct: Decimal, sube: bool) -> Decimal:
    factor = 1 + pct / CIEN if sube else 1 - pct / CIEN
    return redondear_a(base * factor, PASO_ESCENARIO)


def calcular_escenarios(
    operacion: Operacion,
    monto: Decimal,
    compra: Decimal,
    venta: Decimal,
    rendimiento_pesos: Decimal,
    rendimiento_dolares: Decimal,
    dias: int,
    pct_perdida: Decimal | None = None,
    tasa_sube: Decimal | None = None,
    tasa_baja: Decimal | None = None,
) -> Escenarios:
    """Calcula los escenarios de deshacer la operación más adelante.

    - `comprar_usd` (monto en pesos): recibes = monto / compra. Se vuelve a pesos vendiendo
      a la tasa de venta del escenario. "Igual" es la venta de hoy: la diferencia es el
      costo de ida y vuelta.
    - `vender_usd` (monto en dólares): recibes = monto × venta. Se vuelve a dólares
      comprando a la tasa de compra del escenario.

    Los dólares recibidos se usan sin redondear para que las cifras en pesos sean exactas
    ($23.000.000 → US$ 6.534,94; con venta a 3.650 → +$852.549).
    """
    rp, rd, d = rendimiento_pesos, rendimiento_dolares, Decimal(dias)
    if operacion == Operacion.COMPRAR_USD:
        precio = compra
        usd = monto / compra
        recibes = redondear(usd, Moneda.USD)
        sube = tasa_sube if tasa_sube is not None else tasa_escenario(venta, SUBE_PCT, True)
        baja = tasa_baja if tasa_baja is not None else tasa_escenario(venta, BAJA_PCT, False)

        def escenario(nombre: str, tasa: Decimal) -> Escenario:
            vuelves = redondear(usd * tasa, Moneda.COP)
            return Escenario(nombre, tasa, vuelves, vuelves - monto)

        igual = escenario("igual", venta)
        costo = -igual.diferencia
        costo_pct = (1 - venta / compra) * CIEN
        perdido = redondear(monto * (rp - rd) / CIEN * d / DIAS_ANIO, Moneda.COP)
        aviso = redondear_tasa(venta * (1 - pct_perdida / CIEN)) if pct_perdida else None
        return Escenarios(
            operacion,
            monto,
            precio,
            recibes,
            escenario("sube", sube),
            igual,
            escenario("baja", baja),
            costo,
            costo_pct,
            perdido,
            dias,
            aviso,
        )

    precio = venta
    cop = monto * venta
    recibes = redondear(cop, Moneda.COP)
    sube = tasa_sube if tasa_sube is not None else tasa_escenario(compra, SUBE_PCT, True)
    baja = tasa_baja if tasa_baja is not None else tasa_escenario(compra, BAJA_PCT, False)

    def escenario_v(nombre: str, tasa: Decimal) -> Escenario:
        vuelves = redondear(cop / tasa, Moneda.USD)
        return Escenario(nombre, tasa, vuelves, vuelves - monto)

    igual = escenario_v("igual", compra)
    costo = -igual.diferencia
    costo_pct = (1 - venta / compra) * CIEN
    # Al pasar a pesos se gana el rendimiento de los pesos y se deja el de los dólares.
    perdido = redondear(cop * (rd - rp) / CIEN * d / DIAS_ANIO, Moneda.COP)
    return Escenarios(
        operacion,
        monto,
        precio,
        recibes,
        escenario_v("sube", sube),
        igual,
        escenario_v("baja", baja),
        costo,
        costo_pct,
        perdido,
        dias,
        None,
    )
