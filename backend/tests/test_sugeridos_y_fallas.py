"""Motivo de falla, serie de la prueba histórica, pagos sugeridos y fecha de la primera conexión."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from kairo.application.casos_uso.conexion import CasosConexion
from kairo.composicion import Config, construir
from kairo.domain.calendario import Repeticion
from kairo.domain.dinero import Moneda
from kairo.domain.escenarios import Operacion
from kairo.domain.propuesta import (
    CotizacionVigente,
    EstadoPropuesta,
    MotivoFalla,
    Propuesta,
    motivo_de_falla,
)
from kairo.domain.prueba_historica import probar_reglas
from kairo.domain.recurrencia import (
    Confianza,
    Salida,
    clave_nombre,
    detectar_pagos_recurrentes,
    proxima_fecha,
)
from kairo.infrastructure.belo.oauth import ConexionSimulada
from kairo.infrastructure.persistencia import codecs, sqlite
from kairo.infrastructure.semilla import reglas_del_brief
from kairo.interfaces.api.app import crear_app

from .conftest import AHORA
from .dobles import EventosMemoria

HOY = date(2026, 11, 28)
NOMINA = Decimal("61300000")
ARRIENDO = Decimal("9800000")


def correr(coro):
    return asyncio.run(coro)


@pytest.fixture
def contenedor(reloj):
    c = construir(Config(db=":memory:", vigilar=False, segundos_codigo=5), reloj=reloj)
    yield c
    c.cerrar()


@pytest.fixture
def cliente(contenedor):
    with TestClient(crear_app(contenedor, vigilar=False)) as cliente:
        yield cliente


def _salidas(nombre: str, monto: Decimal, fechas: list[date], moneda: Moneda = Moneda.COP) -> list[Salida]:
    return [Salida(nombre, monto, moneda, f) for f in fechas]


def _esperando_codigo() -> Propuesta:
    p = Propuesta(Operacion.COMPRAR_USD, "23000000", ["prueba"], AHORA)
    cot = CotizacionVigente("tx-1", "3519.54", "23000000", Moneda.COP, "6534.94", Moneda.USD, AHORA + timedelta(60))
    p.cotizar(cot, AHORA)
    p.aprobar(AHORA)
    return p


# --------------------------------------------------------------------------- motivo de falla


class TestFailureReason:
    @pytest.mark.parametrize(
        ("causa", "motivo"),
        [
            ("insufficient_funds", MotivoFalla.SALDO),
            ("INSUFFICIENT_BALANCE", MotivoFalla.SALDO),
            ("No alcanzó el saldo en Belo.", MotivoFalla.SALDO),
            ("rejected", MotivoFalla.RECHAZADA),
            ("La rechazaste en la app de Belo.", MotivoFalla.RECHAZADA),
            ("expired", MotivoFalla.VENCIDA),
            ("Venció sin tu código.", MotivoFalla.VENCIDA),
            ("failed", MotivoFalla.BELO),
            (None, MotivoFalla.BELO),
        ],
    )
    def test_classifies_belo_cause(self, causa, motivo):
        """La causa cruda de Belo (código, estado de la aprobación o texto) se clasifica en cuatro motivos."""
        assert motivo_de_falla(causa) == motivo

    def test_failed_result_keeps_reason_and_success_clears_it(self):
        """Una falla guarda el motivo (belo si no se sabe); una exitosa no tiene motivo."""
        p = _esperando_codigo()
        assert p.registrar_resultado("tx-1", False, AHORA, "x", MotivoFalla.SALDO)
        assert p.estado == EstadoPropuesta.FALLIDA and p.motivo_falla == MotivoFalla.SALDO

        sin_motivo = _esperando_codigo()
        sin_motivo.registrar_resultado("tx-1", False, AHORA)
        assert sin_motivo.motivo_falla == MotivoFalla.BELO

        exitosa = _esperando_codigo()
        exitosa.registrar_resultado("tx-1", True, AHORA)
        assert exitosa.motivo_falla is None

    def test_codec_round_trip_and_old_records(self):
        """Se guarda y se lee; una fallida guardada antes del campo lo deriva del detalle."""
        p = _esperando_codigo()
        p.registrar_resultado("tx-1", False, AHORA, "Rechazada en la app de Belo.", MotivoFalla.RECHAZADA)
        datos = codecs.propuesta_a_dict(p)
        assert codecs.propuesta_de_dict("p1", datos).motivo_falla == MotivoFalla.RECHAZADA
        datos.pop("motivo_falla")
        assert codecs.propuesta_de_dict("p1", datos).motivo_falla == MotivoFalla.RECHAZADA
        assert codecs.propuesta_de_dict("p2", codecs.propuesta_a_dict(_esperando_codigo())).motivo_falla is None

    def test_api_reports_balance_failure(self, cliente, contenedor, reloj):
        """Si al liquidar ya no alcanza el saldo, la propuesta queda fallida con motivo «saldo»."""
        [p] = cliente.get("/api/propuestas").json()
        assert p["motivo_falla"] is None
        cliente.post(f"/api/propuestas/{p['id']}/cotizar")
        cliente.post(f"/api/propuestas/{p['id']}/aprobar")
        contenedor.belo._saldos[Moneda.COP] = Decimal("1000")  # salió plata por otro lado
        reloj.avanzar(seconds=6)
        final = cliente.get(f"/api/propuestas/{p['id']}").json()
        assert final["estado"] == "fallida" and final["motivo_falla"] == "saldo"
        assert "saldo" in final["detalle"]

    def test_api_reports_rejection(self, cliente, contenedor, reloj):
        """Un rechazo en la app de Belo queda con motivo «rechazada»."""
        contenedor.belo.fallar_confirmaciones = True
        [p] = cliente.get("/api/propuestas").json()
        cliente.post(f"/api/propuestas/{p['id']}/cotizar")
        cliente.post(f"/api/propuestas/{p['id']}/aprobar")
        reloj.avanzar(seconds=6)
        final = cliente.get(f"/api/propuestas/{p['id']}").json()
        assert final["estado"] == "fallida" and final["motivo_falla"] == "rechazada"


# --------------------------------------------------------------------------- prueba histórica


class TestBacktestSeries:
    def test_result_carries_the_daily_series(self):
        """El resultado trae la TRM diaria que se usó, tal cual."""
        trm = [(HOY - timedelta(days=i), Decimal("4000") - i) for i in range(10, -1, -1)]
        assert probar_reglas(trm, reglas_del_brief(), Decimal("1")).serie == trm

    def test_api_returns_one_point_per_day(self, cliente):
        """La serie cubre el año usado, un punto por día, con la TRM como cadena."""
        cuerpo = cliente.get("/api/prueba-historica").json()
        serie = cuerpo["serie"]
        assert len(serie) == 366
        assert serie[0]["fecha"] == cuerpo["desde"] and serie[-1]["fecha"] == cuerpo["hasta"]
        assert isinstance(serie[0]["trm"], str)
        fechas = {p["fecha"] for p in serie}
        assert all(o["compra_fecha"] in fechas and o["venta_fecha"] in fechas for o in cuerpo["operaciones"])


# --------------------------------------------------------------------------- pagos sugeridos


class TestRecurringDetection:
    def test_biweekly_payroll(self):
        """Nómina el 15 y el 30 durante tres meses → quincenal, confianza alta, próxima el 30/11."""
        fechas = [date(2026, m, d) for m in (9, 10) for d in (15, 30)] + [date(2026, 11, 15)]
        [s] = detectar_pagos_recurrentes(_salidas("Nómina quincena", NOMINA, fechas), HOY)
        assert (s.repeticion, s.monto, s.fecha_proxima) == (Repeticion.QUINCENAL, NOMINA, date(2026, 11, 30))
        assert s.confianza == Confianza.ALTA and s.veces == 5

    def test_monthly_rent(self):
        """Arriendo el 1 de cada mes → mensual, próxima el 1/12."""
        fechas = [date(2026, m, 1) for m in (8, 9, 10, 11)]
        [s] = detectar_pagos_recurrentes(_salidas("Arriendo bodega", ARRIENDO, fechas), HOY)
        assert (s.repeticion, s.fecha_proxima, s.confianza) == (Repeticion.MENSUAL, date(2026, 12, 1), Confianza.ALTA)

    def test_similar_amounts_and_names_group_together(self):
        """Montos dentro del ±10 % y nombres que solo cambian en fechas o tildes cuentan como el mismo pago."""
        salidas = [
            Salida("Nómina 15/10", Decimal("60000000"), Moneda.COP, date(2026, 10, 15)),
            Salida("NOMINA 30/10", Decimal("62000000"), Moneda.COP, date(2026, 10, 30)),
            Salida("nomina 15-11", Decimal("61300000"), Moneda.COP, date(2026, 11, 15)),
        ]
        [s] = detectar_pagos_recurrentes(salidas, HOY)
        assert s.repeticion == Repeticion.QUINCENAL and s.monto == NOMINA
        assert s.confianza == Confianza.MEDIA  # los montos varían más del 2 %
        assert clave_nombre("Nómina 15/10") == clave_nombre("NOMINA 30/10") == "nomina"

    def test_two_occurrences_are_medium_confidence(self):
        """Con solo dos salidas se sugiere, pero con confianza media."""
        fechas = [date(2026, 10, 1), date(2026, 11, 1)]
        [s] = detectar_pagos_recurrentes(_salidas("Arriendo", ARRIENDO, fechas), HOY)
        assert s.confianza == Confianza.MEDIA

    @pytest.mark.parametrize(
        "salidas",
        [
            _salidas("Madera", Decimal("27450000"), [date(2026, 9, 3), date(2026, 10, 21)]),  # 48 días
            _salidas("Madera", Decimal("27450000"), [date(2026, 11, 3)]),  # una sola vez
            _salidas("Arriendo", ARRIENDO, [date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1)]),  # ya no se repite
            [
                Salida("Proveedor", Decimal("10000000"), Moneda.COP, date(2026, 10, 1)),
                Salida("Proveedor", Decimal("30000000"), Moneda.COP, date(2026, 11, 1)),
            ],  # montos distintos
            [
                Salida("Herrajes", Decimal("8200"), Moneda.USD, date(2026, 10, 4)),
                Salida("Herrajes", Decimal("8200"), Moneda.COP, date(2026, 11, 4)),
            ],  # monedas distintas
        ],
    )
    def test_ignores_what_does_not_repeat(self, salidas):
        """Intervalos irregulares, una sola salida, recurrencias viejas o montos/monedas distintos no se sugieren."""
        assert detectar_pagos_recurrentes(salidas, HOY) == []

    def test_next_date_follows_payment_rules(self):
        """La próxima fecha usa la regla de los pagos: 15 y 30 (28 en febrero), mismo día cada mes."""
        assert proxima_fecha(15, Repeticion.QUINCENAL, date(2027, 2, 16)) == date(2027, 2, 28)
        assert proxima_fecha(15, Repeticion.QUINCENAL, date(2027, 3, 1)) == date(2027, 3, 15)
        assert proxima_fecha(31, Repeticion.MENSUAL, date(2027, 2, 1)) == date(2027, 2, 28)

    def test_sorted_by_amount(self):
        """Primero el más grande."""
        salidas = _salidas("Arriendo", ARRIENDO, [date(2026, 10, 1), date(2026, 11, 1)]) + _salidas(
            "Nómina", NOMINA, [date(2026, 10, 30), date(2026, 11, 15)]
        )
        assert [s.nombre for s in detectar_pagos_recurrentes(salidas, HOY)] == ["Nómina", "Arriendo"]

    def test_api_suggests_payroll_and_rent_from_simulated_movements(self, cliente):
        """En la cuenta simulada se ven la nómina quincenal y el arriendo mensual del brief, nada más."""
        sugeridos = cliente.get("/api/pagos/sugeridos").json()
        assert [(s["nombre"], s["monto"], s["repeticion"], s["fecha_proxima"]) for s in sugeridos] == [
            ("Nómina quincena", "61300000", "quincenal", "2026-11-30"),
            ("Arriendo bodega", "9800000", "mensual", "2026-12-01"),
        ]
        assert all(s["origen"] == "movimientos_belo" and s["confianza"] == "alta" for s in sugeridos)

    def test_api_returns_empty_list_without_movements(self, cliente, contenedor):
        """Sin movimientos (o si Belo no responde) la lista viene vacía."""
        contenedor.belo._movimientos = []
        assert cliente.get("/api/pagos/sugeridos").json() == []


# --------------------------------------------------------------------------- primera conexión


class TestConnectedSince:
    def test_simulated_account_reports_fixed_date(self, cliente):
        """La cuenta de demostración está conectada desde el 1/11/2026."""
        cuerpo = cliente.get("/api/conexion").json()
        assert datetime.fromisoformat(cuerpo["conectada_desde"]).date() == date(2026, 11, 1)

    def test_null_while_disconnected_and_kept_after_reconnecting(self, cliente):
        """Desconectada no reporta fecha; al volver a conectar se conserva la primera."""
        assert cliente.post("/api/conexion/desconectar").json()["conectada_desde"] is None
        url = cliente.post("/api/conexion/iniciar").json()["url_autorizacion"]
        cliente.get(url.split("localhost:8000")[1], follow_redirects=False)
        cuerpo = cliente.get("/api/conexion").json()
        assert cuerpo["conectado"] is True
        assert datetime.fromisoformat(cuerpo["conectada_desde"]).date() == date(2026, 11, 1)

    def test_first_successful_connection_is_persisted(self, reloj):
        """Sin fecha por defecto se guarda el instante de la primera conexión y no cambia con las siguientes."""
        base = sqlite.BaseSqlite(":memory:")
        conexion = ConexionSimulada(conectado=False)
        casos = CasosConexion(conexion, EventosMemoria(), reloj, sqlite.RepositorioConexionSqlite(base))
        assert casos.conectada_desde(False) is None

        async def conectar() -> None:
            url = await conexion.iniciar()
            await casos.completar("simulado", url.split("state=")[1])

        correr(conectar())
        assert casos.conectada_desde(True) == AHORA
        reloj.avanzar(days=3)
        correr(conectar())
        assert sqlite.RepositorioConexionSqlite(base).conectada_desde() == AHORA
        base.cerrar()
