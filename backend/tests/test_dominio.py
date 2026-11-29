"""Pruebas unitarias del dominio: montos, calendario, cobertura, escenarios y propuestas."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from kairo.domain import formato
from kairo.domain.calendario import Entrada, Pago, Repeticion, expandir_pagos
from kairo.domain.cobertura import calcular_excedente, cobertura_por_moneda, sobrante
from kairo.domain.dinero import Moneda, Monto, cadena, decimal_de, truncar_a
from kairo.domain.errores import DatoInvalido, MontoInvalido, TransicionInvalida
from kairo.domain.escenarios import Operacion, calcular_escenarios
from kairo.domain.propuesta import (
    Conversion,
    CotizacionVigente,
    EstadoPropuesta,
    Propuesta,
    RegistroConversiones,
)
from kairo.infrastructure.semilla import entradas_del_brief, pagos_del_brief

from .conftest import AHORA

HOY = date(2026, 11, 28)


class TestMoney:
    def test_rejects_floats(self):
        """Un float nunca entra como monto."""
        with pytest.raises(MontoInvalido):
            decimal_de(3519.54)

    def test_reads_strings_and_formats_without_exponent(self):
        """Las cadenas se leen exactas y salen sin notación científica."""
        assert decimal_de("184600000") == Decimal("184600000")
        assert cadena(Decimal("1.846E+8")) == "184600000"
        assert cadena(Decimal("3519.540")) == "3519.54"

    def test_amounts_in_different_currencies_do_not_add(self):
        """No se suman pesos con dólares sin convertir."""
        with pytest.raises(MontoInvalido):
            Monto.de("1", Moneda.COP) + Monto.de("1", Moneda.USD)

    def test_colombian_format(self):
        """Formato es-CO: puntos de miles y coma decimal."""
        assert formato.pesos(Decimal("184600000")) == "$184.600.000"
        assert formato.pesos(Decimal("-539000")) == "−$539.000"
        assert formato.tasa(Decimal("3519.54")) == "3.519,54"
        assert formato.dolares(Decimal("12480")) == "US$ 12.480"
        assert formato.porcentaje(Decimal("2.4")) == "2,4 %"

    def test_truncates_to_step(self):
        """Un tercio del excedente se baja al múltiplo de $100.000."""
        assert truncar_a(Decimal("69050000") / 3, Decimal("100000")) == Decimal("23000000")


class TestCalendar:
    def test_monthly_repeat_clamps_short_months(self):
        """Un pago mensual el 31 cae el último día de los meses cortos."""
        pago = Pago("Arriendo", "100", Moneda.COP, date(2027, 1, 31), Repeticion.MENSUAL)
        assert pago.ocurrencias(date(2027, 1, 1), date(2027, 4, 30)) == [
            date(2027, 1, 31),
            date(2027, 2, 28),
            date(2027, 3, 31),
            date(2027, 4, 30),
        ]

    def test_biweekly_repeat_pays_twice_a_month(self):
        """La quincena del 15 se paga el 15 y el 30 (28 en febrero)."""
        pago = Pago("Nómina", "61300000", Moneda.COP, date(2026, 12, 15), Repeticion.QUINCENAL)
        assert pago.ocurrencias(date(2026, 12, 1), date(2027, 2, 28)) == [
            date(2026, 12, 15),
            date(2026, 12, 30),
            date(2027, 1, 15),
            date(2027, 1, 30),
            date(2027, 2, 15),
            date(2027, 2, 28),
        ]

    def test_one_off_payment_only_inside_range(self):
        """Un pago sin repetición aparece solo si cae en el rango."""
        pago = Pago("Madera", "1", Moneda.COP, date(2026, 12, 20))
        assert pago.ocurrencias(HOY, date(2026, 12, 19)) == []
        assert pago.ocurrencias(HOY, date(2026, 12, 20)) == [date(2026, 12, 20)]

    def test_validates_name_and_amount(self):
        """Sin nombre o con monto cero, el pago no es válido."""
        with pytest.raises(DatoInvalido):
            Pago(" ", "1", Moneda.COP, HOY)
        with pytest.raises(DatoInvalido):
            Entrada("Cobro", "0", Moneda.USD, HOY)


class TestCoverage:
    def test_surplus_of_the_brief(self):
        """$184.600.000 − $98.550.000 − $17.000.000 = $69.050.000."""
        ocurrencias = expandir_pagos(pagos_del_brief(HOY), HOY, HOY + timedelta(days=60))
        exc = calcular_excedente(Decimal("184600000"), ocurrencias, HOY, 30, Decimal("17000000"))
        assert exc.pagos_pesos == Decimal("98550000")
        assert exc.valor == Decimal("69050000")
        assert exc.convertible == Decimal("69050000")

    def test_surplus_never_negative_when_converting(self):
        """Si los pagos superan el saldo, no hay nada convertible."""
        ocurrencias = expandir_pagos(pagos_del_brief(HOY), HOY, HOY + timedelta(days=60))
        exc = calcular_excedente(Decimal("50000000"), ocurrencias, HOY, 30, Decimal("17000000"))
        assert exc.valor < 0
        assert exc.convertible == 0

    def test_dollar_payment_is_covered_by_current_balance(self):
        """El pago del 4/12 en dólares ya está cubierto con los US$ 12.480."""
        hasta = HOY + timedelta(days=45)
        ocurrencias = expandir_pagos(pagos_del_brief(HOY), HOY, hasta)
        saldos = {Moneda.COP: Decimal("184600000"), Moneda.USD: Decimal("12480"), Moneda.MXN: Decimal("0")}
        coberturas = {
            c.moneda: c for c in cobertura_por_moneda(saldos, ocurrencias, entradas_del_brief(HOY), HOY, hasta)
        }
        usd = coberturas[Moneda.USD]
        assert usd.cubierta
        assert usd.neto == Decimal("19280")
        assert sobrante(usd) == Decimal("4280")  # no cuenta con el cobro del mismo día
        assert coberturas[Moneda.COP].cubierta

    def test_detects_first_uncovered_payment(self):
        """Marca el primer pago que no alcanza a cubrirse."""
        ocurrencias = expandir_pagos(pagos_del_brief(HOY), HOY, HOY + timedelta(days=45))
        cob = cobertura_por_moneda({Moneda.COP: Decimal("80000000")}, ocurrencias, [], HOY, HOY + timedelta(days=45))
        pesos = next(c for c in cob if c.moneda == Moneda.COP)
        assert not pesos.cubierta
        assert pesos.primer_faltante == date(2026, 12, 20)


class TestScenarios:
    def _brief(self):
        return calcular_escenarios(
            Operacion.COMPRAR_USD,
            Decimal("23000000"),
            Decimal("3519.54"),
            Decimal("3437.11"),
            Decimal("14.23"),
            Decimal("10.00"),
            15,
            Decimal("3"),
        )

    def test_receives_dollars(self):
        """$23.000.000 a 3.519,54 → US$ 6.534,94."""
        assert self._brief().recibes == Decimal("6534.94")

    def test_up_same_and_down(self):
        """Sube a 3.650: +$852.549; igual: −$538.676 (el costo); baja a 3.350: −$1.107.935."""
        e = self._brief()
        assert (e.sube.tasa, e.sube.diferencia) == (Decimal("3650"), Decimal("852549"))
        assert e.igual.tasa == Decimal("3437.11")
        assert e.igual.diferencia == Decimal("-538676")
        assert (e.baja.tasa, e.baja.diferencia) == (Decimal("3350"), Decimal("-1107935"))
        assert e.costo_ida_vuelta == Decimal("538676")
        assert round(e.costo_ida_vuelta_pct, 2) == Decimal("2.34")

    def test_yield_lost_and_loss_alert(self):
        """Dejar de ganar 14,23 % vs 10 % por 15 días ≈ $40.000; la regla del 3 % avisa en 3.334."""
        e = self._brief()
        assert e.rendimiento_perdido == Decimal("39982")
        assert e.aviso_en == Decimal("3334.00")

    def test_selling_dollars_scenarios(self):
        """Vender US$ 1.000 a 3.437,11 da $3.437.110; volver a dólares cuesta el diferencial."""
        e = calcular_escenarios(
            Operacion.VENDER_USD,
            Decimal("1000"),
            Decimal("3519.54"),
            Decimal("3437.11"),
            Decimal("14.23"),
            Decimal("10"),
            15,
        )
        assert e.recibes == Decimal("3437110")
        assert e.igual.diferencia == Decimal("-23.42")
        assert e.baja.diferencia > e.igual.diferencia > e.sube.diferencia
        assert e.rendimiento_perdido < 0  # en pesos se gana más rendimiento


def _propuesta(estado=EstadoPropuesta.LISTA) -> Propuesta:
    return Propuesta(Operacion.COMPRAR_USD, Decimal("23000000"), ["motivo"], AHORA, estado=estado, id="p1")


def _cotizacion(vence: datetime) -> CotizacionVigente:
    return CotizacionVigente("tx-1", "3519.54", "23000000", Moneda.COP, "6534.94", Moneda.USD, vence)


class TestProposalStateMachine:
    def test_full_happy_path(self):
        """en_espera → lista → cotizada → esperando_codigo → completada."""
        p = _propuesta(EstadoPropuesta.EN_ESPERA)
        p.pasar_a(EstadoPropuesta.LISTA, AHORA)
        p.cotizar(_cotizacion(AHORA + timedelta(seconds=60)), AHORA)
        assert p.aprobar(AHORA + timedelta(seconds=10)) == "tx-1"
        assert p.estado == EstadoPropuesta.ESPERANDO_CODIGO
        assert p.registrar_resultado("tx-1", True, AHORA) is True
        assert p.estado == EstadoPropuesta.COMPLETADA

    @pytest.mark.parametrize(
        ("desde", "hacia"),
        [
            (EstadoPropuesta.LISTA, EstadoPropuesta.ESPERANDO_CODIGO),
            (EstadoPropuesta.LISTA, EstadoPropuesta.COMPLETADA),
            (EstadoPropuesta.EN_ESPERA, EstadoPropuesta.COMPLETADA),
            (EstadoPropuesta.DESCARTADA, EstadoPropuesta.LISTA),
            (EstadoPropuesta.COMPLETADA, EstadoPropuesta.FALLIDA),
            (EstadoPropuesta.ESPERANDO_CODIGO, EstadoPropuesta.DESCARTADA),
        ],
    )
    def test_rejects_invalid_jumps(self, desde, hacia):
        """Los saltos que no están en la máquina de estados se rechazan."""
        with pytest.raises(TransicionInvalida):
            _propuesta(desde).pasar_a(hacia, AHORA)

    def test_cannot_approve_without_quote(self):
        """No se aprueba sin cotización."""
        with pytest.raises(TransicionInvalida):
            _propuesta().aprobar(AHORA)

    def test_cannot_approve_an_expired_quote(self):
        """Una cotización vencida no se aprueba; al revisarla, vuelve a lista."""
        p = _propuesta()
        p.cotizar(_cotizacion(AHORA + timedelta(seconds=60)), AHORA)
        tarde = AHORA + timedelta(seconds=61)
        with pytest.raises(TransicionInvalida):
            p.aprobar(tarde)
        assert p.vencer_cotizacion(tarde)
        assert p.estado == EstadoPropuesta.LISTA

    def test_result_is_idempotent_by_transaction_id(self):
        """Aplicar dos veces el mismo resultado no cambia nada; otro id se rechaza."""
        p = _propuesta()
        p.cotizar(_cotizacion(AHORA + timedelta(seconds=60)), AHORA)
        p.aprobar(AHORA)
        assert p.registrar_resultado("tx-1", True, AHORA)
        assert not p.registrar_resultado("tx-1", True, AHORA)
        with pytest.raises(TransicionInvalida):
            p.registrar_resultado("otro", True, AHORA)

    def test_conversion_registry_ignores_duplicates(self):
        """La misma transacción de Belo se registra una sola vez."""
        c = Conversion(
            "tx-1",
            "p1",
            Operacion.COMPRAR_USD,
            Decimal("3519.54"),
            Decimal("23000000"),
            Moneda.COP,
            Decimal("6534.94"),
            Moneda.USD,
            AHORA,
        )
        registro = RegistroConversiones()
        assert registro.registrar(c)
        assert not registro.registrar(c)
        assert len(registro) == 1
