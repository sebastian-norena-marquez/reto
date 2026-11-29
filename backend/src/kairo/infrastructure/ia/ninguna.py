"""Sin IA: el intérprete por patrones y explicaciones con plantilla."""

from __future__ import annotations

from kairo.application.casos_uso.ia import explicacion_plantilla
from kairo.application.puertos import (
    Herramienta,
    Interpretacion,
    InterpreteReglas,
    ProveedorIA,
    Respuesta,
    Turno,
)
from kairo.infrastructure.interprete.patrones import InterpretePatrones

SIN_IA = (
    "Todavía no hay una IA conectada. Conéctala en Ajustes → Conecta tu IA "
    "(Claude con tu API key, o el Claude Code de este computador para la demo)."
)


class AsistenteNinguno:
    """Implementación de `AsistenteIA` sin modelos de lenguaje."""

    proveedor = ProveedorIA.NINGUNA
    modelo: str | None = None

    def __init__(self, interprete: InterpreteReglas | None = None) -> None:
        self.interprete = interprete or InterpretePatrones()

    async def interpretar_regla(self, texto: str) -> Interpretacion:
        return await self.interprete.interpretar(texto)

    async def explicar_propuesta(self, contexto: dict[str, str]) -> str:
        return explicacion_plantilla(contexto)

    async def responder(self, pregunta: str, historial: list[Turno], herramientas: list[Herramienta]) -> Respuesta:
        return Respuesta(SIN_IA, [])
