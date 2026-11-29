"""Prueba histórica: qué habrían sugerido las reglas sobre una serie diaria (TRM)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal

from kairo.domain.cotizacion import Cotizacion, Serie
from kairo.domain.dinero import CERO, CIEN, Moneda, redondear
from kairo.domain.reglas import Regla, TipoRegla, condicion_en

#: Margen sobre la TRM para simular compra y venta (≈ 2,4 % de ida y vuelta, como en Belo).
MARGEN_PCT = Decimal("1.2")


@dataclass(frozen=True)
class OperacionHistorica:
    compra_fecha: date
    compra_tasa: Decimal
    venta_fecha: date
    venta_tasa: Decimal
    monto: Decimal
    resultado: Decimal  # en pesos, después del costo de ida y vuelta
    cerrada_por: str  # "vender_sobre_promedio" | "perdida_maxima" | "fin_del_periodo"

    @property
    def gano(self) -> bool:
        return self.resultado > 0


@dataclass
class ResultadoPrueba:
    desde: date | None
    hasta: date | None
    monto_por_operacion: Decimal
    operaciones: list[OperacionHistorica] = field(default_factory=list)
    serie: list[tuple[date, Decimal]] = field(default_factory=list)  # TRM diaria usada

    @property
    def conversiones(self) -> int:
        return len(self.operaciones)

    @property
    def ganadoras(self) -> int:
        return sum(1 for o in self.operaciones if o.gano)

    @property
    def perdedoras(self) -> int:
        return self.conversiones - self.ganadoras

    @property
    def neto(self) -> Decimal:
        return sum((o.resultado for o in self.operaciones), CERO)


def serie_desde_trm(trm: list[tuple[date, Decimal]], margen_pct: Decimal = MARGEN_PCT) -> Serie:
    """Convierte la TRM diaria en cotizaciones con compra y venta alrededor de la TRM."""
    m = margen_pct / CIEN
    return Serie([Cotizacion(datetime.combine(f, time(12), tzinfo=UTC), v * (1 + m), v * (1 - m)) for f, v in trm])


def probar_reglas(trm: list[tuple[date, Decimal]], reglas: list[Regla], monto: Decimal) -> ResultadoPrueba:
    """Simula las reglas activas de compra y venta sobre la serie.

    Se parte de pesos: un cruce de `comprar_bajo_promedio` compra dólares por `monto`; un
    cruce de `vender_sobre_promedio` o de `perdida_maxima` (respecto al precio de compra)
    vuelve a pesos. Si al final queda una posición abierta, se cierra con la última tasa.
    """
    serie = serie_desde_trm(trm)
    activas = [r for r in reglas if r.activa]
    compra = next((r for r in activas if r.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO), None)
    venta = next((r for r in activas if r.tipo == TipoRegla.VENDER_SOBRE_PROMEDIO), None)
    perdida = next((r for r in activas if r.tipo == TipoRegla.PERDIDA_MAXIMA), None)
    resultado = ResultadoPrueba(trm[0][0] if trm else None, trm[-1][0] if trm else None, monto, serie=list(trm))
    if compra is None or not len(serie):
        return resultado

    previas: dict[str, bool] = {"compra": False, "venta": False, "perdida": False}
    posicion: tuple[date, Decimal] | None = None

    def cruza(clave: str, regla: Regla | None, i: int, referencia: Decimal | None = None) -> bool:
        if regla is None:
            return False
        cumple = bool(condicion_en(regla, serie, i, referencia).cumple)
        cruce = cumple and not previas[clave]
        previas[clave] = cumple
        return cruce

    def cerrar(i: int, motivo: str) -> None:
        nonlocal posicion
        assert posicion is not None
        fecha_c, tasa_c = posicion
        tasa_v = serie[i].venta
        res = redondear(monto * tasa_v / tasa_c - monto, Moneda.COP)
        resultado.operaciones.append(
            OperacionHistorica(
                fecha_c,
                redondear(tasa_c, Moneda.USD),
                serie[i].instante.date(),
                redondear(tasa_v, Moneda.USD),
                monto,
                res,
                motivo,
            )
        )
        posicion = None

    for i in range(len(serie)):
        c = cruza("compra", compra, i)
        v = cruza("venta", venta, i)
        p = cruza("perdida", perdida, i, posicion[1] if posicion else None)
        if posicion is None and c:
            posicion = (serie[i].instante.date(), serie[i].compra)
        elif posicion is not None and v:
            cerrar(i, TipoRegla.VENDER_SOBRE_PROMEDIO.value)
        elif posicion is not None and p:
            cerrar(i, TipoRegla.PERDIDA_MAXIMA.value)
    if posicion is not None:
        cerrar(len(serie) - 1, "fin_del_periodo")
    return resultado
