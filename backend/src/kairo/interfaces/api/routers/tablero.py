"""Conexión, Hoy, saldos, tasa y cobertura."""

from typing import Literal

from fastapi import APIRouter, Query

from kairo.domain.calendario import Entrada, Pago
from kairo.interfaces.api import esquemas as e
from kairo.interfaces.api import presentadores as p
from kairo.interfaces.api.dependencias import ContenedorDep

router = APIRouter(tags=["tablero"])


@router.get("/conexion", response_model=e.ConexionSalida)
async def conexion(c: ContenedorDep) -> e.ConexionSalida:
    estado = await c.tablero.conexion()
    return e.ConexionSalida(
        conectado=estado.conectado,
        modo=estado.modo,
        detalle=estado.detalle,
        cuenta=estado.cuenta,
        ultimo_dato=c.tablero.ultimo_dato(),
        conectada_desde=c.conexion.conectada_desde(estado.conectado),
    )


@router.get("/hoy", response_model=e.HoySalida)
async def hoy(c: ContenedorDep) -> e.HoySalida:
    return p.hoy(await c.tablero.hoy(), c.deps.reloj.ahora())


@router.get("/saldos", response_model=e.SaldosSalida)
async def saldos(c: ContenedorDep) -> e.SaldosSalida:
    return p.saldos(await c.tablero.saldos())


@router.get("/tasa", response_model=e.TasaSalida)
async def tasa(c: ContenedorDep, rango: Literal["24h", "7d", "30d"] = "7d") -> e.TasaSalida:
    return p.tasa(await c.tablero.tasa(rango))


@router.get("/cobertura", response_model=e.CoberturaSalida)
async def cobertura(c: ContenedorDep, dias: int = Query(45, ge=1, le=366)) -> e.CoberturaSalida:
    return p.cobertura(await c.tablero.cobertura(dias))


@router.post("/cobertura/simular", response_model=e.SimulacionSalida)
async def simular_cobertura(datos: e.SimularEntrada, c: ContenedorDep) -> e.SimulacionSalida:
    """Cómo quedan lo libre y la cobertura si se guardara este pago o entrada. No guarda nada."""
    if datos.tipo == "pago":
        borrador: Pago | Entrada = Pago(datos.nombre, datos.monto, datos.moneda, datos.fecha, datos.repeticion)
    else:
        borrador = Entrada(datos.nombre, datos.monto, datos.moneda, datos.fecha)
    return p.simulacion(await c.tablero.simular_borrador(borrador, datos.dias, datos.id))


@router.get("/conversiones", response_model=list[e.ConversionSalida])
async def conversiones(c: ContenedorDep) -> list[e.ConversionSalida]:
    """Conversiones hechas en Belo (más reciente primero), con el resultado de cada ciclo compra → venta."""
    return [p.conversion(v) for v in c.conversiones.listar()]


@router.get("/conversiones/{id_transaccion}", response_model=e.ConversionSalida)
async def conversion(id_transaccion: str, c: ContenedorDep) -> e.ConversionSalida:
    return p.conversion(c.conversiones.obtener(id_transaccion))
