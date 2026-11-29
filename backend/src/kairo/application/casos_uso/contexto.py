"""Dependencias de los casos de uso y cálculos compartidos (saldos, serie, límites)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from kairo.application.errores import BeloNoDisponible, Conflicto
from kairo.application.puertos import (
    Cotizador,
    CuentaBelo,
    EjecutorCambios,
    FuenteHistorica,
    InterpreteReglas,
    Reloj,
    RepositorioAjustes,
    RepositorioConversiones,
    RepositorioCotizaciones,
    RepositorioEntradas,
    RepositorioEventos,
    RepositorioPagos,
    RepositorioPropuestas,
    RepositorioReglas,
    Saldo,
)
from kairo.domain.calendario import Entrada, Pago, expandir_pagos
from kairo.domain.cobertura import (
    CoberturaMoneda,
    ConversionPlaneada,
    Excedente,
    calcular_excedente,
    cobertura_por_moneda,
)
from kairo.domain.cotizacion import Cotizacion, Serie
from kairo.domain.dinero import CERO, Moneda, redondear
from kairo.domain.escenarios import Escenarios, Operacion, calcular_escenarios
from kairo.domain.propuesta import Conversion
from kairo.domain.reglas import Regla, TipoRegla, fraccion_decimal

DIAS_SERIE = 37  # 30 días visibles + 7 para el primer promedio


@dataclass
class Dependencias:
    cuenta: CuentaBelo
    cotizador: Cotizador
    ejecutor: EjecutorCambios
    pagos: RepositorioPagos
    entradas: RepositorioEntradas
    reglas: RepositorioReglas
    cotizaciones: RepositorioCotizaciones
    propuestas: RepositorioPropuestas
    conversiones: RepositorioConversiones
    eventos: RepositorioEventos
    ajustes: RepositorioAjustes
    reloj: Reloj
    interprete: InterpreteReglas
    historica: FuenteHistorica


@dataclass(frozen=True)
class Limites:
    """Lo que dicen las reglas que no se disparan (proteger, por partes, costo)."""

    dias_protegidos: int
    reserva: Decimal
    fraccion: Decimal
    fraccion_texto: str | None
    exige_ganancia: bool
    regla_ids: tuple[str, ...]


class Contexto:
    """Cálculos que varios casos de uso comparten."""

    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps

    # ------------------------------------------------------------------ Belo
    async def saldos(self) -> list[Saldo]:
        try:
            return await self.deps.cuenta.saldos()
        except BeloNoDisponible:
            raise
        except Exception as error:  # noqa: BLE001 - cualquier falla de red se traduce
            raise BeloNoDisponible(
                "No pudimos leer tus saldos en Belo.", accion="Revisa la conexión e intenta de nuevo."
            ) from error

    async def saldos_por_moneda(self) -> dict[Moneda, Decimal]:
        return {s.moneda: s.disponible for s in await self.saldos()}

    @staticmethod
    def rendimiento(saldos: list[Saldo], moneda: Moneda) -> Decimal:
        for s in saldos:
            if s.moneda == moneda and s.rendimiento_anual is not None:
                return s.rendimiento_anual
        return CERO

    # ------------------------------------------------------------------ serie
    def serie(self, dias: int = DIAS_SERIE) -> Serie:
        desde = self.deps.reloj.ahora() - timedelta(days=dias)
        return Serie(self.deps.cotizaciones.desde(desde))

    def tasa(self) -> Cotizacion:
        ultima = self.deps.cotizaciones.ultima()
        if ultima is None:
            raise Conflicto("Todavía no hay cotizaciones.", accion="Espera la primera revisión del agente.")
        return ultima

    # ------------------------------------------------------------------ reglas
    def reglas_activas(self) -> list[Regla]:
        return [r for r in self.deps.reglas.listar() if r.activa]

    def regla_activa(self, tipo: TipoRegla) -> Regla | None:
        return next((r for r in self.reglas_activas() if r.tipo == tipo), None)

    def limites(self) -> Limites:
        ajustes = self.deps.ajustes.obtener()
        dias, reserva = 30, ajustes.reserva
        fraccion, fraccion_texto = Decimal(1), None
        ids: list[str] = []
        proteger = self.regla_activa(TipoRegla.PROTEGER_PAGOS)
        if proteger:
            dias, reserva = proteger.parametros["dias"], proteger.parametros["reserva"]
            ids.append(proteger.id or "")
        partes = self.regla_activa(TipoRegla.POR_PARTES)
        if partes:
            fraccion_texto = partes.parametros["fraccion"]
            fraccion = fraccion_decimal(fraccion_texto)
            ids.append(partes.id or "")
        costo = self.regla_activa(TipoRegla.GANANCIA_SOBRE_COSTO)
        if costo:
            ids.append(costo.id or "")
        return Limites(dias, reserva, fraccion, fraccion_texto, costo is not None, tuple(ids))

    def referencia_perdida(self) -> Decimal | None:
        """Precio de la última compra de dólares, para la regla de pérdida máxima."""
        compras = [c for c in self.deps.conversiones.listar() if c.operacion == Operacion.COMPRAR_USD]
        if not compras:
            return None
        ultima: Conversion = max(compras, key=lambda c: c.instante)
        return ultima.precio

    # ------------------------------------------------------------------ cobertura
    async def excedente(
        self, saldos: dict[Moneda, Decimal] | None = None, pagos: list[Pago] | None = None
    ) -> Excedente:
        """`pagos` reemplaza los guardados (para simular sin escribir)."""
        saldos = saldos if saldos is not None else await self.saldos_por_moneda()
        limites = self.limites()
        hoy = self.deps.reloj.hoy()
        pagos = pagos if pagos is not None else self.deps.pagos.listar()
        ocurrencias = expandir_pagos(pagos, hoy, hoy + timedelta(days=limites.dias_protegidos))
        return calcular_excedente(
            saldos.get(Moneda.COP, CERO), ocurrencias, hoy, limites.dias_protegidos, limites.reserva
        )

    async def coberturas(
        self,
        dias: int,
        saldos: dict[Moneda, Decimal] | None = None,
        pagos: list[Pago] | None = None,
        entradas: list[Entrada] | None = None,
        planeadas: list[ConversionPlaneada] | None = None,
    ) -> tuple[date, date, list[CoberturaMoneda]]:
        """`pagos` y `entradas` reemplazan los guardados (para simular sin escribir).

        `planeadas` (volver a pesos) solo se cuentan si se pasan: las propuestas se calculan
        sobre lo que hay en Belo; lo que se muestra al usuario, con lo planeado.
        """
        saldos = saldos if saldos is not None else await self.saldos_por_moneda()
        hoy = self.deps.reloj.hoy()
        hasta = hoy + timedelta(days=dias)
        pagos = pagos if pagos is not None else self.deps.pagos.listar()
        entradas = entradas if entradas is not None else self.deps.entradas.listar()
        ocurrencias = expandir_pagos(pagos, hoy, hasta)
        return hoy, hasta, cobertura_por_moneda(saldos, ocurrencias, entradas, hoy, hasta, planeadas)

    def planeadas(self) -> list[ConversionPlaneada]:
        """Volver a pesos planeados (propuestas de venta abiertas con fecha límite)."""
        tasa = self.deps.cotizaciones.ultima()
        resultado = []
        for p in self.deps.propuestas.listar():
            if not (p.abierta and p.planeada and p.fecha_limite):
                continue
            if p.escenarios is not None:
                pesos = p.escenarios.recibes
            elif tasa is not None:
                pesos = redondear(p.monto * tasa.venta, Moneda.COP)
            else:
                continue
            resultado.append(ConversionPlaneada(p.fecha_limite, p.monto, pesos, "Volver a pesos", p.id))
        return resultado

    # ------------------------------------------------------------------ escenarios
    def escenarios(
        self,
        operacion: Operacion,
        monto: Decimal,
        saldos: list[Saldo],
        tasa: Cotizacion,
        precio: Decimal | None = None,
    ) -> Escenarios:
        """Escenarios con la tasa dada; `precio` reemplaza la tasa si viene de una cotización."""
        compra, venta = tasa.compra, tasa.venta
        if precio is not None:
            if operacion == Operacion.COMPRAR_USD:
                compra = precio
            else:
                venta = precio
        perdida = self.regla_activa(TipoRegla.PERDIDA_MAXIMA)
        return calcular_escenarios(
            operacion,
            monto,
            compra,
            venta,
            self.rendimiento(saldos, Moneda.COP),
            self.rendimiento(saldos, Moneda.USD),
            self.deps.ajustes.obtener().horizonte_dias,
            perdida.parametros["pct"] if perdida else None,
        )
