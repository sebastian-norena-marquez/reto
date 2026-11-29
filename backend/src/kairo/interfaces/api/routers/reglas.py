"""Reglas, interpretación de texto y vista previa."""

from fastapi import APIRouter, Response

from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(prefix="/reglas", tags=["reglas"])


@router.get("", response_model=list[e.ReglaSalida])
async def listar(c: ContenedorDep) -> list[e.ReglaSalida]:
    return [p.regla(v) for v in await c.reglas.listar()]


@router.post("", response_model=e.ReglaSalida, status_code=201)
async def crear(datos: e.ReglaEntrada, c: ContenedorDep) -> e.ReglaSalida:
    return p.regla(await c.reglas.crear(datos.tipo, datos.parametros, datos.activa))


@router.post("/interpretar", response_model=e.InterpretacionSalida)
async def interpretar(datos: e.TextoEntrada, c: ContenedorDep) -> e.InterpretacionSalida:
    """Con la IA activa (si falla o no hay, por patrones); `fuente` dice cuál respondió. No guarda la regla."""
    interpretacion, fuente = await c.ia.interpretar_regla(datos.texto, c.reglas.interpretar)
    return p.interpretacion(interpretacion).model_copy(update={"fuente": fuente})


@router.post("/vista-previa", response_model=e.VistaPreviaSalida)
async def vista_previa(datos: e.VistaPreviaEntrada, c: ContenedorDep) -> e.VistaPreviaSalida:
    return p.vista_previa(await c.reglas.vista_previa(datos.tipo, datos.parametros))


@router.put("/{id}", response_model=e.ReglaSalida)
async def actualizar(id: str, datos: e.ReglaCambio, c: ContenedorDep) -> e.ReglaSalida:
    return p.regla(await c.reglas.actualizar(id, datos.tipo, datos.parametros, datos.activa))


@router.delete("/{id}", status_code=204)
async def eliminar(id: str, c: ContenedorDep) -> Response:
    c.reglas.eliminar(id)
    return Response(status_code=204)
