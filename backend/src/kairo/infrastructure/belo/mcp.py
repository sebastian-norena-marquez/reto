"""BeloMcp: la cuenta real de Belo por su servidor MCP (streamable HTTP + OAuth).

Regla de oro del servidor: todo movimiento es cotizar (`belo_preview_swap`) → confirmar
(`belo_confirm_swap`), y la confirmación queda esperando que el usuario apruebe con su
código en la app de Belo. Los montos viajan siempre como cadenas decimales.

El adaptador habla con un `LlamadorHerramientas`: en producción, `SesionMcp` (SDK `mcp`)
con el token de `OAuthBelo` (ver `oauth.py`); en pruebas, un doble que devuelve respuestas grabadas.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from kairo.application.errores import BeloNoDisponible, Conflicto
from kairo.application.puertos import (
    ConexionBelo,
    EstadoConexion,
    EstadoTransaccion,
    Movimiento,
    Reloj,
    ResultadoTransaccion,
    Saldo,
)
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.dinero import MONEDA_DE_BELO, Moneda, cadena, decimal_de, redondear
from kairo.domain.errores import MontoInvalido
from kairo.domain.escenarios import Operacion, moneda_destino, moneda_origen
from kairo.domain.propuesta import CotizacionVigente
from kairo.infrastructure.belo.oauth import URL_BELO_MCP, AlmacenTokensArchivo

__all__ = ["URL_BELO_MCP", "AlmacenTokensArchivo", "BeloMcp", "ErrorHerramienta", "SesionMcp", "resultado_a_dict"]

log = logging.getLogger(__name__)

PAR = "USDT/COLt"
MONTO_REFERENCIA = "100"  # USDT que se cotizan para leer la tasa (cotizar no mueve plata)
#: Belo no expone la vía de retiro directo a banco; se estima con la relación observada
#: el 28/11/2026 (3.406,82 / 3.437,11).
FACTOR_DIRECTO = Decimal("3406.82") / Decimal("3437.11")
VIGENCIA_POR_DEFECTO = timedelta(seconds=60)

ESTADOS = {
    "awaiting_approval": EstadoTransaccion.ESPERANDO_CODIGO,
    "pending": EstadoTransaccion.PENDIENTE,
    "processing": EstadoTransaccion.PENDIENTE,
    "success": EstadoTransaccion.EXITOSA,
    "completed": EstadoTransaccion.EXITOSA,
    "failed": EstadoTransaccion.FALLIDA,
    "rejected": EstadoTransaccion.FALLIDA,
    "expired": EstadoTransaccion.FALLIDA,
}


class LlamadorHerramientas(Protocol):
    async def llamar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]: ...


class ErrorHerramienta(Exception):
    """La herramienta respondió con error (`is_error`)."""


# --------------------------------------------------------------------------- lectura


def resultado_a_dict(resultado: Any) -> dict[str, Any]:
    """Convierte un `CallToolResult` en dict: contenido estructurado o el JSON del texto."""
    texto = " ".join(getattr(bloque, "text", "") for bloque in getattr(resultado, "content", None) or []).strip()
    if getattr(resultado, "is_error", False):
        raise ErrorHerramienta(texto or "La herramienta devolvió un error.")
    estructurado = getattr(resultado, "structured_content", None)
    if isinstance(estructurado, dict):
        return estructurado
    if isinstance(estructurado, list):
        return {"items": estructurado}
    if not texto:
        return {}
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError:
        return {"texto": texto}
    return datos if isinstance(datos, dict) else {"items": datos}


def _primero(datos: dict[str, Any], *claves: str) -> Any:
    for clave in claves:
        if clave in datos and datos[clave] not in (None, ""):
            return datos[clave]
    return None


def _decimal(valor: Any) -> Decimal | None:
    if valor is None:
        return None
    try:
        return decimal_de(valor if not isinstance(valor, float) else repr(valor))
    except MontoInvalido:
        return None


def _instante(valor: Any) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None


def _lista(datos: dict[str, Any], *claves: str) -> list[dict[str, Any]]:
    for clave in (*claves, "items", "data"):
        valor = datos.get(clave)
        if isinstance(valor, list):
            return [v for v in valor if isinstance(v, dict)]
    return []


def _estado(datos: dict[str, Any]) -> EstadoTransaccion:
    texto = str(_primero(datos, "status", "state") or "").lower()
    aprobacion = datos.get("approval")
    if isinstance(aprobacion, dict) and str(aprobacion.get("status", "")).lower() in ("rejected", "expired"):
        return EstadoTransaccion.FALLIDA
    return ESTADOS.get(texto, EstadoTransaccion.PENDIENTE)


def _causa(datos: dict[str, Any], aprobacion: dict[str, Any]) -> str:
    """Causa cruda de una falla: estado de la aprobación, código o razón que dé Belo."""
    if str(aprobacion.get("status", "")).lower() in ("rejected", "expired"):
        return str(aprobacion["status"]).lower()
    error = datos.get("error") if isinstance(datos.get("error"), dict) else {}
    valor = _primero(datos, "failureReason", "failure_reason", "reason", "errorCode") or _primero(
        error, "code", "type", "message"
    )
    return str(valor or _primero(datos, "status", "state") or "failed")


# --------------------------------------------------------------------------- adaptador


class BeloMcp:
    """Implementa `CuentaBelo`, `Cotizador` y `EjecutorCambios` sobre el servidor MCP."""

    def __init__(self, llamador: LlamadorHerramientas, reloj: Reloj, autorizacion: ConexionBelo | None = None) -> None:
        self.llamador = llamador
        self.reloj = reloj
        self.autorizacion = autorizacion

    async def _llamar(self, nombre: str, argumentos: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            return await self.llamador.llamar(nombre, argumentos or {})
        except ErrorHerramienta as error:
            raise BeloNoDisponible(
                "Belo rechazó la operación. No se movió plata.", accion="Revisa el detalle e intenta de nuevo."
            ) from error
        except BeloNoDisponible:
            raise
        except Exception as error:  # noqa: BLE001
            log.warning("Falla llamando %s: %s", nombre, error)
            raise BeloNoDisponible(
                "No pudimos hablar con Belo. No se movió plata.", accion="Revisa la conexión e intenta de nuevo."
            ) from error

    # ------------------------------------------------------------------ CuentaBelo
    async def conexion(self) -> EstadoConexion:
        if self.autorizacion is not None and not await self.autorizacion.conectado():
            return EstadoConexion(False, "mcp", "Belo no está conectado. Conéctalo desde la app.")
        try:
            await self._llamar("belo_get_balances")
        except BeloNoDisponible as error:
            return EstadoConexion(False, "mcp", error.mensaje)
        return EstadoConexion(True, "mcp", "Conectado a Belo.")

    async def saldos(self) -> list[Saldo]:
        datos = await self._llamar("belo_get_balances")
        filas = _lista(datos, "balances") or ([datos] if "currency" in datos else [])
        saldos: list[Saldo] = []
        for fila in filas:
            codigo = str(_primero(fila, "currency", "asset", "code") or "")
            moneda = MONEDA_DE_BELO.get(codigo)
            if moneda is None:
                continue
            disponible = _decimal(_primero(fila, "available", "amount", "balance")) or Decimal(0)
            rendimiento = None
            if isinstance(fila.get("yield"), dict):
                y = fila["yield"]
                rendimiento = _decimal(_primero(y, "totalYield", "rate"))
            ganado = Decimal(0)
            if isinstance(fila.get("earned"), dict):
                ganado = _decimal(fila["earned"].get("month")) or Decimal(0)
            saldos.append(Saldo(moneda, disponible, rendimiento, ganado))
        return saldos

    async def movimientos(self, desde: datetime | None = None) -> list[Movimiento]:
        argumentos: dict[str, Any] = {"limit": 100}
        if desde is not None:
            argumentos["from"] = desde.isoformat()
        datos = await self._llamar("belo_list_transactions", argumentos)
        movimientos = []
        for fila in _lista(datos, "transactions"):
            codigo = str(_primero(fila, "currency", "asset") or "")
            movimientos.append(
                Movimiento(
                    str(fila.get("id", "")),
                    str(_primero(fila, "type") or ""),
                    MONEDA_DE_BELO.get(codigo),
                    _decimal(_primero(fila, "amount", "netAmount")) or Decimal(0),
                    str(_primero(fila, "status") or ""),
                    _instante(_primero(fila, "createdAt", "date")) or self.reloj.ahora(),
                    str(_primero(fila, "description") or ""),
                )
            )
        return movimientos

    # ------------------------------------------------------------------ Cotizador
    async def _preview(self, tipo: str, monto: str, moneda: str) -> dict[str, Any]:
        return await self._llamar(
            "belo_preview_swap",
            {"pairCode": PAR, "type": tipo, "quoteAmount": monto, "quoteCurrency": moneda},
        )

    async def tasa_actual(self) -> Cotizacion:
        compra = await self._preview("BUY", MONTO_REFERENCIA, "USDT")
        venta = await self._preview("SELL", MONTO_REFERENCIA, "USDT")
        precio_compra = _decimal(_primero(compra, "price", "rate"))
        precio_venta = _decimal(_primero(venta, "price", "rate"))
        if precio_compra is None or precio_venta is None:
            raise BeloNoDisponible("Belo no devolvió la tasa.", accion="Intenta de nuevo en un momento.")
        return Cotizacion(
            self.reloj.ahora(), precio_compra, precio_venta, (precio_venta * FACTOR_DIRECTO).quantize(Decimal("0.01"))
        )

    async def historial_inicial(self) -> list[Cotizacion]:
        return []  # Belo no da historial: lo arma Kairo cotizando cada N minutos.

    async def cotizar(self, operacion: Operacion, monto: Decimal) -> CotizacionVigente:
        origen, destino = moneda_origen(operacion), moneda_destino(operacion)
        if operacion == Operacion.COMPRAR_USD:
            datos = await self._preview("BUY", cadena(monto), "COLt")
        else:
            datos = await self._preview("SELL", cadena(monto), "USDT")
        id_tx = _primero(datos, "id", "transactionId")
        precio = _decimal(_primero(datos, "price", "rate"))
        if not id_tx or precio is None or precio <= 0:
            raise BeloNoDisponible("Belo no devolvió una cotización válida. No se movió plata.")
        monto_destino = self._monto_destino(datos, operacion, monto, precio)
        vence = _instante(_primero(datos, "expiresAt", "expires_at")) or self.reloj.ahora() + VIGENCIA_POR_DEFECTO
        return CotizacionVigente(str(id_tx), precio, monto, origen, monto_destino, destino, vence)

    @staticmethod
    def _monto_destino(datos: dict[str, Any], operacion: Operacion, monto: Decimal, precio: Decimal) -> Decimal:
        """Lee el monto que se recibe; si la respuesta no lo trae, lo calcula con el precio."""
        destino = moneda_destino(operacion)
        codigo = "USDT" if destino == Moneda.USD else "COLt"
        for clave in ("baseAmount", "quoteAmount", "receiveAmount", "toAmount", "amountOut"):
            valor = datos.get(clave)
            if isinstance(valor, dict) and valor.get("currency") == codigo:
                encontrado = _decimal(valor.get("amount"))
                if encontrado is not None:
                    return encontrado
        for pierna in _lista(datos, "legs"):
            if pierna.get("currency") == codigo:
                encontrado = _decimal(pierna.get("amount"))
                if encontrado is not None:
                    return encontrado
        if operacion == Operacion.COMPRAR_USD:
            return redondear(monto / precio, Moneda.USD)
        return redondear(monto * precio, Moneda.COP)

    # ------------------------------------------------------------------ EjecutorCambios
    async def confirmar(self, id_transaccion: str) -> ResultadoTransaccion:
        datos = await self._llamar("belo_confirm_swap", {"transactionId": id_transaccion})
        enlace = _primero(datos, "approvalUrl", "url", "link")
        estado = _estado(datos)
        if enlace and estado == EstadoTransaccion.PENDIENTE:
            estado = EstadoTransaccion.ESPERANDO_CODIGO
        if estado == EstadoTransaccion.FALLIDA:
            raise Conflicto("Belo no aceptó la conversión. No se movió plata.", accion="Pide una cotización nueva.")
        return ResultadoTransaccion(id_transaccion, estado, None, str(enlace) if enlace else None)

    async def consultar(self, id_transaccion: str) -> ResultadoTransaccion:
        datos = await self._llamar("belo_get_transaction", {"transactionId": id_transaccion})
        estado = _estado(datos)
        detalle = causa = None
        if estado == EstadoTransaccion.FALLIDA:
            aprobacion = datos.get("approval") if isinstance(datos.get("approval"), dict) else {}
            causa = _causa(datos, aprobacion)
            if aprobacion.get("status") == "rejected":
                detalle = "La rechazaste en la app de Belo. No se movió plata."
            elif aprobacion.get("status") == "expired":
                detalle = "Venció sin tu código. No se movió plata."
            elif "insufficient" in causa.lower():
                detalle = "No alcanzó el saldo en Belo. No se movió plata."
            else:
                detalle = "Belo no pudo completar la conversión."
        return ResultadoTransaccion(id_transaccion, estado, detalle, causa=causa)


# --------------------------------------------------------------------------- sesión real


class ProveedorToken(Protocol):
    async def token_acceso(self) -> str: ...


class SesionMcp:
    """Llamador real: abre una sesión MCP por llamada con el bearer token de `OAuthBelo`.

    Una sesión por llamada evita compartir el grupo de tareas del transporte entre
    peticiones. La autorización la hace el usuario desde la app (`/api/conexion/iniciar`);
    aquí solo se pide el token vigente, que se renueva solo cuando vence.
    """

    def __init__(self, credenciales: ProveedorToken, url: str = URL_BELO_MCP) -> None:
        self.credenciales = credenciales
        self.url = url

    async def llamar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        from mcp import Client
        from mcp.client.streamable_http import streamable_http_client
        from mcp.shared._httpx_utils import create_mcp_http_client

        token = await self.credenciales.token_acceso()
        async with create_mcp_http_client(headers={"Authorization": f"Bearer {token}"}) as http:
            async with Client(streamable_http_client(self.url, http_client=http)) as cliente:
                resultado = await cliente.call_tool(nombre, argumentos)
        return resultado_a_dict(resultado)
