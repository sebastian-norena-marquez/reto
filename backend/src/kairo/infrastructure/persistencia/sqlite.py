"""Repositorios sobre SQLite (stdlib). Cada entidad se guarda como documento JSON;
los montos van como cadenas decimales."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, TypeVar

from kairo.application.puertos import ConfigIA, ProveedorIA
from kairo.domain.ajustes import Ajustes
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.dinero import cadena
from kairo.domain.evento import Evento
from kairo.domain.propuesta import Conversion, Propuesta
from kairo.domain.reglas import Regla
from kairo.infrastructure.persistencia import codecs

T = TypeVar("T")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS documentos (
    coleccion TEXT NOT NULL,
    id TEXT NOT NULL,
    orden TEXT NOT NULL DEFAULT '',
    datos TEXT NOT NULL,
    PRIMARY KEY (coleccion, id)
);
CREATE INDEX IF NOT EXISTS documentos_orden ON documentos (coleccion, orden);
CREATE TABLE IF NOT EXISTS cotizaciones (
    instante TEXT PRIMARY KEY,
    utc TEXT NOT NULL,
    compra TEXT NOT NULL,
    venta TEXT NOT NULL,
    venta_directo TEXT
);
CREATE INDEX IF NOT EXISTS cotizaciones_utc ON cotizaciones (utc);
CREATE TABLE IF NOT EXISTS configuracion (
    clave TEXT PRIMARY KEY,
    datos TEXT NOT NULL
);
"""


