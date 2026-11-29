"""Claude Code local en modo no interactivo (`claude -p`), para la demo sin API key.

Aislamiento: el usuario tiene MCP, hooks, plugins y CLAUDE.md personales que NO deben cargarse.
Cada llamada corre así:

- `--restricted`: ignora los settings de usuario, proyecto y local (ahí viven hooks y plugins habilitados),
  quita las herramientas que ejecutan código y WebFetch, y confina los archivos al directorio temporal.
- `--setting-sources ""`: no lee settings de usuario, proyecto ni local (refuerza lo anterior).
- `--strict-mcp-config --mcp-config <archivo temporal>`: el único MCP es el stdio de Kairo.
- `--tools ""`: sin herramientas integradas (Bash, Edit, Write, Read, WebFetch...).
- `--allowedTools mcp__kairo__*` y `--permission-mode dontAsk`: solo las herramientas de Kairo, sin preguntar.
- `--disable-slash-commands`, `--no-session-persistence`, `--system-prompt` propio.
- Directorio de trabajo temporal vacío, timeout y un entorno mínimo (sin variables de Kairo ni secretos de Belo).

Probado con Claude Code 2.1.332: el `init` solo trae `mcp__kairo__*`, ningún plugin ni skill del usuario y
`slash_commands` vacío. No se usa `--safe-mode` porque también apaga los MCP de `--mcp-config`, ni `--bare`
porque exige `ANTHROPIC_API_KEY` y no lee el login del usuario, que es justo lo que la demo necesita.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from kairo.application.errores import IANoDisponible
from kairo.application.puertos import Herramienta, Interpretacion, ProveedorIA, Respuesta, Turno
from kairo.infrastructure.ia.comun import (
    SISTEMA_EXPLICAR,
    SISTEMA_INTERPRETAR,
    SISTEMA_RESPONDER,
    ReglaIA,
    a_interpretacion,
    contexto_en_texto,
    esquema_regla,
    historial_en_texto,
)

log = logging.getLogger(__name__)

PREFIJO_KAIRO = "mcp__kairo__"
TIMEOUT_SEGUNDOS = 120.0
#: Variables que el CLI necesita para encontrar su instalación y el login del usuario.
ENTORNO_PERMITIDO = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL", "TERM", "SHELL")
#: Credenciales de Claude: se pasan solo si el usuario autentica el CLI así.
ENTORNO_CREDENCIALES = ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")

Ejecutor = Callable[[list[str], dict[str, str], str, float], Awaitable[tuple[int, str, str]]]


async def ejecutar_proceso(args: list[str], entorno: dict[str, str], cwd: str, timeout: float) -> tuple[int, str, str]:
    """Corre el CLI sin shell y con timeout; mata el proceso si se pasa."""
    proceso = await asyncio.create_subprocess_exec(
        *args,
        cwd=cwd,
        env=entorno,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        salida, error = await asyncio.wait_for(proceso.communicate(), timeout)
    except TimeoutError:
        proceso.kill()
        await proceso.wait()
        raise
    return proceso.returncode or 0, salida.decode("utf-8", "replace"), error.decode("utf-8", "replace")


def claude_instalado(binario: str = "claude") -> str | None:
    return shutil.which(binario)


class AsistenteClaudeLocal:
    """Implementación de `AsistenteIA` sobre el CLI `claude` del computador."""

    proveedor = ProveedorIA.CLAUDE_LOCAL

    def __init__(
        self,
        entorno_mcp: dict[str, str],
        binario: str = "claude",
        modelo: str | None = None,
        timeout: float = TIMEOUT_SEGUNDOS,
        ejecutor: Ejecutor = ejecutar_proceso,
        comando_mcp: list[str] | None = None,
    ) -> None:
        self.binario = binario
        self.modelo = modelo
        self.timeout = timeout
        self.ejecutor = ejecutor
        self.entorno_mcp = entorno_mcp
        self.comando_mcp = comando_mcp or [sys.executable, "-m", "kairo.interfaces.mcp"]

    # ------------------------------------------------------------------ armado
    def _entorno(self) -> dict[str, str]:
        permitidas = ENTORNO_PERMITIDO + ENTORNO_CREDENCIALES
        return {k: os.environ[k] for k in permitidas if k in os.environ}

    def configuracion_mcp(self) -> dict[str, Any]:
        """El único MCP que ve el CLI: el stdio de Kairo, con la misma base y modo de Belo."""
        return {
            "mcpServers": {
                "kairo": {
                    "type": "stdio",
                    "command": self.comando_mcp[0],
                    "args": self.comando_mcp[1:],
                    "env": self.entorno_mcp,
                }
            }
        }

    def argumentos(self, prompt: str, sistema: str, archivo_mcp: str | None, esquema: dict | None = None) -> list[str]:
        """Flags exactos de aislamiento (ver el docstring del módulo)."""
        args = [
            self.binario,
            "-p",
            prompt,
            "--output-format",
            "stream-json",
            "--verbose",
            "--restricted",
            "--setting-sources",
            "",
            "--strict-mcp-config",
            "--tools",
            "",
            "--permission-mode",
            "dontAsk",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--system-prompt",
            sistema,
        ]
        if archivo_mcp:
            args += ["--mcp-config", archivo_mcp, "--allowedTools", f"{PREFIJO_KAIRO}*"]
        if esquema is not None:
            args += ["--json-schema", json.dumps(esquema, ensure_ascii=False)]
        if self.modelo:
            args += ["--model", self.modelo]
        return args

    # ------------------------------------------------------------------ ejecución
    async def _correr(
        self, prompt: str, sistema: str, con_mcp: bool, esquema: dict | None = None
    ) -> tuple[dict[str, Any], list[str]]:
        if claude_instalado(self.binario) is None:
            raise IANoDisponible(
                "No encontramos Claude Code en este computador.",
                accion="Instálalo (https://claude.com/claude-code) o conecta Claude con tu API key.",
            )
        with tempfile.TemporaryDirectory(prefix="kairo-claude-") as carpeta:
            archivo = None
            if con_mcp:
                archivo = str(Path(carpeta) / "mcp.json")
                Path(archivo).write_text(json.dumps(self.configuracion_mcp()), encoding="utf-8")
            args = self.argumentos(prompt, sistema, archivo, esquema)
            try:
                codigo, salida, error = await self.ejecutor(args, self._entorno(), carpeta, self.timeout)
            except TimeoutError as fallo:
                raise IANoDisponible(
                    "Claude Code tardó demasiado.", accion="Intenta con una pregunta más corta."
                ) from fallo
            except OSError as fallo:
                raise IANoDisponible("No pudimos abrir Claude Code.") from fallo
        resultado, usadas = self._leer(salida)
        if resultado is None or codigo != 0 or resultado.get("is_error"):
            log.warning("claude -p falló (código %s): %s", codigo, (error or salida)[-500:])
            raise IANoDisponible(
                "Claude Code no pudo responder.", accion="Revisa que hayas iniciado sesión con `claude` en la terminal."
            )
        return resultado, usadas

    @staticmethod
    def _leer(salida: str) -> tuple[dict[str, Any] | None, list[str]]:
        """Recorre el stream JSON: herramientas que usó y el mensaje final `result`."""
        resultado = None
        usadas: list[str] = []
        for linea in salida.splitlines():
            try:
                evento = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if evento.get("type") == "assistant":
                for bloque in evento.get("message", {}).get("content", []):
                    if bloque.get("type") == "tool_use":
                        nombre = str(bloque.get("name", "")).removeprefix(PREFIJO_KAIRO)
                        if nombre not in usadas:
                            usadas.append(nombre)
            elif evento.get("type") == "result":
                resultado = evento
        return resultado, usadas

    # ------------------------------------------------------------------ puerto
    async def interpretar_regla(self, texto: str) -> Interpretacion:
        resultado, _ = await self._correr(texto, SISTEMA_INTERPRETAR, con_mcp=False, esquema=esquema_regla())
        datos = resultado.get("structured_output")
        try:
            salida = ReglaIA.model_validate(datos) if datos else ReglaIA.model_validate_json(resultado["result"])
        except (ValidationError, KeyError, TypeError) as error:
            raise IANoDisponible("Claude Code devolvió una regla ilegible.") from error
        return a_interpretacion(salida)

    async def explicar_propuesta(self, contexto: dict[str, str]) -> str:
        prompt = "Contexto de la propuesta:\n" + contexto_en_texto(contexto)
        resultado, _ = await self._correr(prompt, SISTEMA_EXPLICAR, con_mcp=False)
        return str(resultado.get("result", "")).strip()

    async def responder(self, pregunta: str, historial: list[Turno], herramientas: list[Herramienta]) -> Respuesta:
        resultado, usadas = await self._correr(historial_en_texto(historial, pregunta), SISTEMA_RESPONDER, con_mcp=True)
        return Respuesta(str(resultado.get("result", "")).strip(), usadas)
