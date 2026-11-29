"""Propuesta del agente y su máquina de estados.

en_espera → lista → cotizada → esperando_codigo → completada | fallida
(y vencida | descartada desde los estados abiertos)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from kairo.domain.calendario import Ocurrencia
from kairo.domain.dinero import Moneda, decimal_de
from kairo.domain.errores import DatoInvalido, TransicionInvalida
from kairo.domain.escenarios import Escenarios, Operacion, moneda_origen


class EstadoPropuesta(StrEnum):
    EN_ESPERA = "en_espera"  # la señal se acerca, pero la regla aún no cruza
    LISTA = "lista"  # la regla cruzó: se puede cotizar
    COTIZADA = "cotizada"  # hay una cotización vigente de Belo (~60 s)
    ESPERANDO_CODIGO = "esperando_codigo"  # confirmada en Belo; falta el código en la app
    COMPLETADA = "completada"
    FALLIDA = "fallida"
    VENCIDA = "vencida"
    DESCARTADA = "descartada"


E = EstadoPropuesta

TRANSICIONES: dict[EstadoPropuesta, frozenset[EstadoPropuesta]] = {
    E.EN_ESPERA: frozenset({E.LISTA, E.COTIZADA, E.DESCARTADA, E.VENCIDA}),
    E.LISTA: frozenset({E.COTIZADA, E.DESCARTADA, E.VENCIDA}),
    # cotizada → cotizada: volver a cotizar; cotizada → lista: venció la cotización.
    E.COTIZADA: frozenset({E.COTIZADA, E.ESPERANDO_CODIGO, E.LISTA, E.DESCARTADA, E.VENCIDA}),
    E.ESPERANDO_CODIGO: frozenset({E.COMPLETADA, E.FALLIDA}),
    E.COMPLETADA: frozenset(),
    E.FALLIDA: frozenset(),
    E.VENCIDA: frozenset(),
    E.DESCARTADA: frozenset(),
}


class MotivoFalla(StrEnum):
    """Por qué no se hizo una conversión que ya estaba en Belo."""

    SALDO = "saldo"  # no alcanzó el saldo al liquidar
    BELO = "belo"  # Belo no pudo completarla (u otra causa)
    VENCIDA = "vencida"  # venció sin el código del usuario
    RECHAZADA = "rechazada"  # el usuario la rechazó en la app de Belo


#: Pistas en la causa que reporta Belo (código, estado de la aprobación o texto).
_PISTAS_FALLA: tuple[tuple[MotivoFalla, tuple[str, ...]], ...] = (
    (MotivoFalla.SALDO, ("insufficient", "saldo", "balance", "funds", "fondos")),
    (MotivoFalla.RECHAZADA, ("reject", "rechaz", "declin", "denied", "cancel")),
    (MotivoFalla.VENCIDA, ("expir", "venci", "timeout")),
)


def motivo_de_falla(causa: str | None) -> MotivoFalla:
    """Clasifica la causa cruda que da Belo; si no se reconoce, la falla es de Belo."""
    texto = (causa or "").strip().lower()
    for motivo, pistas in _PISTAS_FALLA:
        if any(p in texto for p in pistas):
            return motivo
    return MotivoFalla.BELO


ESTADOS_ABIERTOS = frozenset({E.EN_ESPERA, E.LISTA, E.COTIZADA, E.ESPERANDO_CODIGO})

NOMBRES = {
    E.EN_ESPERA: "en espera",
    E.LISTA: "lista",
    E.COTIZADA: "cotizada",
    E.ESPERANDO_CODIGO: "esperando tu código en Belo",
    E.COMPLETADA: "completada",
    E.FALLIDA: "fallida",
    E.VENCIDA: "vencida",
    E.DESCARTADA: "descartada",
}


@dataclass(frozen=True)
class CotizacionVigente:
    """Una cotización de Belo para una propuesta. Vence en ~60 s y no mueve plata."""

    id_transaccion: str
    precio: Decimal
    monto_origen: Decimal
    moneda_origen: Moneda
    monto_destino: Decimal
    moneda_destino: Moneda
    vence: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "precio", decimal_de(self.precio))
        object.__setattr__(self, "monto_origen", decimal_de(self.monto_origen))
        object.__setattr__(self, "monto_destino", decimal_de(self.monto_destino))

    def vencida(self, ahora: datetime) -> bool:
        return ahora >= self.vence


@dataclass(frozen=True)
class PagoObjetivo:
    """El pago que obliga a volver a pesos."""

    pago_id: str | None
    nombre: str
    fecha: date


@dataclass
class Propuesta:
    """Lo que el agente sugiere convertir, por qué y con qué escenarios."""

    operacion: Operacion
    monto: Decimal  # en la moneda de origen de la operación
    motivo: list[str]
    creada: datetime
    reglas: list[str] = field(default_factory=list)  # ids de las reglas que la dispararon
    escenarios: Escenarios | None = None
    estado: EstadoPropuesta = E.LISTA
    actualizada: datetime | None = None
    cotizacion: CotizacionVigente | None = None
    id_transaccion: str | None = None
    detalle: str | None = None
    id: str | None = None
    motivo_falla: MotivoFalla | None = None  # solo si quedó fallida
    # Solo en ventas (volver a pesos):
    fecha_limite: date | None = None
    pago_objetivo: PagoObjetivo | None = None
    conversion_origen_id: str | None = None  # la compra que esta venta cierra
    costo_original_pesos: Decimal | None = None  # lo que costaron esos dólares

    def __post_init__(self) -> None:
        self.operacion = Operacion(self.operacion)
        if self.costo_original_pesos is not None:
            self.costo_original_pesos = decimal_de(self.costo_original_pesos)
        self.estado = EstadoPropuesta(self.estado)
        if self.motivo_falla is not None:
            self.motivo_falla = MotivoFalla(self.motivo_falla)
        self.monto = decimal_de(self.monto)
        if self.monto <= 0:
            raise DatoInvalido("El monto de la propuesta debe ser mayor que cero.")
        if self.actualizada is None:
            self.actualizada = self.creada

    @property
    def moneda(self) -> Moneda:
        return moneda_origen(self.operacion)

    @property
    def planeada(self) -> bool:
        """Volver a pesos planeado tras una compra (tiene fecha límite)."""
        return self.operacion == Operacion.VENDER_USD and self.fecha_limite is not None

    @property
    def resultado_vs_costo(self) -> Decimal | None:
        """En ventas: pesos que se reciben (con la cotización o la tasa de los escenarios) − lo que costaron."""
        if self.operacion != Operacion.VENDER_USD or self.costo_original_pesos is None or self.escenarios is None:
            return None
        return self.escenarios.recibes - self.costo_original_pesos

    @property
    def abierta(self) -> bool:
        return self.estado in ESTADOS_ABIERTOS

    def puede_pasar_a(self, nuevo: EstadoPropuesta) -> bool:
        return EstadoPropuesta(nuevo) in TRANSICIONES[self.estado]

    def pasar_a(self, nuevo: EstadoPropuesta, ahora: datetime) -> None:
        nuevo = EstadoPropuesta(nuevo)
        if not self.puede_pasar_a(nuevo):
            raise TransicionInvalida(
                f"Esta propuesta está {NOMBRES[self.estado]} y no puede quedar {NOMBRES[nuevo]}.",
                accion="Actualiza la propuesta para ver su estado.",
            )
        self.estado = nuevo
        self.actualizada = ahora

    def cotizar(self, cotizacion: CotizacionVigente, ahora: datetime) -> None:
        self.pasar_a(E.COTIZADA, ahora)
        self.cotizacion = cotizacion

    def aprobar(self, ahora: datetime) -> str:
        """Pasa a esperar el código; devuelve el id de transacción que hay que confirmar."""
        if self.estado != E.COTIZADA or self.cotizacion is None:
            raise TransicionInvalida("Primero hay que pedir la cotización.", accion="Pide una cotización vigente.")
        if self.cotizacion.vencida(ahora):
            raise TransicionInvalida("La cotización venció y no se movió plata.", accion="Pide una cotización nueva.")
        self.pasar_a(E.ESPERANDO_CODIGO, ahora)
        self.id_transaccion = self.cotizacion.id_transaccion
        return self.id_transaccion

    def vencer_cotizacion(self, ahora: datetime) -> bool:
        """Si la cotización ya venció, vuelve a `lista`. Devuelve si cambió."""
        if self.estado == E.COTIZADA and self.cotizacion and self.cotizacion.vencida(ahora):
            self.pasar_a(E.LISTA, ahora)
            return True
        return False

    def registrar_resultado(
        self,
        id_transaccion: str,
        exitosa: bool,
        ahora: datetime,
        detalle: str | None = None,
        motivo_falla: MotivoFalla | None = None,
    ) -> bool:
        """Aplica el resultado de Belo. Es idempotente por id de transacción.

        Si falló, queda el motivo (`belo` si no se sabe). Devuelve `True` si la propuesta
        cambió y `False` si ese resultado ya estaba aplicado.
        """
        if self.id_transaccion is None or id_transaccion != self.id_transaccion:
            raise TransicionInvalida("El resultado no corresponde a la transacción de esta propuesta.")
        final = E.COMPLETADA if exitosa else E.FALLIDA
        if self.estado == final:
            return False
        self.pasar_a(final, ahora)
        self.detalle = detalle
        self.motivo_falla = None if exitosa else (motivo_falla or MotivoFalla.BELO)
        return True


@dataclass(frozen=True)
class Conversion:
    """Una propuesta ejecutada en Belo. El id de transacción es único."""

    id_transaccion: str
    propuesta_id: str | None
    operacion: Operacion
    precio: Decimal
    monto_origen: Decimal
    moneda_origen: Moneda
    monto_destino: Decimal
    moneda_destino: Moneda
    instante: datetime


class RegistroConversiones:
    """Conjunto de conversiones que no admite dos veces la misma transacción."""

    def __init__(self, existentes: list[Conversion] | None = None) -> None:
        self._por_id = {c.id_transaccion: c for c in existentes or []}

    def registrar(self, conversion: Conversion) -> bool:
        if conversion.id_transaccion in self._por_id:
            return False
        self._por_id[conversion.id_transaccion] = conversion
        return True

    def __len__(self) -> int:
        return len(self._por_id)


def resultado_ciclo(compra: Conversion, venta: Conversion) -> Decimal:
    """Pesos de la venta − lo que costaron esos dólares (proporcional si se vendió una parte)."""
    costo = compra.monto_origen * venta.monto_origen / compra.monto_destino
    return venta.monto_destino - costo


DIAS_ANTES_DEL_PAGO = 4


def planear_vuelta(
    saldo_pesos: Decimal,
    ocurrencias_pesos: list[Ocurrencia],
    hoy: date,
    dias_protegidos: int,
    dias_antes: int = DIAS_ANTES_DEL_PAGO,
) -> tuple[PagoObjetivo | None, date]:
    """Cuándo volver a pesos después de una compra: `dias_antes` días antes del pago que lo necesita.

    El pago que lo necesita es el primero en pesos que el saldo de Belo ya no alcanza a cubrir;
    si todos alcanzan, el primero después de los días protegidos (la compra se hizo con lo que
    sobraba para ese periodo). Sin pagos, la fecha límite es el fin de los días protegidos.
    Nunca es antes de hoy.
    """
    ordenadas = sorted((o for o in ocurrencias_pesos if o.fecha >= hoy), key=lambda o: (o.fecha, o.nombre))
    objetivo: Ocurrencia | None = None
    saldo = saldo_pesos
    for o in ordenadas:
        saldo -= o.monto
        if saldo < 0:
            objetivo = o
            break
    if objetivo is None:
        limite = hoy + timedelta(days=dias_protegidos)
        objetivo = next((o for o in ordenadas if o.fecha > limite), None)
    if objetivo is None:
        return None, hoy + timedelta(days=dias_protegidos)
    fecha = max(hoy, objetivo.fecha - timedelta(days=dias_antes))
    return PagoObjetivo(objetivo.pago_id, objetivo.nombre, objetivo.fecha), fecha
