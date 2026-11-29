"""Conectar y desconectar Belo desde la app (OAuth en dos pasos)."""

from __future__ import annotations

from datetime import datetime

from kairo.application.errores import AutorizacionInvalida
from kairo.application.puertos import ConexionBelo, Reloj, RepositorioConexion, RepositorioEventos
from kairo.domain.evento import Evento, TipoEvento

#: Errores que Belo puede devolver al callback (RFC 6749 §4.1.2.1), en lenguaje llano.
ERRORES_BELO = {
    "access_denied": "No autorizaste a Kairo en Belo.",
    "invalid_scope": "Belo no aceptó los permisos que pide Kairo.",
}


class CasosConexion:
    def __init__(
        self,
        conexion: ConexionBelo,
        eventos: RepositorioEventos,
        reloj: Reloj,
        registro: RepositorioConexion,
        desde_por_defecto: datetime | None = None,
    ) -> None:
        """`desde_por_defecto`: la primera conexión que se asume si no hay una guardada (demo)."""
        self.conexion = conexion
        self.eventos = eventos
        self.reloj = reloj
        self.registro = registro
        self.desde_por_defecto = desde_por_defecto

    def _marcar_primera(self) -> datetime:
        desde = self.registro.conectada_desde()
        if desde is None:
            desde = self.desde_por_defecto or self.reloj.ahora()
            self.registro.marcar_conectada(desde)
        return desde

    def conectada_desde(self, conectado: bool) -> datetime | None:
        """Instante de la primera conexión exitosa; `None` mientras no esté conectada.

        Si ya estaba conectada sin registro (tokens de antes), se toma desde ahora.
        """
        return self._marcar_primera() if conectado else None

    async def iniciar(self) -> str:
        return await self.conexion.iniciar()

    async def completar(self, codigo: str | None, estado: str | None, error: str | None = None) -> None:
        """Termina la autorización. Lanza `AutorizacionInvalida` con un mensaje para la persona."""
        if error:
            raise AutorizacionInvalida(
                ERRORES_BELO.get(error, "Belo no completó la autorización."), accion="Intenta conectar de nuevo."
            )
        if not codigo or not estado:
            raise AutorizacionInvalida("La vuelta de Belo llegó incompleta.", accion="Intenta conectar de nuevo.")
        await self.conexion.completar(codigo, estado)
        self._marcar_primera()
        self.eventos.agregar(Evento(TipoEvento.AVISO, "Conectaste tu cuenta de Belo", self.reloj.ahora()))

    async def desconectar(self) -> None:
        await self.conexion.desconectar()
        self.eventos.agregar(Evento(TipoEvento.AVISO, "Desconectaste tu cuenta de Belo", self.reloj.ahora()))
