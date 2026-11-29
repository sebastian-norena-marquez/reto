"""Intérprete de reglas por patrones (expresiones regulares).

Entiende frases como «compra si baja de 3.450», «2 % bajo el promedio de 7 días»,
«si se mueve más de 1,5 % en un día», «si pierdo 3 %», «deja $17.000.000 de reserva»
o «convierte un tercio por vez». Si no entiende, sugiere tipos de regla.
El puerto `InterpreteReglas` admite más adelante una implementación con Claude.
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from kairo.application.puertos import Interpretacion
from kairo.domain.errores import ReglaInvalida
from kairo.domain.reglas import Regla, TipoRegla

NUMERO = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
RE_PCT = re.compile(NUMERO + r"\s*(?:%|por\s*ciento)")
RE_DIAS = re.compile(r"(\d+)\s*dias?")
RE_UMBRAL = re.compile(
    r"(baja|bajo|cae|caiga|baje|sube|subo|suba|pasa|supera)\s+"
    r"(?:de|a|del|por debajo de|por encima de)?\s*\$?\s*" + NUMERO
)
RE_DINERO = re.compile(r"\$?\s*" + NUMERO + r"\s*(millones|millon|m\b|mil\b)?")

FRACCIONES = {"mitad": "1/2", "tercio": "1/3", "cuarto": "1/4"}
PISTAS: dict[TipoRegla, tuple[str, ...]] = {
    TipoRegla.COMPRAR_BAJO_PROMEDIO: ("compra", "barato", "debajo", "baja"),
    TipoRegla.VENDER_SOBRE_PROMEDIO: ("vend", "caro", "encima", "sube"),
    TipoRegla.UMBRAL: ("avis", "llega", "precio", "tasa"),
    TipoRegla.MOVIMIENTO_DIARIO: ("mueve", "dia", "volatil", "brusco"),
    TipoRegla.PERDIDA_MAXIMA: ("pierd", "perdida", "caen", "cae"),
    TipoRegla.PROTEGER_PAGOS: ("pago", "nomina", "reserva", "toca"),
    TipoRegla.POR_PARTES: ("partes", "poco", "maximo", "vez"),
    TipoRegla.GANANCIA_SOBRE_COSTO: ("costo", "comision", "gananc", "vale la pena"),
}


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar."""
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sin_tildes if not unicodedata.combining(c))


def numero(texto: str) -> Decimal:
    """Lee números en formato colombiano: «3.450» → 3450, «1,5» → 1.5, «3450.5» → 3450.5."""
    texto = texto.strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", texto):
        texto = texto.replace(".", "").replace(",", ".")
    else:
        texto = texto.replace(",", ".")
    try:
        return Decimal(texto)
    except InvalidOperation as error:  # pragma: no cover - el patrón ya lo garantiza
        raise ValueError(texto) from error


def _dinero(texto: str) -> Decimal | None:
    """Encuentra un monto en pesos: «$17.000.000», «17 millones», «17M»."""
    candidatos = []
    for m in RE_DINERO.finditer(texto):
        valor = numero(m.group(1))
        sufijo = (m.group(2) or "").strip()
        if sufijo in ("millones", "millon", "m"):
            valor *= Decimal(1_000_000)
        elif sufijo == "mil":
            valor *= Decimal(1_000)
        candidatos.append(valor)
    grandes = [c for c in candidatos if c >= 1000]
    return max(grandes) if grandes else None


class InterpretePatrones:
    """Implementación de `InterpreteReglas` sin modelos de lenguaje."""

    async def interpretar(self, texto: str) -> Interpretacion:
        t = normalizar(texto)
        try:
            regla = self._leer(t)
        except ReglaInvalida as error:
            return Interpretacion(None, self._sugerir(t), error.mensaje)
        if regla is None:
            return Interpretacion(None, self._sugerir(t), "No entendí la regla. Elige un tipo y la armamos.")
        return Interpretacion(regla, [], f"Entendí: {regla.frase()}.")

    def _leer(self, t: str) -> Regla | None:
        pct = RE_PCT.search(t)
        pct_valor = numero(pct.group(1)) if pct else None
        dias = RE_DIAS.search(t)
        dias_valor = int(dias.group(1)) if dias else None

        if "promedio" in t or "media" in t:
            vender = any(p in t for p in ("vend", "encima", "sobre", "sube", "caro"))
            tipo = TipoRegla.VENDER_SOBRE_PROMEDIO if vender else TipoRegla.COMPRAR_BAJO_PROMEDIO
            if pct_valor is None:
                raise ReglaInvalida("Dime el porcentaje, por ejemplo «2 %».")
            return Regla(tipo, {"pct": pct_valor, "dias": dias_valor or 7})

        if re.search(r"en un dia|en el dia|diari|en 24", t) and pct_valor is not None:
            return Regla(TipoRegla.MOVIMIENTO_DIARIO, {"pct": pct_valor})

        if re.search(r"pierd|perdida|caen|cae\b|caiga", t) and pct_valor is not None:
            return Regla(TipoRegla.PERDIDA_MAXIMA, {"pct": pct_valor})

        if "reserva" in t or re.search(r"no se toca|no toques|proteg|cubr", t):
            reserva = _dinero(RE_DIAS.sub(" ", t)) or Decimal(0)
            return Regla(TipoRegla.PROTEGER_PAGOS, {"dias": dias_valor or 30, "reserva": reserva})

        fraccion = next((f for palabra, f in FRACCIONES.items() if palabra in t), None)
        if fraccion or "por partes" in t:
            return Regla(TipoRegla.POR_PARTES, {"fraccion": fraccion or "1/3"})

        if re.search(r"costo|ida y vuelta|comision", t):
            return Regla(TipoRegla.GANANCIA_SOBRE_COSTO, {})

        umbral = RE_UMBRAL.search(t)
        if umbral:
            verbo, valor = umbral.group(1), numero(umbral.group(2))
            direccion = "baja" if verbo in ("baja", "bajo", "cae", "caiga", "baje") else "sube"
            proponer = bool(re.search(r"compr|vend|sugi|propon", t))
            return Regla(
                TipoRegla.UMBRAL,
                {"direccion": direccion, "tasa": valor, "accion": "proponer" if proponer else "avisar"},
            )
        return None

    @staticmethod
    def _sugerir(t: str) -> list[TipoRegla]:
        puntaje = {tipo: sum(1 for p in pistas if p in t) for tipo, pistas in PISTAS.items()}
        con_pista = [tipo for tipo, _ in sorted(puntaje.items(), key=lambda kv: -kv[1]) if puntaje[tipo] > 0]
        return con_pista or list(TipoRegla)
