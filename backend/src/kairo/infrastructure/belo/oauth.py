"""OAuth de Belo para una app web: autorización en dos pasos, PKCE y refresh automático.

El proveedor OAuth del SDK `mcp` resuelve todo dentro de una sola petición (abre el navegador
y espera el código en el mismo proceso), lo que no sirve para un backend web: aquí el usuario
sale a Belo desde el frontend y vuelve a `/api/conexion/callback` en otra petición. Por eso el
flujo se implementa con httpx, siguiendo lo que publica el servidor de Belo:

- `https://b2b.belo.app/.well-known/oauth-protected-resource` → servidor de autorización
  (`https://bifrost.belo.app`), cuyos metadatos dan los endpoints de registro, autorización y token.
- Registro dinámico de cliente público (`token_endpoint_auth_method: none`), PKCE S256.
- `state` de un solo uso guardado en el almacén con vencimiento.
- El access token se renueva con el refresh token cuando está por vencer.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx

from kairo.application.errores import AutorizacionInvalida, BeloNoDisponible
from kairo.application.puertos import Reloj

log = logging.getLogger(__name__)

URL_BELO_MCP = "https://b2b.belo.app/mcp"
REDIRECCION_POR_DEFECTO = "http://localhost:8000/api/conexion/callback"

#: Permisos mínimos que Kairo pide a Belo (configurable con `KAIRO_BELO_SCOPES`):
#: - `account:read`: saldos y rendimientos (`belo_get_balances`).
#: - `transactions:read`: movimientos y estado de una conversión (`belo_list_transactions`,
#:   `belo_get_transaction`).
#: - `swaps:execute`: cotizar y confirmar conversiones (`belo_preview_swap`, `belo_confirm_swap`);
#:   la confirmación final siempre la aprueba el usuario con su código en la app de Belo.
#: - `offline_access`: refresh token, para no pedir autorización cada hora.
#: Nada de transferencias, tarjetas, pix, vaults, pagos ni contactos.
SCOPES_BELO = "account:read transactions:read swaps:execute offline_access"

VIGENCIA_ESTADO = timedelta(minutes=10)
MARGEN_REFRESH = timedelta(seconds=60)
TIEMPO_ESPERA = 15.0


def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def pkce() -> tuple[str, str]:
    """`(code_verifier, code_challenge)` con S256 (RFC 7636)."""
    verificador = _b64url(secrets.token_bytes(48))  # 64 caracteres
    return verificador, _b64url(hashlib.sha256(verificador.encode("ascii")).digest())


def _origen(url: str) -> str:
    partes = urlsplit(url)
    return f"{partes.scheme}://{partes.netloc}"


# --------------------------------------------------------------------------- almacén


class AlmacenTokensArchivo:
    """Archivo JSON local (permisos 0600, ignorado por git) con tokens, cliente y `state` pendientes.

    Secciones: `tokens`, `cliente` (registro dinámico) y `pendientes` (`state` → verificador
    PKCE y vencimiento). Conserva la interfaz `TokenStorage` del SDK `mcp`.
    """

    def __init__(self, ruta: Path) -> None:
        self.ruta = Path(ruta)

    def _leer(self) -> dict[str, Any]:
        if not self.ruta.exists():
            return {}
        try:
            return json.loads(self.ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _escribir(self, datos: dict[str, Any]) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.write_text(json.dumps(datos, indent=2), encoding="utf-8")
        self.ruta.chmod(0o600)

    # ------------------------------------------------------------------ genérico
    def obtener(self, seccion: str) -> Any:
        return self._leer().get(seccion)

    def guardar(self, seccion: str, valor: Any) -> None:
        datos = self._leer()
        datos[seccion] = valor
        self._escribir(datos)

    def borrar(self, *secciones: str) -> None:
        datos = self._leer()
        for seccion in secciones:
            datos.pop(seccion, None)
        self._escribir(datos)

    # ------------------------------------------------------------------ TokenStorage del SDK
    async def get_tokens(self):  # noqa: ANN201 - firma del SDK
        from mcp.shared.auth import OAuthToken

        datos = self.obtener("tokens")
        return OAuthToken.model_validate(datos) if datos else None

    async def set_tokens(self, tokens) -> None:  # noqa: ANN001
        self.guardar("tokens", tokens.model_dump(mode="json", exclude_none=True))

    async def get_client_info(self):  # noqa: ANN201
        from mcp.shared.auth import OAuthClientInformationFull

        datos = self.obtener("cliente")
        return OAuthClientInformationFull.model_validate(datos) if datos else None

    async def set_client_info(self, client_info) -> None:  # noqa: ANN001
        self.guardar("cliente", client_info.model_dump(mode="json", exclude_none=True))


# --------------------------------------------------------------------------- adaptador


class OAuthBelo:
    """Implementa `ConexionBelo` y entrega el bearer token vigente a la sesión MCP."""

    def __init__(
        self,
        almacen: AlmacenTokensArchivo,
        reloj: Reloj,
        redireccion: str = REDIRECCION_POR_DEFECTO,
        scopes: str = SCOPES_BELO,
        url_recurso: str = URL_BELO_MCP,
        cliente_http: Callable[[], httpx.AsyncClient] | None = None,
        vigencia_estado: timedelta = VIGENCIA_ESTADO,
    ) -> None:
        self.almacen = almacen
        self.reloj = reloj
        self.redireccion = redireccion
        self.scopes = scopes
        self.url_recurso = url_recurso
        self._cliente_http = cliente_http or (lambda: httpx.AsyncClient(timeout=TIEMPO_ESPERA))
        self.vigencia_estado = vigencia_estado
        self._metadatos: dict[str, Any] | None = None
        self._cerrojo = asyncio.Lock()

    # ------------------------------------------------------------------ HTTP
    async def _pedir(self, metodo: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            async with self._cliente_http() as http:
                return await http.request(metodo, url, **kwargs)
        except httpx.HTTPError as error:
            log.warning("Falla hablando con el servidor de autorización de Belo: %s", error)
            raise BeloNoDisponible(
                "No pudimos hablar con Belo.", accion="Revisa la conexión e intenta de nuevo."
            ) from error

    async def _json(self, url: str) -> dict[str, Any]:
        respuesta = await self._pedir("GET", url)
        if respuesta.status_code != 200:
            raise BeloNoDisponible("Belo no publicó sus datos de autorización.", accion="Intenta más tarde.")
        return respuesta.json()

    async def metadatos(self) -> dict[str, Any]:
        """Endpoints del servidor de autorización (descubiertos una vez y guardados en memoria)."""
        if self._metadatos is None:
            recurso = await self._json(f"{_origen(self.url_recurso)}/.well-known/oauth-protected-resource")
            servidores = recurso.get("authorization_servers") or [_origen(self.url_recurso)]
            emisor = str(servidores[0]).rstrip("/")
            self._metadatos = await self._json(f"{emisor}/.well-known/oauth-authorization-server")
        return self._metadatos

    # ------------------------------------------------------------------ registro
    async def cliente(self) -> dict[str, Any]:
        """Cliente registrado; lo registra (o re-registra si cambió la redirección)."""
        guardado = self.almacen.obtener("cliente")
        if guardado and self.redireccion in guardado.get("redirect_uris", []):
            return guardado
        meta = await self.metadatos()
        if not meta.get("registration_endpoint"):
            raise BeloNoDisponible("Belo no permite registrar a Kairo.", accion="Contacta a Belo.")
        respuesta = await self._pedir(
            "POST",
            meta["registration_endpoint"],
            json={
                "client_name": "Kairo",
                "redirect_uris": [self.redireccion],
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "token_endpoint_auth_method": "none",
                "scope": self.scopes,
            },
        )
        if respuesta.status_code not in (200, 201):
            log.warning("Registro de cliente rechazado (%s): %s", respuesta.status_code, respuesta.text)
            raise BeloNoDisponible("Belo no aceptó registrar a Kairo.", accion="Intenta más tarde.")
        cliente = respuesta.json()
        self.almacen.guardar("cliente", cliente)
        return cliente

    # ------------------------------------------------------------------ ConexionBelo
    async def iniciar(self) -> str:
        meta = await self.metadatos()
        cliente = await self.cliente()
        verificador, reto = pkce()
        estado = secrets.token_urlsafe(32)
        ahora = self.reloj.ahora()
        pendientes = {k: v for k, v in (self.almacen.obtener("pendientes") or {}).items() if self._vigente(v, ahora)}
        pendientes[estado] = {"verificador": verificador, "vence": (ahora + self.vigencia_estado).isoformat()}
        self.almacen.guardar("pendientes", pendientes)
        parametros = {
            "response_type": "code",
            "client_id": cliente["client_id"],
            "redirect_uri": self.redireccion,
            "scope": self.scopes,
            "state": estado,
            "code_challenge": reto,
            "code_challenge_method": "S256",
            "resource": self.url_recurso,
        }
        return f"{meta['authorization_endpoint']}?{urlencode(parametros)}"

    @staticmethod
    def _vigente(pendiente: dict[str, Any], ahora: datetime) -> bool:
        try:
            return datetime.fromisoformat(pendiente["vence"]) > ahora
        except (KeyError, TypeError, ValueError):
            return False

    async def completar(self, codigo: str, estado: str) -> None:
        pendientes = self.almacen.obtener("pendientes") or {}
        pendiente = pendientes.pop(estado, None)
        self.almacen.guardar("pendientes", pendientes)  # un solo uso, salga bien o mal
        if pendiente is None:
            raise AutorizacionInvalida(
                "La autorización no corresponde a una conexión iniciada desde Kairo.",
                accion="Vuelve a conectar Belo desde la app.",
            )
        if not self._vigente(pendiente, self.reloj.ahora()):
            raise AutorizacionInvalida(
                "La autorización tardó demasiado y venció.", accion="Vuelve a conectar Belo desde la app."
            )
        meta = await self.metadatos()
        cliente = await self.cliente()
        respuesta = await self._pedir(
            "POST",
            meta["token_endpoint"],
            data={
                "grant_type": "authorization_code",
                "code": codigo,
                "redirect_uri": self.redireccion,
                "client_id": cliente["client_id"],
                "code_verifier": pendiente["verificador"],
                "resource": self.url_recurso,
            },
        )
        if respuesta.status_code != 200:
            log.warning("Intercambio de código rechazado (%s): %s", respuesta.status_code, respuesta.text)
            raise AutorizacionInvalida("Belo no aceptó la autorización.", accion="Vuelve a conectar Belo.")
        self._guardar_tokens(respuesta.json())

    async def desconectar(self) -> None:
        self.almacen.borrar("tokens", "pendientes")

    async def conectado(self) -> bool:
        tokens = self.almacen.obtener("tokens")
        return bool(tokens and tokens.get("access_token"))

    # ------------------------------------------------------------------ tokens
    def _guardar_tokens(self, datos: dict[str, Any], anterior: dict[str, Any] | None = None) -> None:
        tokens = dict(datos)
        if not tokens.get("refresh_token") and anterior and anterior.get("refresh_token"):
            tokens["refresh_token"] = anterior["refresh_token"]  # Belo puede no rotarlo
        if tokens.get("expires_in") is not None:
            tokens["vence"] = (self.reloj.ahora() + timedelta(seconds=int(tokens["expires_in"]))).isoformat()
        self.almacen.guardar("tokens", tokens)

    def _por_vencer(self, tokens: dict[str, Any]) -> bool:
        if not tokens.get("vence"):
            return False
        return datetime.fromisoformat(tokens["vence"]) - MARGEN_REFRESH <= self.reloj.ahora()

    async def token_acceso(self) -> str:
        """Access token vigente; lo renueva si está por vencer. `BeloNoDisponible` si no hay conexión."""
        async with self._cerrojo:
            tokens = self.almacen.obtener("tokens")
            if not tokens or not tokens.get("access_token"):
                raise BeloNoDisponible("Belo no está conectado.", accion="Conecta tu cuenta de Belo desde la app.")
            if self._por_vencer(tokens):
                tokens = await self._renovar(tokens)
            return tokens["access_token"]

    async def _renovar(self, tokens: dict[str, Any]) -> dict[str, Any]:
        if not tokens.get("refresh_token"):
            self.almacen.borrar("tokens")
            raise BeloNoDisponible("La conexión con Belo venció.", accion="Vuelve a conectar Belo desde la app.")
        meta = await self.metadatos()
        cliente = await self.cliente()
        respuesta = await self._pedir(
            "POST",
            meta["token_endpoint"],
            data={
                "grant_type": "refresh_token",
                "refresh_token": tokens["refresh_token"],
                "client_id": cliente["client_id"],
                "resource": self.url_recurso,
            },
        )
        if respuesta.status_code in (400, 401):
            log.warning("Refresh rechazado (%s): %s", respuesta.status_code, respuesta.text)
            self.almacen.borrar("tokens")
            raise BeloNoDisponible("La conexión con Belo venció.", accion="Vuelve a conectar Belo desde la app.")
        if respuesta.status_code != 200:
            raise BeloNoDisponible("Belo no renovó la conexión.", accion="Intenta de nuevo en un momento.")
        self._guardar_tokens(respuesta.json(), tokens)
        return self.almacen.obtener("tokens")


# --------------------------------------------------------------------------- simulado


class ConexionSimulada:
    """`ConexionBelo` para el modo simulado: el "consentimiento" vuelve directo al callback.

    `iniciar` devuelve la URL del propio callback con `code=simulado` y un `state` válido, así el
    frontend recorre el mismo camino que con Belo real sin salir de Kairo.
    """

    def __init__(self, redireccion: str = REDIRECCION_POR_DEFECTO, conectado: bool = True) -> None:
        self.redireccion = redireccion
        self._conectado = conectado
        self._pendientes: set[str] = set()

    async def iniciar(self) -> str:
        estado = secrets.token_urlsafe(16)
        self._pendientes.add(estado)
        return f"{self.redireccion}?{urlencode({'code': 'simulado', 'state': estado})}"

    async def completar(self, codigo: str, estado: str) -> None:
        if estado not in self._pendientes:
            raise AutorizacionInvalida(
                "La autorización no corresponde a una conexión iniciada desde Kairo.",
                accion="Vuelve a conectar Belo desde la app.",
            )
        self._pendientes.discard(estado)
        self._conectado = True

    async def desconectar(self) -> None:
        self._conectado = False

    async def conectado(self) -> bool:
        return self._conectado
