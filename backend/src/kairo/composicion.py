"""Composición: arma los adaptadores y casos de uso según las variables de entorno.

- `KAIRO_BELO=simulado|mcp` (por defecto `simulado`)
- `KAIRO_DB=ruta` de la base SQLite (por defecto `kairo.db`; `:memory:` para pruebas)
- `KAIRO_VIGILAR=1|0` activa la tarea periódica (por defecto 1)
- `KAIRO_TRM=simulada|datos_abiertos` fuente de la prueba histórica (por defecto `simulada`)
- `KAIRO_BELO_MCP_URL`, `KAIRO_BELO_TOKEN` (archivo de tokens OAuth, por defecto `.belo-token.json`)
- `KAIRO_BELO_REDIRECT_URI` (callback OAuth, por defecto `http://localhost:8000/api/conexion/callback`)
- `KAIRO_BELO_SCOPES` (permisos que se piden a Belo, por defecto `SCOPES_BELO`)
- `KAIRO_FRONTEND_URL` (a dónde vuelve el usuario tras conectar, por defecto `http://localhost:5173/`)
- `KAIRO_IA=ninguna|claude_local|claude_api` IA por defecto mientras no se elija una en Ajustes (por defecto `ninguna`)
- `KAIRO_SECRETO` clave para cifrar la API key; si no está, se usa el archivo `KAIRO_SECRETO_ARCHIVO` (`.kairo-secreto`)
- `KAIRO_MCP_TOKEN` token fijo para el MCP HTTP (además del que se genera desde la app)
- `KAIRO_CLAUDE_BIN` (por defecto `claude`) y `KAIRO_CLAUDE_MODELO` (modelo del CLI, opcional) para `claude_local`
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet

from kairo.application.casos_uso.calendario import CasosCalendario
from kairo.application.casos_uso.conexion import CasosConexion
from kairo.application.casos_uso.contexto import Dependencias
from kairo.application.casos_uso.conversiones import CasosConversiones
from kairo.application.casos_uso.ia import CasosIA
from kairo.application.casos_uso.otros import CasosActividad, CasosAjustes, CasosPrueba
from kairo.application.casos_uso.propuestas import CasosPropuestas
from kairo.application.casos_uso.reglas import CasosReglas
from kairo.application.casos_uso.tablero import Tablero
from kairo.application.casos_uso.vigilancia import Vigilancia
from kairo.application.puertos import Cifrador, ConexionBelo, FabricaAsistentes, ProveedorIA, Reloj
from kairo.infrastructure.belo.mcp import BeloMcp, SesionMcp
from kairo.infrastructure.belo.oauth import (
    REDIRECCION_POR_DEFECTO,
    SCOPES_BELO,
    URL_BELO_MCP,
    AlmacenTokensArchivo,
    ConexionSimulada,
    OAuthBelo,
)
from kairo.infrastructure.belo.simulado import BeloSimulado
from kairo.infrastructure.historico.trm import TrmDatosAbiertos, TrmSimulada
from kairo.infrastructure.ia.cifrado import CifradorFernet, clave_local
from kairo.infrastructure.ia.fabrica import FabricaAsistentesKairo
from kairo.infrastructure.interprete.patrones import InterpretePatrones
from kairo.infrastructure.persistencia import sqlite
from kairo.infrastructure.reloj import ZONA_COLOMBIA, RelojSistema
from kairo.infrastructure.semilla import sembrar

#: En la demo, la cuenta de Talleres Quimbaya se conectó a Kairo el 1/11/2026.
CONECTADA_DESDE_DEMO = datetime(2026, 11, 1, 9, 0, tzinfo=ZONA_COLOMBIA)


def _bool(valor: str | None, defecto: bool) -> bool:
    if valor is None:
        return defecto
    return valor.strip().lower() in ("1", "true", "si", "sí", "yes")


@dataclass(frozen=True)
class Config:
    belo: str = "simulado"
    db: str = "kairo.db"
    vigilar: bool = True
    trm: str = "simulada"
    mcp_url: str = URL_BELO_MCP
    archivo_tokens: str = ".belo-token.json"
    redireccion: str = REDIRECCION_POR_DEFECTO
    scopes: str = SCOPES_BELO
    frontend_url: str = "http://localhost:5173/"
    segundos_codigo: float = 6
    ia: str = "ninguna"
    secreto: str | None = None
    archivo_secreto: str = ".kairo-secreto"
    mcp_token: str | None = None
    claude_bin: str = "claude"
    claude_modelo: str | None = None
    # Clave compartida para la API. Vacía en local: sin credenciales, como antes.
    clave: str | None = None

    @classmethod
    def desde_entorno(cls) -> Config:
        e = os.environ
        return cls(
            belo=e.get("KAIRO_BELO", "simulado").strip().lower(),
            db=e.get("KAIRO_DB", "kairo.db"),
            vigilar=_bool(e.get("KAIRO_VIGILAR"), True),
            trm=e.get("KAIRO_TRM", "simulada").strip().lower(),
            mcp_url=e.get("KAIRO_BELO_MCP_URL", URL_BELO_MCP),
            archivo_tokens=e.get("KAIRO_BELO_TOKEN", ".belo-token.json"),
            redireccion=e.get("KAIRO_BELO_REDIRECT_URI", REDIRECCION_POR_DEFECTO),
            scopes=" ".join(e.get("KAIRO_BELO_SCOPES", SCOPES_BELO).split()),
            frontend_url=e.get("KAIRO_FRONTEND_URL", "http://localhost:5173/"),
            ia=e.get("KAIRO_IA", "ninguna").strip().lower(),
            secreto=e.get("KAIRO_SECRETO") or None,
            archivo_secreto=e.get("KAIRO_SECRETO_ARCHIVO", ".kairo-secreto"),
            mcp_token=e.get("KAIRO_MCP_TOKEN") or None,
            claude_bin=e.get("KAIRO_CLAUDE_BIN", "claude"),
            claude_modelo=e.get("KAIRO_CLAUDE_MODELO") or None,
            clave=e.get("KAIRO_CLAVE") or None,
        )

    def entorno_mcp(self) -> dict[str, str]:
        """Lo que recibe el MCP stdio de Kairo cuando lo abre `claude -p`: misma base y modo de Belo, sin vigilante."""

        def absoluta(ruta: str) -> str:
            return ruta if ruta == ":memory:" else str(Path(ruta).resolve())

        return {
            "KAIRO_DB": absoluta(self.db),
            "KAIRO_BELO": self.belo,
            "KAIRO_TRM": self.trm,
            "KAIRO_VIGILAR": "0",
            "KAIRO_BELO_MCP_URL": self.mcp_url,
            "KAIRO_BELO_TOKEN": absoluta(self.archivo_tokens),
        }


@dataclass
class Contenedor:
    config: Config
    deps: Dependencias
    base: sqlite.BaseSqlite
    belo: object
    conexion_belo: ConexionBelo
    fabrica_ia: FabricaAsistentes | None = None
    cifrador: Cifrador | None = None
    conexion: CasosConexion = field(init=False)
    tablero: Tablero = field(init=False)
    calendario: CasosCalendario = field(init=False)
    reglas: CasosReglas = field(init=False)
    propuestas: CasosPropuestas = field(init=False)
    vigilancia: Vigilancia = field(init=False)
    actividad: CasosActividad = field(init=False)
    ajustes: CasosAjustes = field(init=False)
    prueba: CasosPrueba = field(init=False)
    conversiones: CasosConversiones = field(init=False)
    ia: CasosIA = field(init=False)

    def __post_init__(self) -> None:
        self.conexion = CasosConexion(
            self.conexion_belo,
            self.deps.eventos,
            self.deps.reloj,
            sqlite.RepositorioConexionSqlite(self.base),
            CONECTADA_DESDE_DEMO if self.config.belo == "simulado" else None,
        )
        self.propuestas = CasosPropuestas(self.deps)
        self.tablero = Tablero(self.deps, self.propuestas)
        self.calendario = CasosCalendario(self.deps)
        self.reglas = CasosReglas(self.deps)
        self.vigilancia = Vigilancia(self.deps, self.propuestas)
        self.actividad = CasosActividad(self.deps)
        self.ajustes = CasosAjustes(self.deps)
        self.prueba = CasosPrueba(self.deps)
        self.conversiones = CasosConversiones(self.deps)
        from kairo.interfaces.herramientas import crear_herramientas  # raíz de composición

        fabrica = self.fabrica_ia or FabricaAsistentesKairo(
            self.deps.interprete, self.config.entorno_mcp(), self.config.claude_bin, self.config.claude_modelo
        )
        cifrador = self.cifrador or _cifrador(self.config)
        try:
            por_defecto = ProveedorIA(self.config.ia)
        except ValueError as error:
            raise ValueError("KAIRO_IA debe ser 'ninguna', 'claude_local' o 'claude_api'.") from error
        self.ia = CasosIA(
            sqlite.RepositorioConfigIASqlite(self.base),
            cifrador,
            fabrica,
            crear_herramientas(lambda: self),
            por_defecto,
            self.config.mcp_token,
        )

    async def arrancar(self) -> None:
        """Siembra los datos del brief si la base está vacía y hace una primera revisión."""
        if await sembrar(self.deps):
            await self.vigilancia.ciclo()

    def cerrar(self) -> None:
        self.base.cerrar()


def _cifrador(config: Config) -> Cifrador:
    """Con base en memoria (pruebas) y sin secreto, una clave efímera: no se escribe ningún archivo."""
    if config.db == ":memory:" and not config.secreto:
        return CifradorFernet(Fernet.generate_key())
    return CifradorFernet(clave_local(config.secreto, Path(config.archivo_secreto)))


def construir(
    config: Config | None = None,
    reloj: Reloj | None = None,
    belo: object | None = None,
    conexion: ConexionBelo | None = None,
    fabrica_ia: FabricaAsistentes | None = None,
) -> Contenedor:
    config = config or Config.desde_entorno()
    reloj = reloj or RelojSistema()
    if config.belo not in ("simulado", "mcp"):
        raise ValueError(f"KAIRO_BELO debe ser 'simulado' o 'mcp', no {config.belo!r}.")
    if conexion is None:
        if config.belo == "mcp":
            almacen = AlmacenTokensArchivo(Path(config.archivo_tokens))
            conexion = OAuthBelo(almacen, reloj, config.redireccion, config.scopes, config.mcp_url)
        else:
            conexion = ConexionSimulada(config.redireccion)
    if belo is None:
        if config.belo == "mcp":
            if not isinstance(conexion, OAuthBelo):
                raise ValueError("El modo mcp necesita una conexión OAuthBelo.")
            belo = BeloMcp(SesionMcp(conexion, config.mcp_url), reloj, conexion)
        else:
            belo = BeloSimulado(reloj, segundos_codigo=config.segundos_codigo, autorizacion=conexion)
    base = sqlite.BaseSqlite(config.db)
    historica = TrmDatosAbiertos() if config.trm == "datos_abiertos" else TrmSimulada()
    deps = Dependencias(
        cuenta=belo,  # type: ignore[arg-type]
        cotizador=belo,  # type: ignore[arg-type]
        ejecutor=belo,  # type: ignore[arg-type]
        pagos=sqlite.RepositorioPagosSqlite(base),
        entradas=sqlite.RepositorioEntradasSqlite(base),
        reglas=sqlite.RepositorioReglasSqlite(base),
        cotizaciones=sqlite.RepositorioCotizacionesSqlite(base),
        propuestas=sqlite.RepositorioPropuestasSqlite(base),
        conversiones=sqlite.RepositorioConversionesSqlite(base),
        eventos=sqlite.RepositorioEventosSqlite(base),
        ajustes=sqlite.RepositorioAjustesSqlite(base),
        reloj=reloj,
        interprete=InterpretePatrones(),
        historica=historica,
    )
    return Contenedor(config, deps, base, belo, conexion, fabrica_ia)