class BaseSqlite:
    """Conexión compartida por todos los repositorios (una sola base por proceso)."""

    def __init__(self, ruta: str | Path) -> None:
        self.ruta = str(ruta)
        if self.ruta != ":memory:":
            Path(self.ruta).parent.mkdir(parents=True, exist_ok=True)
        self.conexion = sqlite3.connect(self.ruta, check_same_thread=False, isolation_level=None)
        self.conexion.execute("PRAGMA journal_mode=WAL")
        self.cerrojo = threading.RLock()
        with self.cerrojo:
            self.conexion.executescript(ESQUEMA)

    def ejecutar(self, sql: str, parametros: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        with self.cerrojo:
            return self.conexion.execute(sql, parametros).fetchall()

    def ejecutar_varios(self, sql: str, filas: list[tuple[Any, ...]]) -> None:
        with self.cerrojo:
            self.conexion.execute("BEGIN")
            try:
                self.conexion.executemany(sql, filas)
                self.conexion.execute("COMMIT")
            except Exception:
                self.conexion.execute("ROLLBACK")
                raise

    def vacia(self) -> bool:
        return not self.ejecutar("SELECT 1 FROM documentos LIMIT 1")

    def cerrar(self) -> None:
        with self.cerrojo:
            self.conexion.close()


class _Coleccion[T]:
    """Repositorio genérico de documentos con id."""

    coleccion = ""

    def __init__(
        self,
        base: BaseSqlite,
        a_dict: Callable[[T], dict[str, Any]],
        de_dict: Callable[[str, dict[str, Any]], T],
        orden: Callable[[T], str] = lambda _: "",
    ) -> None:
        self.base = base
        self._a_dict, self._de_dict, self._orden = a_dict, de_dict, orden

    def listar(self) -> list[T]:
        filas = self.base.ejecutar(
            "SELECT id, datos FROM documentos WHERE coleccion = ? ORDER BY orden, rowid", (self.coleccion,)
        )
        return [self._de_dict(i, json.loads(d)) for i, d in filas]

    def obtener(self, id: str) -> T | None:
        filas = self.base.ejecutar("SELECT datos FROM documentos WHERE coleccion = ? AND id = ?", (self.coleccion, id))
        return self._de_dict(id, json.loads(filas[0][0])) if filas else None

    def guardar(self, entidad: T) -> T:
        id = getattr(entidad, "id", None) or uuid.uuid4().hex[:12]
        datos = json.dumps(self._a_dict(entidad), ensure_ascii=False)
        self.base.ejecutar(
            "INSERT INTO documentos (coleccion, id, orden, datos) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (coleccion, id) DO UPDATE SET orden = excluded.orden, datos = excluded.datos",
            (self.coleccion, id, self._orden(entidad), datos),
        )
        return self._de_dict(id, json.loads(datos))

    def eliminar(self, id: str) -> bool:
        with self.base.cerrojo:
            antes = self.base.conexion.total_changes
            self.base.conexion.execute("DELETE FROM documentos WHERE coleccion = ? AND id = ?", (self.coleccion, id))
            return self.base.conexion.total_changes > antes


class RepositorioPagosSqlite(_Coleccion[Pago]):
    coleccion = "pagos"

    def __init__(self, base: BaseSqlite) -> None:
        super().__init__(base, codecs.pago_a_dict, codecs.pago_de_dict, lambda p: p.fecha.isoformat())


class RepositorioEntradasSqlite(_Coleccion[Entrada]):
    coleccion = "entradas"

    def __init__(self, base: BaseSqlite) -> None:
        super().__init__(base, codecs.entrada_a_dict, codecs.entrada_de_dict, lambda e: e.fecha.isoformat())


class RepositorioReglasSqlite(_Coleccion[Regla]):
    coleccion = "reglas"

    def __init__(self, base: BaseSqlite) -> None:
        super().__init__(base, codecs.regla_a_dict, codecs.regla_de_dict)


class RepositorioPropuestasSqlite(_Coleccion[Propuesta]):
    coleccion = "propuestas"

    def __init__(self, base: BaseSqlite) -> None:
        super().__init__(base, codecs.propuesta_a_dict, codecs.propuesta_de_dict, lambda p: p.creada.isoformat())


class RepositorioEventosSqlite(_Coleccion[Evento]):
    coleccion = "eventos"

    def __init__(self, base: BaseSqlite) -> None:
        super().__init__(base, codecs.evento_a_dict, codecs.evento_de_dict, lambda e: e.instante.isoformat())

    def agregar(self, evento: Evento) -> Evento:
        return self.guardar(evento)

    def recientes(self, limite: int = 50) -> list[Evento]:
        filas = self.base.ejecutar(
            "SELECT id, datos FROM documentos WHERE coleccion = ? ORDER BY orden DESC, rowid DESC LIMIT ?",
            (self.coleccion, limite),
        )
        return [codecs.evento_de_dict(i, json.loads(d)) for i, d in filas]


class RepositorioConversionesSqlite:
    coleccion = "conversiones"

    def __init__(self, base: BaseSqlite) -> None:
        self.base = base

    def registrar(self, conversion: Conversion) -> bool:
        """Inserta solo si el id de transacción no existe (idempotencia)."""
        with self.base.cerrojo:
            antes = self.base.conexion.total_changes
            self.base.conexion.execute(
                "INSERT OR IGNORE INTO documentos (coleccion, id, orden, datos) VALUES (?, ?, ?, ?)",
                (
                    self.coleccion,
                    conversion.id_transaccion,
                    conversion.instante.isoformat(),
                    json.dumps(codecs.conversion_a_dict(conversion)),
                ),
            )
            return self.base.conexion.total_changes > antes

    def listar(self) -> list[Conversion]:
        filas = self.base.ejecutar(
            "SELECT id, datos FROM documentos WHERE coleccion = ? ORDER BY orden", (self.coleccion,)
        )
        return [codecs.conversion_de_dict(i, json.loads(d)) for i, d in filas]


class RepositorioAjustesSqlite:
    def __init__(self, base: BaseSqlite) -> None:
        self.base = base

    def obtener(self) -> Ajustes:
        filas = self.base.ejecutar("SELECT datos FROM documentos WHERE coleccion = 'ajustes' AND id = 'ajustes'")
        return codecs.ajustes_de_dict(json.loads(filas[0][0])) if filas else Ajustes()

    def guardar(self, ajustes: Ajustes) -> Ajustes:
        self.base.ejecutar(
            "INSERT INTO documentos (coleccion, id, datos) VALUES ('ajustes', 'ajustes', ?) "
            "ON CONFLICT (coleccion, id) DO UPDATE SET datos = excluded.datos",
            (json.dumps(codecs.ajustes_a_dict(ajustes)),),
        )
        return ajustes


class RepositorioCotizacionesSqlite:
    def __init__(self, base: BaseSqlite) -> None:
        self.base = base

    @staticmethod
    def _utc(instante: datetime) -> str:
        return instante.astimezone(UTC).isoformat()

    def agregar(self, cotizaciones: list[Cotizacion]) -> None:
        self.base.ejecutar_varios(
            "INSERT OR REPLACE INTO cotizaciones (instante, utc, compra, venta, venta_directo) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    c.instante.isoformat(),
                    self._utc(c.instante),
                    cadena(c.compra),
                    cadena(c.venta),
                    cadena(c.venta_directo) if c.venta_directo is not None else None,
                )
                for c in cotizaciones
            ],
        )

    @staticmethod
    def _fila(f: tuple[Any, ...]) -> Cotizacion:
        return Cotizacion(datetime.fromisoformat(f[0]), Decimal(f[1]), Decimal(f[2]), Decimal(f[3]) if f[3] else None)

    def desde(self, instante: datetime) -> list[Cotizacion]:
        filas = self.base.ejecutar(
            "SELECT instante, compra, venta, venta_directo FROM cotizaciones WHERE utc >= ? ORDER BY utc",
            (self._utc(instante),),
        )
        return [self._fila(f) for f in filas]

    def ultima(self) -> Cotizacion | None:
        filas = self.base.ejecutar(
            "SELECT instante, compra, venta, venta_directo FROM cotizaciones ORDER BY utc DESC LIMIT 1"
        )
        return self._fila(filas[0]) if filas else None

    def contar(self) -> int:
        return self.base.ejecutar("SELECT COUNT(*) FROM cotizaciones")[0][0]


