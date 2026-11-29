"""Conectar Belo desde la app: iniciar, callback OAuth y desconectar.

`GET /conexion` (estado) vive en el router del tablero.
"""

from urllib.parse import urlencode, urlsplit, urlunsplit

from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from kairo.application.errores import ErrorKairo
from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(prefix="/conexion", tags=["conexion"])


def _al_frontend(base: str, **parametros: str) -> RedirectResponse:
    partes = urlsplit(base)
    consulta = "&".join(x for x in (partes.query, urlencode(parametros)) if x)
    return RedirectResponse(urlunsplit(partes._replace(query=consulta)), status_code=303)


@router.post("/iniciar", response_model=e.InicioConexionSalida)
async def iniciar(c: ContenedorDep) -> e.InicioConexionSalida:
    return e.InicioConexionSalida(url_autorizacion=await c.conexion.iniciar())


@router.get("/callback", include_in_schema=True)
async def callback(
    c: ContenedorDep, code: str | None = None, state: str | None = None, error: str | None = None
) -> RedirectResponse:
    """Belo vuelve aquí; se completa la autorización y se redirige al frontend."""
    try:
        await c.conexion.completar(code, state, error)
    except ErrorKairo as fallo:
        return _al_frontend(c.config.frontend_url, error=fallo.mensaje)
    return _al_frontend(c.config.frontend_url, conectado="1")


@router.post("/desconectar", response_model=e.ConexionSalida)
async def desconectar(c: ContenedorDep) -> e.ConexionSalida:
    await c.conexion.desconectar()
    estado = await c.tablero.conexion()
    return e.ConexionSalida(
        conectado=estado.conectado,
        modo=estado.modo,
        detalle=estado.detalle,
        cuenta=estado.cuenta,
        ultimo_dato=c.tablero.ultimo_dato(),
        conectada_desde=c.conexion.conectada_desde(estado.conectado),
    )
