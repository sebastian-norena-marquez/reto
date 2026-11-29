"""Pruebas de infraestructura: intérprete por patrones, SQLite, TRM y BeloMcp con un doble."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest

from kairo.application.errores import BeloNoDisponible, Conflicto
from kairo.application.puertos import EstadoTransaccion
from kairo.domain.calendario import Pago, Repeticion
from kairo.domain.dinero import Moneda
from kairo.domain.escenarios import Operacion, calcular_escenarios
from kairo.domain.evento import Evento, TipoEvento
from kairo.domain.propuesta import Conversion, CotizacionVigente, Propuesta
from kairo.domain.reglas import Regla, TipoRegla
from kairo.infrastructure.belo.mcp import AlmacenTokensArchivo, BeloMcp, ErrorHerramienta, resultado_a_dict
from kairo.infrastructure.historico.trm import TrmDatosAbiertos
from kairo.infrastructure.interprete.patrones import InterpretePatrones
from kairo.infrastructure.persistencia import sqlite

from .conftest import AHORA
from .dobles import cotizacion


def correr(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------- intérprete


class TestPatternInterpreter:
    @pytest.mark.parametrize(
        ("texto", "tipo", "parametros"),
        [
            (
                "Sugiéreme comprar dólares si están 2 % por debajo del promedio de los últimos 7 días.",
                TipoRegla.COMPRAR_BAJO_PROMEDIO,
                {"pct": Decimal("2"), "dias": 7},
            ),
            (
                "Sugiéreme vender dólares si están 2,5 % por encima del promedio de 14 días.",
                TipoRegla.VENDER_SOBRE_PROMEDIO,
                {"pct": Decimal("2.5"), "dias": 14},
            ),
            (
                "La plata de los pagos de los próximos 30 días no se toca, y siempre queda una reserva de $17.000.000.",
                TipoRegla.PROTEGER_PAGOS,
                {"dias": 30, "reserva": Decimal("17000000")},
            ),
            (
                "Solo sugiere si la ganancia esperada supera el costo de ida y vuelta.",
                TipoRegla.GANANCIA_SOBRE_COSTO,
                {},
            ),
            (
                "Convierte por partes: máximo un tercio del excedente por vez.",
                TipoRegla.POR_PARTES,
                {"fraccion": "1/3"},
            ),
            ("Si compré dólares y caen 3 %, avísame.", TipoRegla.PERDIDA_MAXIMA, {"pct": Decimal("3")}),
            (
                "Avísame si el dólar se mueve más de 1,5 % en un día",
                TipoRegla.MOVIMIENTO_DIARIO,
                {"pct": Decimal("1.5")},
            ),
            (
                "avísame si baja de 3.450",
                TipoRegla.UMBRAL,
                {"direccion": "baja", "tasa": Decimal("3450"), "accion": "avisar"},
            ),
            (
                "Proponme vender si sube de 3650",
                TipoRegla.UMBRAL,
                {"direccion": "sube", "tasa": Decimal("3650"), "accion": "proponer"},
            ),
            ("Deja una reserva de 20 millones", TipoRegla.PROTEGER_PAGOS, {"dias": 30, "reserva": Decimal("20000000")}),
            ("Convierte la mitad cada vez", TipoRegla.POR_PARTES, {"fraccion": "1/2"}),
        ],
    )
    def test_understands_plain_language(self, texto, tipo, parametros):
        """Lee las reglas del brief y otras frases comunes."""
        resultado = correr(InterpretePatrones().interpretar(texto))
        assert resultado.regla is not None, resultado.explicacion
        assert resultado.regla.tipo == tipo
        assert resultado.regla.parametros == parametros

    def test_suggests_types_when_it_does_not_understand(self):
        """Si no entiende, devuelve tipos sugeridos según las pistas del texto."""
        resultado = correr(InterpretePatrones().interpretar("quiero cuidar la nómina"))
        assert resultado.regla is None
        assert resultado.tipos_sugeridos[0] == TipoRegla.PROTEGER_PAGOS

    def test_asks_for_percentage_in_average_rules(self):
        """«Promedio» sin porcentaje no alcanza para armar la regla."""
        resultado = correr(InterpretePatrones().interpretar("compra bajo el promedio de 7 días"))
        assert resultado.regla is None
        assert "porcentaje" in resultado.explicacion


# --------------------------------------------------------------------------- SQLite


class TestSqlite:
    @pytest.fixture
    def base(self, tmp_path):
        b = sqlite.BaseSqlite(tmp_path / "kairo.db")
        yield b
        b.cerrar()

    def test_payments_roundtrip_keeps_decimals(self, base):
        """Un pago vuelve igual, con el monto exacto."""
        repo = sqlite.RepositorioPagosSqlite(base)
        guardado = repo.guardar(Pago("Arriendo", "9800000.50", Moneda.COP, date(2026, 12, 1), Repeticion.MENSUAL))
        leido = repo.obtener(guardado.id)
        assert leido == guardado and leido.monto == Decimal("9800000.50")
        assert repo.eliminar(guardado.id) and not repo.eliminar(guardado.id)

    def test_rules_and_proposals_roundtrip(self, base):
        """Reglas y propuestas (con escenarios y cotización) se guardan y se leen completas."""
        reglas = sqlite.RepositorioReglasSqlite(base)
        r = reglas.guardar(Regla("umbral", {"direccion": "baja", "tasa": "3450.5"}))
        assert reglas.obtener(r.id).parametros["tasa"] == Decimal("3450.5")

        props = sqlite.RepositorioPropuestasSqlite(base)
        esc = calcular_escenarios(
            Operacion.COMPRAR_USD,
            Decimal("23000000"),
            Decimal("3519.54"),
            Decimal("3437.11"),
            Decimal("14.23"),
            Decimal("10"),
            15,
            Decimal("3"),
        )
        p = Propuesta(Operacion.COMPRAR_USD, Decimal("23000000"), ["m"], AHORA, ["r1"], esc)
        p.cotizar(
            CotizacionVigente(
                "tx", "3519.54", "23000000", Moneda.COP, "6534.94", Moneda.USD, AHORA + timedelta(seconds=60)
            ),
            AHORA,
        )
        guardada = props.guardar(p)
        leida = props.obtener(guardada.id)
        assert leida.escenarios == esc
        assert leida.cotizacion == p.cotizacion

    def test_conversions_are_unique_by_transaction(self, base):
        """La base rechaza registrar dos veces la misma transacción."""
        repo = sqlite.RepositorioConversionesSqlite(base)
        c = Conversion(
            "tx-1",
            "p",
            Operacion.COMPRAR_USD,
            Decimal("3519.54"),
            Decimal("1"),
            Moneda.COP,
            Decimal("1"),
            Moneda.USD,
            AHORA,
        )
        assert repo.registrar(c) and not repo.registrar(c)
        assert len(repo.listar()) == 1

    def test_quotes_and_events_are_ordered(self, base):
        """Las cotizaciones salen en orden y los eventos del más nuevo al más viejo."""
        cot = sqlite.RepositorioCotizacionesSqlite(base)
        cot.agregar([cotizacion(AHORA + timedelta(hours=h), str(3500 + h)) for h in (2, 0, 1)])
        assert [c.compra for c in cot.desde(AHORA)] == [Decimal(3500), Decimal(3501), Decimal(3502)]
        assert cot.ultima().compra == Decimal(3502) and cot.contar() == 3

        ev = sqlite.RepositorioEventosSqlite(base)
        ev.agregar(Evento(TipoEvento.AVISO, "viejo", AHORA))
        ev.agregar(Evento(TipoEvento.AVISO, "nuevo", AHORA + timedelta(minutes=1)))
        assert [e.titulo for e in ev.recientes()] == ["nuevo", "viejo"]


# --------------------------------------------------------------------------- TRM


class TestTrm:
    def test_reads_open_data_and_fills_weekends(self):
        """La TRM de viernes vale para el fin de semana."""
        filas = [
            {"valor": "3900.5", "vigenciadesde": "2026-01-02T00:00:00.000", "vigenciahasta": "2026-01-04T00:00:00.000"},
            {"valor": "3910", "vigenciadesde": "2026-01-05T00:00:00.000", "vigenciahasta": "2026-01-05T00:00:00.000"},
        ]
        transporte = httpx.MockTransport(lambda request: httpx.Response(200, json=filas))

        async def leer():
            async with httpx.AsyncClient(transport=transporte) as cliente:
                return await TrmDatosAbiertos(cliente).serie(date(2026, 1, 1), date(2026, 1, 31))

        serie = correr(leer())
        assert serie == [
            (date(2026, 1, 2), Decimal("3900.5")),
            (date(2026, 1, 3), Decimal("3900.5")),
            (date(2026, 1, 4), Decimal("3900.5")),
            (date(2026, 1, 5), Decimal("3910")),
        ]

    def test_network_error_is_explained(self):
        """Si datos.gov.co falla, el error es para la persona."""
        transporte = httpx.MockTransport(lambda request: httpx.Response(503))

        async def leer():
            async with httpx.AsyncClient(transport=transporte) as cliente:
                return await TrmDatosAbiertos(cliente).serie(date(2026, 1, 1), date(2026, 1, 31))

        with pytest.raises(BeloNoDisponible):
            correr(leer())


# --------------------------------------------------------------------------- BeloMcp


class LlamadorGrabado:
    """Doble del servidor MCP de Belo: responde lo grabado y anota cada llamada."""

    def __init__(self, respuestas: dict[str, Any]) -> None:
        self.respuestas = respuestas
        self.llamadas: list[tuple[str, dict[str, Any]]] = []

    async def llamar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        self.llamadas.append((nombre, argumentos))
        respuesta = self.respuestas[nombre]
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta(argumentos) if callable(respuesta) else respuesta


def _preview(argumentos):
    precio = "3519.54" if argumentos["type"] == "BUY" else "3437.11"
    return {"id": "0b8f6a52-6c4e-4c43-9a51-6f1f3f2b9e10", "price": precio, "expiresAt": "2026-11-28T15:01:00Z"}


@pytest.fixture
def belo_grabado(reloj):
    llamador = LlamadorGrabado(
        {
            "belo_get_balances": {
                "balances": [
                    {
                        "currency": "COLt",
                        "available": "184600000.00",
                        "yield": {"rate": "14.23"},
                        "earned": {"total": "1", "today": "0", "month": "350000"},
                    },
                    {
                        "currency": "USDT",
                        "available": "12480.00",
                        "yield": {"rate": "3.32", "extraYield": "6.67", "totalYield": "10.00"},
                    },
                    {"currency": "ARGt", "available": "5"},
                ]
            },
            "belo_preview_swap": _preview,
            "belo_confirm_swap": {
                "id": "0b8f6a52-6c4e-4c43-9a51-6f1f3f2b9e10",
                "status": "awaiting_approval",
                "approvalExpiresAt": "2026-11-28T15:10:00Z",
            },
            "belo_get_transaction": {
                "id": "0b8f6a52-6c4e-4c43-9a51-6f1f3f2b9e10",
                "status": "success",
                "approval": {"status": "approved"},
            },
            "belo_list_transactions": {
                "transactions": [
                    {
                        "id": "t1",
                        "type": "deposit",
                        "currency": "USDT",
                        "amount": "15000.00",
                        "status": "success",
                        "createdAt": "2026-12-04T10:00:00Z",
                    }
                ],
                "pagination": {"total": 1, "nextPage": None},
            },
        }
    )
    return BeloMcp(llamador, reloj), llamador


class TestBeloMcp:
    def test_reads_balances_and_yields(self, belo_grabado):
        """Lee saldos como decimales exactos y usa el rendimiento total con campaña."""
        belo, _ = belo_grabado
        saldos = {s.moneda: s for s in correr(belo.saldos())}
        assert saldos[Moneda.COP].disponible == Decimal("184600000.00")
        assert saldos[Moneda.COP].ganado_mes == Decimal("350000")
        assert saldos[Moneda.USD].rendimiento_anual == Decimal("10.00")
        assert set(saldos) == {Moneda.COP, Moneda.USD}  # ARGt no aplica

    def test_current_rate_uses_previews_with_string_amounts(self, belo_grabado):
        """La tasa sale de dos cotizaciones (compra y venta) con montos como cadenas."""
        belo, llamador = belo_grabado
        tasa = correr(belo.tasa_actual())
        assert (tasa.compra, tasa.venta, tasa.venta_directo) == (
            Decimal("3519.54"),
            Decimal("3437.11"),
            Decimal("3406.82"),
        )
        for nombre, argumentos in llamador.llamadas:
            assert nombre == "belo_preview_swap"
            assert argumentos["pairCode"] == "USDT/COLt" and isinstance(argumentos["quoteAmount"], str)

    def test_quote_buy_in_pesos(self, belo_grabado):
        """Comprar dólares cotiza BUY con el monto en COLt y calcula lo que se recibe."""
        belo, llamador = belo_grabado
        cot = correr(belo.cotizar(Operacion.COMPRAR_USD, Decimal("23000000")))
        assert llamador.llamadas[-1] == (
            "belo_preview_swap",
            {"pairCode": "USDT/COLt", "type": "BUY", "quoteAmount": "23000000", "quoteCurrency": "COLt"},
        )
        assert cot.monto_destino == Decimal("6534.94") and cot.moneda_destino == Moneda.USD
        assert cot.vence.isoformat() == "2026-11-28T15:01:00+00:00"

    def test_quote_sell_in_dollars(self, belo_grabado):
        """Vender dólares cotiza SELL con el monto en USDT."""
        belo, llamador = belo_grabado
        cot = correr(belo.cotizar(Operacion.VENDER_USD, Decimal("1000.50")))
        assert llamador.llamadas[-1][1] == {
            "pairCode": "USDT/COLt",
            "type": "SELL",
            "quoteAmount": "1000.5",
            "quoteCurrency": "USDT",
        }
        assert cot.monto_destino == Decimal("3438829")

    def test_confirm_waits_for_code_and_poll_reads_success(self, belo_grabado):
        """Confirmar deja la transacción esperando el código; la consulta lee el resultado."""
        belo, llamador = belo_grabado
        tx = "0b8f6a52-6c4e-4c43-9a51-6f1f3f2b9e10"
        assert correr(belo.confirmar(tx)).estado == EstadoTransaccion.ESPERANDO_CODIGO
        assert llamador.llamadas[-1] == ("belo_confirm_swap", {"transactionId": tx})
        assert correr(belo.consultar(tx)).estado == EstadoTransaccion.EXITOSA

    def test_rejected_approval_is_failed_without_money_moved(self, belo_grabado):
        """Un rechazo en la app es fallida y lo dice en lenguaje llano."""
        belo, llamador = belo_grabado
        llamador.respuestas["belo_get_transaction"] = {"status": "failed", "approval": {"status": "rejected"}}
        resultado = correr(belo.consultar("x"))
        assert resultado.estado == EstadoTransaccion.FALLIDA
        assert "No se movió plata" in resultado.detalle

    @pytest.mark.parametrize(
        ("respuesta", "causa"),
        [
            ({"status": "failed", "approval": {"status": "expired"}}, "expired"),
            ({"status": "failed", "failureReason": "INSUFFICIENT_BALANCE"}, "INSUFFICIENT_BALANCE"),
            ({"status": "failed", "error": {"code": "provider_down"}}, "provider_down"),
            ({"status": "failed"}, "failed"),
        ],
    )
    def test_failed_transaction_reports_raw_cause(self, belo_grabado, respuesta, causa):
        """La falla trae la causa cruda de Belo para que el dominio la clasifique."""
        belo, llamador = belo_grabado
        llamador.respuestas["belo_get_transaction"] = respuesta
        resultado = correr(belo.consultar("x"))
        assert resultado.estado == EstadoTransaccion.FALLIDA and resultado.causa == causa

    def test_confirm_with_link_waits_for_approval(self, belo_grabado):
        """Si Belo responde con un enlace de aprobación, queda esperando el código."""
        belo, llamador = belo_grabado
        llamador.respuestas["belo_confirm_swap"] = {"status": "pending", "url": "https://belo.app/aprobar/x"}
        resultado = correr(belo.confirmar("x"))
        assert resultado.estado == EstadoTransaccion.ESPERANDO_CODIGO and resultado.enlace

    def test_failed_confirm_raises_conflict(self, belo_grabado):
        """Una confirmación fallida se informa como conflicto, sin plata movida."""
        belo, llamador = belo_grabado
        llamador.respuestas["belo_confirm_swap"] = {"status": "failed"}
        with pytest.raises(Conflicto) as error:
            correr(belo.confirmar("x"))
        assert error.value.se_movio_plata is False

    def test_tool_errors_become_friendly_errors(self, belo_grabado):
        """Un error de la herramienta o de red se traduce a un mensaje para la persona."""
        belo, llamador = belo_grabado
        llamador.respuestas["belo_get_balances"] = ErrorHerramienta("insufficient_scope")
        with pytest.raises(BeloNoDisponible):
            correr(belo.saldos())
        llamador.respuestas["belo_get_balances"] = ConnectionError("sin red")
        estado = correr(belo.conexion())
        assert not estado.conectado

    def test_lists_movements(self, belo_grabado):
        """Lee los movimientos con su moneda y monto exacto."""
        belo, _ = belo_grabado
        movs = correr(belo.movimientos(AHORA))
        assert movs[0].moneda == Moneda.USD and movs[0].monto == Decimal("15000.00")

    def test_history_is_empty(self, belo_grabado):
        """El servidor real no da historial: lo arma Kairo."""
        assert correr(belo_grabado[0].historial_inicial()) == []


@dataclass
class _Bloque:
    text: str


@dataclass
class _Resultado:
    content: list
    structured_content: Any = None
    is_error: bool = False


class TestToolResultParsing:
    def test_prefers_structured_content(self):
        """Si hay contenido estructurado, se usa tal cual."""
        assert resultado_a_dict(_Resultado([], {"price": "1"})) == {"price": "1"}

    def test_reads_json_text(self):
        """Si solo hay texto, se lee como JSON."""
        assert resultado_a_dict(_Resultado([_Bloque(json.dumps({"id": "x"}))])) == {"id": "x"}

    def test_error_result_raises(self):
        """Un resultado con error se convierte en excepción."""
        with pytest.raises(ErrorHerramienta):
            resultado_a_dict(_Resultado([_Bloque("quote_expired")], is_error=True))


class TestTokenStorage:
    def test_saves_tokens_and_client_in_private_file(self, tmp_path):
        """Los tokens OAuth y el cliente registrado quedan en un archivo solo del usuario."""
        from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

        ruta = tmp_path / ".belo-token.json"
        almacen = AlmacenTokensArchivo(ruta)
        assert correr(almacen.get_tokens()) is None
        correr(almacen.set_tokens(OAuthToken(access_token="a", refresh_token="r", expires_in=3600)))
        correr(
            almacen.set_client_info(
                OAuthClientInformationFull(client_id="kairo", redirect_uris=["http://localhost:8765/callback"])
            )
        )
        assert correr(almacen.get_tokens()).refresh_token == "r"
        assert correr(almacen.get_client_info()).client_id == "kairo"
        assert oct(ruta.stat().st_mode & 0o777) == "0o600"
