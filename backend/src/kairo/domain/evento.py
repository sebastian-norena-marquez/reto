"""Eventos para la pantalla de Actividad."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class TipoEvento(StrEnum):
    ENTRADA_DETECTADA = "entrada_detectada"
    PROPUESTA = "propuesta"
    CONVERSION = "conversion"
    AVISO = "aviso"


@dataclass(frozen=True)
class Evento:
    tipo: TipoEvento
    titulo: str
    instante: datetime
    detalle: str | None = None
    propuesta_id: str | None = None
    datos: dict[str, Any] = field(default_factory=dict)
    id: str | None = None
