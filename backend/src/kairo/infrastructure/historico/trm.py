"""TRM diaria: simulada (sin red) o desde datos abiertos de Colombia (datos.gov.co)."""

from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import Decimal

import httpx

from kairo.application.errores import BeloNoDisponible

URL_DATOS_ABIERTOS = "https://www.datos.gov.co/resource/32sa-8pi3.json"


class TrmSimulada:
    """Serie diaria determinista que termina cerca de la tasa del brief."""

    nombre = "TRM simulada (sin conexión)"

    async def serie(self, desde: date, hasta: date) -> list[tuple[date, Decimal]]:
        semilla = 11
        ruido = 0.0
        puntos: list[tuple[date, Decimal]] = []
        total = (hasta - desde).days
        for i in range(total + 1):
            semilla = (semilla * 16807) % 2147483647
            ruido = 0.8 * ruido + (semilla / 2147483647 - 0.5) * 30
            t = i / max(total, 1)
            tendencia = 4050 - 560 * t  # de ≈ 4.050 hace un año a ≈ 3.490 hoy
            ciclo = 70 * math.sin(t * math.pi * 9) + 35 * math.sin(t * math.pi * 23)
            valor = Decimal(str(round(tendencia + ciclo + ruido, 2)))
            puntos.append((desde + timedelta(days=i), valor))
        return puntos


class TrmDatosAbiertos:
    """TRM oficial publicada por la Superintendencia Financiera en datos.gov.co."""

    nombre = "TRM oficial (datos.gov.co)"

    def __init__(self, cliente: httpx.AsyncClient | None = None, url: str = URL_DATOS_ABIERTOS) -> None:
        self.cliente = cliente
        self.url = url
        self._cache: dict[tuple[date, date], list[tuple[date, Decimal]]] = {}

    async def serie(self, desde: date, hasta: date) -> list[tuple[date, Decimal]]:
        if (desde, hasta) in self._cache:
            return self._cache[(desde, hasta)]
        parametros = {
            "$select": "valor,vigenciadesde,vigenciahasta",
            "$where": (
                f"vigenciadesde >= '{desde.isoformat()}T00:00:00' AND vigenciadesde <= '{hasta.isoformat()}T23:59:59'"
            ),
            "$order": "vigenciadesde",
            "$limit": "2000",
        }
        try:
            if self.cliente is not None:
                respuesta = await self.cliente.get(self.url, params=parametros)
            else:
                async with httpx.AsyncClient(timeout=20) as cliente:
                    respuesta = await cliente.get(self.url, params=parametros)
            respuesta.raise_for_status()
            filas = respuesta.json()
        except (httpx.HTTPError, ValueError) as error:
            raise BeloNoDisponible("No pudimos traer la TRM histórica.", accion="Intenta más tarde.") from error
        serie = self.expandir(filas, desde, hasta)
        self._cache[(desde, hasta)] = serie
        return serie

    @staticmethod
    def expandir(filas: list[dict], desde: date, hasta: date) -> list[tuple[date, Decimal]]:
        """Una TRM vale de `vigenciadesde` a `vigenciahasta` (fines de semana incluidos)."""
        por_dia: dict[date, Decimal] = {}
        for fila in filas:
            inicio = date.fromisoformat(str(fila["vigenciadesde"])[:10])
            fin = date.fromisoformat(str(fila.get("vigenciahasta") or fila["vigenciadesde"])[:10])
            valor = Decimal(str(fila["valor"]))
            dia = inicio
            while dia <= fin:
                if desde <= dia <= hasta:
                    por_dia[dia] = valor
                dia += timedelta(days=1)
        return sorted(por_dia.items())
