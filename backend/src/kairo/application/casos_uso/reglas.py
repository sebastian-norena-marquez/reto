"""Reglas: listar, crear, editar, interpretar texto y vista previa sobre 30 días."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.casos_uso.propuestas import PASO_PESOS
from kairo.application.errores import BeloNoDisponible, DatosInvalidos, NoEncontrado
from kairo.application.puertos import Interpretacion
from kairo.domain import formato
from kairo.domain.calendario import expandir_pagos
from kairo.domain.cobertura import calcular_excedente
from kairo.domain.cotizacion import Cotizacion, PuntoLinea, muestrear
from kairo.domain.dinero import CERO, Moneda, truncar_a
from kairo.domain.reglas import Disparo, Regla, TipoRegla, disparos, estado_actual, fraccion_decimal, linea_movil

DIAS_PRUEBA = 30
INTERVALO_PREVIA = timedelta(hours=1)  # la serie de la vista previa va con un punto por hora como mucho


@dataclass(frozen=True)
class VistaRegla:
    regla: Regla
    veces_30d: int | None  # None para las reglas que no se disparan
    permite_hoy: str | None


@dataclass(frozen=True)
class VistaPrevia:
    regla: Regla
    veces: int | None
    disparos: list[Disparo]
    linea_actual: Decimal | None
    permite_hoy: str | None
    serie: list[Cotizacion] = field(default_factory=list)  # los 30 días evaluados
    linea_umbral: list[PuntoLinea] = field(default_factory=list)  # umbral de la regla en cada punto


class CasosReglas:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)

    async def listar(self) -> list[VistaRegla]:
        return [await self._vista(r) for r in self.deps.reglas.listar()]

    async def _vista(self, regla: Regla) -> VistaRegla:
        if regla.es_senal:
            return VistaRegla(regla, len(self._disparos(regla)), None)
        return VistaRegla(regla, None, await self.permite_hoy(regla))

    def _disparos(self, regla: Regla) -> list[Disparo]:
        desde = self.deps.reloj.ahora() - timedelta(days=DIAS_PRUEBA)
        referencia = self.ctx.referencia_perdida() if regla.tipo == TipoRegla.PERDIDA_MAXIMA else None
        return disparos(regla, self.ctx.serie(), desde, referencia)

    async def crear(self, tipo: str, parametros: dict[str, Any], activa: bool = True) -> VistaRegla:
        regla = self.deps.reglas.guardar(Regla(TipoRegla(tipo), parametros, activa))
        return await self._vista(regla)

    async def actualizar(
        self, id: str, tipo: str | None, parametros: dict[str, Any] | None, activa: bool | None
    ) -> VistaRegla:
        actual = self.deps.reglas.obtener(id)
        if actual is None:
            raise NoEncontrado("No encontramos esa regla.")
        nueva = Regla(
            TipoRegla(tipo) if tipo else actual.tipo,
            parametros if parametros is not None else actual.parametros,
            actual.activa if activa is None else activa,
            id,
        )
        return await self._vista(self.deps.reglas.guardar(nueva))

    def eliminar(self, id: str) -> None:
        if not self.deps.reglas.eliminar(id):
            raise NoEncontrado("No encontramos esa regla.")

    async def interpretar(self, texto: str) -> Interpretacion:
        if not texto or not texto.strip():
            raise DatosInvalidos("Escribe la regla como la dirías.", accion="Por ejemplo: «avísame si baja de 3.450».")
        return await self.deps.interprete.interpretar(texto.strip())

    async def vista_previa(self, tipo: str, parametros: dict[str, Any]) -> VistaPrevia:
        regla = Regla(TipoRegla(tipo), parametros)
        if not regla.es_senal:
            return VistaPrevia(regla, None, [], None, await self.permite_hoy(regla))
        lista = self._disparos(regla)
        serie = self.ctx.serie()
        referencia = self.ctx.referencia_perdida() if regla.tipo == TipoRegla.PERDIDA_MAXIMA else None
        estado = estado_actual(regla, serie)
        puntos = muestrear(serie.desde(self.deps.reloj.ahora() - timedelta(days=DIAS_PRUEBA)), INTERVALO_PREVIA)
        linea = linea_movil(regla, serie, puntos, referencia)
        return VistaPrevia(regla, len(lista), lista, estado.linea, None, puntos, linea)

    async def permite_hoy(self, regla: Regla) -> str | None:
        """Lo que permite hoy una regla que no se dispara, en una frase."""
        p = regla.parametros
        try:
            match regla.tipo:
                case TipoRegla.PROTEGER_PAGOS:
                    saldos = await self.ctx.saldos_por_moneda()
                    hoy = self.deps.reloj.hoy()
                    ocurrencias = expandir_pagos(self.deps.pagos.listar(), hoy, hoy + timedelta(days=p["dias"]))
                    exc = calcular_excedente(saldos.get(Moneda.COP, CERO), ocurrencias, hoy, p["dias"], p["reserva"])
                    return f"Hoy deja libres {formato.pesos(exc.convertible)} para convertir."
                case TipoRegla.POR_PARTES:
                    exc = await self.ctx.excedente()
                    tope = truncar_a(exc.convertible * fraccion_decimal(p["fraccion"]), PASO_PESOS)
                    return f"Hoy permite hasta ≈ {formato.pesos(tope)} por vez."
                case TipoRegla.GANANCIA_SOBRE_COSTO:
                    tasa = self.deps.cotizaciones.ultima()
                    if tasa is None:
                        return "Frena lo que no supere el costo de ida y vuelta."
                    return (
                        f"Frena lo que no supere el costo de hoy, {formato.porcentaje(tasa.costo_ida_vuelta_pct, 1)}."
                    )
        except BeloNoDisponible:
            return None
        return None
