"""Fábrica de asistentes: arma el adaptador de cada proveedor."""

from __future__ import annotations

from kairo.application.errores import DatosInvalidos
from kairo.application.puertos import AsistenteIA, InterpreteReglas, ProveedorIA
from kairo.infrastructure.ia import claude_api
from kairo.infrastructure.ia.claude_local import AsistenteClaudeLocal, claude_instalado
from kairo.infrastructure.ia.ninguna import AsistenteNinguno


class FabricaAsistentesKairo:
    """Implementación de `FabricaAsistentes`.

    `entorno_mcp` es lo que recibe el MCP stdio de Kairo cuando lo abre `claude -p` (misma base y modo
    de Belo que la API, sin vigilante).
    """

    def __init__(
        self,
        interprete: InterpreteReglas,
        entorno_mcp: dict[str, str],
        binario_claude: str = "claude",
        modelo_local: str | None = None,
    ) -> None:
        self.interprete = interprete
        self.entorno_mcp = entorno_mcp
        self.binario_claude = binario_claude
        self.modelo_local = modelo_local

    def crear(self, proveedor: ProveedorIA, api_key: str | None = None) -> AsistenteIA:
        match proveedor:
            case ProveedorIA.CLAUDE_LOCAL:
                return AsistenteClaudeLocal(self.entorno_mcp, self.binario_claude, self.modelo_local)
            case ProveedorIA.CLAUDE_API:
                if not api_key:
                    raise DatosInvalidos("Falta la API key de Claude.", accion="Pégala en Conecta tu IA.")
                return claude_api.AsistenteClaudeApi(api_key)
        return AsistenteNinguno(self.interprete)

    def local_disponible(self) -> bool:
        return claude_instalado(self.binario_claude) is not None

    async def validar_api_key(self, api_key: str) -> None:
        await claude_api.validar_api_key(api_key)
