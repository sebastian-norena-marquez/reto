"""Datos que antes calculaba el frontend: serie de Hoy, líneas móviles, estados de cobertura,
volver a pesos planeado, conversiones, simulación de borradores, ajustes y último dato."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from kairo.application.casos_uso.conversiones import CasosConversiones
from kairo.composicion import Config, construir
from kairo.domain.ajustes import Ajustes
from kairo.domain.calendario import Entrada, Ocurrencia, Pago, Repeticion
from kairo.domain.cobertura import (
    ConversionPlaneada,
    EstadoLinea,
    TipoLinea,
    cobertura_por_moneda,
    cubierto_hasta,
)
from kairo.domain.cotizacion import Serie, muestrear, promedios_moviles
from kairo.domain.dinero import Moneda
from kairo.domain.errores import DatoInvalido
from kairo.domain.escenarios import Operacion
from kairo.domain.propuesta import (
    Conversion,
    EstadoPropuesta,
    PagoObjetivo,
    Propuesta,
    planear_vuelta,
    resultado_ciclo,
)
from kairo.domain.reglas import Regla, TipoRegla, condicion_en, linea_movil
from kairo.infrastructure.persistencia import codecs
from kairo.interfaces.api.app import crear_app

from .conftest import AHORA
from .dobles import cotizacion
from .test_casos_uso import Escena, correr

HOY = AHORA.date()
D = Decimal


def _serie_horaria(horas: int, cada_minutos: int = 15) -> list:
    """Una cotización cada `cada_minutos` durante `horas`, terminando en AHORA, con algo de vaivén."""
    pasos = horas * 60 // cada_minutos
    return [
        cotizacion(AHORA - timedelta(minutes=cada_minutos * (pasos - i)), str(3500 + (i % 37) - (i % 11)))
        for i in range(pasos + 1)
    ]


def _ocurrencia(nombre: str, monto: str, fecha: date, moneda=Moneda.COP, repite=Repeticion.NO, id=None):
    return Ocurrencia(id or nombre, nombre, D(monto), moneda, fecha, repeticion=repite)


# --------------------------------------------------------------------------- dominio: series


class TestSeriesHelpers:
    def test_sampling_keeps_at_most_one_point_per_hour_and_the_last(self):
        """Muestrear deja como mucho un punto por hora y siempre conserva el último."""
        puntos = _serie_horaria(48)
        muestra = muestrear(puntos, timedelta(hours=1))
        assert len(muestra) <= 49
        assert muestra[-1] == puntos[-1]
        horas = [int((c.instante - puntos[0].instante) / timedelta(hours=1)) for c in muestra]
        assert len(horas) == len(set(horas))
        assert muestrear([], timedelta(hours=1)) == []

    def test_moving_averages_match_serie_promedio(self):
        """Los promedios con sumas acumuladas dan exactamente lo mismo que `Serie.promedio`."""
        serie = Serie(_serie_horaria(24 * 10, 60))
        instantes = [c.instante for c in serie.puntos]
        rapidos = promedios_moviles(serie, instantes, 7)
        assert rapidos == [serie.promedio(i, 7) for i in instantes]
        assert rapidos[0] is None and rapidos[-1] is not None

    @pytest.mark.parametrize(
        "regla",
        [
            Regla(TipoRegla.COMPRAR_BAJO_PROMEDIO, {"pct": "2", "dias": 3}),
            Regla(TipoRegla.VENDER_SOBRE_PROMEDIO, {"pct": "1.5", "dias": 2}),
            Regla(TipoRegla.UMBRAL, {"direccion": "baja", "tasa": "3480"}),
            Regla(TipoRegla.PERDIDA_MAXIMA, {"pct": "3"}),
        ],
    )
    def test_moving_threshold_matches_rule_condition(self, regla):
        """La línea punto a punto es la misma que usa la regla para dispararse."""
        serie = Serie(_serie_horaria(24 * 5, 60))
        linea = linea_movil(regla, serie, serie.puntos)
        assert [p.valor for p in linea] == [condicion_en(regla, serie, i).linea for i in range(len(serie))]

    def test_daily_move_rule_has_no_line(self):
        """`movimiento_diario` no tiene umbral que dibujar."""
        serie = Serie(_serie_horaria(30, 60))
        linea = linea_movil(Regla(TipoRegla.MOVIMIENTO_DIARIO, {"pct": "1"}), serie, serie.puntos)
        assert all(p.valor is None for p in linea)


# --------------------------------------------------------------------------- dominio: cobertura


class TestCoverageStates:
    def test_states_depends_on_and_shortfall(self):
        """Cubierto con el saldo de Belo, depende de un cobro, o en riesgo con lo que falta."""
        ocurrencias = [
            _ocurrencia("Arriendo", "40", date(2026, 12, 1), repite=Repeticion.MENSUAL),
            _ocurrencia("Nómina", "80", date(2026, 12, 15), repite=Repeticion.QUINCENAL),
            _ocurrencia("Prima", "100", date(2026, 12, 30)),
        ]
        entradas = [Entrada("Cliente", D("50"), Moneda.COP, date(2026, 12, 10), "e1")]
        [cop] = cobertura_por_moneda({Moneda.COP: D("100")}, ocurrencias, entradas, HOY, date(2027, 1, 10))
        pagos = [li for li in cop.lineas if li.tipo == TipoLinea.PAGO]
        assert [li.estado for li in pagos] == [EstadoLinea.CUBIERTO, EstadoLinea.DEPENDE, EstadoLinea.EN_RIESGO]
        assert pagos[1].depende_de == "cobro del 10/12" and pagos[1].cubierto
        assert pagos[2].faltante == D("70") and not pagos[2].cubierto
        assert [li.se_repite for li in pagos] == [Repeticion.MENSUAL, Repeticion.QUINCENAL, Repeticion.NO]
        [entrada] = [li for li in cop.lineas if li.tipo == TipoLinea.ENTRADA]
        assert entrada.estado is None

    def test_shortfall_is_capped_at_the_payment(self):
        """Si ya faltaba antes, el faltante de un pago no pasa de su monto."""
        ocurrencias = [_ocurrencia("A", "50", date(2026, 12, 1)), _ocurrencia("B", "20", date(2026, 12, 2))]
        [cop] = cobertura_por_moneda({Moneda.COP: D("10")}, ocurrencias, [], HOY, date(2026, 12, 31))
        assert [li.faltante for li in cop.lineas] == [D("40"), D("20")]

    def test_planned_return_to_pesos(self):
        """Un volver a pesos planeado entra en pesos (esperado) y saca los dólares en su fecha."""
        planeada = ConversionPlaneada(date(2026, 12, 26), D("1000"), D("3400000"), propuesta_id="p1")
        ocurrencias = [
            _ocurrencia("Prima", "5000000", date(2026, 12, 30)),
            _ocurrencia("Proveedor", "500", date(2026, 12, 28), Moneda.USD),
        ]
        cop, usd = cobertura_por_moneda(
            {Moneda.COP: D("2000000"), Moneda.USD: D("1200")}, ocurrencias, [], HOY, date(2027, 1, 10), [planeada]
        )
        assert [li.tipo for li in cop.lineas] == [TipoLinea.VOLVER_A_PESOS, TipoLinea.PAGO]
        prima = cop.lineas[1]
        assert prima.estado == EstadoLinea.DEPENDE and prima.depende_de == "volver a pesos el 26/12"
        assert cop.planeado == D("3400000") and cop.neto == D("400000")
        proveedor = usd.lineas[-1]
        assert proveedor.estado == EstadoLinea.EN_RIESGO and proveedor.faltante == D("300")
        assert usd.planeado == D("-1000") and usd.lineas[0].referencia_id == "p1"

    def test_covered_until_ignores_recurring_and_stops_at_risk(self):
        """Cubierto hasta = último pago no recurrente cubierto antes del primero que no alcanza."""
        ocurrencias = [
            _ocurrencia("Arriendo", "10", date(2026, 12, 1), repite=Repeticion.MENSUAL),
            _ocurrencia("Madera", "10", date(2026, 12, 20)),
            _ocurrencia("Prima", "500", date(2026, 12, 30)),
            _ocurrencia("Arriendo", "10", date(2027, 1, 1), repite=Repeticion.MENSUAL),
        ]
        cob = cobertura_por_moneda({Moneda.COP: D("100")}, ocurrencias, [], HOY, date(2027, 1, 10))
        assert cubierto_hasta(cob) == date(2026, 12, 20)
        holgada = cobertura_por_moneda({Moneda.COP: D("1000")}, ocurrencias, [], HOY, date(2027, 1, 10))
        assert cubierto_hasta(holgada) == date(2026, 12, 30)
        solo_recurrentes = cobertura_por_moneda({Moneda.COP: D("1000")}, ocurrencias[:1], [], HOY, date(2026, 12, 5))
        assert cubierto_hasta(solo_recurrentes) == date(2026, 12, 1)
        sin_plata = cobertura_por_moneda({Moneda.COP: D("0")}, ocurrencias, [], HOY, date(2027, 1, 10))
        assert cubierto_hasta(sin_plata) is None


# --------------------------------------------------------------------------- dominio: volver a pesos


class TestReturnPlanning:
    def test_target_is_first_payment_belo_cannot_cover(self):
        """El pago objetivo es el primero que el saldo ya no cubre; la fecha límite, 4 días antes."""
        ocurrencias = [_ocurrencia("A", "60", date(2026, 12, 15)), _ocurrencia("Prima", "100", date(2026, 12, 30))]
        objetivo, limite = planear_vuelta(D("100"), ocurrencias, HOY, 30)
        assert objetivo == PagoObjetivo("Prima", "Prima", date(2026, 12, 30))
        assert limite == date(2026, 12, 26)

    def test_falls_back_to_first_payment_after_protected_days(self):
        """Si todo alcanza, el objetivo es el primer pago después de los días protegidos."""
        ocurrencias = [_ocurrencia("A", "1", date(2026, 12, 15)), _ocurrencia("B", "1", date(2027, 1, 5))]
        objetivo, limite = planear_vuelta(D("100"), ocurrencias, HOY, 30)
        assert objetivo.nombre == "B" and limite == date(2027, 1, 1)

    def test_without_payments_and_never_before_today(self):
        """Sin pagos, la fecha límite es el fin de los días protegidos; nunca antes de hoy."""
        assert planear_vuelta(D("100"), [], HOY, 30) == (None, HOY + timedelta(days=30))
        objetivo, limite = planear_vuelta(D("0"), [_ocurrencia("Ya", "5", HOY + timedelta(days=1))], HOY, 30)
        assert objetivo.nombre == "Ya" and limite == HOY

    def test_cycle_result_is_proportional(self):
        """El resultado del ciclo descuenta lo que costaron los dólares vendidos (proporcional)."""
        compra = Conversion(
            "c", None, Operacion.COMPRAR_USD, D("3500"), D("3500000"), Moneda.COP, D("1000"), Moneda.USD, AHORA
        )
        venta = Conversion(
            "v", None, Operacion.VENDER_USD, D("3600"), D("500"), Moneda.USD, D("1800000"), Moneda.COP, AHORA
        )
        assert resultado_ciclo(compra, venta) == D("50000")

    def test_sale_proposal_fields_roundtrip_and_result_vs_cost(self, reloj):
        """Fecha límite, pago objetivo, compra de origen y costo se guardan; el resultado sale de los escenarios."""
        escena = Escena(reloj)
        tasa = escena.deps.cotizaciones.ultima()
        escenarios = escena.tablero.ctx.escenarios(Operacion.VENDER_USD, D("1000"), [], tasa)
        p = Propuesta(
            Operacion.VENDER_USD,
            D("1000"),
            ["x"],
            AHORA,
            escenarios=escenarios,
            estado=EstadoPropuesta.EN_ESPERA,
            fecha_limite=date(2026, 12, 26),
            pago_objetivo=PagoObjetivo("p1", "Prima", date(2026, 12, 30)),
            conversion_origen_id="tx1",
            costo_original_pesos=D("3500000"),
        )
        assert p.planeada and p.resultado_vs_costo == escenarios.recibes - D("3500000")
        vuelta = codecs.propuesta_de_dict("id", codecs.propuesta_a_dict(p))
        assert vuelta.fecha_limite == p.fecha_limite and vuelta.pago_objetivo == p.pago_objetivo
        assert vuelta.conversion_origen_id == "tx1" and vuelta.costo_original_pesos == D("3500000")
        compra = Propuesta(Operacion.COMPRAR_USD, D("1000"), [], AHORA)
        assert compra.resultado_vs_costo is None and not compra.planeada


# --------------------------------------------------------------------------- dominio: ajustes


class TestSettingsChannels:
    def test_legacy_flag_fills_both_channels_and_is_derived(self):
        """`avisos` llena los dos canales si no vienen, y luego se deriva de ellos."""
        assert Ajustes(avisos=False).avisos_push is False
        a = Ajustes(avisos_push=False, avisos_correo=True)
        assert a.avisos is True and a.moneda_reporte == Moneda.COP
        assert Ajustes(avisos=True, avisos_push=False, avisos_correo=False).avisos is False

    def test_report_currency_validation(self):
        """La moneda de reporte solo puede ser COP o USD."""
        assert Ajustes(moneda_reporte="USD").moneda_reporte == Moneda.USD
        for mala in ("MXN", "EUR"):
            with pytest.raises(DatoInvalido):
                Ajustes(moneda_reporte=mala)

    def test_old_stored_settings_still_load(self):
        """Ajustes guardados antes (sin canales ni moneda) se leen con los canales del booleano."""
        a = codecs.ajustes_de_dict({"frecuencia_minutos": 15, "reserva": "1", "avisos": False, "horizonte_dias": 15})
        assert (a.avisos_push, a.avisos_correo, a.moneda_reporte) == (False, False, Moneda.COP)
        assert codecs.ajustes_de_dict(codecs.ajustes_a_dict(Ajustes(avisos_correo=False))).avisos_correo is False


# --------------------------------------------------------------------------- casos de uso


def _comprar(escena: Escena):
    """Cruza la regla de compra, cotiza, aprueba y deja completar la compra."""
    escena.ciclo(minutos=0)
    escena.ciclo("3480", "3398.50")
    [p] = escena.abiertas()
    correr(escena.propuestas.cotizar(p.id))
    correr(escena.propuestas.aprobar(p.id))
    escena.reloj.avanzar(seconds=6)
    return correr(escena.propuestas.obtener(p.id))


class TestReturnToPesosAfterBuying:
    def test_completed_buy_plans_the_return(self, reloj):
        """Tras la compra queda planeado volver a pesos 4 días antes de la prima del 30/12."""
        escena = Escena(reloj)
        compra = _comprar(escena)
        assert compra.estado == EstadoPropuesta.COMPLETADA
        [vuelta] = escena.abiertas()
        [conversion] = escena.deps.conversiones.listar()
        assert vuelta.operacion == Operacion.VENDER_USD and vuelta.estado == EstadoPropuesta.EN_ESPERA
        assert vuelta.monto == conversion.monto_destino == D("6609.20")
        assert vuelta.fecha_limite == date(2026, 12, 26)
        assert vuelta.pago_objetivo.nombre == "Nómina quincena + prima"
        assert vuelta.pago_objetivo.fecha == date(2026, 12, 30)
        assert vuelta.conversion_origen_id == conversion.id_transaccion
        assert vuelta.costo_original_pesos == D("23000000")
        assert vuelta.resultado_vs_costo == vuelta.escenarios.recibes - D("23000000")
        titulos = [e.titulo for e in escena.deps.eventos.recientes()]
        assert titulos.count("Planeado: volver a pesos") == 1
        correr(escena.propuestas.obtener(compra.id))  # volver a consultar no planea otra vez
        assert len(escena.abiertas()) == 1

    def test_coverage_reflects_the_planned_return(self, reloj):
        """La cobertura muestra el volver a pesos y la prima depende de él."""
        escena = Escena(reloj)
        _comprar(escena)
        vista = correr(escena.tablero.cobertura())
        cop = next(c for c in vista.monedas if c.moneda == Moneda.COP)
        tipos = [(li.fecha, li.tipo) for li in cop.lineas]
        assert (date(2026, 12, 26), TipoLinea.VOLVER_A_PESOS) in tipos
        prima = next(li for li in cop.lineas if li.fecha == date(2026, 12, 30))
        assert prima.estado == EstadoLinea.DEPENDE and prima.depende_de == "volver a pesos el 26/12"
        usd = next(c for c in vista.monedas if c.moneda == Moneda.USD)
        assert usd.planeado == -D("6609.20")

    def test_sell_rule_brings_the_planned_return_forward(self, reloj):
        """Si la regla de venta cruza, el volver a pesos planeado pasa a lista con los mismos dólares."""
        escena = Escena(reloj)
        _comprar(escena)
        escena.ciclo("3700", "3620")
        [vuelta] = escena.abiertas()
        assert vuelta.estado == EstadoPropuesta.LISTA and vuelta.monto == D("6609.20")
        assert vuelta.fecha_limite == date(2026, 12, 26) and "promedio" in vuelta.motivo[0]

    def test_conversion_history_pairs_buy_and_sell(self, reloj):
        """El historial empareja la compra con la venta que la cierra y da el resultado en pesos."""
        escena = Escena(reloj)
        _comprar(escena)
        [vuelta] = escena.abiertas()
        correr(escena.propuestas.cotizar(vuelta.id))
        correr(escena.propuestas.aprobar(vuelta.id))
        escena.reloj.avanzar(seconds=6)
        correr(escena.propuestas.obtener(vuelta.id))
        venta, compra = CasosConversiones(escena.deps).listar()
        assert venta.conversion.operacion == Operacion.VENDER_USD
        assert venta.conversion_origen_id == compra.conversion.id_transaccion
        assert compra.cerrada_por_id == venta.conversion.id_transaccion
        esperado = venta.conversion.monto_destino - D("23000000")
        assert venta.resultado_pesos == compra.resultado_pesos == esperado
        assert venta.costo_original_pesos == D("23000000")
        assert escena.abiertas() == []  # vender no planea otra vuelta


class TestDraftSimulation:
    def test_draft_payment_state_and_free_money(self, reloj):
        """Un pago grande queda cubierto, pero baja lo libre y deja en riesgo los siguientes."""
        escena = Escena(reloj)
        borrador = Pago("Impuestos", D("80000000"), Moneda.COP, date(2026, 12, 12))
        v = correr(escena.tablero.simular_borrador(borrador))
        assert v.libre_antes == D("69050000") and v.libre == D("-10950000")
        assert v.estado == EstadoLinea.CUBIERTO and v.rescata == []
        prima = next(li for c in v.cobertura.monedas for li in c.lineas if li.nombre == "Nómina quincena + prima")
        assert prima.estado == EstadoLinea.EN_RIESGO
        assert len(escena.deps.pagos.listar()) == 5  # no se guardó

    def test_draft_payment_at_risk(self, reloj):
        """Un pago que no alcanza dice en riesgo y cuánto falta."""
        escena = Escena(reloj)
        v = correr(escena.tablero.simular_borrador(Pago("Máquina", D("500000000"), Moneda.COP, date(2026, 12, 2))))
        assert v.estado == EstadoLinea.EN_RIESGO and v.faltante == D("325200000")

    def test_draft_inflow_rescues_payments(self, reloj):
        """Una entrada antes de la prima la rescata cuando estaba en riesgo."""
        escena = Escena(reloj)
        escena.deps.pagos.guardar(Pago("Impuestos", D("80000000"), Moneda.COP, date(2026, 12, 12)))
        v = correr(escena.tablero.simular_borrador(Entrada("Anticipo", D("90000000"), Moneda.COP, date(2026, 12, 5))))
        assert v.estado is None
        assert [(r.nombre, r.fecha) for r in v.rescata][0] == ("Nómina quincena + prima", date(2026, 12, 30))
        assert v.libre == v.libre_antes  # lo libre cambia cuando la plata llega a Belo

    def test_editing_replaces_the_saved_payment(self, reloj):
        """Al editar, el borrador reemplaza al pago guardado en vez de sumarse."""
        escena = Escena(reloj)
        madera = next(p for p in escena.deps.pagos.listar() if p.nombre.startswith("Madera"))
        cambiado = Pago(madera.nombre, D("1000000"), Moneda.COP, madera.fecha)
        v = correr(escena.tablero.simular_borrador(cambiado, reemplaza_id=madera.id))
        assert v.libre - v.libre_antes == madera.monto - D("1000000")
        lineas = [li for c in v.cobertura.monedas for li in c.lineas if li.referencia_id == madera.id]
        assert len(lineas) == 1 and lineas[0].monto == D("1000000")


# --------------------------------------------------------------------------- API


@pytest.fixture
def contenedor(reloj):
    c = construir(Config(db=":memory:", vigilar=False, segundos_codigo=5), reloj=reloj)
    yield c
    c.cerrar()


@pytest.fixture
def cliente(contenedor):
    with TestClient(crear_app(contenedor, vigilar=False)) as cliente:
        yield cliente


class TestApiNewFields:
    def test_today_has_short_7_day_series(self, cliente):
        """Hoy trae `serie_7d` con {instante, compra}, ≤ 1 punto por hora, terminando en la tasa actual."""
        cuerpo = cliente.get("/api/hoy").json()
        serie = cuerpo["serie_7d"]
        assert 0 < len(serie) <= 7 * 24 + 1
        assert set(serie[0]) == {"instante", "compra"}
        assert serie[-1]["compra"] == cuerpo["tasa"]["compra"]
        assert [p["instante"] for p in serie] == sorted(p["instante"] for p in serie)
        assert cuerpo["cobertura"]["cubierto_hasta"] == "2026-12-30"

    def test_rate_has_moving_lines(self, cliente):
        """La tasa trae el promedio móvil y los umbrales móviles punto a punto, alineados con la serie."""
        cuerpo = cliente.get("/api/tasa", params={"rango": "7d"}).json()
        n = len(cuerpo["serie"])
        assert len(cuerpo["promedio_movil"]) == len(cuerpo["umbral_compra_movil"]) == n
        assert len(cuerpo["umbral_venta_movil"]) == n
        assert cuerpo["promedio_movil"][-1]["instante"] == cuerpo["serie"][-1]["instante"]
        assert cuerpo["umbral_compra_movil"][-1]["valor"] == cuerpo["regla_activa"]["linea"]
        compra = D(cuerpo["umbral_compra_movil"][-1]["valor"])
        venta = D(cuerpo["umbral_venta_movil"][-1]["valor"])
        assert compra < D(cuerpo["promedio_movil"][-1]["valor"]) < venta

    def test_rate_without_buy_rule_has_null_threshold(self, cliente):
        """Sin regla de compra activa, `umbral_compra_movil` es null."""
        regla = next(r for r in cliente.get("/api/reglas").json() if r["tipo"] == "comprar_bajo_promedio")
        cliente.put(f"/api/reglas/{regla['id']}", json={"activa": False})
        cuerpo = cliente.get("/api/tasa", params={"rango": "24h"}).json()
        assert cuerpo["umbral_compra_movil"] is None and cuerpo["umbral_venta_movil"]

    def test_rule_preview_has_series_and_line(self, cliente):
        """La vista previa trae la serie de 30 días y el umbral en cada punto."""
        cuerpo = cliente.post(
            "/api/reglas/vista-previa", json={"tipo": "comprar_bajo_promedio", "parametros": {"pct": "1", "dias": 7}}
        ).json()
        assert len(cuerpo["serie"]) == len(cuerpo["linea_umbral"]) > 300
        assert cuerpo["linea_umbral"][-1]["valor"] == cuerpo["linea_actual"]
        assert len({p["valor"] for p in cuerpo["linea_umbral"]}) > 1  # umbral móvil
        fija = cliente.post(
            "/api/reglas/vista-previa", json={"tipo": "umbral", "parametros": {"direccion": "baja", "tasa": "3450"}}
        ).json()
        assert {p["valor"] for p in fija["linea_umbral"]} == {"3450"}
        limite = cliente.post(
            "/api/reglas/vista-previa", json={"tipo": "por_partes", "parametros": {"fraccion": "1/3"}}
        ).json()
        assert limite["serie"] == [] and limite["linea_umbral"] == []

    def test_coverage_lines_have_states(self, cliente):
        """Cada línea de cobertura trae estado, depende_de, se_repite y faltante."""
        cuerpo = cliente.get("/api/cobertura").json()
        cop = next(m for m in cuerpo["monedas"] if m["moneda"] == "COP")
        prima = next(li for li in cop["lineas"] if li["nombre"] == "Nómina quincena + prima")
        assert prima["estado"] == "depende" and prima["depende_de"] == "cobro del 10/12"
        arriendo = cop["lineas"][0]
        assert arriendo["estado"] == "cubierto" and arriendo["se_repite"] == "mensual"
        entrada = next(li for li in cop["lineas"] if li["tipo"] == "entrada")
        assert entrada["estado"] is None and entrada["faltante"] is None
        assert cuerpo["cubierto_hasta"] == "2026-12-30"

    def test_buy_then_sale_proposal_and_conversions(self, cliente, reloj):
        """Tras comprar aparece la propuesta de volver a pesos con sus campos, y el historial de conversiones."""
        [p] = cliente.get("/api/propuestas").json()
        cliente.post(f"/api/propuestas/{p['id']}/cotizar")
        cliente.post(f"/api/propuestas/{p['id']}/aprobar")
        reloj.avanzar(seconds=6)
        assert cliente.get(f"/api/propuestas/{p['id']}").json()["estado"] == "completada"
        [vuelta] = cliente.get("/api/propuestas", params={"abiertas": True}).json()
        assert vuelta["operacion"] == "vender_usd" and vuelta["fecha_limite"] == "2026-12-26"
        assert vuelta["pago_objetivo"]["nombre"] == "Nómina quincena + prima"
        assert vuelta["pago_objetivo"]["fecha"] == "2026-12-30"
        assert vuelta["costo_original_pesos"] == "23000000"
        recibes = D(vuelta["escenarios"]["recibes"])
        assert D(vuelta["resultado_vs_costo"]) == recibes - D("23000000")
        [compra] = cliente.get("/api/conversiones").json()
        assert vuelta["conversion_origen_id"] == compra["id_transaccion"]
        assert compra["operacion"] == "comprar_usd" and compra["resultado_pesos"] is None
        uno = cliente.get(f"/api/conversiones/{compra['id_transaccion']}").json()
        assert uno == compra
        assert _codigo(cliente.get("/api/conversiones/nada")) == 404
        lineas = cliente.get("/api/cobertura").json()["monedas"][0]["lineas"]
        assert any(li["tipo"] == "volver_a_pesos" for li in lineas)

    def test_buy_proposal_has_null_sale_fields(self, cliente):
        """Una propuesta de compra trae los campos de venta en null."""
        [p] = cliente.get("/api/propuestas").json()
        assert p["fecha_limite"] is None and p["pago_objetivo"] is None
        assert p["costo_original_pesos"] is None and p["resultado_vs_costo"] is None

    def test_settings_channels_and_report_currency(self, cliente):
        """Avisos push y correo por separado, moneda de reporte, y el booleano de antes derivado."""
        cuerpo = cliente.put("/api/ajustes", json={"avisos_correo": False, "moneda_reporte": "USD"}).json()
        assert (cuerpo["avisos_push"], cuerpo["avisos_correo"], cuerpo["avisos"]) == (True, False, True)
        assert cuerpo["moneda_reporte"] == "USD"
        cuerpo = cliente.put("/api/ajustes", json={"avisos": False}).json()
        assert (cuerpo["avisos_push"], cuerpo["avisos_correo"], cuerpo["avisos"]) == (False, False, False)
        cuerpo = cliente.put("/api/ajustes", json={"avisos_push": True}).json()
        assert cuerpo["avisos"] is True and cliente.get("/api/ajustes").json() == cuerpo
        assert _codigo(cliente.put("/api/ajustes", json={"moneda_reporte": "MXN"})) == 422

    def test_connection_has_last_data(self, cliente, contenedor):
        """La conexión dice cuándo fue la última lectura de Belo."""
        cuerpo = cliente.get("/api/conexion").json()
        assert cuerpo["ultimo_dato"] == contenedor.deps.cotizaciones.ultima().instante.isoformat()
        assert cliente.post("/api/conexion/desconectar").json()["ultimo_dato"] == cuerpo["ultimo_dato"]

    def test_simulate_payment_and_inflow(self, cliente):
        """Simular un pago o una entrada devuelve lo libre, el estado y lo que rescata, sin guardar."""
        pago = {"tipo": "pago", "nombre": "Impuestos", "monto": "80000000", "moneda": "COP", "fecha": "2026-12-12"}
        cuerpo = cliente.post("/api/cobertura/simular", json=pago).json()
        assert cuerpo["libre"] == "-10950000" and cuerpo["libre_antes"] == "69050000"
        assert cuerpo["estado"] == "cubierto" and cuerpo["cobertura"]["cubierto_hasta"] == "2026-12-20"
        assert len(cliente.get("/api/pagos").json()) == 5
        entrada = {"tipo": "entrada", "nombre": "Anticipo", "monto": "1", "moneda": "COP", "fecha": "2026-12-05"}
        cuerpo = cliente.post("/api/cobertura/simular", json=entrada).json()
        assert cuerpo["estado"] is None and cuerpo["rescata"] == []
        assert _codigo(cliente.post("/api/cobertura/simular", json={**pago, "monto": "-1"})) == 422
        madera = next(x for x in cliente.get("/api/pagos").json() if x["nombre"].startswith("Madera"))
        editado = {**pago, "id": madera["id"], "monto": "1000000", "fecha": madera["fecha"]}
        cuerpo = cliente.post("/api/cobertura/simular", json=editado).json()
        assert D(cuerpo["libre"]) - D(cuerpo["libre_antes"]) == D(madera["monto"]) - D("1000000")


def _codigo(respuesta) -> int:
    return respuesta.status_code
