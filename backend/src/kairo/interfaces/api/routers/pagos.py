"""Pagos."""

from fastapi import APIRouter, Response

from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(prefix="/pagos", tags=["pagos"])


@router.get("", response_model=list[e.PagoSalida])
async def listar(c: ContenedorDep) -> list[e.PagoSalida]:
    return [p.pago(v) for v in await c.calendario.listar_pagos()]


@router.get("/sugeridos", response_model=list[e.PagoSugeridoSalida])
async def sugeridos(c: ContenedorDep) -> list[e.PagoSugeridoSalida]:
    """Pagos recurrentes que se ven en los movimientos de Belo (salidas parecidas cada ~15 o ~30 días)."""
    return [p.pago_sugerido(s) for s in await c.calendario.pagos_sugeridos()]


@router.post("", response_model=e.PagoSalida, status_code=201)
async def crear(datos: e.PagoEntrada, c: ContenedorDep) -> e.PagoSalida:
    return p.pago(c.calendario.crear_pago(datos.model_dump()))


@router.put("/{id}", response_model=e.PagoSalida)
async def actualizar(id: str, datos: e.PagoEntrada, c: ContenedorDep) -> e.PagoSalida:
    return p.pago(c.calendario.actualizar_pago(id, datos.model_dump()))


@router.delete("/{id}", status_code=204)
async def eliminar(id: str, c: ContenedorDep) -> Response:
    c.calendario.eliminar_pago(id)
    return Response(status_code=204)
