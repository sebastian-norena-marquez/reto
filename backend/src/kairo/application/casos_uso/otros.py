"""Actividad, ajustes y prueba histórica."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.casos_uso.propuestas import PASO_PESOS
from kairo.application.errores import BeloNoDisponible
from kairo.domain.ajustes import Ajustes
from kairo.domain.dinero import truncar_a
from kairo.domain.evento import Evento
from kairo.domain.prueba_historica import ResultadoPrueba, probar_reglas
from kairo.domain.reglas import Regla, TipoRegla

MONTO_PRUEBA_POR_DEFECTO = Decimal("23000000")


class CasosActividad:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps

    def recientes(self, limite: int = 50) -> list[Evento]:
        return self.deps.eventos.recientes(max(1, min(limite, 200)))


class CasosAjustes:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps

    def obtener(self) -> Ajustes:
        return self.deps.ajustes.obtener()

    def actualizar(self, cambios: dict[str, Any]) -> Ajustes:
        """Actualiza los ajustes. Si cambia la reserva, también la de `proteger_pagos`."""
        actual = self.deps.ajustes.obtener()
        datos = {
            "frecuencia_minutos": actual.frecuencia_minutos,
            "reserva": actual.reserva,
            "avisos": actual.avisos,
            "horizonte_dias": actual.horizonte_dias,
            "avisos_push": actual.avisos_push,
            "avisos_correo": actual.avisos_correo,
            "moneda_reporte": actual.moneda_reporte,
        }
        cambios = {k: v for k, v in cambios.items() if v is not None}
        if "avisos" in cambios:  # el booleano de antes prende o apaga los dos canales
            cambios.setdefault("avisos_push", cambios["avisos"])
            cambios.setdefault("avisos_correo", cambios["avisos"])
        datos.update(cambios)
        nuevos = self.deps.ajustes.guardar(Ajustes(**datos))
        if "reserva" in cambios and cambios["reserva"] is not None:
            for regla in self.deps.reglas.listar():
                if regla.tipo == TipoRegla.PROTEGER_PAGOS:
                    parametros = {**regla.parametros, "reserva": nuevos.reserva}
                    self.deps.reglas.guardar(Regla(regla.tipo, parametros, regla.activa, regla.id))
        return nuevos


class CasosPrueba:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)

    async def ejecutar(self) -> tuple[ResultadoPrueba, str]:
        """Corre las reglas activas sobre la TRM del último año."""
        hoy = self.deps.reloj.hoy()
        trm = await self.deps.historica.serie(hoy - timedelta(days=365), hoy)
        monto = MONTO_PRUEBA_POR_DEFECTO
        try:
            excedente = await self.ctx.excedente()
            limites = self.ctx.limites()
            calculado = truncar_a(excedente.convertible * limites.fraccion, PASO_PESOS)
            if calculado > 0:
                monto = calculado
        except BeloNoDisponible:
            pass
        return probar_reglas(trm, self.ctx.reglas_activas(), monto), self.deps.historica.nombre
