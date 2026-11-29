"""Lo que comparten los adaptadores de Claude: instrucciones, esquema de reglas y verificación de cifras."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from kairo.application.puertos import Interpretacion, Turno
from kairo.domain.errores import ReglaInvalida
from kairo.domain.reglas import Regla, TipoRegla

MODELO_CLAUDE = "claude-opus-5-5"

TipoReglaIA = Literal[
    "comprar_bajo_promedio",
    "vender_sobre_promedio",
    "umbral",
    "movimiento_diario",
    "perdida_maxima",
    "proteger_pagos",
    "por_partes",
    "ganancia_sobre_costo",
]

SISTEMA_RESPONDER = """Eres Kairo, el asistente de tesorería multimoneda de una empresa colombiana conectada a Belo \
(saldos en pesos COP y dólares USD/USDT).

Reglas que no se rompen:
- Las cifras salen SIEMPRE de las herramientas de Kairo. No inventes, no estimes ni recalcules montos, tasas \
o fechas: cítalas tal como vienen. Si una cifra no está en lo que consultaste, dilo.
- Solo puedes leer y simular. No puedes cotizar, aprobar, confirmar, guardar ni borrar nada. Si te piden mover \
plata o cambiar una regla, explica que eso lo hace la persona en la app de Kairo (y la confirmación final en Belo).
- Responde en español, claro y breve (2 a 5 frases), para el dueño de una empresa, sin jerga técnica ni \
nombres de herramientas.
- Los montos vienen como cadenas decimales ("69050000"); preséntalos con formato colombiano ($69.050.000)."""

SISTEMA_INTERPRETAR = """Interpretas reglas de tesorería escritas en lenguaje llano (español de Colombia) y las \
conviertes a uno de estos tipos, sin guardarlas:
- comprar_bajo_promedio: pct (porcentaje como texto decimal), dias (entero, por defecto 7)
- vender_sobre_promedio: pct, dias
- umbral: direccion ("baja"|"sube"), tasa (texto decimal en pesos por dólar), accion ("avisar"|"proponer")
- movimiento_diario: pct · perdida_maxima: pct
- proteger_pagos: dias (por defecto 30), reserva (pesos, texto decimal, "0" si no la dice)
- por_partes: fraccion ("1/2"|"1/3"|"1/4") · ganancia_sobre_costo: sin parámetros
Números en formato colombiano: "3.450" es 3450, "1,5" es 1.5, "17 millones" es 17000000.
Deja en null los campos que no aplican. Si no entiendes la regla, entendida=false y sugiere hasta 3 tipos. \
explicacion: una frase corta en español."""

SISTEMA_EXPLICAR = """Explicas en 1 o 2 frases, en español y para el dueño de una empresa, por qué Kairo propone \
una conversión. Usa SOLO las cifras que vienen en el contexto, escritas tal cual; no agregues ninguna otra cifra, \
porcentaje ni fecha. No recomiendes aprobar ni rechazar: explica. Devuelve solo las frases."""


class ReglaIA(BaseModel):
    """Salida estructurada de la IA al interpretar una regla (esquema estricto)."""

    model_config = ConfigDict(extra="forbid")

    entendida: bool
    tipo: TipoReglaIA | None
    pct: str | None = Field(description="Porcentaje como texto decimal, p. ej. '2' o '1.5'.")
    dias: int | None
    direccion: Literal["baja", "sube"] | None
    tasa: str | None = Field(description="Pesos por dólar como texto decimal, p. ej. '3450'.")
    accion: Literal["avisar", "proponer"] | None
    reserva: str | None = Field(description="Pesos como texto decimal, p. ej. '17000000'.")
    fraccion: Literal["1/2", "1/3", "1/4"] | None
    tipos_sugeridos: list[TipoReglaIA]
    explicacion: str


PARAMETROS = ("pct", "dias", "direccion", "tasa", "accion", "reserva", "fraccion")


def esquema_regla() -> dict:
    """JSON Schema de `ReglaIA` para structured outputs."""
    return ReglaIA.model_json_schema()


def a_interpretacion(salida: ReglaIA) -> Interpretacion:
    """Pasa la salida de la IA por el dominio: la regla la valida y la redacta el código, no el modelo."""
    sugeridos = [TipoRegla(t) for t in salida.tipos_sugeridos]
    if not salida.entendida or salida.tipo is None:
        return Interpretacion(None, sugeridos or list(TipoRegla), salida.explicacion or "No entendí la regla.")
    parametros = {k: getattr(salida, k) for k in PARAMETROS if getattr(salida, k) is not None}
    try:
        regla = Regla(TipoRegla(salida.tipo), parametros)
    except ReglaInvalida as error:
        return Interpretacion(None, sugeridos or [TipoRegla(salida.tipo)], error.mensaje)
    return Interpretacion(regla, [], f"Entendí: {regla.frase()}.")


def contexto_en_texto(contexto: dict[str, str]) -> str:
    return "\n".join(f"- {clave}: {valor}" for clave, valor in contexto.items())


def historial_en_texto(historial: list[Turno], pregunta: str) -> str:
    """La conversación previa como texto, para el CLI (que recibe un solo prompt)."""
    lineas = [f"{'Persona' if t.rol == 'usuario' else 'Kairo'}: {t.texto}" for t in historial[-10:]]
    if lineas:
        return "Conversación hasta ahora:\n" + "\n".join(lineas) + f"\n\nNueva pregunta: {pregunta}"
    return pregunta
