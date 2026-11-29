"""Lo que se consulta: conexión, saldos, Hoy, Tasa y Cobertura."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.casos_uso.propuestas import CasosPropuestas
from kairo.application.errores import DatosInvalidos, NoEncontrado
from kairo.application.puertos import EstadoConexion, Saldo
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.cobertura import CoberturaMoneda, EstadoLinea, Excedente, LineaCobertura, TipoLinea, cubierto_hasta
from kairo.domain.cotizacion import Cotizacion, PuntoLinea, Serie, minimo, muestrear, pico, promedios_moviles
from kairo.domain.dinero import CERO, Moneda, redondear
from kairo.domain.evento import Evento, TipoEvento
from kairo.domain.propuesta import Propuesta
from kairo.domain.reglas import Disparo, EstadoRegla, Regla, TipoRegla, disparos, estado_actual, linea_movil

RANGOS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
PRIORIDAD_SENAL = (TipoRegla.COMPRAR_BAJO_PROMEDIO, TipoRegla.VENDER_SOBRE_PROMEDIO, TipoRegla.UMBRAL)
INTERVALO_MINI = timedelta(hours=1)  # como mucho un punto por hora en la mini gráfica de Hoy
ID_BORRADOR = "borrador"
GRAVEDAD = {EstadoLinea.CUBIERTO: 0, EstadoLinea.DEPENDE: 1, EstadoLinea.EN_RIESGO: 2}


@dataclass(frozen=True)
class SaldoValorado:
    saldo: Saldo
    valor_pesos: Decimal | None


@dataclass(frozen=True)
class VistaSaldos:
    total_pesos: Decimal
    saldos: list[SaldoValorado]
    tasa: Cotizacion | None


@dataclass(frozen=True)
class Senal:
    regla: Regla
    estado: EstadoRegla


@dataclass(frozen=True)
class VistaCobertura:
    desde: object
    hasta: object
    monedas: list[CoberturaMoneda]
    excedente: Excedente

    @property
    def cubierta(self) -> bool:
        return all(c.cubierta for c in self.monedas)

    @property
    def cubierto_hasta(self) -> date | None:
        return cubierto_hasta(self.monedas)


@dataclass(frozen=True)
class VistaHoy:
    saldos: VistaSaldos
    cobertura: VistaCobertura
    tasa: Cotizacion | None
    senal: Senal | None
    propuestas: list[Propuesta]
    avisos: list[Evento]
    serie_7d: list[Cotizacion]


@dataclass(frozen=True)
class VistaTasa:
    rango: str
    serie: list[Cotizacion]
    actual: Cotizacion
    promedio: Decimal | None
    dias_promedio: int
    pico: Cotizacion | None
    minimo: Cotizacion | None
    senal: Senal | None
    vias: list[tuple[str, Decimal]]
    disparos: list[Disparo]
    promedio_movil: list[PuntoLinea]
    umbral_compra_movil: list[PuntoLinea] | None  # None: no hay regla activa de compra
    umbral_venta_movil: list[PuntoLinea] | None


@dataclass(frozen=True)
class PagoRescatado:
    nombre: str
    fecha: date
    moneda: str


@dataclass(frozen=True)
class VistaSimulacion:
    """Cómo queda todo si se guarda un pago o una entrada (sin guardarlo)."""

    libre: Decimal
    libre_antes: Decimal
    estado: EstadoLinea | None  # del pago simulado (el peor de sus ocurrencias); None en entradas
    depende_de: str | None
    faltante: Decimal | None
    rescata: list[PagoRescatado]  # pagos en riesgo que dejan de estarlo
    cobertura: VistaCobertura


class Tablero:
    def __init__(self, deps: Dependencias, propuestas: CasosPropuestas) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)
        self.casos_propuestas = propuestas

    async def conexion(self) -> EstadoConexion:
        try:
            return await self.deps.cuenta.conexion()
        except Exception as error:  # noqa: BLE001
            return EstadoConexion(False, "desconocido", getattr(error, "mensaje", "Belo no respondió."))

    def ultimo_dato(self) -> datetime | None:
        """Instante de la última cotización leída de Belo con éxito."""
        ultima = self.deps.cotizaciones.ultima()
        return ultima.instante if ultima else None

    async def saldos(self, saldos: list[Saldo] | None = None) -> VistaSaldos:
        saldos = saldos if saldos is not None else await self.ctx.saldos()
        tasa = self.deps.cotizaciones.ultima()
        valorados: list[SaldoValorado] = []
        total = CERO
        for s in saldos:
            valor: Decimal | None = None
            if s.moneda == Moneda.COP:
                valor = s.disponible
            elif s.moneda == Moneda.USD and tasa is not None:
                valor = redondear(s.disponible * tasa.compra, Moneda.COP)
            elif s.disponible == 0:
                valor = CERO
            if valor is not None:
                total += valor
            valorados.append(SaldoValorado(s, valor))
        return VistaSaldos(total, valorados, tasa)

    async def cobertura(self, dias: int = 45, saldos: dict[Moneda, Decimal] | None = None) -> VistaCobertura:
        if not 1 <= dias <= 366:
            raise DatosInvalidos("El rango de días debe estar entre 1 y 366.")
        saldos = saldos if saldos is not None else await self.ctx.saldos_por_moneda()
        desde, hasta, monedas = await self.ctx.coberturas(dias, saldos, planeadas=self.ctx.planeadas())
        return VistaCobertura(desde, hasta, monedas, await self.ctx.excedente(saldos))

    async def simular(
        self,
        dias: int = 45,
        pago_extra: Pago | None = None,
        entrada_atrasada: str | None = None,
        dias_atraso: int = 0,
        entrada_extra: Entrada | None = None,
    ) -> tuple[VistaCobertura, VistaCobertura]:
        """Cobertura actual y la que quedaría con un pago o entrada extra, o una entrada atrasada.

        Si el pago o la entrada extra traen el id de uno guardado, lo reemplazan (editar). No escribe nada.
        """
        if not 1 <= dias <= 366:
            raise DatosInvalidos("El rango de días debe estar entre 1 y 366.")
        if not 0 <= dias_atraso <= 366:
            raise DatosInvalidos("El atraso debe estar entre 0 y 366 días.")
        saldos = await self.ctx.saldos_por_moneda()
        actual = await self.cobertura(dias, saldos)
        pagos = self.deps.pagos.listar()
        if pago_extra:
            pagos = [p for p in pagos if p.id is None or p.id != pago_extra.id] + [pago_extra]
        entradas = self.deps.entradas.listar()
        if entrada_extra:
            entradas = [e for e in entradas if e.id is None or e.id != entrada_extra.id] + [entrada_extra]
        if entrada_atrasada:
            if not any(e.id == entrada_atrasada for e in entradas):
                raise NoEncontrado("No encontramos esa entrada.", accion="Lista las entradas para ver sus ids.")
            entradas = [
                replace(e, fecha=e.fecha + timedelta(days=dias_atraso)) if e.id == entrada_atrasada else e
                for e in entradas
            ]
        desde, hasta, monedas = await self.ctx.coberturas(dias, saldos, pagos, entradas, self.ctx.planeadas())
        simulada = VistaCobertura(desde, hasta, monedas, await self.ctx.excedente(saldos, pagos))
        return actual, simulada

    async def simular_borrador(
        self, borrador: Pago | Entrada, dias: int = 45, reemplaza_id: str | None = None
    ) -> VistaSimulacion:
        """Lo libre, el estado del pago (o qué pagos rescata la entrada) si se guardara el borrador."""
        id_ = reemplaza_id or ID_BORRADOR
        borrador = replace(borrador, id=id_)
        if isinstance(borrador, Pago):
            actual, simulada = await self.simular(dias, pago_extra=borrador)
        else:
            actual, simulada = await self.simular(dias, entrada_extra=borrador)

        estado = depende = faltante = None
        if isinstance(borrador, Pago):
            propias = [
                li for c in simulada.monedas for li in c.lineas if li.tipo == TipoLinea.PAGO and li.referencia_id == id_
            ]
            peor: LineaCobertura | None = None
            for li in propias:
                if li.estado and (peor is None or GRAVEDAD[li.estado] > GRAVEDAD[peor.estado]):  # type: ignore[index]
                    peor = li
            if peor:
                estado, depende, faltante = peor.estado, peor.depende_de, peor.faltante

        def en_riesgo(v: VistaCobertura) -> dict[tuple[str | None, date, str], LineaCobertura]:
            return {
                (li.referencia_id, li.fecha, c.moneda.value): li
                for c in v.monedas
                for li in c.lineas
                if li.tipo == TipoLinea.PAGO and li.estado == EstadoLinea.EN_RIESGO
            }

        antes, despues = en_riesgo(actual), en_riesgo(simulada)
        rescata = [
            PagoRescatado(li.nombre, li.fecha, clave[2])
            for clave, li in sorted(antes.items(), key=lambda x: x[1].fecha)
            if clave not in despues and clave[0] != id_
        ]
        return VistaSimulacion(
            simulada.excedente.valor, actual.excedente.valor, estado, depende, faltante, rescata, simulada
        )

    def senal(self, serie: Serie) -> Senal | None:
        activas = self.ctx.reglas_activas()
        for tipo in PRIORIDAD_SENAL:
            regla = next((r for r in activas if r.tipo == tipo), None)
            if regla:
                return Senal(regla, estado_actual(regla, serie))
        return None

    async def hoy(self) -> VistaHoy:
        saldos = await self.ctx.saldos()
        por_moneda = {s.moneda: s.disponible for s in saldos}
        serie = self.ctx.serie()
        propuestas = await self.casos_propuestas.listar(solo_abiertas=True)
        avisos = [e for e in self.deps.eventos.recientes(20) if e.tipo == TipoEvento.AVISO][:5]
        return VistaHoy(
            await self.saldos(saldos),
            await self.cobertura(45, por_moneda),
            serie.ultima,
            self.senal(serie),
            propuestas,
            avisos,
            muestrear(serie.desde(self.deps.reloj.ahora() - timedelta(days=7)), INTERVALO_MINI),
        )

    async def tasa(self, rango: str = "7d") -> VistaTasa:
        if rango not in RANGOS:
            raise DatosInvalidos("El rango debe ser 24h, 7d o 30d.", accion="Elige 24h, 7d o 30d.")
        serie = self.ctx.serie()
        actual = self.ctx.tasa()
        desde = self.deps.reloj.ahora() - RANGOS[rango]
        visibles = serie.desde(desde)
        senal = self.senal(serie)
        dias = senal.regla.parametros.get("dias", 7) if senal else 7
        promedio = senal.estado.referencia if senal and senal.regla.tipo != TipoRegla.UMBRAL else None
        if promedio is None:
            promedio = serie.promedio(self.deps.reloj.ahora(), dias)
        lista_disparos = [d for r in self.ctx.reglas_activas() if r.es_senal for d in disparos(r, serie, desde)]
        instantes = [c.instante for c in visibles]
        promedio_movil = [
            PuntoLinea(i, v) for i, v in zip(instantes, promedios_moviles(serie, instantes, dias), strict=True)
        ]
        referencia = self.ctx.referencia_perdida()
        umbral_compra = umbral_venta = None
        compra = self._regla_de_lado(comprar=True)
        if compra:
            umbral_compra = linea_movil(compra, serie, visibles, referencia)
        venta = self._regla_de_lado(comprar=False)
        if venta:
            umbral_venta = linea_movil(venta, serie, visibles, referencia)
        vias = [("proveedor", actual.venta)]
        if actual.venta_directo is not None:
            vias.append(("directo", actual.venta_directo))
        return VistaTasa(
            rango,
            visibles,
            actual,
            promedio,
            dias,
            pico(visibles),
            minimo(visibles),
            senal,
            vias,
            sorted(lista_disparos, key=lambda d: d.instante),
            promedio_movil,
            umbral_compra,
            umbral_venta,
        )

    def _regla_de_lado(self, comprar: bool) -> Regla | None:
        """La regla activa que marca el umbral de compra (o de venta): la del promedio, o un umbral fijo."""
        activas = self.ctx.reglas_activas()
        tipo = TipoRegla.COMPRAR_BAJO_PROMEDIO if comprar else TipoRegla.VENDER_SOBRE_PROMEDIO
        direccion = "baja" if comprar else "sube"
        return next((r for r in activas if r.tipo == tipo), None) or next(
            (r for r in activas if r.tipo == TipoRegla.UMBRAL and r.parametros["direccion"] == direccion), None
        )
