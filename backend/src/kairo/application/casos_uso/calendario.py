"""Pagos y entradas esperadas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.errores import BeloNoDisponible, NoEncontrado
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.cobertura import EstadoLinea, LineaCobertura, TipoLinea
from kairo.domain.recurrencia import PagoSugerido, Salida, detectar_pagos_recurrentes, ventana_historial

DIAS_LISTA = 60
#: Tipos de movimiento de Belo que son plata que sale de la cuenta.
TIPOS_SALIDA = frozenset({"withdrawal", "transfer", "payment", "payout", "pix_payout", "transfer_out", "retiro"})


@dataclass(frozen=True)
class OcurrenciaVista:
    fecha: date
    cubierto: bool | None  # None si no se pudo calcular (Belo sin respuesta)
    estado: EstadoLinea | None = None
    depende_de: str | None = None


@dataclass(frozen=True)
class PagoVista:
    pago: Pago
    proximas: list[OcurrenciaVista]


@dataclass(frozen=True)
class EntradaVista:
    entrada: Entrada
    recibida: bool  # la fecha ya pasó


class CasosCalendario:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)

    # ------------------------------------------------------------------ pagos
    async def listar_pagos(self) -> list[PagoVista]:
        hoy = self.deps.reloj.hoy()
        hasta = hoy + timedelta(days=DIAS_LISTA)
        lineas: dict[tuple[str | None, date], LineaCobertura] = {}
        try:
            _, _, coberturas = await self.ctx.coberturas(DIAS_LISTA, planeadas=self.ctx.planeadas())
            for cob in coberturas:
                for linea in cob.lineas:
                    if linea.tipo == TipoLinea.PAGO:
                        lineas[(linea.referencia_id, linea.fecha)] = linea
        except BeloNoDisponible:
            pass
        vistas = []
        for pago in self.deps.pagos.listar():
            proximas = []
            for f in pago.ocurrencias(hoy, hasta):
                li = lineas.get((pago.id, f))
                proximas.append(
                    OcurrenciaVista(f, li.cubierto, li.estado, li.depende_de) if li else OcurrenciaVista(f, None)
                )
            vistas.append(PagoVista(pago, proximas))
        return sorted(vistas, key=lambda v: v.proximas[0].fecha if v.proximas else v.pago.fecha)

    async def pagos_sugeridos(self) -> list[PagoSugerido]:
        """Pagos recurrentes detectados en los movimientos de Belo (vacío si Belo no responde)."""
        hoy = self.deps.reloj.hoy()
        zona = self.deps.reloj.ahora().tzinfo
        try:
            movimientos = await self.deps.cuenta.movimientos(datetime.combine(ventana_historial(hoy), time(), zona))
        except BeloNoDisponible:
            return []
        salidas = [
            Salida(m.descripcion or m.tipo, abs(m.monto), m.moneda, m.instante.astimezone(zona).date())
            for m in movimientos
            if m.moneda is not None
            and (m.tipo.lower() in TIPOS_SALIDA or m.monto < 0)
            and m.estado.lower() in ("success", "completed", "exitosa", "")
        ]
        return detectar_pagos_recurrentes(salidas, hoy)

    def crear_pago(self, datos: dict[str, Any]) -> Pago:
        return self.deps.pagos.guardar(Pago(**datos))

    def actualizar_pago(self, id: str, datos: dict[str, Any]) -> Pago:
        if self.deps.pagos.obtener(id) is None:
            raise NoEncontrado("No encontramos ese pago.")
        return self.deps.pagos.guardar(Pago(**datos, id=id))

    def eliminar_pago(self, id: str) -> None:
        if not self.deps.pagos.eliminar(id):
            raise NoEncontrado("No encontramos ese pago.")

    # ------------------------------------------------------------------ entradas
    def listar_entradas(self) -> list[EntradaVista]:
        hoy = self.deps.reloj.hoy()
        entradas = sorted(self.deps.entradas.listar(), key=lambda e: e.fecha)
        return [EntradaVista(e, e.fecha < hoy) for e in entradas]

    def crear_entrada(self, datos: dict[str, Any]) -> Entrada:
        return self.deps.entradas.guardar(Entrada(**datos))

    def actualizar_entrada(self, id: str, datos: dict[str, Any]) -> Entrada:
        if self.deps.entradas.obtener(id) is None:
            raise NoEncontrado("No encontramos esa entrada.")
        return self.deps.entradas.guardar(Entrada(**datos, id=id))

    def eliminar_entrada(self, id: str) -> None:
        if not self.deps.entradas.eliminar(id):
            raise NoEncontrado("No encontramos esa entrada.")
