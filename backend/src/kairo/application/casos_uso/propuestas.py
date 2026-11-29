"""Propuestas: listar, cotizar, aprobar, descartar y seguir su resultado en Belo."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from kairo.application.casos_uso.contexto import Contexto, Dependencias
from kairo.application.errores import BeloNoDisponible, Conflicto, NoEncontrado
from kairo.application.puertos import EstadoTransaccion, ResultadoTransaccion
from kairo.domain import formato
from kairo.domain.calendario import expandir_pagos
from kairo.domain.cobertura import sobrante
from kairo.domain.cotizacion import Serie
from kairo.domain.dinero import CERO, Moneda, redondear, truncar_a
from kairo.domain.errores import TransicionInvalida
from kairo.domain.escenarios import Operacion, moneda_destino, moneda_origen
from kairo.domain.evento import Evento, TipoEvento
from kairo.domain.propuesta import Conversion, EstadoPropuesta, Propuesta, motivo_de_falla, planear_vuelta

PASO_PESOS = Decimal("100000")
PASO_DOLARES = Decimal("10")
DIAS_BUSCAR_PAGO = 120  # hasta dónde se busca el pago que obliga a volver a pesos

VERBO = {Operacion.COMPRAR_USD: "comprar dólares", Operacion.VENDER_USD: "vender dólares"}


class CasosPropuestas:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps
        self.ctx = Contexto(deps)

    # ------------------------------------------------------------------ consultas
    async def listar(self, solo_abiertas: bool = False) -> list[Propuesta]:
        propuestas = self.deps.propuestas.listar()
        for p in propuestas:
            await self._refrescar(p)
        if solo_abiertas:
            propuestas = [p for p in propuestas if p.abierta]
        return sorted(propuestas, key=lambda p: p.creada, reverse=True)

    async def obtener(self, id: str) -> Propuesta:
        p = self._buscar(id)
        await self._refrescar(p)
        return p

    def _buscar(self, id: str) -> Propuesta:
        p = self.deps.propuestas.obtener(id)
        if p is None:
            raise NoEncontrado("No encontramos esa propuesta.", accion="Vuelve a Hoy.")
        return p

    async def _refrescar(self, p: Propuesta) -> None:
        """Vence cotizaciones viejas y consulta en Belo las que esperan código."""
        if p.vencer_cotizacion(self.deps.reloj.ahora()):
            self.deps.propuestas.guardar(p)
        if p.estado == EstadoPropuesta.ESPERANDO_CODIGO:
            try:
                await self.sincronizar(p)
            except BeloNoDisponible:
                pass  # se reintenta en la próxima consulta

    # ------------------------------------------------------------------ acciones
    async def cotizar(self, id: str) -> Propuesta:
        p = self._buscar(id)
        ahora = self.deps.reloj.ahora()
        p.vencer_cotizacion(ahora)
        if not p.puede_pasar_a(EstadoPropuesta.COTIZADA):
            raise TransicionInvalida("Esta propuesta ya no se puede cotizar.", accion="Revisa su estado en Actividad.")
        try:
            cotizacion = await self.deps.cotizador.cotizar(p.operacion, p.monto)
        except BeloNoDisponible:
            raise
        except Exception as error:  # noqa: BLE001
            raise BeloNoDisponible(
                "Belo no nos dio cotización y no se movió plata.", accion="Intenta de nuevo en un momento."
            ) from error
        p.cotizar(cotizacion, ahora)
        saldos = await self.ctx.saldos()
        p.escenarios = self.ctx.escenarios(p.operacion, p.monto, saldos, self.ctx.tasa(), cotizacion.precio)
        return self.deps.propuestas.guardar(p)

    async def aprobar(self, id: str) -> Propuesta:
        p = self._buscar(id)
        ahora = self.deps.reloj.ahora()
        id_tx = p.aprobar(ahora)  # valida estado y vencimiento antes de llamar a Belo
        try:
            resultado = await self.deps.ejecutor.confirmar(id_tx)
        except Exception as error:  # noqa: BLE001
            resultado = await self._leer_tras_falla(id_tx)
            if resultado is None:
                raise BeloNoDisponible(
                    "Belo no confirmó la conversión y no se movió plata.",
                    accion="Pide una cotización nueva e intenta otra vez.",
                ) from error
        self.deps.propuestas.guardar(p)
        self.deps.eventos.agregar(
            Evento(
                TipoEvento.PROPUESTA,
                "Conversión enviada a Belo",
                ahora,
                "Confírmala con tu código en la app de Belo.",
                p.id,
                {"estado": p.estado.value},
            )
        )
        await self._aplicar(p, resultado)
        return p

    async def _leer_tras_falla(self, id_tx: str) -> ResultadoTransaccion | None:
        """Tras una falla al confirmar, lee el estado real antes de concluir nada."""
        try:
            resultado = await self.deps.ejecutor.consultar(id_tx)
        except Exception:  # noqa: BLE001
            return None
        return resultado if resultado.estado != EstadoTransaccion.FALLIDA else None

    async def descartar(self, id: str) -> Propuesta:
        p = self._buscar(id)
        ahora = self.deps.reloj.ahora()
        p.pasar_a(EstadoPropuesta.DESCARTADA, ahora)
        self.deps.propuestas.guardar(p)
        self.deps.eventos.agregar(Evento(TipoEvento.PROPUESTA, "Propuesta descartada", ahora, None, p.id))
        return p

    async def sincronizar(self, p: Propuesta) -> Propuesta:
        if p.estado != EstadoPropuesta.ESPERANDO_CODIGO or not p.id_transaccion:
            return p
        try:
            resultado = await self.deps.ejecutor.consultar(p.id_transaccion)
        except BeloNoDisponible:
            raise
        except Exception as error:  # noqa: BLE001
            raise BeloNoDisponible("No pudimos consultar la conversión en Belo.") from error
        await self._aplicar(p, resultado)
        return p

    async def _aplicar(self, p: Propuesta, resultado: ResultadoTransaccion) -> None:
        """Aplica un resultado terminal de Belo (idempotente por id de transacción)."""
        if resultado.estado not in (EstadoTransaccion.EXITOSA, EstadoTransaccion.FALLIDA):
            return
        ahora = self.deps.reloj.ahora()
        exitosa = resultado.estado == EstadoTransaccion.EXITOSA
        motivo = None if exitosa else motivo_de_falla(resultado.causa or resultado.detalle)
        if not p.registrar_resultado(resultado.id_transaccion, exitosa, ahora, resultado.detalle, motivo):
            return
        self.deps.propuestas.guardar(p)
        if exitosa and p.cotizacion:
            conversion = Conversion(
                resultado.id_transaccion,
                p.id,
                p.operacion,
                p.cotizacion.precio,
                p.cotizacion.monto_origen,
                p.cotizacion.moneda_origen,
                p.cotizacion.monto_destino,
                p.cotizacion.moneda_destino,
                ahora,
            )
            nueva = self.deps.conversiones.registrar(conversion)
            if nueva:
                c = p.cotizacion
                self.deps.eventos.agregar(
                    Evento(
                        TipoEvento.CONVERSION,
                        f"Convertiste {formato.monto(c.monto_origen, c.moneda_origen)}",
                        ahora,
                        f"Recibiste {formato.monto(c.monto_destino, c.moneda_destino)} a {formato.tasa(c.precio)}.",
                        p.id,
                        {"id_transaccion": resultado.id_transaccion},
                    )
                )
                if p.operacion == Operacion.COMPRAR_USD:
                    await self.planear_vuelta(conversion)
        elif not exitosa:
            self.deps.eventos.agregar(
                Evento(
                    TipoEvento.PROPUESTA,
                    "La conversión no se hizo",
                    ahora,
                    resultado.detalle or "Belo la rechazó o venció el código. No se movió plata.",
                    p.id,
                )
            )

    # ------------------------------------------------------------------ volver a pesos
    async def planear_vuelta(self, compra: Conversion) -> Propuesta | None:
        """Después de una compra, deja planeado volver a pesos antes del pago que lo necesita.

        Crea una propuesta de venta en espera con los dólares comprados, su fecha límite
        (4 días antes de ese pago), el pago objetivo y lo que costaron esos dólares.
        """
        ahora = self.deps.reloj.ahora()
        hoy = self.deps.reloj.hoy()
        try:
            saldos = await self.ctx.saldos()
        except BeloNoDisponible:
            saldos = []
        saldo_pesos = next((s.disponible for s in saldos if s.moneda == Moneda.COP), CERO)
        ocurrencias = [
            o
            for o in expandir_pagos(self.deps.pagos.listar(), hoy, hoy + timedelta(days=DIAS_BUSCAR_PAGO))
            if o.moneda == Moneda.COP
        ]
        objetivo, fecha_limite = planear_vuelta(saldo_pesos, ocurrencias, hoy, self.ctx.limites().dias_protegidos)
        try:
            escenarios = self.ctx.escenarios(Operacion.VENDER_USD, compra.monto_destino, saldos, self.ctx.tasa())
        except Conflicto:
            escenarios = None
        para = f" para {objetivo.nombre} del {formato.fecha_corta(objetivo.fecha)}" if objetivo else ""
        motivo = [
            f"Compraste {formato.monto(compra.monto_destino, Moneda.USD)} con "
            f"{formato.pesos(compra.monto_origen)}; vuelve a pesos a más tardar el "
            f"{formato.fecha_corta(fecha_limite)}{para}."
        ]
        p = self.deps.propuestas.guardar(
            Propuesta(
                Operacion.VENDER_USD,
                compra.monto_destino,
                motivo,
                ahora,
                [],
                escenarios,
                EstadoPropuesta.EN_ESPERA,
                fecha_limite=fecha_limite,
                pago_objetivo=objetivo,
                conversion_origen_id=compra.id_transaccion,
                costo_original_pesos=compra.monto_origen,
            )
        )
        self.deps.eventos.agregar(
            Evento(
                TipoEvento.PROPUESTA,
                "Planeado: volver a pesos",
                ahora,
                " ".join(motivo),
                p.id,
                {"estado": p.estado.value, "fecha_limite": fecha_limite.isoformat()},
            )
        )
        return p

    def _costo_estimado(self, monto_usd: Decimal) -> Decimal | None:
        """Lo que costaron unos dólares, al precio de la última compra (si hubo)."""
        precio = self.ctx.referencia_perdida()
        return redondear(monto_usd * precio, Moneda.COP) if precio is not None else None

    # ------------------------------------------------------------------ creación
    async def proponer(
        self,
        operacion: Operacion,
        motivo: list[str],
        regla_ids: list[str],
        estado: EstadoPropuesta,
        serie: Serie | None = None,
    ) -> Propuesta | None:
        """Crea (o promueve) la propuesta para una operación respetando los límites.

        Si ya hay una propuesta abierta para la misma operación, no se duplica: una en
        espera pasa a lista cuando la regla cruza. Devuelve `None` si no hay nada que mover.
        """
        ahora = self.deps.reloj.ahora()
        abiertas = [p for p in self.deps.propuestas.listar() if p.abierta and p.operacion == operacion]
        existente = abiertas[0] if abiertas else None
        if existente and not (existente.estado == EstadoPropuesta.EN_ESPERA and estado == EstadoPropuesta.LISTA):
            return None

        saldos = await self.ctx.saldos()
        if existente and existente.planeada:
            return self._adelantar_vuelta(existente, motivo, regla_ids, saldos)
        por_moneda = {s.moneda: s.disponible for s in saldos}
        limites = self.ctx.limites()
        if operacion == Operacion.COMPRAR_USD:
            excedente = await self.ctx.excedente(por_moneda)
            monto = truncar_a(excedente.convertible * limites.fraccion, PASO_PESOS)
        else:
            _, _, coberturas = await self.ctx.coberturas(limites.dias_protegidos, por_moneda)
            usd = next((c for c in coberturas if c.moneda == Moneda.USD), None)
            monto = truncar_a(sobrante(usd) * limites.fraccion, PASO_DOLARES) if usd else CERO

        if monto <= 0:
            self._avisar(f"Señal para {VERBO[operacion]}, pero no hay plata libre para mover.", motivo)
            return None

        tasa = self.ctx.tasa()
        escenarios = self.ctx.escenarios(operacion, monto, saldos, tasa)
        if limites.exige_ganancia and not self._supera_costo(operacion, monto, serie or self.ctx.serie()):
            self._avisar(
                f"Señal para {VERBO[operacion]}, pero la ganancia esperada no supera el costo de ida y vuelta.",
                motivo,
            )
            return None

        regla_ids = regla_ids + [i for i in limites.regla_ids if i]
        if existente:
            existente.pasar_a(EstadoPropuesta.LISTA, ahora)
            existente.monto, existente.motivo, existente.reglas = monto, motivo, regla_ids
            existente.escenarios = escenarios
            p = self.deps.propuestas.guardar(existente)
            titulo = f"Ya puedes {VERBO[operacion]}"
        else:
            costo = self._costo_estimado(monto) if operacion == Operacion.VENDER_USD else None
            p = self.deps.propuestas.guardar(
                Propuesta(operacion, monto, motivo, ahora, regla_ids, escenarios, estado, costo_original_pesos=costo)
            )
            titulo = (
                f"Propuesta: {VERBO[operacion]}"
                if estado == EstadoPropuesta.LISTA
                else f"Atento para {VERBO[operacion]}"
            )
        self.deps.eventos.agregar(
            Evento(
                TipoEvento.PROPUESTA,
                titulo,
                ahora,
                f"{formato.monto(monto, moneda_origen(operacion))} a {moneda_destino(operacion).value}. "
                + " ".join(motivo),
                p.id,
                {"estado": p.estado.value},
            )
        )
        return p

    def _adelantar_vuelta(self, p: Propuesta, motivo: list[str], regla_ids: list[str], saldos) -> Propuesta:  # noqa: ANN001
        """Una regla de venta cruza con un volver a pesos planeado: pasa a lista con los mismos dólares."""
        ahora = self.deps.reloj.ahora()
        p.pasar_a(EstadoPropuesta.LISTA, ahora)
        p.motivo, p.reglas = motivo + p.motivo, regla_ids
        p.escenarios = self.ctx.escenarios(p.operacion, p.monto, saldos, self.ctx.tasa())
        p = self.deps.propuestas.guardar(p)
        self.deps.eventos.agregar(
            Evento(
                TipoEvento.PROPUESTA,
                f"Ya puedes {VERBO[p.operacion]}",
                ahora,
                f"{formato.monto(p.monto, p.moneda)} a COP. " + " ".join(motivo),
                p.id,
                {"estado": p.estado.value},
            )
        )
        return p

    def _supera_costo(self, operacion: Operacion, monto: Decimal, serie: Serie) -> bool:
        """La ganancia del escenario favorable (volver al extremo de 30 días) es positiva.

        Como esa cifra ya descuenta la compra y la venta, ser positiva significa que el
        movimiento esperado supera el costo de ida y vuelta.
        """
        ahora = self.deps.reloj.ahora()
        puntos = serie.desde(ahora - timedelta(days=30))
        if not puntos:
            return False
        tasa = self.ctx.tasa()
        if operacion == Operacion.COMPRAR_USD:
            mejor_venta = max(c.venta for c in puntos)
            return monto / tasa.compra * mejor_venta - monto > 0
        mejor_compra = min(c.compra for c in puntos)
        return monto * tasa.venta / mejor_compra - monto > 0

    def _avisar(self, titulo: str, motivo: list[str]) -> None:
        self.deps.eventos.agregar(Evento(TipoEvento.AVISO, titulo, self.deps.reloj.ahora(), " ".join(motivo)))
