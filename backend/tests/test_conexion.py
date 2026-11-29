"""Pruebas del flujo OAuth web con Belo: un servidor de autorización falso sobre httpx.MockTransport.

No se contacta a Belo ni se abre ningún navegador.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from kairo.application.errores import AutorizacionInvalida, BeloNoDisponible
from kairo.composicion import Config, construir
from kairo.infrastructure.belo.mcp import BeloMcp, SesionMcp
from kairo.infrastructure.belo.oauth import SCOPES_BELO, AlmacenTokensArchivo, OAuthBelo
from kairo.infrastructure.belo.simulado import BeloSimulado
from kairo.interfaces.api.app import crear_app

REDIRECCION = "http://localhost:8000/api/conexion/callback"
FRONTEND = "http://localhost:5173/"
EMISOR = "https://bifrost.belo.app"


def correr(coro):
    return asyncio.run(coro)


def _reto(verificador: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()


class ServidorBeloFalso:
    """Imita los metadatos, el registro dinámico y el endpoint de tokens de Belo."""

    def __init__(self) -> None:
        self.peticiones: list[httpx.Request] = []
        self.registros: list[dict] = []
        self.intercambios: list[dict] = []
        self.retos: dict[str, str] = {}  # state → code_challenge que vio el usuario
        self.rechazar_refresh = False

    def manejar(self, peticion: httpx.Request) -> httpx.Response:
        self.peticiones.append(peticion)
        url = str(peticion.url)
        if url == "https://b2b.belo.app/.well-known/oauth-protected-resource":
            return httpx.Response(200, json={"resource": "https://b2b.belo.app/mcp", "authorization_servers": [EMISOR]})
        if url == f"{EMISOR}/.well-known/oauth-authorization-server":
            return httpx.Response(
                200,
                json={
                    "issuer": EMISOR,
                    "authorization_endpoint": f"{EMISOR}/oauth/authorize",
                    "token_endpoint": f"{EMISOR}/oauth/token",
                    "registration_endpoint": f"{EMISOR}/oauth/register",
                    "grant_types_supported": ["authorization_code", "refresh_token"],
                    "code_challenge_methods_supported": ["S256"],
                    "token_endpoint_auth_methods_supported": ["none"],
                },
            )
        if url == f"{EMISOR}/oauth/register":
            cuerpo = json.loads(peticion.content)
            self.registros.append(cuerpo)
            return httpx.Response(201, json={"client_id": "cliente-kairo", **cuerpo})
        if url == f"{EMISOR}/oauth/token":
            datos = {k: v[0] for k, v in parse_qs(peticion.content.decode()).items()}
            self.intercambios.append(datos)
            if datos.get("client_id") != "cliente-kairo":
                return httpx.Response(401, json={"error": "invalid_client"})
            if datos["grant_type"] == "authorization_code":
                reto_esperado = self.retos.get(datos["code"])
                if reto_esperado is None or _reto(datos["code_verifier"]) != reto_esperado:
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(
                    200,
                    json={
                        "access_token": "acceso-1",
                        "refresh_token": "refresco-1",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                        "scope": SCOPES_BELO,
                    },
                )
            if datos["grant_type"] == "refresh_token":
                if self.rechazar_refresh or datos["refresh_token"] != "refresco-1":
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(
                    200, json={"access_token": "acceso-2", "expires_in": 3600, "token_type": "Bearer"}
                )
        return httpx.Response(404)

    def autorizar(self, url_autorizacion: str, codigo: str = "codigo-ok") -> tuple[str, str]:
        """Simula el consentimiento: Belo recuerda el reto PKCE y devuelve (code, state)."""
        q = {k: v[0] for k, v in parse_qs(urlsplit(url_autorizacion).query).items()}
        self.retos[codigo] = q["code_challenge"]
        return codigo, q["state"]


@pytest.fixture
def servidor() -> ServidorBeloFalso:
    return ServidorBeloFalso()


@pytest.fixture
def almacen(tmp_path) -> AlmacenTokensArchivo:
    return AlmacenTokensArchivo(tmp_path / ".belo-token.json")


@pytest.fixture
def oauth(servidor, almacen, reloj) -> OAuthBelo:
    transporte = httpx.MockTransport(servidor.manejar)
    return OAuthBelo(almacen, reloj, REDIRECCION, cliente_http=lambda: httpx.AsyncClient(transport=transporte))


def _conectar(oauth: OAuthBelo, servidor: ServidorBeloFalso) -> None:
    codigo, estado = servidor.autorizar(correr(oauth.iniciar()))
    correr(oauth.completar(codigo, estado))


# --------------------------------------------------------------------------- adaptador


class TestMinimumScopes:
    def test_default_scopes_are_minimal(self):
        """Solo se piden lectura de cuenta y movimientos, conversiones y refresh."""
        assert SCOPES_BELO.split() == ["account:read", "transactions:read", "swaps:execute", "offline_access"]
        prohibidos = ("transfer", "card", "pix", "vault", "payment", "contact")
        assert not any(p in scope for scope in SCOPES_BELO.split() for p in prohibidos)

    def test_scopes_come_from_environment(self, monkeypatch):
        """`KAIRO_BELO_SCOPES` cambia los permisos pedidos."""
        monkeypatch.setenv("KAIRO_BELO_SCOPES", "account:read  offline_access")
        assert Config.desde_entorno().scopes == "account:read offline_access"


class TestStartAuthorization:
    def test_registers_public_client_and_builds_pkce_url(self, oauth, servidor, almacen):
        """Registra un cliente público con los scopes mínimos y arma la URL con PKCE S256 y state."""
        url = correr(oauth.iniciar())
        [registro] = servidor.registros
        assert registro["redirect_uris"] == [REDIRECCION]
        assert registro["token_endpoint_auth_method"] == "none"
        assert registro["scope"] == SCOPES_BELO
        assert url.startswith(f"{EMISOR}/oauth/authorize?")
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        assert q["client_id"] == "cliente-kairo" and q["redirect_uri"] == REDIRECCION
        assert q["scope"] == SCOPES_BELO and q["code_challenge_method"] == "S256"
        assert q["resource"] == "https://b2b.belo.app/mcp" and q["response_type"] == "code"
        pendiente = almacen.obtener("pendientes")[q["state"]]
        assert _reto(pendiente["verificador"]) == q["code_challenge"]
        assert almacen.obtener("cliente")["client_id"] == "cliente-kairo"

    def test_reuses_registered_client(self, oauth, servidor):
        """El cliente se registra una sola vez y cada inicio usa un state distinto."""
        a, b = correr(oauth.iniciar()), correr(oauth.iniciar())
        assert len(servidor.registros) == 1
        assert parse_qs(urlsplit(a).query)["state"] != parse_qs(urlsplit(b).query)["state"]

    def test_unreachable_server_is_friendly(self, almacen, reloj):
        """Sin red, el inicio falla con un mensaje para la persona."""

        def caido(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("sin red")

        oauth = OAuthBelo(almacen, reloj, cliente_http=lambda: httpx.AsyncClient(transport=httpx.MockTransport(caido)))
        with pytest.raises(BeloNoDisponible):
            correr(oauth.iniciar())


class TestCallback:
    def test_valid_state_exchanges_code_with_verifier(self, oauth, servidor, almacen):
        """Con un state válido cambia el código (con el verificador PKCE) y guarda los tokens."""
        assert not correr(oauth.conectado())
        _conectar(oauth, servidor)
        intercambio = servidor.intercambios[-1]
        assert intercambio["grant_type"] == "authorization_code"
        assert intercambio["redirect_uri"] == REDIRECCION
        assert almacen.obtener("tokens")["access_token"] == "acceso-1"
        assert almacen.obtener("pendientes") == {}
        assert correr(oauth.conectado())

    def test_unknown_state_is_rejected_without_calling_belo(self, oauth, servidor):
        """Un state que Kairo no emitió se rechaza sin pedir tokens."""
        correr(oauth.iniciar())
        with pytest.raises(AutorizacionInvalida):
            correr(oauth.completar("codigo-ok", "state-falso"))
        assert servidor.intercambios == []

    def test_state_is_single_use(self, oauth, servidor):
        """El mismo state no sirve dos veces."""
        codigo, estado = servidor.autorizar(correr(oauth.iniciar()))
        correr(oauth.completar(codigo, estado))
        with pytest.raises(AutorizacionInvalida):
            correr(oauth.completar(codigo, estado))

    def test_expired_state_is_rejected(self, oauth, servidor, reloj):
        """Si el usuario tarda más de 10 minutos, la autorización vence."""
        codigo, estado = servidor.autorizar(correr(oauth.iniciar()))
        reloj.avanzar(minutes=11)
        with pytest.raises(AutorizacionInvalida) as error:
            correr(oauth.completar(codigo, estado))
        assert "venció" in error.value.mensaje
        assert servidor.intercambios == []

    def test_code_rejected_by_belo(self, oauth, servidor):
        """Si Belo no acepta el código, no quedan tokens."""
        _, estado = servidor.autorizar(correr(oauth.iniciar()))
        with pytest.raises(AutorizacionInvalida):
            correr(oauth.completar("otro-codigo", estado))
        assert not correr(oauth.conectado())


class TestAccessToken:
    def test_valid_token_is_reused(self, oauth, servidor):
        """Mientras el token no venza, no se pide otro."""
        _conectar(oauth, servidor)
        antes = len(servidor.intercambios)
        assert correr(oauth.token_acceso()) == "acceso-1"
        assert len(servidor.intercambios) == antes

    def test_expired_token_is_refreshed(self, oauth, servidor, reloj, almacen):
        """Al vencer, se renueva con el refresh token y se conserva el refresh si Belo no lo rota."""
        _conectar(oauth, servidor)
        reloj.avanzar(minutes=59, seconds=30)
        assert correr(oauth.token_acceso()) == "acceso-2"
        assert servidor.intercambios[-1]["grant_type"] == "refresh_token"
        assert almacen.obtener("tokens")["refresh_token"] == "refresco-1"

    def test_rejected_refresh_disconnects(self, oauth, servidor, reloj):
        """Si Belo rechaza el refresh, se borran los tokens y hay que volver a conectar."""
        _conectar(oauth, servidor)
        servidor.rechazar_refresh = True
        reloj.avanzar(hours=2)
        with pytest.raises(BeloNoDisponible) as error:
            correr(oauth.token_acceso())
        assert "conectar" in (error.value.accion or "")
        assert not correr(oauth.conectado())

    def test_without_tokens_asks_to_connect(self, oauth):
        """Sin conexión no hay token y la sesión MCP no sale a la red."""
        with pytest.raises(BeloNoDisponible):
            correr(oauth.token_acceso())
        with pytest.raises(BeloNoDisponible):
            correr(SesionMcp(oauth).llamar("belo_get_balances", {}))


class TestDisconnect:
    def test_disconnect_deletes_tokens(self, oauth, servidor, almacen):
        """Desconectar borra los tokens (el cliente registrado se conserva)."""
        _conectar(oauth, servidor)
        correr(oauth.desconectar())
        assert not correr(oauth.conectado())
        assert almacen.obtener("tokens") is None
        assert almacen.obtener("cliente")["client_id"] == "cliente-kairo"

    def test_mcp_connection_reflects_authorization(self, oauth, servidor, reloj):
        """En modo mcp, sin tokens se reporta desconectado sin llamar a Belo."""

        class Llamador:
            llamadas = 0

            async def llamar(self, nombre, argumentos):
                Llamador.llamadas += 1
                return {"balances": []}

        belo = BeloMcp(Llamador(), reloj, oauth)
        assert correr(belo.conexion()).conectado is False and Llamador.llamadas == 0
        _conectar(oauth, servidor)
        assert correr(belo.conexion()).conectado is True and Llamador.llamadas == 1


# --------------------------------------------------------------------------- API


def _consulta(respuesta) -> dict[str, str]:
    assert respuesta.status_code == 303, respuesta.text
    destino = respuesta.headers["location"]
    assert destino.startswith(FRONTEND)
    return {k: v[0] for k, v in parse_qs(urlsplit(destino).query).items()}


@pytest.fixture
def cliente_simulado(reloj):
    c = construir(Config(db=":memory:", vigilar=False, frontend_url=FRONTEND), reloj=reloj)
    with TestClient(crear_app(c, vigilar=False)) as cliente:
        yield cliente
    c.cerrar()


class TestSimulatedConnectionApi:
    def test_full_flow(self, cliente_simulado):
        """Desconectar, iniciar, pasar por el callback simulado y volver conectado."""
        assert cliente_simulado.post("/api/conexion/desconectar").json()["conectado"] is False
        assert cliente_simulado.get("/api/conexion").json()["conectado"] is False
        url = cliente_simulado.post("/api/conexion/iniciar").json()["url_autorizacion"]
        assert url.startswith(REDIRECCION)
        assert _consulta(cliente_simulado.get(url, follow_redirects=False)) == {"conectado": "1"}
        assert cliente_simulado.get("/api/conexion").json()["conectado"] is True
        actividad = [x["titulo"] for x in cliente_simulado.get("/api/actividad").json()]
        assert "Conectaste tu cuenta de Belo" in actividad

    def test_invalid_state_returns_error_to_frontend(self, cliente_simulado):
        """Un state inválido vuelve al frontend con `?error=` en lenguaje llano."""
        r = cliente_simulado.get("/api/conexion/callback?code=x&state=falso", follow_redirects=False)
        assert "Kairo" in _consulta(r)["error"]

    def test_denied_consent_returns_error(self, cliente_simulado):
        """Si el usuario no autoriza en Belo, el frontend recibe el motivo."""
        r = cliente_simulado.get("/api/conexion/callback?error=access_denied&state=x", follow_redirects=False)
        assert _consulta(r)["error"] == "No autorizaste a Kairo en Belo."


class TestOAuthConnectionApi:
    def test_flow_against_fake_belo(self, oauth, servidor, reloj):
        """Con el adaptador OAuth real y un Belo falso: iniciar, callback y desconectar por la API."""
        belo = BeloSimulado(reloj, autorizacion=oauth)
        c = construir(
            Config(db=":memory:", vigilar=False, frontend_url=FRONTEND), reloj=reloj, belo=belo, conexion=oauth
        )
        with TestClient(crear_app(c, vigilar=False)) as cliente:
            assert cliente.get("/api/conexion").json()["conectado"] is False
            url = cliente.post("/api/conexion/iniciar").json()["url_autorizacion"]
            assert url.startswith(f"{EMISOR}/oauth/authorize?")
            codigo, estado = servidor.autorizar(url)
            vencido = cliente.get(f"/api/conexion/callback?code={codigo}&state=otro", follow_redirects=False)
            assert "error" in _consulta(vencido)
            ok = cliente.get(f"/api/conexion/callback?code={codigo}&state={estado}", follow_redirects=False)
            assert _consulta(ok) == {"conectado": "1"}
            assert cliente.get("/api/conexion").json()["conectado"] is True
            assert cliente.post("/api/conexion/desconectar").json()["conectado"] is False
        c.cerrar()
