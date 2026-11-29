"""Actividad, prueba histórica y ajustes."""

from fastapi import APIRouter, Query

from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(tags=["otros"])


@router.get("/actividad", response_model=list[e.EventoSalida])
async def actividad(c: ContenedorDep, limite: int = Query(50, ge=1, le=200)) -> list[e.EventoSalida]:
    return [p.evento(x) for x in c.actividad.recientes(limite)]


@router.get("/prueba-historica", response_model=e.PruebaSalida)
async def prueba_historica(c: ContenedorDep) -> e.PruebaSalida:
    resultado, fuente = await c.prueba.ejecutar()
    return p.prueba(resultado, fuente)


@router.get("/ajustes", response_model=e.AjustesSalida)
async def obtener_ajustes(c: ContenedorDep) -> e.AjustesSalida:
    return p.ajustes(c.ajustes.obtener())


@router.put("/ajustes", response_model=e.AjustesSalida)
async def actualizar_ajustes(datos: e.AjustesEntrada, c: ContenedorDep) -> e.AjustesSalida:
    return p.ajustes(c.ajustes.actualizar(datos.model_dump()))
