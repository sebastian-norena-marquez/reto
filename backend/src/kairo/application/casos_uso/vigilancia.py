"""El ciclo del agente: cotiza, guarda la serie, evalúa las reglas y propone o avisa."""

from __future__ import annotations

from dataclasses import dataclass, field

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.casos_uso.propuestas import CasosPropuestas
from kairo.application.errores import BeloNoDisponible
from kairo.domain import formato
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.escenarios import Operacion
from kairo.domain.evento import Evento, TipoEvento
from kairo.domain.propuesta import EstadoPropuesta, Propuesta
from kairo.domain.reglas import EstadoRegla, Regla, TipoRegla, estado_actual

CERCANIA = 2  # en espera cuando la brecha llega a la mitad del porcentaje de la regla


@dataclass
class ResumenCiclo:
    cotizacion: Cotizacion | None = None
    error: str | None = None
    avisos: list[str] = field(default_factory=list)
    propuestas: list[Propuesta] = field(default_factory=list)


class Vigilancia:
    def __init__(self, deps: Dependencias, propuestas: CasosPropuestas) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)
        self.casos_propuestas = propuestas

    async def ciclo(self) -> ResumenCiclo:
        resumen = ResumenCiclo()
        try:
            cotizacion = await self.deps.cotizador.tasa_actual()
        except Exception as error:  # noqa: BLE001
            resumen.error = getattr(error, "mensaje", None) or "Belo no respondió la cotización."
            return resumen
        self.deps.cotizaciones.agregar([cotizacion])
        resumen.cotizacion = cotizacion

        # Propuestas que esperan código o con cotización vencida.
        try:
            await self.casos_propuestas.listar()
        except BeloNoDisponible:
            pass

        serie = self.ctx.serie()
        referencia = self.ctx.referencia_perdida()
        ajustes = self.deps.ajustes.obtener()
        for regla in self.ctx.reglas_activas():
            if not regla.es_senal:
                continue
            estado = estado_actual(regla, serie, referencia if regla.tipo == TipoRegla.PERDIDA_MAXIMA else None)
            try:
                await self._evaluar(regla, estado, resumen, ajustes.avisos, serie)
            except BeloNoDisponible as error:
                resumen.error = error.mensaje
        return resumen

    async def _evaluar(self, regla: Regla, estado: EstadoRegla, resumen: ResumenCiclo, avisos: bool, serie) -> None:
        p = regla.parametros
        precio = formato.tasa(estado.precio) if estado.precio is not None else ""
        match regla.tipo:
            case TipoRegla.COMPRAR_BAJO_PROMEDIO | TipoRegla.VENDER_SOBRE_PROMEDIO:
                compra = regla.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO
                operacion = Operacion.COMPRAR_USD if compra else Operacion.VENDER_USD
                lado = "bajo" if compra else "sobre"
                if estado.brecha_pct is None:
                    return
                brecha = formato.porcentaje(estado.brecha_pct, 2)
                if estado.cruza_ahora:
                    motivo = [
                        f"El dólar está a {precio}, {brecha} {lado} el promedio de {p['dias']} días "
                        f"({formato.tasa(estado.referencia)})."
                    ]
                    nueva = await self.casos_propuestas.proponer(
                        operacion, motivo, [regla.id or ""], EstadoPropuesta.LISTA, serie
                    )
                    if nueva:
                        resumen.propuestas.append(nueva)
                elif not estado.cumple and estado.brecha_pct * CERCANIA >= p["pct"]:
                    motivo = [
                        f"El dólar está {brecha} {lado} el promedio de {p['dias']} días; "
                        f"tu regla pide {formato.porcentaje(p['pct'])}."
                    ]
                    nueva = await self.casos_propuestas.proponer(
                        operacion, motivo, [regla.id or ""], EstadoPropuesta.EN_ESPERA, serie
                    )
                    if nueva:
                        resumen.propuestas.append(nueva)
            case TipoRegla.UMBRAL:
                if not estado.cruza_ahora:
                    return
                verbo = "bajó de" if p["direccion"] == "baja" else "subió de"
                texto = f"El dólar {verbo} {formato.tasa(p['tasa'])}: está a {precio}."
                if p["accion"] == "proponer":
                    operacion = Operacion.COMPRAR_USD if p["direccion"] == "baja" else Operacion.VENDER_USD
                    nueva = await self.casos_propuestas.proponer(
                        operacion, [texto], [regla.id or ""], EstadoPropuesta.LISTA, serie
                    )
                    if nueva:
                        resumen.propuestas.append(nueva)
                elif avisos:
                    self._aviso(regla, texto, resumen)
            case TipoRegla.MOVIMIENTO_DIARIO:
                if estado.cruza_ahora and avisos:
                    cambio = formato.porcentaje(estado.brecha_pct or 0, 1)
                    self._aviso(regla, f"El dólar se movió {cambio} en un día: está a {precio}.", resumen)
            case TipoRegla.PERDIDA_MAXIMA:
                if estado.cruza_ahora and avisos:
                    self._aviso(
                        regla,
                        f"El dólar cayó {formato.porcentaje(p['pct'])} desde tu referencia: está a {precio}. "
                        "Revisa si conviene volver a pesos antes de la fecha de pago.",
                        resumen,
                    )

    def _aviso(self, regla: Regla, texto: str, resumen: ResumenCiclo) -> None:
        self.deps.eventos.agregar(
            Evento(TipoEvento.AVISO, regla.frase(), self.deps.reloj.ahora(), texto, None, {"regla_id": regla.id})
        )
        resumen.avisos.append(texto)
