"""Dobles en memoria para probar los casos de uso sin SQLite ni red."""

from __future__ import annotations

import copy
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from kairo.application.casos_uso.contexto import Dependencias
from kairo.application.puertos import Interpretacion
from kairo.domain.ajustes import Ajustes
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.evento import Evento
from kairo.domain.propuesta import Conversion
from kairo.infrastructure.historico.trm import TrmSimulada
from kairo.infrastructure.interprete.patrones import InterpretePatrones


class RepoMemoria:
    """Repositorio genérico: guarda copias para que nadie mute lo guardado por accidente."""

    def __init__(self) -> None:
        self._datos: dict[str, Any] = {}

    def listar(self) -> list[Any]:
        return [copy.deepcopy(x) for x in self._datos.values()]

    def obtener(self, id: str) -> Any | None:
        x = self._datos.get(id)
        return copy.deepcopy(x) if x is not None else None

    def guardar(self, entidad: Any) -> Any:
        entidad = copy.deepcopy(entidad)
        if getattr(entidad, "id", None) is None:
            try:
                entidad.id = uuid.uuid4().hex[:8]
            except AttributeError:  # dataclass congelada
                object.__setattr__(entidad, "id", uuid.uuid4().hex[:8])
        self._datos[entidad.id] = entidad
        return copy.deepcopy(entidad)

    def eliminar(self, id: str) -> bool:
        return self._datos.pop(id, None) is not None


class EventosMemoria(RepoMemoria):
    def agregar(self, evento: Evento) -> Evento:
        return self.guardar(evento)

    def recientes(self, limite: int = 50) -> list[Evento]:
        return sorted(self.listar(), key=lambda e: e.instante, reverse=True)[:limite]


class CotizacionesMemoria:
    def __init__(self) -> None:
        self._por_instante: dict[datetime, Cotizacion] = {}

    def agregar(self, cotizaciones: list[Cotizacion]) -> None:
        for c in cotizaciones:
            self._por_instante[c.instante] = c

    def desde(self, instante: datetime) -> list[Cotizacion]:
        return sorted((c for c in self._por_instante.values() if c.instante >= instante), key=lambda c: c.instante)

    def ultima(self) -> Cotizacion | None:
        return max(self._por_instante.values(), key=lambda c: c.instante, default=None)

    def contar(self) -> int:
        return len(self._por_instante)


class ConversionesMemoria:
    def __init__(self) -> None:
        self._por_id: dict[str, Conversion] = {}

    def registrar(self, conversion: Conversion) -> bool:
        if conversion.id_transaccion in self._por_id:
            return False
        self._por_id[conversion.id_transaccion] = conversion
        return True

    def listar(self) -> list[Conversion]:
        return list(self._por_id.values())


class AjustesMemoria:
    def __init__(self) -> None:
        self._ajustes = Ajustes()

    def obtener(self) -> Ajustes:
        return copy.deepcopy(self._ajustes)

    def guardar(self, ajustes: Ajustes) -> Ajustes:
        self._ajustes = copy.deepcopy(ajustes)
        return ajustes


class InterpreteFijo:
    """Intérprete que no entiende nada (para probar la sugerencia de tipos)."""

    async def interpretar(self, texto: str) -> Interpretacion:
        return Interpretacion(None, [], "No entendí.")


def dependencias_memoria(belo: Any, reloj: Any) -> Dependencias:
    return Dependencias(
        cuenta=belo,
        cotizador=belo,
        ejecutor=belo,
        pagos=RepoMemoria(),
        entradas=RepoMemoria(),
        reglas=RepoMemoria(),
        cotizaciones=CotizacionesMemoria(),
        propuestas=RepoMemoria(),
        conversiones=ConversionesMemoria(),
        eventos=EventosMemoria(),
        ajustes=AjustesMemoria(),
        reloj=reloj,
        interprete=InterpretePatrones(),
        historica=TrmSimulada(),
    )


def cotizacion(instante: datetime, compra: str, venta: str | None = None) -> Cotizacion:
    c = Decimal(compra)
    return Cotizacion(instante, c, Decimal(venta) if venta else c - Decimal("82.43"))
