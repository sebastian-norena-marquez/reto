"""Tarea periódica: cada N minutos (según ajustes) cotiza y evalúa las reglas."""

from __future__ import annotations

import asyncio
import logging

from kairo.application.casos_uso.vigilancia import Vigilancia
from kairo.application.puertos import RepositorioAjustes

log = logging.getLogger(__name__)


class Vigilante:
    def __init__(self, vigilancia: Vigilancia, ajustes: RepositorioAjustes) -> None:
        self.vigilancia = vigilancia
        self.ajustes = ajustes
        self._tarea: asyncio.Task[None] | None = None

    async def _bucle(self) -> None:
        while True:
            espera = self.ajustes.obtener().frecuencia_minutos * 60
            await asyncio.sleep(espera)
            try:
                resumen = await self.vigilancia.ciclo()
                if resumen.error:
                    log.warning("Revisión sin cotización: %s", resumen.error)
            except Exception:  # noqa: BLE001 - la tarea no se debe morir
                log.exception("Falló la revisión periódica")

    def iniciar(self) -> None:
        if self._tarea is None:
            self._tarea = asyncio.create_task(self._bucle(), name="kairo-vigilante")

    async def detener(self) -> None:
        if self._tarea is not None:
            self._tarea.cancel()
            try:
                await self._tarea
            except asyncio.CancelledError:
                pass
            self._tarea = None
