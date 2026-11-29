"""Entradas esperadas."""

from fastapi import APIRouter, Response

from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(prefix="/entradas", tags=["entradas"])


@router.get("", response_model=list[e.EntradaSalida])
async def listar(c: ContenedorDep) -> list[e.EntradaSalida]:
    return [p.entrada(v) for v in c.calendario.listar_entradas()]


@router.post("", response_model=e.EntradaSalida, status_code=201)
async def crear(datos: e.EntradaEntrada, c: ContenedorDep) -> e.EntradaSalida:
    return p.entrada(c.calendario.crear_entrada(datos.model_dump()))


@router.put("/{id}", response_model=e.EntradaSalida)
async def actualizar(id: str, datos: e.EntradaEntrada, c: ContenedorDep) -> e.EntradaSalida:
    return p.entrada(c.calendario.actualizar_entrada(id, datos.model_dump()))


@router.delete("/{id}", status_code=204)
async def eliminar(id: str, c: ContenedorDep) -> Response:
    c.calendario.eliminar_entrada(id)
    return Response(status_code=204)
