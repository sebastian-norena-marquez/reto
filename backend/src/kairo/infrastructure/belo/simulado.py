"""BeloSimulado: la cuenta de Talleres Quimbaya SAS del brief, sin plata de verdad."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from kairo.application.errores import Conflicto, NoEncontrado
from kairo.application.puertos import (
    ConexionBelo,
    EstadoConexion,
    EstadoTransaccion,
    Movimiento,
    Reloj,
    ResultadoTransaccion,
    Saldo,
)
from kairo.domain.calendario import _dia_en_mes
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.dinero import Moneda, redondear
from kairo.domain.escenarios import Operacion, moneda_destino, moneda_origen
from kairo.domain.propuesta import CotizacionVigente
from kairo.infrastructure.belo.serie_demo import serie_demo

VIGENCIA_COTIZACION = timedelta(seconds=60)
SALDOS_INICIALES = {Moneda.COP: Decimal("184600000"), Moneda.USD: Decimal("12480"), Moneda.MXN: Decimal("0")}
RENDIMIENTOS = {Moneda.COP: Decimal("14.23"), Moneda.USD: Decimal("10.00"), Moneda.MXN: Decimal("4.50")}


#: Salidas que se repiten en la cuenta del brief (nombre, monto, días del mes).
RECURRENTES_DEMO: tuple[tuple[str, Decimal, tuple[int, ...]], ...] = (
    ("Nómina quincena", Decimal("61300000"), (15, 30)),
    ("Arriendo bodega", Decimal("9800000"), (1,)),
)
#: Movimientos sueltos (días antes de hoy, tipo, moneda, monto, descripción): no se repiten.
SUELTOS_DEMO: tuple[tuple[int, str, Moneda, Decimal, str], ...] = (
    (84, "withdrawal", Moneda.COP, Decimal("31200000"), "Madera Risaralda (proveedor)"),
    (71, "deposit", Moneda.COP, Decimal("48500000"), "Cliente Bogotá"),
    (52, "withdrawal", Moneda.USD, Decimal("7900"), "Herrajes Dongguan (proveedor)"),
    (38, "withdrawal", Moneda.COP, Decimal("27450000"), "Madera Risaralda (proveedor)"),
    (33, "deposit", Moneda.USD, Decimal("15000"), "Cobro distribuidor CDMX"),
    (9, "deposit", Moneda.COP, Decimal("52000000"), "Cliente Bogotá"),
)
MESES_HISTORIAL = 4
DETALLES_FALLA = {
    "rejected": "Rechazada en la app de Belo. No se movió plata.",
    "insufficient_funds": "Cuando ibas a confirmar ya no alcanzaba el saldo. No se movió plata.",
}


def movimientos_demo(hoy: date, zona) -> list[Movimiento]:  # noqa: ANN001
    """Historial de ~4 meses coherente con el brief: nómina el 15 y el 30, arriendo el 1.

    Va antes de `hoy` (solo pasado), en orden cronológico.
    """
    movs: list[Movimiento] = []
    anio, mes = hoy.year, hoy.month
    for _ in range(MESES_HISTORIAL + 1):
        for nombre, monto, dias in RECURRENTES_DEMO:
            for dia in dias:
                fecha = _dia_en_mes(anio, mes, dia)
                if fecha < hoy and (hoy - fecha).days <= 31 * MESES_HISTORIAL:
                    instante = datetime.combine(fecha, time(9, 30), zona)
                    movs.append(
                        Movimiento(
                            f"demo-{fecha.isoformat()}-{nombre}",
                            "withdrawal",
                            Moneda.COP,
                            monto,
                            "success",
                            instante,
                            nombre,
                        )
                    )
        anio, mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
    for dias, tipo, moneda, monto, descripcion in SUELTOS_DEMO:
        fecha = hoy - timedelta(days=dias)
        movs.append(
            Movimiento(
                f"demo-{fecha.isoformat()}-{descripcion}",
                tipo,
                moneda,
                monto,
                "success",
                datetime.combine(fecha, time(11), zona),
                descripcion,
            )
        )
    return sorted(movs, key=lambda m: m.instante)


@dataclass
class _Transaccion:
    cotizacion: CotizacionVigente
    operacion: Operacion
    estado: EstadoTransaccion | None = None  # None: solo cotizada
    confirmada: datetime | None = None
    liquidada: bool = False
    causa: str | None = None  # por qué falló


class BeloSimulado:
    """Implementa `CuentaBelo`, `Cotizador` y `EjecutorCambios` en memoria.

    La tasa es la del último punto de la serie del brief. Al confirmar, la transacción
    queda esperando el código y se completa sola tras `segundos_codigo`.
    """

    def __init__(
        self,
        reloj: Reloj,
        segundos_codigo: float = 6,
        fallar_confirmaciones: bool = False,
        autorizacion: ConexionBelo | None = None,
    ) -> None:
        self.reloj = reloj
        self.autorizacion = autorizacion
        self.segundos_codigo = segundos_codigo
        self.fallar_confirmaciones = fallar_confirmaciones
        self._saldos = dict(SALDOS_INICIALES)
        self._transacciones: dict[str, _Transaccion] = {}
        self._inicio = reloj.ahora()
        self._movimientos: list[Movimiento] = movimientos_demo(reloj.hoy(), self._inicio.tzinfo)
        self._demo = serie_demo(self._inicio - timedelta(minutes=1))
        self.tasa_fija: Cotizacion | None = None  # para forzar una tasa en pruebas o demos

    # ------------------------------------------------------------------ CuentaBelo
    async def conexion(self) -> EstadoConexion:
        if self.autorizacion is not None and not await self.autorizacion.conectado():
            return EstadoConexion(False, "simulado", "Cuenta de demostración desconectada. Conéctala desde la app.")
        return EstadoConexion(True, "simulado", "Cuenta de demostración, sin plata real.", "Talleres Quimbaya SAS")

    async def saldos(self) -> list[Saldo]:
        return [Saldo(m, v, RENDIMIENTOS[m]) for m, v in self._saldos.items()]

    async def movimientos(self, desde: datetime | None = None) -> list[Movimiento]:
        return [m for m in self._movimientos if desde is None or m.instante >= desde][::-1]

    # ------------------------------------------------------------------ Cotizador
    def _ultima_demo(self) -> Cotizacion:
        return self._demo[-1]

    async def tasa_actual(self) -> Cotizacion:
        base = self.tasa_fija or self._ultima_demo()
        return Cotizacion(self.reloj.ahora(), base.compra, base.venta, base.venta_directo)

    async def historial_inicial(self) -> list[Cotizacion]:
        # La serie termina un instante antes de "ahora" para que la primera revisión agregue el punto actual.
        return list(self._demo)

    async def cotizar(self, operacion: Operacion, monto: Decimal) -> CotizacionVigente:
        tasa = await self.tasa_actual()
        if operacion == Operacion.COMPRAR_USD:
            precio, destino = tasa.compra, redondear(monto / tasa.compra, Moneda.USD)
        else:
            precio, destino = tasa.venta, redondear(monto * tasa.venta, Moneda.COP)
        origen = moneda_origen(operacion)
        if self._saldos.get(origen, Decimal(0)) < monto:
            raise Conflicto(
                "No te alcanza el saldo para esta conversión. No se movió plata.",
                accion="Baja el monto o espera una entrada.",
            )
        cot = CotizacionVigente(
            str(uuid.uuid4()),
            precio,
            monto,
            origen,
            destino,
            moneda_destino(operacion),
            self.reloj.ahora() + VIGENCIA_COTIZACION,
        )
        self._transacciones[cot.id_transaccion] = _Transaccion(cot, operacion)
        return cot

    # ------------------------------------------------------------------ EjecutorCambios
    def _buscar(self, id_transaccion: str) -> _Transaccion:
        tx = self._transacciones.get(id_transaccion)
        if tx is None:
            raise NoEncontrado("Belo no encuentra esa transacción.")
        return tx

    async def confirmar(self, id_transaccion: str) -> ResultadoTransaccion:
        tx = self._buscar(id_transaccion)
        if tx.estado is not None:  # repetir la confirmación devuelve la respuesta original
            return ResultadoTransaccion(id_transaccion, EstadoTransaccion.ESPERANDO_CODIGO)
        if tx.cotizacion.vencida(self.reloj.ahora()):
            raise Conflicto("La cotización venció y no se movió plata.", accion="Pide una cotización nueva.")
        tx.estado = EstadoTransaccion.ESPERANDO_CODIGO
        tx.confirmada = self.reloj.ahora()
        return ResultadoTransaccion(id_transaccion, tx.estado)

    async def consultar(self, id_transaccion: str) -> ResultadoTransaccion:
        tx = self._buscar(id_transaccion)
        if tx.estado is None:
            return ResultadoTransaccion(id_transaccion, EstadoTransaccion.PENDIENTE, "Cotizada, sin confirmar.")
        if tx.estado == EstadoTransaccion.ESPERANDO_CODIGO and tx.confirmada is not None:
            if self.reloj.ahora() - tx.confirmada >= timedelta(seconds=self.segundos_codigo):
                if self.fallar_confirmaciones:
                    tx.estado, tx.causa = EstadoTransaccion.FALLIDA, "rejected"
                elif self._saldos.get(tx.cotizacion.moneda_origen, Decimal(0)) < tx.cotizacion.monto_origen:
                    tx.estado, tx.causa = EstadoTransaccion.FALLIDA, "insufficient_funds"
                else:
                    self._liquidar(id_transaccion, tx)
                    tx.estado = EstadoTransaccion.EXITOSA
        if tx.estado != EstadoTransaccion.FALLIDA:
            return ResultadoTransaccion(id_transaccion, tx.estado)
        detalle = DETALLES_FALLA.get(tx.causa or "", "Belo no pudo completar la conversión. No se movió plata.")
        return ResultadoTransaccion(id_transaccion, tx.estado, detalle, causa=tx.causa)

    def _liquidar(self, id_transaccion: str, tx: _Transaccion) -> None:
        """Mueve los saldos una sola vez por transacción."""
        if tx.liquidada:
            return
        c = tx.cotizacion
        self._saldos[c.moneda_origen] -= c.monto_origen
        self._saldos[c.moneda_destino] = self._saldos.get(c.moneda_destino, Decimal(0)) + c.monto_destino
        tx.liquidada = True
        self._movimientos.append(
            Movimiento(
                id_transaccion,
                "swap",
                c.moneda_destino,
                c.monto_destino,
                "success",
                self.reloj.ahora(),
                f"Cambio {c.moneda_origen.value} → {c.moneda_destino.value}",
            )
        )