class RepositorioConfigIASqlite:
    """IA conectada (la API key ya viene cifrada) y hash del token del MCP HTTP.

    Va en su propia tabla para no contar como dato sembrado."""

    def __init__(self, base: BaseSqlite) -> None:
        self.base = base

    def obtener(self) -> ConfigIA | None:
        filas = self.base.ejecutar("SELECT datos FROM configuracion WHERE clave = 'ia'")
        if not filas:
            return None
        d = json.loads(filas[0][0])
        return ConfigIA(ProveedorIA(d["proveedor"]), d.get("api_key_cifrada"), d.get("token_mcp_hash"))

    def guardar(self, config: ConfigIA) -> ConfigIA:
        datos = {
            "proveedor": config.proveedor.value,
            "api_key_cifrada": config.api_key_cifrada,
            "token_mcp_hash": config.token_mcp_hash,
        }
        self.base.ejecutar(
            "INSERT INTO configuracion (clave, datos) VALUES ('ia', ?) "
            "ON CONFLICT (clave) DO UPDATE SET datos = excluded.datos",
            (json.dumps(datos),),
        )
        return config


class RepositorioConexionSqlite:
    """Primera conexión exitosa con Belo. En `configuracion` para no contar como dato sembrado."""

    def __init__(self, base: BaseSqlite) -> None:
        self.base = base

    def conectada_desde(self) -> datetime | None:
        filas = self.base.ejecutar("SELECT datos FROM configuracion WHERE clave = 'conexion'")
        if not filas:
            return None
        valor = json.loads(filas[0][0]).get("conectada_desde")
        return datetime.fromisoformat(valor) if valor else None

    def marcar_conectada(self, instante: datetime) -> None:
        self.base.ejecutar(
            "INSERT INTO configuracion (clave, datos) VALUES ('conexion', ?) "
            "ON CONFLICT (clave) DO UPDATE SET datos = excluded.datos",
            (json.dumps({"conectada_desde": instante.isoformat()}),),
        )
