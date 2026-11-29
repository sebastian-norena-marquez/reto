"""Pruebas de la capa de IA y del servidor MCP de Kairo (sin invocar el CLI real ni la API de Anthropic)."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import anthropic
import httpx2
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from kairo.application.casos_uso.ia import cifras_ajenas, explicacion_plantilla
from kairo.application.errores import Conflicto, DatosInvalidos, IANoDisponible
from kairo.application.puertos import Interpretacion, ProveedorIA, Respuesta
from kairo.composicion import Config, construir
from kairo.domain.reglas import Regla, TipoRegla
from kairo.infrastructure.ia import claude_local as modulo_local
from kairo.infrastructure.ia.cifrado import CifradorFernet, clave_local
from kairo.infrastructure.ia.claude_api import AsistenteClaudeApi, validar_api_key
from kairo.infrastructure.ia.claude_local import AsistenteClaudeLocal
from kairo.infrastructure.ia.comun import ReglaIA, a_interpretacion
from kairo.infrastructure.ia.ninguna import SIN_IA, AsistenteNinguno
from kairo.interfaces.api.app import crear_app
from kairo.interfaces.herramientas import NOMBRES
from kairo.interfaces.mcp.servidor import crear_servidor_mcp

PELIGROSAS = ("aprobar", "cotizar", "confirmar", "guardar", "borrar", "eliminar", "crear", "descartar", "transfer")
ACEPTA_MCP = {"accept": "application/json, text/event-stream", "mcp-protocol-version": "2025-06-18"}


# --------------------------------------------------------------------------- dobles


class AsistenteFalso:
    """Asistente programable: responde lo que se le diga o falla con `IANoDisponible`."""

    def __init__(self, proveedor=ProveedorIA.CLAUDE_API, falla=False, texto="Explicación con $23.000.000."):
        self.proveedor = proveedor
        self.modelo = "claude-opus-5-5"
        self.falla = falla
        self.texto = texto
        self.herramientas_recibidas: list = []

    async def interpretar_regla(self, texto):
        if self.falla:
            raise IANoDisponible("caída")
        return Interpretacion(Regla(TipoRegla.MOVIMIENTO_DIARIO, {"pct": "3"}), [], "Entendí.")

    async def explicar_propuesta(self, contexto):
        if self.falla:
            raise IANoDisponible("caída")
        return self.texto

    async def responder(self, pregunta, historial, herramientas):
        self.herramientas_recibidas = herramientas
        resultado = json.loads(await herramientas[0]())
        return Respuesta(f"Tu excedente es {resultado['cobertura']['excedente']['valor']}.", ["kairo_resumen_hoy"])


class FabricaFalsa:
    def __init__(self, asistente=None, local=True):
        self.asistente = asistente or AsistenteFalso()
        self.local = local
        self.keys_validadas: list[str] = []

    def crear(self, proveedor, api_key=None):
        if proveedor == ProveedorIA.NINGUNA:
            return AsistenteNinguno()
        self.asistente.proveedor = proveedor
        return self.asistente

    def local_disponible(self):
        return self.local

    async def validar_api_key(self, api_key):
        if api_key == "sk-mala":
            raise DatosInvalidos("La API key de Claude no es válida.")
        self.keys_validadas.append(api_key)


@pytest.fixture
def fabrica():
    return FabricaFalsa()


@pytest.fixture
def contenedor(reloj, fabrica):
    c = construir(Config(db=":memory:", vigilar=False, mcp_token="token-del-entorno"), reloj=reloj, fabrica_ia=fabrica)
    yield c
    c.cerrar()


@pytest.fixture
def cliente(contenedor):
    with TestClient(crear_app(contenedor, vigilar=False)) as cliente:
        yield cliente


def _llamar(servidor, nombre, argumentos=None):
    resultado = asyncio.run(servidor.call_tool(nombre, argumentos or {}))
    return json.loads(resultado.content[0].text)


# --------------------------------------------------------------------------- MCP


class TestMcpTools:
    @pytest.fixture
    def servidor(self, contenedor):
        asyncio.run(contenedor.arrancar())
        return crear_servidor_mcp(lambda: contenedor)

    def test_lists_only_read_and_simulation_tools(self, servidor):
        """El MCP expone exactamente las herramientas de lectura y simulación, todas marcadas como solo lectura."""
        herramientas = asyncio.run(servidor.list_tools())
        assert [h.name for h in herramientas] == list(NOMBRES)
        assert all(h.annotations.read_only_hint and not h.annotations.destructive_hint for h in herramientas)
        assert all(h.description for h in herramientas)

    def test_no_dangerous_write_tool(self, servidor):
        """Ninguna herramienta aprueba, cotiza, confirma, guarda ni borra."""
        nombres = [h.name for h in asyncio.run(servidor.list_tools())]
        assert not [n for n in nombres if any(p in n for p in PELIGROSAS)]

    def test_today_summary_amounts_as_strings(self, servidor):
        """El resumen trae las cifras del dominio como cadenas decimales."""
        datos = _llamar(servidor, "kairo_resumen_hoy")
        assert datos["saldo_total"] == "228523859"
        assert datos["cobertura"]["excedente"]["valor"] == "69050000"
        assert "lineas" not in datos["cobertura"]["monedas"][0]

    def test_coverage_and_rate(self, servidor):
        """Cobertura con detalle y tasa sin la serie completa."""
        assert _llamar(servidor, "kairo_cobertura", {"dias": 30})["cubierta"] is True
        tasa = _llamar(servidor, "kairo_tasa", {"rango": "24h"})
        assert tasa["actual"]["compra"] == "3519.54" and "serie" not in tasa and tasa["puntos_en_serie"] > 0

    def test_lists(self, servidor):
        """Pagos, entradas, reglas, propuestas, actividad y prueba histórica responden."""
        assert _llamar(servidor, "kairo_listar_pagos")
        assert _llamar(servidor, "kairo_listar_entradas")
        assert len(_llamar(servidor, "kairo_listar_reglas")) == 6
        [propuesta] = _llamar(servidor, "kairo_listar_propuestas", {"abiertas": True})
        assert _llamar(servidor, "kairo_ver_propuesta", {"id": propuesta["id"]})["monto"] == "23000000"
        assert isinstance(_llamar(servidor, "kairo_actividad", {"limite": 5}), list)
        assert "neto" in _llamar(servidor, "kairo_prueba_historica")

    def test_simulate_extra_payment(self, servidor, contenedor):
        """Un pago extra baja el neto en pesos y no queda guardado."""
        antes = len(contenedor.deps.pagos.listar())
        datos = _llamar(servidor, "kairo_simular_escenario", {"pago_extra_monto": "100000000"})
        actual, simulada = datos["actual"]["monedas"][0], datos["simulada"]["monedas"][0]
        assert int(simulada["neto"]) == int(actual["neto"]) - 100000000
        assert simulada["cubierta"] is False
        assert len(contenedor.deps.pagos.listar()) == antes

    def test_simulate_late_inflow(self, servidor, contenedor):
        """Una entrada que se atrasa fuera del rango deja de contar en la cobertura simulada."""
        entrada = next(e for e in contenedor.deps.entradas.listar() if e.moneda.value == "COP")
        datos = _llamar(servidor, "kairo_simular_escenario", {"entrada_id": entrada.id, "dias_atraso": 200})
        cop = datos["simulada"]["monedas"][0]
        assert int(cop["entradas"]) == int(datos["actual"]["monedas"][0]["entradas"]) - int(entrada.monto)

    def test_propose_rule_does_not_save(self, servidor, contenedor):
        """Proponer una regla devuelve la interpretación sin guardarla."""
        datos = _llamar(servidor, "kairo_proponer_regla", {"texto": "avísame si baja de 3.450"})
        assert datos["entendida"] is True and datos["guardada"] is False
        assert len(contenedor.deps.reglas.listar()) == 6

    def test_rule_preview(self, servidor):
        """La vista previa cuenta disparos sin guardar."""
        datos = _llamar(servidor, "kairo_vista_previa_regla", {"tipo": "movimiento_diario", "parametros": {"pct": "1"}})
        assert datos["veces"] is not None

    def test_errors_come_back_as_json(self, servidor):
        """Un error de Kairo vuelve como JSON legible, sin plata movida."""
        datos = _llamar(servidor, "kairo_ver_propuesta", {"id": "no-existe"})
        assert datos["se_movio_plata"] is False and "propuesta" in datos["error"]


class TestMcpHttp:
    def _listar(self, cliente, token=None):
        cabeceras = dict(ACEPTA_MCP)
        if token:
            cabeceras["authorization"] = f"Bearer {token}"
        return cliente.post(
            "/mcp", headers=cabeceras, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        )

    def test_rejects_without_token(self, cliente):
        """Sin token el MCP HTTP responde 401 con el formato de error de Kairo."""
        respuesta = self._listar(cliente)
        assert respuesta.status_code == 401
        assert respuesta.json()["error"]["se_movio_plata"] is False
        assert self._listar(cliente, "token-falso").status_code == 401

    def test_generated_token_works_and_is_shown_once(self, cliente):
        """El token generado sirve, se muestra solo al generarlo y el anterior deja de servir."""
        assert cliente.get("/api/mcp/conexion").json()["token"] is None
        primero = cliente.post("/api/mcp/token").json()
        assert primero["token"].startswith("kairo_")
        assert primero["config_http"]["mcpServers"]["kairo"]["headers"]["Authorization"] == f"Bearer {primero['token']}"
        respuesta = self._listar(cliente, primero["token"])
        assert respuesta.status_code == 200
        assert [t["name"] for t in respuesta.json()["result"]["tools"]] == list(NOMBRES)
        segundo = cliente.post("/api/mcp/token").json()["token"]
        assert self._listar(cliente, primero["token"]).status_code == 401
        assert self._listar(cliente, segundo).status_code == 200
        conexion = cliente.get("/api/mcp/conexion").json()
        assert conexion["token"] is None and conexion["token_configurado"] is True
        assert conexion["url"].endswith("/mcp")
        assert conexion["config_stdio"]["mcpServers"]["kairo"]["args"][-1] == "kairo-mcp"

    def test_environment_token(self, cliente):
        """`KAIRO_MCP_TOKEN` también abre el MCP HTTP."""
        assert self._listar(cliente, "token-del-entorno").status_code == 200

    def test_tool_call_over_http(self, cliente):
        """Una llamada de herramienta por HTTP devuelve las cifras del dominio."""
        token = cliente.post("/api/mcp/token").json()["token"]
        respuesta = cliente.post(
            "/mcp",
            headers={**ACEPTA_MCP, "authorization": f"Bearer {token}"},
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "kairo_cobertura", "arguments": {"dias": 45}},
            },
        )
        datos = json.loads(respuesta.json()["result"]["content"][0]["text"])
        assert datos["excedente"]["valor"] == "69050000"


# --------------------------------------------------------------------------- API de IA


class TestAiApi:
    def test_default_is_none(self, cliente):
        """Por defecto no hay IA conectada."""
        assert cliente.get("/api/ia").json() == {
            "proveedor": "ninguna",
            "conectado": False,
            "modelo": None,
            "disponible_local": True,
        }

    def test_connect_api_key_encrypted_and_never_returned(self, cliente, contenedor, fabrica):
        """La key se valida, se guarda cifrada y nunca vuelve en la respuesta."""
        respuesta = cliente.put("/api/ia", json={"proveedor": "claude_api", "api_key": "sk-ant-secreta"})
        assert respuesta.status_code == 200, respuesta.text
        assert respuesta.json()["conectado"] is True and respuesta.json()["modelo"] == "claude-opus-5-5"
        assert "sk-ant-secreta" not in respuesta.text
        assert fabrica.keys_validadas == ["sk-ant-secreta"]
        [(crudo,)] = contenedor.base.ejecutar("SELECT datos FROM configuracion WHERE clave = 'ia'")
        assert "sk-ant-secreta" not in crudo
        assert "sk-ant-secreta" not in cliente.get("/api/ia").text

    def test_invalid_key_is_not_saved(self, cliente):
        """Una key que no pasa la validación da 422 y no cambia el proveedor."""
        respuesta = cliente.put("/api/ia", json={"proveedor": "claude_api", "api_key": "sk-mala"})
        assert respuesta.status_code == 422
        assert cliente.get("/api/ia").json()["proveedor"] == "ninguna"

    def test_api_requires_key(self, cliente):
        """Claude por API sin key es un error de validación."""
        assert cliente.put("/api/ia", json={"proveedor": "claude_api"}).status_code == 422

    def test_disconnect_deletes_key(self, cliente, contenedor):
        """DELETE vuelve a `ninguna` y borra la key."""
        cliente.put("/api/ia", json={"proveedor": "claude_api", "api_key": "sk-ant-secreta"})
        assert cliente.delete("/api/ia").json()["proveedor"] == "ninguna"
        assert contenedor.ia._config().api_key_cifrada is None

    def test_local_unavailable(self, reloj):
        """Sin el CLI `claude`, no se puede elegir el modo local."""
        c = construir(Config(db=":memory:", vigilar=False), reloj=reloj, fabrica_ia=FabricaFalsa(local=False))
        with TestClient(crear_app(c, vigilar=False)) as cliente:
            assert cliente.get("/api/ia").json()["disponible_local"] is False
            assert cliente.put("/api/ia", json={"proveedor": "claude_local"}).status_code == 422
        c.cerrar()

    def test_ask_without_ai(self, cliente):
        """Sin IA, «Pregúntale a Kairo» dice que no hay IA conectada."""
        cuerpo = cliente.post("/api/ia/preguntar", json={"pregunta": "¿cuánto excedente tengo?"}).json()
        assert cuerpo == {"respuesta": SIN_IA, "herramientas_usadas": [], "proveedor": "ninguna"}

    def test_ask_with_ai_uses_kairo_tools(self, cliente, fabrica):
        """Con IA, la respuesta usa las herramientas de Kairo (las cifras salen del dominio)."""
        cliente.put("/api/ia", json={"proveedor": "claude_local"})
        cuerpo = cliente.post(
            "/api/ia/preguntar",
            json={"pregunta": "¿cuánto excedente tengo?", "historial": [{"rol": "usuario", "texto": "hola"}]},
        ).json()
        assert cuerpo["respuesta"] == "Tu excedente es 69050000."
        assert cuerpo["herramientas_usadas"] == ["kairo_resumen_hoy"] and cuerpo["proveedor"] == "claude_local"
        assert [h.__name__ for h in fabrica.asistente.herramientas_recibidas] == list(NOMBRES)

    def test_ask_validates(self, cliente):
        """Pregunta vacía o historial mal formado → 422."""
        assert cliente.post("/api/ia/preguntar", json={"pregunta": ""}).status_code == 422
        assert cliente.post("/api/ia/preguntar", json={"pregunta": "x", "historial": [{"rol": "x"}]}).status_code == 422

    def test_interpret_uses_ai_or_falls_back(self, cliente, fabrica):
        """Interpretar usa la IA activa; si falla, cae a patrones e indica la fuente."""
        texto = {"texto": "avísame si baja de 3.450"}
        assert cliente.post("/api/reglas/interpretar", json=texto).json()["fuente"] == "patrones"
        cliente.put("/api/ia", json={"proveedor": "claude_local"})
        cuerpo = cliente.post("/api/reglas/interpretar", json=texto).json()
        assert cuerpo["fuente"] == "ia" and cuerpo["regla"]["tipo"] == "movimiento_diario"
        fabrica.asistente.falla = True
        cuerpo = cliente.post("/api/reglas/interpretar", json=texto).json()
        assert cuerpo["fuente"] == "patrones" and cuerpo["regla"]["tipo"] == "umbral"

    def test_proposal_explanation(self, cliente, fabrica):
        """La explicación sale de la IA si solo usa cifras del dominio; si inventa, se usa la plantilla."""
        [propuesta] = cliente.get("/api/propuestas?abiertas=true").json()
        ruta = f"/api/propuestas/{propuesta['id']}/explicacion"
        sin_ia = cliente.get(ruta).json()
        assert sin_ia["fuente"] == "patrones" and "$23.000.000" in sin_ia["texto"]
        cliente.put("/api/ia", json={"proveedor": "claude_local"})
        assert cliente.get(ruta).json() == {"texto": "Explicación con $23.000.000.", "fuente": "ia"}
        cliente.delete("/api/ia")
        fabrica.asistente.texto = "Compra ya, el dólar llegará a 4.100."
        cliente.put("/api/ia", json={"proveedor": "claude_local"})
        assert cliente.get(ruta).json()["fuente"] == "patrones"


# --------------------------------------------------------------------------- piezas


class TestPieces:
    def test_digit_guard(self):
        """Solo se aceptan cifras que vienen del contexto."""
        contexto = {"monto": "$23.000.000", "precio": "3.519,54"}
        assert cifras_ajenas("Propone $23.000.000 a 3.519,54.", contexto) == set()
        assert cifras_ajenas("Llegará a 4.100.", contexto) == {"4100"}

    def test_template(self):
        """La plantilla arma la frase con lo que trae el contexto."""
        texto = explicacion_plantilla({"operacion": "comprar dólares", "monto": "$1", "motivo": "El dólar bajó."})
        assert texto == "Kairo propone comprar dólares por $1 porque el dólar bajó."

    def test_cipher_roundtrip_and_wrong_key(self, tmp_path):
        """Cifrar y descifrar; con otra clave, error claro."""
        clave = clave_local(None, tmp_path / ".kairo-secreto")
        assert (tmp_path / ".kairo-secreto").stat().st_mode & 0o777 == 0o600
        assert clave_local(None, tmp_path / ".kairo-secreto") == clave
        cifrado = CifradorFernet(clave).cifrar("sk-ant-x")
        assert "sk-ant-x" not in cifrado and CifradorFernet(clave).descifrar(cifrado) == "sk-ant-x"
        with pytest.raises(Conflicto):
            CifradorFernet(Fernet.generate_key()).descifrar(cifrado)
        assert clave_local("mi-secreto", tmp_path / "otro") == clave_local("mi-secreto", tmp_path / "otro2")

    def test_structured_rule_goes_through_domain(self):
        """La regla de la IA la valida el dominio; parámetros inválidos no pasan."""
        base = dict(dias=None, direccion=None, tasa=None, accion=None, reserva=None, fraccion=None)
        buena = ReglaIA(entendida=True, tipo="perdida_maxima", pct="3", tipos_sugeridos=[], explicacion="", **base)
        assert a_interpretacion(buena).regla.parametros["pct"] == 3
        mala = ReglaIA(entendida=True, tipo="perdida_maxima", pct="90", tipos_sugeridos=[], explicacion="", **base)
        resultado = a_interpretacion(mala)
        assert resultado.regla is None and "porcentaje" in resultado.explicacion
        nada = ReglaIA(entendida=False, tipo=None, pct=None, tipos_sugeridos=["umbral"], explicacion="?", **base)
        assert a_interpretacion(nada).tipos_sugeridos == [TipoRegla.UMBRAL]


# --------------------------------------------------------------------------- claude local (subproceso simulado)


def _stream(*eventos):
    return "\n".join(json.dumps(e) for e in eventos)


class EjecutorFalso:
    def __init__(self, codigo=0, salida="", error=None):
        self.codigo, self.salida, self.error = codigo, salida, error
        self.llamadas: list = []

    async def __call__(self, args, entorno, cwd, timeout):
        mcp = json.loads(open(args[args.index("--mcp-config") + 1]).read()) if "--mcp-config" in args else None
        self.llamadas.append({"args": args, "entorno": entorno, "cwd": cwd, "timeout": timeout, "mcp": mcp})
        if self.error:
            raise self.error
        return self.codigo, self.salida, ""


@pytest.fixture
def con_claude(monkeypatch):
    monkeypatch.setattr(modulo_local.shutil, "which", lambda binario: "/usr/local/bin/claude")


class TestClaudeLocal:
    SALIDA = _stream(
        {"type": "system", "subtype": "init"},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "mcp__kairo__kairo_resumen_hoy"}]}},
        {"type": "result", "subtype": "success", "is_error": False, "result": "Tienes $69.050.000 de excedente."},
    )

    def test_isolation_flags_and_tool_parsing(self, con_claude, monkeypatch):
        """Corre aislado (solo el MCP de Kairo, sin herramientas integradas ni settings) y lee las usadas."""
        monkeypatch.setenv("KAIRO_BELO_TOKEN", "no-debe-pasar")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-del-usuario")
        ejecutor = EjecutorFalso(salida=self.SALIDA)
        asistente = AsistenteClaudeLocal({"KAIRO_DB": "/tmp/kairo.db"}, ejecutor=ejecutor)
        respuesta = asyncio.run(asistente.responder("¿excedente?", [], []))
        assert respuesta == Respuesta("Tienes $69.050.000 de excedente.", ["kairo_resumen_hoy"])
        [llamada] = ejecutor.llamadas
        args = llamada["args"]
        for flag in (
            "-p",
            "--restricted",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
        ):
            assert flag in args
        assert args[args.index("--tools") + 1] == ""
        assert args[args.index("--setting-sources") + 1] == ""
        assert args[args.index("--allowedTools") + 1] == "mcp__kairo__*"
        assert args[args.index("--permission-mode") + 1] == "dontAsk"
        assert args[args.index("--output-format") + 1] == "stream-json"
        assert "--dangerously-skip-permissions" not in args
        assert list(llamada["mcp"]["mcpServers"]) == ["kairo"]
        assert llamada["mcp"]["mcpServers"]["kairo"]["env"] == {"KAIRO_DB": "/tmp/kairo.db"}
        assert (
            "KAIRO_BELO_TOKEN" not in llamada["entorno"] and llamada["entorno"]["ANTHROPIC_API_KEY"] == "sk-del-usuario"
        )
        assert "kairo-claude-" in llamada["cwd"]

    def test_interpret_with_json_schema_and_no_mcp(self, con_claude):
        """Interpretar usa --json-schema, sin MCP, y la regla la valida el dominio."""
        salida = {
            "entendida": True, "tipo": "umbral", "pct": None, "dias": None, "direccion": "baja", "tasa": "3400",
            "accion": "proponer", "reserva": None, "fraccion": None, "tipos_sugeridos": [], "explicacion": "ok",
        }  # fmt: skip
        ejecutor = EjecutorFalso(salida=_stream({"type": "result", "is_error": False, "structured_output": salida}))
        resultado = asyncio.run(AsistenteClaudeLocal({}, ejecutor=ejecutor).interpretar_regla("tres mil cuatrocientos"))
        assert resultado.regla.parametros["tasa"] == 3400
        args = ejecutor.llamadas[0]["args"]
        assert "--json-schema" in args and "--mcp-config" not in args

    def test_failure_is_clear(self, con_claude):
        """Si el CLI falla o se pasa del tiempo, error claro (no se movió plata)."""
        fallo = EjecutorFalso(codigo=1, salida=_stream({"type": "result", "is_error": True, "result": "x"}))
        with pytest.raises(IANoDisponible):
            asyncio.run(AsistenteClaudeLocal({}, ejecutor=fallo).explicar_propuesta({}))
        with pytest.raises(IANoDisponible, match="tardó"):
            asyncio.run(AsistenteClaudeLocal({}, ejecutor=EjecutorFalso(error=TimeoutError())).explicar_propuesta({}))

    def test_not_installed(self, monkeypatch):
        """Sin el CLI instalado, error que dice qué hacer."""
        monkeypatch.setattr(modulo_local.shutil, "which", lambda binario: None)
        with pytest.raises(IANoDisponible, match="Claude Code"):
            asyncio.run(AsistenteClaudeLocal({}, ejecutor=EjecutorFalso()).responder("x", [], []))


# --------------------------------------------------------------------------- claude por API (cliente simulado)


def _mensaje(texto, stop_reason="end_turn", bloques=None):
    return SimpleNamespace(
        stop_reason=stop_reason, content=bloques or [SimpleNamespace(type="text", text=texto)], model="claude-opus-5-5"
    )


def _cliente(create=None, runner_mensajes=None):
    cliente = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace()), models=SimpleNamespace())
    cliente.beta.messages.create = AsyncMock(return_value=create)
    cliente.parametros_runner = {}

    def tool_runner(**parametros):
        cliente.parametros_runner = parametros

        async def iterar():
            for m in runner_mensajes or []:
                yield m

        return iterar()

    cliente.beta.messages.tool_runner = tool_runner
    return cliente


def _error_autenticacion():
    respuesta = httpx2.Response(401, request=httpx2.Request("GET", "https://api.anthropic.com/v1/models"))
    return anthropic.AuthenticationError("invalid x-api-key", response=respuesta, body=None)


class TestClaudeApi:
    def test_interpret_with_structured_output(self):
        """Interpretar pide structured outputs con effort low, fallback por defecto y sin thinking explícito."""
        salida = {
            "entendida": True, "tipo": "comprar_bajo_promedio", "pct": "2", "dias": 7, "direccion": None,
            "tasa": None, "accion": None, "reserva": None, "fraccion": None, "tipos_sugeridos": [], "explicacion": "",
        }  # fmt: skip
        cliente = _cliente(create=_mensaje(json.dumps(salida)))
        resultado = asyncio.run(AsistenteClaudeApi("sk", cliente=cliente).interpretar_regla("2 % bajo el promedio"))
        assert resultado.regla.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO
        kwargs = cliente.beta.messages.create.call_args.kwargs
        assert kwargs["model"] == "claude-opus-5-5"
        assert kwargs["output_config"]["effort"] == "low"
        assert kwargs["output_config"]["format"]["type"] == "json_schema"
        assert kwargs["betas"] == ["server-side-fallback-2026-07-01"] and kwargs["fallbacks"] == "default"
        assert "thinking" not in kwargs and "tool_choice" not in kwargs

    def test_refusal_and_truncation(self):
        """`refusal` y `max_tokens` se revisan antes de usar el contenido."""
        for stop in ("refusal", "max_tokens"):
            cliente = _cliente(create=_mensaje("parcial", stop_reason=stop))
            with pytest.raises(IANoDisponible):
                asyncio.run(AsistenteClaudeApi("sk", cliente=cliente).explicar_propuesta({"monto": "$1"}))

    def test_respond_with_tool_runner(self):
        """Responder usa el Tool Runner con las herramientas compartidas y effort medium."""

        async def kairo_resumen_hoy() -> str:
            """Resumen de hoy."""
            return "{}"

        uso = SimpleNamespace(type="tool_use", name="kairo_resumen_hoy")
        cliente = _cliente(
            runner_mensajes=[_mensaje("", stop_reason="tool_use", bloques=[uso]), _mensaje("Tienes $69.050.000.")]
        )
        respuesta = asyncio.run(
            AsistenteClaudeApi("sk", cliente=cliente).responder("¿excedente?", [], [kairo_resumen_hoy])
        )
        assert respuesta == Respuesta("Tienes $69.050.000.", ["kairo_resumen_hoy"])
        parametros = cliente.parametros_runner
        assert parametros["output_config"] == {"effort": "medium"}
        assert [t.name for t in parametros["tools"]] == ["kairo_resumen_hoy"]
        assert parametros["fallbacks"] == "default" and "tool_choice" not in parametros

    def test_sdk_errors_are_translated(self):
        """Los errores tipados del SDK se traducen a mensajes para la persona."""
        cliente = _cliente()
        cliente.models.retrieve = AsyncMock(side_effect=_error_autenticacion())
        with pytest.raises(DatosInvalidos, match="API key"):
            asyncio.run(validar_api_key("sk-mala", cliente=cliente))
        cliente.beta.messages.create = AsyncMock(
            side_effect=anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x"))
        )
        with pytest.raises(IANoDisponible):
            asyncio.run(AsistenteClaudeApi("sk", cliente=cliente).explicar_propuesta({}))
