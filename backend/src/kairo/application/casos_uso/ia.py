"""IA conectable: qué proveedor está activo, conectarlo, preguntarle y usarlo con caída a patrones.

La IA razona y explica; las cifras siempre salen del dominio. Si la IA falla, Kairo sigue con el
intérprete por patrones y las explicaciones con plantilla, e indica `fuente: "patrones"`.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Literal

from kairo.application.errores import DatosInvalidos, ErrorKairo
from kairo.application.puertos import (
    AsistenteIA,
    Cifrador,
    ConfigIA,
    FabricaAsistentes,
    Herramienta,
    Interpretacion,
    ProveedorIA,
    RepositorioConfigIA,
    Respuesta,
    Turno,
)
from kairo.domain import formato
from kairo.domain.dinero import Moneda
from kairo.domain.escenarios import Operacion
from kairo.domain.propuesta import Propuesta

log = logging.getLogger(__name__)

Fuente = Literal["ia", "patrones"]
VERBO = {Operacion.COMPRAR_USD: "comprar dólares", Operacion.VENDER_USD: "vender dólares"}


@dataclass(frozen=True)
class EstadoIA:
    proveedor: ProveedorIA
    conectado: bool
    modelo: str | None
    disponible_local: bool


@dataclass(frozen=True)
class Explicacion:
    texto: str
    fuente: Fuente


def _monto(valor, moneda: Moneda) -> str:
    return formato.pesos(valor) if moneda == Moneda.COP else formato.dolares(valor)


def contexto_propuesta(p: Propuesta) -> dict[str, str]:
    """Hechos de la propuesta, ya formateados por el dominio: la IA solo puede usar estas cifras."""
    contexto = {
        "operacion": VERBO[p.operacion],
        "monto": _monto(p.monto, p.moneda),
        "motivo": " ".join(p.motivo),
        "estado": p.estado.value,
    }
    if p.escenarios is not None:
        x = p.escenarios
        contexto |= {
            "precio": formato.tasa(x.precio),
            "recibes": _monto(x.recibes, x.moneda_destino),
            "costo_ida_vuelta": formato.pesos(x.costo_ida_vuelta),
            "si_sube_a": f"{formato.tasa(x.sube.tasa)} → diferencia {formato.pesos(x.sube.diferencia)}",
            "si_baja_a": f"{formato.tasa(x.baja.tasa)} → diferencia {formato.pesos(x.baja.diferencia)}",
        }
    return contexto


def explicacion_plantilla(contexto: dict[str, str]) -> str:
    """Una o dos frases armadas solo con las cifras del contexto (sin IA)."""
    frase = f"Kairo propone {contexto.get('operacion', 'convertir')} por {contexto.get('monto', 'el monto indicado')}"
    motivo = contexto.get("motivo")
    frase += f" porque {motivo[0].lower() + motivo[1:]}" if motivo else ""
    frase = frase.rstrip(".") + "."
    if contexto.get("recibes") and contexto.get("precio"):
        frase += f" A {contexto['precio']} recibirías {contexto['recibes']}"
        if contexto.get("costo_ida_vuelta"):
            frase += f"; deshacerlo costaría {contexto['costo_ida_vuelta']}"
        frase += "."
    return frase


_CIFRA = re.compile(r"\d[\d.,]*\d|\d")


def _normalizar_cifra(texto: str) -> str:
    return re.sub(r"[.,]", "", texto).lstrip("0") or "0"


def cifras_ajenas(texto: str, contexto: dict[str, str]) -> set[str]:
    """Cifras del texto que no aparecen en el contexto: si hay, la explicación se descarta."""
    permitidas = {_normalizar_cifra(c) for valor in contexto.values() for c in _CIFRA.findall(valor)}
    return {c for c in (_normalizar_cifra(x) for x in _CIFRA.findall(texto)) if c not in permitidas}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class CasosIA:
    def __init__(
        self,
        repositorio: RepositorioConfigIA,
        cifrador: Cifrador,
        fabrica: FabricaAsistentes,
        herramientas: list[Herramienta],
        proveedor_por_defecto: ProveedorIA = ProveedorIA.NINGUNA,
        token_mcp_entorno: str | None = None,
    ) -> None:
        self.repositorio = repositorio
        self.cifrador = cifrador
        self.fabrica = fabrica
        self.herramientas = herramientas
        self.por_defecto = proveedor_por_defecto
        self.token_mcp_entorno = token_mcp_entorno or None
        self._activo: tuple[ConfigIA, AsistenteIA] | None = None
        self._explicaciones: dict[tuple[str, str, str], Explicacion] = {}

    # ------------------------------------------------------------------ configuración
    def _config(self) -> ConfigIA:
        return self.repositorio.obtener() or ConfigIA(self.por_defecto)

    def estado(self) -> EstadoIA:
        config = self._config()
        local = self.fabrica.local_disponible()
        match config.proveedor:
            case ProveedorIA.CLAUDE_LOCAL:
                return EstadoIA(config.proveedor, local, None, local)
            case ProveedorIA.CLAUDE_API:
                conectado = config.api_key_cifrada is not None
                modelo = self.asistente().modelo if conectado else None
                return EstadoIA(config.proveedor, conectado, modelo, local)
        return EstadoIA(ProveedorIA.NINGUNA, False, None, local)

    def asistente(self) -> AsistenteIA:
        """El adaptador activo (se rearma solo si cambió la configuración)."""
        config = self._config()
        if self._activo is None or self._activo[0] != config:
            api_key = self.cifrador.descifrar(config.api_key_cifrada) if config.api_key_cifrada else None
            proveedor = config.proveedor
            if proveedor == ProveedorIA.CLAUDE_API and not api_key:
                proveedor = ProveedorIA.NINGUNA
            self._activo = (config, self.fabrica.crear(proveedor, api_key))
            self._explicaciones.clear()
        return self._activo[1]

    async def conectar(self, proveedor: str, api_key: str | None = None) -> EstadoIA:
        try:
            elegido = ProveedorIA(proveedor)
        except ValueError as error:
            raise DatosInvalidos(
                "Ese proveedor de IA no existe.", accion="Elige ninguna, claude_local o claude_api."
            ) from error
        actual = self._config()
        cifrada: str | None = None
        match elegido:
            case ProveedorIA.CLAUDE_API:
                api_key = (api_key or "").strip()
                if api_key:
                    await self.fabrica.validar_api_key(api_key)
                    cifrada = self.cifrador.cifrar(api_key)
                elif actual.api_key_cifrada:
                    cifrada = actual.api_key_cifrada  # reusa la key ya guardada
                else:
                    raise DatosInvalidos("Falta la API key de Claude.", accion="Pégala para conectar.")
            case ProveedorIA.CLAUDE_LOCAL:
                if not self.fabrica.local_disponible():
                    raise DatosInvalidos(
                        "No encontramos Claude Code en este computador.",
                        accion="Instálalo e inicia sesión con `claude`, o conecta Claude con tu API key.",
                    )
        self.repositorio.guardar(replace(actual, proveedor=elegido, api_key_cifrada=cifrada))
        self._activo = None
        self._explicaciones.clear()
        return self.estado()

    def desconectar(self) -> EstadoIA:
        actual = self._config()
        self.repositorio.guardar(replace(actual, proveedor=ProveedorIA.NINGUNA, api_key_cifrada=None))
        self._activo = None
        self._explicaciones.clear()
        return self.estado()

    # ------------------------------------------------------------------ usos
    async def interpretar_regla(
        self, texto: str, base: Callable[[str], Awaitable[Interpretacion]]
    ) -> tuple[Interpretacion, Fuente]:
        """Interpreta con la IA activa; si no hay o falla, con `base` (el intérprete por patrones)."""
        asistente = self.asistente()
        if asistente.proveedor != ProveedorIA.NINGUNA and texto.strip():
            try:
                return await asistente.interpretar_regla(texto.strip()), "ia"
            except ErrorKairo as error:
                log.warning("La IA no interpretó la regla, sigo con patrones: %s", error.mensaje)
        return await base(texto), "patrones"

    async def explicar_propuesta(self, propuesta: Propuesta) -> Explicacion:
        contexto = contexto_propuesta(propuesta)
        asistente = self.asistente()
        clave = (propuesta.id or "", propuesta.estado.value, asistente.proveedor.value)
        if clave in self._explicaciones:
            return self._explicaciones[clave]
        explicacion = Explicacion(explicacion_plantilla(contexto), "patrones")
        if asistente.proveedor != ProveedorIA.NINGUNA:
            try:
                texto = (await asistente.explicar_propuesta(contexto)).strip()
                ajenas = cifras_ajenas(texto, contexto)
                if texto and not ajenas:
                    explicacion = Explicacion(texto, "ia")
                elif ajenas:
                    log.warning("La IA usó cifras que no venían del dominio (%s); uso la plantilla.", ajenas)
            except ErrorKairo as error:
                log.warning("La IA no explicó la propuesta, uso la plantilla: %s", error.mensaje)
        self._explicaciones[clave] = explicacion
        return explicacion

    async def preguntar(self, pregunta: str, historial: list[Turno]) -> Respuesta:
        pregunta = (pregunta or "").strip()
        if not pregunta:
            raise DatosInvalidos("Escribe tu pregunta.", accion="Por ejemplo: «¿cuánto excedente tengo?».")
        return await self.asistente().responder(pregunta, historial, self.herramientas)

    # ------------------------------------------------------------------ token del MCP HTTP
    def token_configurado(self) -> bool:
        return bool(self.token_mcp_entorno) or self._config().token_mcp_hash is not None

    def token_valido(self, token: str | None) -> bool:
        if not token:
            return False
        if self.token_mcp_entorno and hmac.compare_digest(token, self.token_mcp_entorno):
            return True
        guardado = self._config().token_mcp_hash
        return guardado is not None and hmac.compare_digest(_hash(token), guardado)

    def generar_token(self) -> str:
        """Token nuevo para el MCP HTTP; se guarda solo su hash y se muestra una vez."""
        token = "kairo_" + secrets.token_urlsafe(32)
        self.repositorio.guardar(replace(self._config(), token_mcp_hash=_hash(token)))
        return token
