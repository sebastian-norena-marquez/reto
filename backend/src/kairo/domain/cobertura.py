"""Cobertura por moneda y excedente convertible: el cálculo central de Kairo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from kairo.domain import formato
from kairo.domain.calendario import Entrada, Ocurrencia, Repeticion
from kairo.domain.dinero import CERO, Moneda


class TipoLinea(StrEnum):
    PAGO = "pago"
    ENTRADA = "entrada"
    VOLVER_A_PESOS = "volver_a_pesos"  # venta de dólares planeada después de una compra


class EstadoLinea(StrEnum):
    """Cómo queda un pago: con el saldo de Belo, contando con plata que aún no llega, o sin alcanzar."""

    CUBIERTO = "cubierto"
    DEPENDE = "depende"
    EN_RIESGO = "en_riesgo"


@dataclass(frozen=True)
class ConversionPlaneada:
    """Volver a pesos planeado: salen dólares y entran (estimados) pesos en `fecha`."""

    fecha: date
    monto_usd: Decimal
    pesos_estimados: Decimal
    nombre: str = "Volver a pesos"
    propuesta_id: str | None = None


@dataclass(frozen=True)
class LineaCobertura:
    """Un movimiento esperado y cómo queda el saldo de esa moneda después.

    `saldo_despues` y `cubierto` cuentan con la plata esperada (entradas y volver a pesos);
    `estado` separa lo que cubre el saldo de Belo de lo que depende de otra plata. Solo los
    pagos tienen `estado`.
    """

    fecha: date
    tipo: TipoLinea
    nombre: str
    monto: Decimal
    saldo_despues: Decimal
    cubierto: bool
    referencia_id: str | None = None
    estado: EstadoLinea | None = None
    depende_de: str | None = None  # "cobro del 10/12", "volver a pesos el 26/12"
    se_repite: Repeticion = Repeticion.NO
    faltante: Decimal | None = None  # en riesgo: lo que falta para este pago


@dataclass
class CoberturaMoneda:
    moneda: Moneda
    saldo: Decimal
    entradas: Decimal = CERO
    pagos: Decimal = CERO
    lineas: list[LineaCobertura] = field(default_factory=list)
    planeado: Decimal = CERO  # neto de volver a pesos planeado (+ en pesos, − en dólares)

    @property
    def neto(self) -> Decimal:
        """Saldo + entradas esperadas − pagos del periodo (± volver a pesos planeado)."""
        return self.saldo + self.entradas - self.pagos + self.planeado

    @property
    def cubierta(self) -> bool:
        """Todos los pagos del periodo se alcanzan a pagar en su fecha."""
        return all(linea.cubierto for linea in self.lineas if linea.tipo == TipoLinea.PAGO)

    @property
    def primer_faltante(self) -> date | None:
        for linea in self.lineas:
            if linea.tipo == TipoLinea.PAGO and not linea.cubierto:
                return linea.fecha
        return None


_ORDEN = {TipoLinea.PAGO: 0, TipoLinea.VOLVER_A_PESOS: 1, TipoLinea.ENTRADA: 2}


def cobertura_por_moneda(
    saldos: dict[Moneda, Decimal],
    ocurrencias: list[Ocurrencia],
    entradas: list[Entrada],
    desde: date,
    hasta: date,
    planeadas: list[ConversionPlaneada] | None = None,
) -> list[CoberturaMoneda]:
    """Recorre por fecha los pagos, entradas y volver a pesos de cada moneda y marca cada pago.

    En una misma fecha van primero los pagos, luego lo planeado y al final las entradas
    (criterio conservador: no se cuenta con una entrada que llega el mismo día del pago).
    Por moneda se llevan dos saldos: el confirmado (solo el de Belo) y el esperado (más las
    entradas y los volver a pesos). Un pago está cubierto si alcanza el confirmado, depende
    de la última plata esperada si solo alcanza el esperado, y está en riesgo si no alcanza.
    """
    planeadas = planeadas or []
    monedas = set(saldos) | {o.moneda for o in ocurrencias} | {e.moneda for e in entradas}
    if planeadas:
        monedas |= {Moneda.COP, Moneda.USD}
    resultado: list[CoberturaMoneda] = []
    for moneda in [m for m in Moneda if m in monedas]:
        movs: list[tuple[date, TipoLinea, str, Decimal, str | None, Repeticion]] = []
        for o in ocurrencias:
            if o.moneda == moneda and desde <= o.fecha <= hasta:
                movs.append((o.fecha, TipoLinea.PAGO, o.nombre, o.monto, o.pago_id, o.repeticion))
        for e in entradas:
            if e.moneda == moneda and desde <= e.fecha <= hasta:
                movs.append((e.fecha, TipoLinea.ENTRADA, e.nombre, e.monto, e.id, Repeticion.NO))
        if moneda in (Moneda.COP, Moneda.USD):
            for c in planeadas:
                if desde <= c.fecha <= hasta:
                    monto = c.pesos_estimados if moneda == Moneda.COP else c.monto_usd
                    movs.append((c.fecha, TipoLinea.VOLVER_A_PESOS, c.nombre, monto, c.propuesta_id, Repeticion.NO))
        movs.sort(key=lambda m: (m[0], _ORDEN[m[1]], m[2]))

        cob = CoberturaMoneda(moneda=moneda, saldo=saldos.get(moneda, CERO))
        confirmado = esperado = cob.saldo
        apoyo: str | None = None  # la última plata esperada con la que se cuenta
        for fecha, tipo, nombre, monto, ref, repite in movs:
            estado = depende = faltante = None
            if tipo == TipoLinea.PAGO:
                confirmado -= monto
                esperado -= monto
                cob.pagos += monto
                if confirmado >= 0:
                    estado = EstadoLinea.CUBIERTO
                elif esperado >= 0:
                    estado, depende = EstadoLinea.DEPENDE, apoyo
                else:
                    estado, faltante = EstadoLinea.EN_RIESGO, min(monto, -esperado)
            elif tipo == TipoLinea.ENTRADA:
                esperado += monto
                cob.entradas += monto
                apoyo = f"cobro del {formato.fecha_corta(fecha)}"
            elif moneda == Moneda.COP:  # volver a pesos: entran pesos esperados
                esperado += monto
                cob.planeado += monto
                apoyo = f"volver a pesos el {formato.fecha_corta(fecha)}"
            else:  # volver a pesos: esos dólares ya tienen destino
                confirmado -= monto
                esperado -= monto
                cob.planeado -= monto
            cob.lineas.append(
                LineaCobertura(
                    fecha, tipo, nombre, monto, esperado, esperado >= 0, ref, estado, depende, repite, faltante
                )
            )
        resultado.append(cob)
    return resultado


def cubierto_hasta(coberturas: list[CoberturaMoneda]) -> date | None:
    """Fecha del último pago no recurrente cubierto antes del primer pago que no alcanza.

    Los pagos que se repiten se expanden hasta el horizonte; contar con ellos haría decir
    «cubierto hasta» el último día del horizonte. Si no hay pagos no recurrentes cubiertos,
    se usa el último pago cubierto; sin pagos cubiertos, `None`. «Cubierto» incluye los que
    dependen de plata esperada.
    """
    pagos = sorted((li for c in coberturas for li in c.lineas if li.tipo == TipoLinea.PAGO), key=lambda li: li.fecha)
    ultimo = ultimo_no_recurrente = None
    for linea in pagos:
        if not linea.cubierto:
            break
        ultimo = linea.fecha
        if linea.se_repite == Repeticion.NO:
            ultimo_no_recurrente = linea.fecha
    return ultimo_no_recurrente or ultimo


@dataclass(frozen=True)
class Excedente:
    """excedente = saldo_pesos − pagos_en_pesos(próximos N días) − reserva."""

    saldo_pesos: Decimal
    pagos_pesos: Decimal
    reserva: Decimal
    dias: int

    @property
    def valor(self) -> Decimal:
        return self.saldo_pesos - self.pagos_pesos - self.reserva

    @property
    def convertible(self) -> Decimal:
        """Lo que se puede mover sin tocar pagos ni reserva (nunca negativo)."""
        return max(CERO, self.valor)


def calcular_excedente(
    saldo_pesos: Decimal,
    ocurrencias: list[Ocurrencia],
    hoy: date,
    dias: int,
    reserva: Decimal,
) -> Excedente:
    """Excedente en pesos considerando los pagos en COP de hoy a hoy + `dias` (incluido)."""
    hasta = hoy + timedelta(days=dias)
    pagos = sum(
        (o.monto for o in ocurrencias if o.moneda == Moneda.COP and hoy <= o.fecha <= hasta),
        CERO,
    )
    return Excedente(saldo_pesos, pagos, reserva, dias)


def sobrante(cobertura: CoberturaMoneda) -> Decimal:
    """Lo que sobra de una moneda después de sus pagos del periodo (nunca negativo).

    Se toma el saldo mínimo de la serie para no contar con entradas que llegan
    después de un pago.
    """
    minimo = cobertura.saldo
    for linea in cobertura.lineas:
        minimo = min(minimo, linea.saldo_despues)
    return max(CERO, minimo)
