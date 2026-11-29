"""Puertos: interfaces que la infraestructura implementa.

Los adaptadores de Belo son asíncronos (hablan por red); los repositorios son síncronos.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from kairo.domain.ajustes import Ajustes
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.dinero import Moneda
from kairo.domain.escenarios import Operacion
from kairo.domain.evento import Evento
from kairo.domain.propuesta import Conversion, CotizacionVigente, Propuesta
from kairo.domain.reglas import Regla, TipoRegla

# --------------------------------------------------------------------------- Belo


@dataclass(frozen=True)
class EstadoConexion:
    conectado: bool
    modo: str  # "simulado" | "mcp"
    detalle: str
    cuenta: str | None = None


@dataclass(frozen=True)
class Saldo:
    moneda: Moneda
    disponible: Decimal
    rendimiento_anual: Decimal | None  # porcentaje; None = no rinde
    ganado_mes: Decimal = Decimal(0)


@dataclass(frozen=True)
class Movimiento:
    id: str
    tipo: str  # deposit | withdrawal | swap | transfer | ...
    moneda: Moneda | None
    monto: Decimal
    estado: str
    instante: datetime
    descripcion: str = ""


class EstadoTransaccion(StrEnum):
    ESPERANDO_CODIGO = "esperando_codigo"
    PENDIENTE = "pendiente"
    EXITOSA = "exitosa"
    FALLIDA = "fallida"


@dataclass(frozen=True)
class ResultadoTransaccion:
    id_transaccion: str
    estado: EstadoTransaccion
    detalle: str | None = None
    enlace: str | None = None  # enlace de aprobación en Belo, si lo da
    causa: str | None = None  # causa cruda de la falla según Belo (código o estado de la aprobación)


class CuentaBelo(Protocol):
    async def conexion(self) -> EstadoConexion: ...
    async def saldos(self) -> list[Saldo]: ...
    async def movimientos(self, desde: datetime | None = None) -> list[Movimiento]: ...


class ConexionBelo(Protocol):
    """Autorización de Kairo en Belo (OAuth en dos pasos, desde la app web).

    `iniciar` da la URL a la que el frontend manda al usuario; Belo vuelve al callback con
    `code` y `state`, y `completar` cambia el código por tokens.
    """

    async def iniciar(self) -> str:
        """URL de autorización de Belo (con PKCE y `state` de un solo uso)."""
        ...

    async def completar(self, codigo: str, estado: str) -> None:
        """Valida el `state` y cambia el código por tokens; `AutorizacionInvalida` si no cuadra."""
        ...

    async def desconectar(self) -> None:
        """Borra los tokens: Kairo deja de hablar con Belo hasta que lo vuelvas a conectar."""
        ...

    async def conectado(self) -> bool:
        """Si hay tokens guardados (no valida contra Belo)."""
        ...


class RepositorioConexion(Protocol):
    """Lo que Kairo recuerda de la conexión con Belo (no los tokens)."""

    def conectada_desde(self) -> datetime | None: ...
    def marcar_conectada(self, instante: datetime) -> None: ...


class Cotizador(Protocol):
    async def tasa_actual(self) -> Cotizacion:
        """Tasa de compra y venta ahora (cotiza sin mover plata)."""
        ...

    async def cotizar(self, operacion: Operacion, monto: Decimal) -> CotizacionVigente:
        """Cotización vigente (~60 s) para convertir `monto` en la moneda de origen."""
        ...

    async def historial_inicial(self) -> list[Cotizacion]:
        """Serie para arrancar sin historia (el simulado la trae; el real, vacía)."""
        ...


class EjecutorCambios(Protocol):
    async def confirmar(self, id_transaccion: str) -> ResultadoTransaccion:
        """Confirma la cotización; Belo queda esperando el código del usuario."""
        ...

    async def consultar(self, id_transaccion: str) -> ResultadoTransaccion: ...


# --------------------------------------------------------------------------- repositorios


class RepositorioPagos(Protocol):
    def listar(self) -> list[Pago]: ...
    def obtener(self, id: str) -> Pago | None: ...
    def guardar(self, pago: Pago) -> Pago: ...
    def eliminar(self, id: str) -> bool: ...


class RepositorioEntradas(Protocol):
    def listar(self) -> list[Entrada]: ...
    def obtener(self, id: str) -> Entrada | None: ...
    def guardar(self, entrada: Entrada) -> Entrada: ...
    def eliminar(self, id: str) -> bool: ...


class RepositorioReglas(Protocol):
    def listar(self) -> list[Regla]: ...
    def obtener(self, id: str) -> Regla | None: ...
    def guardar(self, regla: Regla) -> Regla: ...
    def eliminar(self, id: str) -> bool: ...


class RepositorioCotizaciones(Protocol):
    def agregar(self, cotizaciones: list[Cotizacion]) -> None: ...
    def desde(self, instante: datetime) -> list[Cotizacion]: ...
    def ultima(self) -> Cotizacion | None: ...
    def contar(self) -> int: ...


class RepositorioPropuestas(Protocol):
    def listar(self) -> list[Propuesta]: ...
    def obtener(self, id: str) -> Propuesta | None: ...
    def guardar(self, propuesta: Propuesta) -> Propuesta: ...


class RepositorioConversiones(Protocol):
    def registrar(self, conversion: Conversion) -> bool:
        """Guarda la conversión; `False` si ese id de transacción ya estaba."""
        ...

    def listar(self) -> list[Conversion]: ...


class RepositorioEventos(Protocol):
    def agregar(self, evento: Evento) -> Evento: ...
    def recientes(self, limite: int = 50) -> list[Evento]: ...


class RepositorioAjustes(Protocol):
    def obtener(self) -> Ajustes: ...
    def guardar(self, ajustes: Ajustes) -> Ajustes: ...


# --------------------------------------------------------------------------- otros


class Reloj(Protocol):
    def ahora(self) -> datetime: ...
    def hoy(self) -> date: ...


@dataclass(frozen=True)
class Interpretacion:
    """Resultado de leer una regla escrita en lenguaje llano."""

    regla: Regla | None
    tipos_sugeridos: list[TipoRegla] = field(default_factory=list)
    explicacion: str = ""


class InterpreteReglas(Protocol):
    """Texto → regla. Hoy por patrones; listo para una implementación con Claude."""

    async def interpretar(self, texto: str) -> Interpretacion: ...


class FuenteHistorica(Protocol):
    """TRM diaria del último año."""

    nombre: str

    async def serie(self, desde: date, hasta: date) -> list[tuple[date, Decimal]]: ...


# --------------------------------------------------------------------------- IA


class ProveedorIA(StrEnum):
    """Qué IA razona y explica por Kairo. Las cifras siempre salen del dominio."""

    NINGUNA = "ninguna"
    CLAUDE_LOCAL = "claude_local"
    CLAUDE_API = "claude_api"


@dataclass(frozen=True)
class Turno:
    """Un mensaje previo de la conversación con Kairo."""

    rol: str  # "usuario" | "kairo"
    texto: str


@dataclass(frozen=True)
class Respuesta:
    """Lo que contesta la IA y qué herramientas (de solo lectura) consultó para hacerlo."""

    texto: str
    herramientas_usadas: list[str] = field(default_factory=list)


Herramienta = Callable[..., Awaitable[str]]
"""Función asíncrona tipada que consulta Kairo y devuelve JSON (texto). La misma implementación
se expone por MCP y se entrega al adaptador de Claude por API. Ninguna mueve plata."""


class AsistenteIA(Protocol):
    """La IA que interpreta reglas, explica propuestas y responde preguntas.

    Regla de oro: razona y explica; nunca recibe una herramienta que confirme movimientos de plata.
    """

    proveedor: ProveedorIA
    modelo: str | None

    async def interpretar_regla(self, texto: str) -> Interpretacion:
        """Texto → regla (sin guardarla) o tipos sugeridos si no entiende."""
        ...

    async def explicar_propuesta(self, contexto: dict[str, str]) -> str:
        """Una o dos frases; solo puede usar las cifras que vienen en `contexto`."""
        ...

    async def responder(self, pregunta: str, historial: list[Turno], herramientas: list[Herramienta]) -> Respuesta:
        """Contesta usando las herramientas de lectura y simulación de Kairo."""
        ...


@dataclass(frozen=True)
class ConfigIA:
    """Lo que se guarda de la IA conectada. La API key va cifrada y nunca sale por la API."""

    proveedor: ProveedorIA = ProveedorIA.NINGUNA
    api_key_cifrada: str | None = None
    token_mcp_hash: str | None = None  # sha256 del token del MCP HTTP generado por Kairo


class RepositorioConfigIA(Protocol):
    def obtener(self) -> ConfigIA | None: ...
    def guardar(self, config: ConfigIA) -> ConfigIA: ...


class Cifrador(Protocol):
    """Cifrado simétrico local para secretos guardados en la base."""

    def cifrar(self, texto: str) -> str: ...
    def descifrar(self, cifrado: str) -> str: ...


class FabricaAsistentes(Protocol):
    """Arma el adaptador de cada proveedor y valida credenciales."""

    def crear(self, proveedor: ProveedorIA, api_key: str | None = None) -> AsistenteIA: ...

    def local_disponible(self) -> bool:
        """Si el CLI `claude` está instalado en esta máquina."""
        ...

    async def validar_api_key(self, api_key: str) -> None:
        """Una llamada mínima al proveedor; `DatosInvalidos` si la key no sirve."""
        ...
