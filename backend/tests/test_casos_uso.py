"""Pruebas de los casos de uso con repositorios en memoria y BeloSimulado."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import Decimal

import pytest

from kairo.application.casos_uso.otros import CasosAjustes, CasosPrueba
from kairo.application.casos_uso.propuestas import CasosPropuestas
from kairo.application.casos_uso.reglas import CasosReglas
from kairo.application.casos_uso.tablero import Tablero
from kairo.application.casos_uso.vigilancia import Vigilancia
from kairo.application.errores import BeloNoDisponible, NoEncontrado
from kairo.domain.cotizacion import Cotizacion
from kairo.domain.dinero import Moneda
from kairo.domain.errores import TransicionInvalida
from kairo.domain.escenarios import Operacion
from kairo.domain.evento import TipoEvento
from kairo.domain.propuesta import EstadoPropuesta
from kairo.domain.reglas import Regla, TipoRegla
from kairo.infrastructure.belo.simulado import BeloSimulado
from kairo.infrastructure.semilla import sembrar

from .dobles import cotizacion, dependencias_memoria


def correr(coro):
    return asyncio.run(coro)


class Escena:
    """Arma deps en memoria, siembra el brief y expone los casos de uso."""

    def __init__(self, reloj, sembrar_datos: bool = True, belo: BeloSimulado | None = None) -> None:
        self.reloj = reloj
        self.belo = belo or BeloSimulado(reloj, segundos_codigo=5)
        self.deps = dependencias_memoria(self.belo, reloj)
        self.propuestas = CasosPropuestas(self.deps)
        self.vigilancia = Vigilancia(self.deps, self.propuestas)
        self.tablero = Tablero(self.deps, self.propuestas)
        self.reglas = CasosReglas(self.deps)
        if sembrar_datos:
            correr(sembrar(self.deps))

    def ciclo(self, compra: str | None = None, venta: str | None = None, minutos: int = 15):
        """Avanza el reloj y corre una revisión, opcionalmente con una tasa forzada."""
        self.reloj.avanzar(minutes=minutos)
        if compra:
            self.belo.tasa_fija = Cotizacion(
                self.reloj.ahora(),
                Decimal(compra),
                Decimal(venta or compra) - (Decimal(0) if venta else Decimal("82.43")),
            )
        return correr(self.vigilancia.ciclo())

    def abiertas(self):
        return correr(self.propuestas.listar(solo_abiertas=True))


@pytest.fixture
def escena(reloj) -> Escena:
    return Escena(reloj)


class TestFirstReview:
    def test_seed_and_first_review_create_a_waiting_proposal(self, escena):
        """Con 1,44 % de brecha (la regla pide 2 %), queda una propuesta en espera de $23.000.000."""
        resumen = escena.ciclo(minutos=0)
        assert resumen.error is None
        [p] = escena.abiertas()
        assert p.estado == EstadoPropuesta.EN_ESPERA
        assert p.operacion == Operacion.COMPRAR_USD
        assert p.monto == Decimal("23000000")
        assert p.escenarios.recibes == Decimal("6534.94")
        assert p.escenarios.sube.diferencia == Decimal("852549")
        assert "1,44 %" in p.motivo[0] and "2 %" in p.motivo[0]

    def test_review_does_not_duplicate_open_proposals(self, escena):
        """Una segunda revisión no crea otra propuesta para la misma operación."""
        escena.ciclo(minutos=0)
        escena.ciclo()
        assert len(escena.abiertas()) == 1


class TestBuyFlow:
    def test_crossing_promotes_cotizar_aprobar_and_completes_once(self, escena):
        """La regla cruza → lista → cotizada → esperando código → completada, una sola conversión."""
        escena.ciclo(minutos=0)
        [espera] = escena.abiertas()
        escena.ciclo("3480", "3398.50")
        [lista] = escena.abiertas()
        assert lista.id == espera.id and lista.estado == EstadoPropuesta.LISTA
        assert "3.480,00" in lista.motivo[0]

        cotizada = correr(escena.propuestas.cotizar(lista.id))
        assert cotizada.estado == EstadoPropuesta.COTIZADA
        assert cotizada.cotizacion.precio == Decimal("3480")
        assert cotizada.escenarios.precio == Decimal("3480")

        esperando = correr(escena.propuestas.aprobar(lista.id))
        assert esperando.estado == EstadoPropuesta.ESPERANDO_CODIGO
        assert correr(escena.propuestas.obtener(lista.id)).estado == EstadoPropuesta.ESPERANDO_CODIGO

        escena.reloj.avanzar(seconds=6)
        completada = correr(escena.propuestas.obtener(lista.id))
        assert completada.estado == EstadoPropuesta.COMPLETADA
        correr(escena.propuestas.obtener(lista.id))  # repetir la consulta no duplica nada
        assert len(escena.deps.conversiones.listar()) == 1
        eventos = [e.tipo for e in escena.deps.eventos.recientes()]
        assert eventos.count(TipoEvento.CONVERSION) == 1
        saldos = {s.moneda: s.disponible for s in correr(escena.belo.saldos())}
        assert saldos[Moneda.COP] == Decimal("161600000")
        assert saldos[Moneda.USD] == Decimal("12480") + Decimal("6609.20")

    def test_loss_rule_warns_after_buying(self, escena):
        """Tras comprar a 3.480, una caída de más de 3 % genera un aviso."""
        escena.ciclo(minutos=0)
        escena.ciclo("3480", "3398.50")
        [p] = escena.abiertas()
        correr(escena.propuestas.cotizar(p.id))
        correr(escena.propuestas.aprobar(p.id))
        escena.reloj.avanzar(seconds=6)
        correr(escena.propuestas.obtener(p.id))
        resumen = escena.ciclo("3370", "3290")
        assert any("cayó 3 %" in a for a in resumen.avisos)

    def test_expired_quote_cannot_be_approved(self, escena):
        """Si pasan más de 60 s, aprobar falla sin mover plata y la propuesta vuelve a lista."""
        escena.ciclo(minutos=0)
        [p] = escena.abiertas()
        correr(escena.propuestas.cotizar(p.id))
        escena.reloj.avanzar(seconds=61)
        with pytest.raises(TransicionInvalida):
            correr(escena.propuestas.aprobar(p.id))
        assert correr(escena.propuestas.obtener(p.id)).estado == EstadoPropuesta.LISTA

    def test_belo_failure_on_confirm_keeps_the_quote(self, escena, monkeypatch):
        """Si Belo falla al confirmar y no hay transacción, la propuesta sigue cotizada."""
        escena.ciclo(minutos=0)
        [p] = escena.abiertas()
        correr(escena.propuestas.cotizar(p.id))

        async def falla(_):
            raise ConnectionError("sin red")

        monkeypatch.setattr(escena.belo, "confirmar", falla)
        monkeypatch.setattr(escena.belo, "consultar", falla)
        with pytest.raises(BeloNoDisponible) as error:
            correr(escena.propuestas.aprobar(p.id))
        assert error.value.se_movio_plata is False
        assert correr(escena.propuestas.obtener(p.id)).estado == EstadoPropuesta.COTIZADA

    def test_rejected_in_app_ends_failed(self, reloj):
        """Si el usuario rechaza en Belo, la propuesta queda fallida y sin conversión."""
        escena = Escena(reloj, belo=BeloSimulado(reloj, segundos_codigo=1, fallar_confirmaciones=True))
        escena.ciclo(minutos=0)
        [p] = escena.abiertas()
        correr(escena.propuestas.cotizar(p.id))
        correr(escena.propuestas.aprobar(p.id))
        reloj.avanzar(seconds=2)
        assert correr(escena.propuestas.obtener(p.id)).estado == EstadoPropuesta.FALLIDA
        assert escena.deps.conversiones.listar() == []

    def test_discard_and_unknown_proposal(self, escena):
        """Descartar cierra la propuesta; una que no existe da «no encontrado»."""
        escena.ciclo(minutos=0)
        [p] = escena.abiertas()
        assert correr(escena.propuestas.descartar(p.id)).estado == EstadoPropuesta.DESCARTADA
        with pytest.raises(TransicionInvalida):
            correr(escena.propuestas.cotizar(p.id))
        with pytest.raises(NoEncontrado):
            correr(escena.propuestas.obtener("no-existe"))


class TestLimits:
    def test_gain_over_cost_blocks_small_moves(self, reloj):
        """Si volver al máximo de 30 días no paga el costo de ida y vuelta, no propone y avisa."""
        escena = Escena(reloj, sembrar_datos=False)
        planos = [cotizacion(reloj.ahora() - timedelta(hours=h), "3600", "3517") for h in range(1, 24 * 9)]
        escena.deps.cotizaciones.agregar(planos)
        correr(sembrar(escena.deps))
        resumen = escena.ciclo("3520", "3437")
        assert resumen.propuestas == []
        avisos = [e.titulo for e in escena.deps.eventos.recientes() if e.tipo == TipoEvento.AVISO]
        assert any("no supera el costo" in a for a in avisos)

    def test_no_surplus_no_proposal(self, escena):
        """Sin excedente (reserva enorme), la señal solo deja un aviso."""
        CasosAjustes(escena.deps).actualizar({"reserva": "200000000"})
        resumen = escena.ciclo(minutos=0)
        assert resumen.propuestas == []
        assert any("no hay plata libre" in e.titulo for e in escena.deps.eventos.recientes())

    def test_reserve_setting_updates_protect_rule(self, escena):
        """Cambiar la reserva en ajustes también cambia la regla de proteger pagos."""
        CasosAjustes(escena.deps).actualizar({"reserva": "20000000"})
        regla = next(r for r in escena.deps.reglas.listar() if r.tipo == TipoRegla.PROTEGER_PAGOS)
        assert regla.parametros["reserva"] == Decimal("20000000")
        assert correr(escena.tablero.cobertura()).excedente.valor == Decimal("66050000")


class TestAlertsAndRules:
    def test_threshold_alert_once_per_crossing(self, escena):
        """Un umbral de aviso avisa al cruzar, no en cada revisión bajo el umbral."""
        escena.deps.reglas.guardar(Regla("umbral", {"direccion": "baja", "tasa": "3500"}))
        escena.ciclo(minutos=0)
        primero = escena.ciclo("3490", "3407")
        segundo = escena.ciclo("3485", "3402")
        assert len([a for a in primero.avisos if "bajó de" in a]) == 1
        assert not [a for a in segundo.avisos if "bajó de" in a]

    def test_rule_listing_counts_and_allows_today(self, escena):
        """Las reglas de señal cuentan activaciones; las de límite dicen lo que permiten hoy."""
        vistas = {v.regla.tipo: v for v in correr(escena.reglas.listar())}
        assert vistas[TipoRegla.COMPRAR_BAJO_PROMEDIO].veces_30d == 1
        assert vistas[TipoRegla.PROTEGER_PAGOS].permite_hoy == "Hoy deja libres $69.050.000 para convertir."
        assert vistas[TipoRegla.POR_PARTES].permite_hoy == "Hoy permite hasta ≈ $23.000.000 por vez."
        assert vistas[TipoRegla.GANANCIA_SOBRE_COSTO].permite_hoy == "Frena lo que no supere el costo de hoy, 2,3 %."

    def test_preview_counts_crossings(self, escena):
        """La vista previa de «baja de 3.450» cuenta un cruce en 30 días."""
        vista = correr(escena.reglas.vista_previa("umbral", {"direccion": "baja", "tasa": "3450"}))
        assert vista.veces == 1 and vista.linea_actual == Decimal("3450")

    def test_interpret_delegates_to_port(self, escena):
        """Interpretar usa el puerto del intérprete."""
        resultado = correr(escena.reglas.interpretar("avísame si baja de 3.450"))
        assert resultado.regla.tipo == TipoRegla.UMBRAL


class TestDashboard:
    def test_today_view(self, escena):
        """Hoy: total ≈ $228.524.000, pagos cubiertos, señal a 1,44 % y la propuesta en espera."""
        escena.ciclo(minutos=0)
        hoy = correr(escena.tablero.hoy())
        assert hoy.saldos.total_pesos == Decimal("184600000") + Decimal("43923859")
        assert hoy.cobertura.cubierta
        assert hoy.cobertura.excedente.valor == Decimal("69050000")
        assert hoy.senal.regla.tipo == TipoRegla.COMPRAR_BAJO_PROMEDIO
        assert len(hoy.propuestas) == 1

    def test_rate_view(self, escena):
        """Tasa: pico de 3.612 en 7 días (≈ 3.646 en 30), vías de venta y activaciones en 30 días."""
        escena.ciclo(minutos=0)
        assert correr(escena.tablero.tasa("7d")).pico.compra == Decimal("3612")
        vista = correr(escena.tablero.tasa("30d"))
        assert vista.pico.compra == Decimal("3646.38")
        assert vista.vias == [("proveedor", Decimal("3437.11")), ("directo", Decimal("3406.82"))]
        assert round(vista.promedio) == 3571
        assert len(vista.disparos) >= 2

    def test_backtest_runs_over_a_year(self, escena):
        """La prueba histórica corre sobre 366 días con el monto de un tercio del excedente."""
        resultado, fuente = correr(CasosPrueba(escena.deps).ejecutar())
        assert "simulada" in fuente
        assert resultado.monto_por_operacion == Decimal("23000000")
        assert resultado.conversiones == resultado.ganadoras + resultado.perdedoras
