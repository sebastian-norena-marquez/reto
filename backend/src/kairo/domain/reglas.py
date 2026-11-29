"""Reglas del dueño y su evaluación sobre una serie de cotizaciones.

Las reglas de señal se evalúan sobre la tasa de compra y cuentan **cruces**: el momento en
que la condición pasa de falsa a verdadera, no cada punto en que se cumple.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Any

from kairo.domain import formato
from kairo.domain.cotizacion import Cotizacion, PuntoLinea, Serie, promedios_moviles
from kairo.domain.dinero import CIEN, decimal_de
from kairo.domain.errores import MontoInvalido, ReglaInvalida


class TipoRegla(StrEnum):
    COMPRAR_BAJO_PROMEDIO = "comprar_bajo_promedio"
    VENDER_SOBRE_PROMEDIO = "vender_sobre_promedio"
    UMBRAL = "umbral"
    MOVIMIENTO_DIARIO = "movimiento_diario"
    PERDIDA_MAXIMA = "perdida_maxima"
    PROTEGER_PAGOS = "proteger_pagos"
    POR_PARTES = "por_partes"
    GANANCIA_SOBRE_COSTO = "ganancia_sobre_costo"


#: Reglas que se disparan con la tasa. Las demás son límites que se aplican al proponer.
TIPOS_SENAL = frozenset(
    {
        TipoRegla.COMPRAR_BAJO_PROMEDIO,
        TipoRegla.VENDER_SOBRE_PROMEDIO,
        TipoRegla.UMBRAL,
        TipoRegla.MOVIMIENTO_DIARIO,
        TipoRegla.PERDIDA_MAXIMA,
    }
)

FRACCIONES = {"1/2": "la mitad", "1/3": "un tercio", "1/4": "un cuarto"}
DIAS_PERDIDA = 7  # ventana del máximo reciente para `perdida_maxima` sin precio de referencia


# --------------------------------------------------------------------------- parámetros


def _pct(valor: Any, nombre: str = "pct") -> Decimal:
    try:
        pct = decimal_de(valor)
    except MontoInvalido as error:
        raise ReglaInvalida(f"El porcentaje «{valor}» no es válido.") from error
    if not (Decimal(0) < pct <= Decimal(50)):
        raise ReglaInvalida("El porcentaje debe estar entre 0 y 50 %.", accion="Revisa el porcentaje.")
    return pct


def _dias(valor: Any) -> int:
    if isinstance(valor, bool):
        raise ReglaInvalida("Los días deben ser un número entero.")
    try:
        dias = int(str(valor))
    except ValueError as error:
        raise ReglaInvalida(f"«{valor}» no es un número de días.") from error
    if not 1 <= dias <= 365:
        raise ReglaInvalida("Los días deben estar entre 1 y 365.")
    return dias


def _positivo(valor: Any, nombre: str, permite_cero: bool = False) -> Decimal:
    try:
        numero = decimal_de(valor)
    except MontoInvalido as error:
        raise ReglaInvalida(f"El valor de {nombre} no es válido.") from error
    if numero < 0 or (numero == 0 and not permite_cero):
        raise ReglaInvalida(f"El valor de {nombre} debe ser mayor que cero.")
    return numero


def fraccion_decimal(fraccion: str) -> Decimal:
    """`"1/3"` → `Decimal(1) / 3`; también acepta decimales como `"0.25"`."""
    if "/" in fraccion:
        num, _, den = fraccion.partition("/")
        return decimal_de(num) / decimal_de(den)
    return decimal_de(fraccion)


def _fraccion(valor: Any) -> str:
    texto = str(valor).strip()
    try:
        f = fraccion_decimal(texto)
    except (MontoInvalido, ArithmeticError) as error:
        raise ReglaInvalida(f"La fracción «{valor}» no es válida.") from error
    if not (Decimal(0) < f <= 1):
        raise ReglaInvalida("La fracción debe estar entre 0 y 1.")
    return texto


def _opcion(valor: Any, opciones: set[str], nombre: str) -> str:
    texto = str(valor).strip().lower()
    if texto not in opciones:
        raise ReglaInvalida(f"{nombre} debe ser una de: {', '.join(sorted(opciones))}.")
    return texto


def normalizar_parametros(tipo: TipoRegla, parametros: dict[str, Any]) -> dict[str, Any]:
    """Valida los parámetros de un tipo de regla y los deja con sus tipos de Python."""
    p = dict(parametros or {})

    def requerido(nombre: str) -> Any:
        if nombre not in p or p[nombre] in (None, ""):
            raise ReglaInvalida(f"Falta «{nombre}» para esta regla.", accion="Completa la regla.")
        return p[nombre]

    match tipo:
        case TipoRegla.COMPRAR_BAJO_PROMEDIO | TipoRegla.VENDER_SOBRE_PROMEDIO:
            return {"pct": _pct(requerido("pct")), "dias": _dias(p.get("dias", 7))}
        case TipoRegla.UMBRAL:
            return {
                "direccion": _opcion(requerido("direccion"), {"baja", "sube"}, "La dirección"),
                "tasa": _positivo(requerido("tasa"), "la tasa"),
                "accion": _opcion(p.get("accion") or "avisar", {"avisar", "proponer"}, "La acción"),
            }
        case TipoRegla.MOVIMIENTO_DIARIO | TipoRegla.PERDIDA_MAXIMA:
            return {"pct": _pct(requerido("pct"))}
        case TipoRegla.PROTEGER_PAGOS:
            return {
                "dias": _dias(p.get("dias", 30)),
                "reserva": _positivo(p.get("reserva", "0"), "la reserva", permite_cero=True),
            }
        case TipoRegla.POR_PARTES:
            return {"fraccion": _fraccion(requerido("fraccion"))}
        case TipoRegla.GANANCIA_SOBRE_COSTO:
            return {}
    raise ReglaInvalida(f"Tipo de regla desconocido: {tipo}.")  # pragma: no cover


# --------------------------------------------------------------------------- regla


@dataclass
class Regla:
    """Criterio del dueño para la plata que sobra."""

    tipo: TipoRegla
    parametros: dict[str, Any] = field(default_factory=dict)
    activa: bool = True
    id: str | None = None

    def __post_init__(self) -> None:
        try:
            self.tipo = TipoRegla(self.tipo)
        except ValueError as error:
            raise ReglaInvalida(f"No conozco el tipo de regla «{self.tipo}».") from error
        self.parametros = normalizar_parametros(self.tipo, self.parametros)

    @property
    def es_senal(self) -> bool:
        return self.tipo in TIPOS_SENAL

    def frase(self) -> str:
        """La regla dicha en lenguaje llano."""
        p = self.parametros
        match self.tipo:
            case TipoRegla.COMPRAR_BAJO_PROMEDIO:
                return (
                    f"Comprar dólares si están {formato.porcentaje(p['pct'])} por debajo "
                    f"del promedio de {p['dias']} días"
                )
            case TipoRegla.VENDER_SOBRE_PROMEDIO:
                return (
                    f"Vender dólares si están {formato.porcentaje(p['pct'])} por encima "
                    f"del promedio de {p['dias']} días"
                )
            case TipoRegla.UMBRAL:
                verbo = "baja de" if p["direccion"] == "baja" else "sube de"
                if p["accion"] == "proponer":
                    que = "comprar" if p["direccion"] == "baja" else "vender"
                    inicio = f"Proponerme {que} dólares"
                else:
                    inicio = "Avisarme"
                return f"{inicio} si el dólar {verbo} {formato.tasa(p['tasa']).removesuffix(',00')}"
            case TipoRegla.MOVIMIENTO_DIARIO:
                return f"Avisarme si el dólar se mueve más de {formato.porcentaje(p['pct'])} en un día"
            case TipoRegla.PERDIDA_MAXIMA:
                return f"Avisarme si compré dólares y caen {formato.porcentaje(p['pct'])}"
            case TipoRegla.PROTEGER_PAGOS:
                return (
                    f"No tocar los pagos de los próximos {p['dias']} días y dejar "
                    f"{formato.pesos(p['reserva'])} de reserva"
                )
            case TipoRegla.POR_PARTES:
                nombre = FRACCIONES.get(p["fraccion"], p["fraccion"])
                return f"Convertir máximo {nombre} del excedente por vez"
            case TipoRegla.GANANCIA_SOBRE_COSTO:
                return "Solo sugerir si la ganancia supera el costo de ida y vuelta"
        return self.tipo.value  # pragma: no cover


# --------------------------------------------------------------------------- evaluación


@dataclass(frozen=True)
class Condicion:
    """Resultado de evaluar una regla en un punto de la serie."""

    cumple: bool | None  # None: no hay historia suficiente
    linea: Decimal | None  # umbral de la regla en ese punto (para graficarlo)
    referencia: Decimal | None = None  # promedio, máximo o tasa previa usada


@dataclass(frozen=True)
class Disparo:
    """Un cruce: la regla pasó de no cumplirse a cumplirse."""

    instante: datetime
    precio: Decimal
    linea: Decimal | None
    regla_id: str | None = None


def condicion_en(regla: Regla, serie: Serie, i: int, referencia: Decimal | None = None) -> Condicion:
    """Evalúa la regla en el punto `i` de la serie, con la tasa de compra.

    `referencia` (opcional) es el precio de compra de una posición abierta, para
    `perdida_maxima`; sin ella se usa el máximo de los últimos 7 días.
    """
    punto = serie[i]
    precio = punto.compra
    p = regla.parametros
    match regla.tipo:
        case TipoRegla.COMPRAR_BAJO_PROMEDIO | TipoRegla.VENDER_SOBRE_PROMEDIO:
            promedio = serie.promedio(punto.instante, p["dias"])
            if promedio is None:
                return Condicion(None, None)
            if regla.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO:
                linea = promedio * (1 - p["pct"] / CIEN)
                return Condicion(precio < linea, linea, promedio)
            linea = promedio * (1 + p["pct"] / CIEN)
            return Condicion(precio > linea, linea, promedio)
        case TipoRegla.UMBRAL:
            tasa = p["tasa"]
            cumple = precio < tasa if p["direccion"] == "baja" else precio > tasa
            return Condicion(cumple, tasa, tasa)
        case TipoRegla.MOVIMIENTO_DIARIO:
            previo = serie.anterior_a(punto.instante - timedelta(days=1))
            if previo is None or punto.instante - previo.instante > timedelta(days=2):
                return Condicion(None, None)
            cambio = abs(precio / previo.compra - 1) * CIEN
            return Condicion(cambio > p["pct"], None, previo.compra)
        case TipoRegla.PERDIDA_MAXIMA:
            base = referencia
            if base is None:
                base = serie.maximo(punto.instante, DIAS_PERDIDA)
            if base is None:
                return Condicion(None, None)
            linea = base * (1 - p["pct"] / CIEN)
            return Condicion(precio < linea, linea, base)
    return Condicion(None, None)


def disparos(
    regla: Regla,
    cotizaciones: Serie | Sequence[Cotizacion],
    desde: datetime | None = None,
    referencia: Decimal | None = None,
) -> list[Disparo]:
    """Los cruces de la regla desde `desde` (o en toda la serie)."""
    serie = cotizaciones if isinstance(cotizaciones, Serie) else Serie(cotizaciones)
    if not regla.es_senal or not len(serie):
        return []
    inicio = serie.indice_desde(desde) if desde else 0
    resultado: list[Disparo] = []
    previa = False
    for i in range(inicio, len(serie)):
        cond = condicion_en(regla, serie, i, referencia)
        cumple = bool(cond.cumple)
        if cumple and not previa:
            resultado.append(Disparo(serie[i].instante, serie[i].compra, cond.linea, regla.id))
        previa = cumple
    return resultado


def linea_movil(
    regla: Regla,
    serie: Serie,
    puntos: Sequence[Cotizacion],
    referencia: Decimal | None = None,
) -> list[PuntoLinea]:
    """El umbral de la regla punto a punto (lo mismo que `condicion_en(...).linea`).

    Para las reglas sobre el promedio es un umbral móvil; para `umbral`, la tasa fija. Las
    reglas sin línea (`movimiento_diario` y las que no son señal) dan valores `None`.
    """
    p = regla.parametros
    instantes = [c.instante for c in puntos]
    match regla.tipo:
        case TipoRegla.COMPRAR_BAJO_PROMEDIO | TipoRegla.VENDER_SOBRE_PROMEDIO:
            factor = 1 - p["pct"] / CIEN if regla.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO else 1 + p["pct"] / CIEN
            promedios = promedios_moviles(serie, instantes, p["dias"])
            valores = [None if x is None else x * factor for x in promedios]
        case TipoRegla.UMBRAL:
            valores = [p["tasa"]] * len(instantes)
        case TipoRegla.PERDIDA_MAXIMA:
            valores = []
            for instante in instantes:
                base = referencia if referencia is not None else serie.maximo(instante, DIAS_PERDIDA)
                valores.append(None if base is None else base * (1 - p["pct"] / CIEN))
        case _:
            valores = [None] * len(instantes)
    return [PuntoLinea(i, v) for i, v in zip(instantes, valores, strict=True)]


@dataclass(frozen=True)
class EstadoRegla:
    """Cómo está una regla de señal en el último punto de la serie."""

    regla_id: str | None
    cumple: bool
    cruza_ahora: bool  # se cumple ahora y no se cumplía en el punto anterior
    precio: Decimal | None
    linea: Decimal | None
    referencia: Decimal | None
    brecha_pct: Decimal | None  # distancia al promedio/referencia, en la dirección de la regla
    faltan: Decimal | None  # pesos que le faltan a la tasa para cruzar la línea


def estado_actual(
    regla: Regla, cotizaciones: Serie | Sequence[Cotizacion], referencia: Decimal | None = None
) -> EstadoRegla:
    serie = cotizaciones if isinstance(cotizaciones, Serie) else Serie(cotizaciones)
    if not regla.es_senal or not len(serie):
        return EstadoRegla(regla.id, False, False, None, None, None, None, None)
    ultimo = len(serie) - 1
    cond = condicion_en(regla, serie, ultimo, referencia)
    previa = condicion_en(regla, serie, ultimo - 1, referencia) if ultimo > 0 else Condicion(False, None)
    precio = serie[ultimo].compra
    cumple = bool(cond.cumple)
    brecha = faltan = None
    if cond.referencia:
        if regla.tipo in (TipoRegla.COMPRAR_BAJO_PROMEDIO, TipoRegla.PERDIDA_MAXIMA):
            brecha = (1 - precio / cond.referencia) * CIEN
        elif regla.tipo == TipoRegla.VENDER_SOBRE_PROMEDIO:
            brecha = (precio / cond.referencia - 1) * CIEN
        elif regla.tipo == TipoRegla.MOVIMIENTO_DIARIO:
            brecha = abs(precio / cond.referencia - 1) * CIEN
    if cond.linea is not None:
        faltan = abs(precio - cond.linea) if not cumple else Decimal(0)
    return EstadoRegla(
        regla.id, cumple, cumple and not bool(previa.cumple), precio, cond.linea, cond.referencia, brecha, faltan
    )
