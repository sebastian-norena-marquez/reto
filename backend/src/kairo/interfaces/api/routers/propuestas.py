"""Propuestas: consultar, cotizar, aprobar y descartar."""

from fastapi import APIRouter

from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(prefix="/propuestas", tags=["propuestas"])


@router.get("", response_model=list[e.PropuestaSalida])
async def listar(c: ContenedorDep, abiertas: bool = False) -> list[e.PropuestaSalida]:
    ahora = c.deps.reloj.ahora()
    return [p.propuesta(x, ahora) for x in await c.propuestas.listar(solo_abiertas=abiertas)]


@router.get("/{id}", response_model=e.PropuestaSalida)
async def obtener(id: str, c: ContenedorDep) -> e.PropuestaSalida:
    return p.propuesta(await c.propuestas.obtener(id), c.deps.reloj.ahora())


@router.get("/{id}/explicacion", response_model=e.ExplicacionSalida)
async def explicacion(id: str, c: ContenedorDep) -> e.ExplicacionSalida:
    """Por qué Kairo propone esto, en 1–2 frases, con la IA activa (o plantilla). Solo usa cifras del dominio."""
    x = await c.ia.explicar_propuesta(await c.propuestas.obtener(id))
    return e.ExplicacionSalida(texto=x.texto, fuente=x.fuente)


@router.post("/{id}/cotizar", response_model=e.PropuestaSalida)
async def cotizar(id: str, c: ContenedorDep) -> e.PropuestaSalida:
    return p.propuesta(await c.propuestas.cotizar(id), c.deps.reloj.ahora())


@router.post("/{id}/aprobar", response_model=e.PropuestaSalida)
async def aprobar(id: str, c: ContenedorDep) -> e.PropuestaSalida:
    return p.propuesta(await c.propuestas.aprobar(id), c.deps.reloj.ahora())


@router.post("/{id}/descartar", response_model=e.PropuestaSalida)
async def descartar(id: str, c: ContenedorDep) -> e.PropuestaSalida:
    return p.propuesta(await c.propuestas.descartar(id), c.deps.reloj.ahora())
