"""Pruebas de las reglas: validación, frases y evaluación por cruces sobre la serie."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from kairo.domain.cotizacion import Serie
from kairo.domain.errores import ReglaInvalida
from kairo.domain.prueba_historica import probar_reglas
from kairo.domain.reglas import Regla, TipoRegla, disparos, estado_actual
from kairo.infrastructure.belo.serie_demo import serie_demo

from .conftest import AHORA
from .dobles import cotizacion

SERIE = Serie(serie_demo(AHORA))
HACE_30 = AHORA - timedelta(days=30)


class TestRuleValidation:
    def test_normalizes_parameters(self):
        """Los parámetros quedan como Decimal e int."""
        r = Regla("comprar_bajo_promedio", {"pct": "2", "dias": "7"})
        assert r.parametros == {"pct": Decimal("2"), "dias": 7}

    @pytest.mark.parametrize(
        ("tipo", "parametros"),
        [
            ("comprar_bajo_promedio", {}),
            ("comprar_bajo_promedio", {"pct": "80"}),
            ("umbral", {"direccion": "al lado", "tasa": "3450"}),
            ("umbral", {"direccion": "baja", "tasa": "-1"}),
            ("por_partes", {"fraccion": "3/2"}),
            ("inventado", {}),
        ],
    )
    def test_rejects_invalid_parameters(self, tipo, parametros):
        """Parámetros faltantes o fuera de rango no forman una regla."""
        with pytest.raises(ReglaInvalida):
            Regla(tipo, parametros)

    def test_plain_language_phrases(self):
        """Cada regla se puede decir en una frase."""
        assert Regla("comprar_bajo_promedio", {"pct": "2", "dias": 7}).frase() == (
            "Comprar dólares si están 2 % por debajo del promedio de 7 días"
        )
        assert Regla("umbral", {"direccion": "baja", "tasa": "3450"}).frase() == "Avisarme si el dólar baja de 3.450"
        assert Regla("proteger_pagos", {"dias": 30, "reserva": "17000000"}).frase() == (
            "No tocar los pagos de los próximos 30 días y dejar $17.000.000 de reserva"
        )
        assert Regla("por_partes", {"fraccion": "1/3"}).frase() == "Convertir máximo un tercio del excedente por vez"


class TestRuleEvaluation:
    @pytest.mark.parametrize(
        ("tipo", "parametros", "veces"),
        [
            ("comprar_bajo_promedio", {"pct": "2", "dias": 7}, 1),
            ("vender_sobre_promedio", {"pct": "2", "dias": 7}, 1),
            ("umbral", {"direccion": "baja", "tasa": "3450"}, 1),
            ("movimiento_diario", {"pct": "1.5"}, 2),
            ("perdida_maxima", {"pct": "3"}, 1),
        ],
    )
    def test_crossings_in_30_days_match_the_prototype(self, tipo, parametros, veces):
        """Sobre la serie del prototipo, las reglas se activan las mismas veces que allá."""
        assert len(disparos(Regla(tipo, parametros), SERIE, HACE_30)) == veces

    def test_counts_crossings_not_points(self):
        """Diez puntos seguidos bajo el umbral son un solo cruce."""
        puntos = [cotizacion(AHORA + timedelta(hours=i), "3500" if 3 <= i < 13 else "3600") for i in range(20)]
        lista = disparos(Regla("umbral", {"direccion": "baja", "tasa": "3550"}), puntos)
        assert len(lista) == 1
        assert lista[0].instante == AHORA + timedelta(hours=3)

    def test_current_signal_of_the_brief(self):
        """Hoy: promedio de 7 días ≈ 3.571, 1,45 % por debajo, sin cruzar el 2 %; pico 3.612."""
        estado = estado_actual(Regla("comprar_bajo_promedio", {"pct": "2", "dias": 7}), SERIE)
        assert round(estado.referencia) == 3571
        assert round(estado.brecha_pct, 2) == Decimal("1.45")
        assert not estado.cumple and not estado.cruza_ahora
        assert round(estado.faltan, 2) == Decimal("19.78")
        assert SERIE.maximo(AHORA + timedelta(minutes=1), 7) == Decimal("3612")

    def test_moving_average_needs_full_window(self):
        """Sin historia suficiente, el promedio no se calcula ni dispara."""
        puntos = [cotizacion(AHORA + timedelta(hours=i), "3500") for i in range(10)]
        estado = estado_actual(Regla("comprar_bajo_promedio", {"pct": "2", "dias": 7}), puntos)
        assert estado.referencia is None and not estado.cumple

    def test_limit_rules_do_not_fire(self):
        """Proteger pagos, por partes y costo no se disparan con la tasa."""
        assert disparos(Regla(TipoRegla.POR_PARTES, {"fraccion": "1/3"}), SERIE) == []


class TestBacktest:
    def test_buys_on_dip_and_sells_on_rise(self):
        """Compra en la bajada, vende en el rebote y descuenta el costo de ida y vuelta."""
        inicio = date(2026, 1, 1)
        valores = [4000] * 10 + [3800] * 3 + [4000] * 5 + [4300] * 8
        trm = [(inicio + timedelta(days=i), Decimal(v)) for i, v in enumerate(valores)]
        reglas = [
            Regla("comprar_bajo_promedio", {"pct": "2", "dias": 7}),
            Regla("vender_sobre_promedio", {"pct": "2", "dias": 7}),
        ]
        r = probar_reglas(trm, reglas, Decimal("23000000"))
        assert r.conversiones == 1 and r.ganadoras == 1
        op = r.operaciones[0]
        assert op.compra_fecha == date(2026, 1, 11) and op.venta_fecha == date(2026, 1, 14)
        assert op.cerrada_por == "vender_sobre_promedio"
        assert r.neto > 0

    def test_without_buy_rule_there_are_no_conversions(self):
        """Sin regla de compra activa, la prueba no hace nada."""
        trm = [(date(2026, 1, 1) + timedelta(days=i), Decimal(4000)) for i in range(30)]
        assert probar_reglas(trm, [], Decimal("1")).conversiones == 0
