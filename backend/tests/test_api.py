"""Pruebas de la API con TestClient sobre BeloSimulado y SQLite en memoria."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kairo.composicion import Config, construir
from kairo.interfaces.api.app import crear_app


@pytest.fixture
def contenedor(reloj):
    c = construir(Config(db=":memory:", vigilar=False, segundos_codigo=5), reloj=reloj)
    yield c
    c.cerrar()


@pytest.fixture
def cliente(contenedor):
    with TestClient(crear_app(contenedor, vigilar=False)) as cliente:
        yield cliente


def _error(respuesta, codigo):
    assert respuesta.status_code == codigo, respuesta.text
    cuerpo = respuesta.json()
    assert set(cuerpo["error"]) == {"mensaje", "se_movio_plata", "accion"}
    assert cuerpo["error"]["se_movio_plata"] is False
    return cuerpo["error"]


class TestReadEndpoints:
    def test_connection(self, cliente):
        """La conexión simulada se reporta como conectada."""
        cuerpo = cliente.get("/api/conexion").json()
        assert cuerpo["conectado"] is True and cuerpo["modo"] == "simulado"

    def test_today(self, cliente):
        """Hoy trae saldo total, cobertura, tasa, señal y la propuesta en espera, con montos como cadenas."""
        cuerpo = cliente.get("/api/hoy").json()
        assert cuerpo["saldo_total"] == "228523859"
        assert cuerpo["cobertura"]["cubierta"] is True
        assert cuerpo["cobertura"]["excedente"]["valor"] == "69050000"
        assert cuerpo["tasa"]["compra"] == "3519.54"
        assert cuerpo["tasa"]["costo_ida_vuelta_pct"] == "2.34"
        assert cuerpo["senal"]["brecha_pct"] == "1.44"
        [p] = cuerpo["propuestas"]
        assert p["estado"] == "en_espera" and p["monto"] == "23000000"
        assert p["escenarios"]["recibes"] == "6534.94"
        assert p["escenarios"]["sube"] == {
            "nombre": "sube",
            "tasa": "3650",
            "vuelves": "23852549",
            "diferencia": "852549",
        }
        assert p["escenarios"]["rendimiento_perdido"] == "39982"
        assert p["acciones"] == ["cotizar", "descartar"]

    def test_balances(self, cliente):
        """Saldos por moneda con rendimiento y valor en pesos."""
        cuerpo = cliente.get("/api/saldos").json()
        usd = next(s for s in cuerpo["saldos"] if s["moneda"] == "USD")
        assert usd["codigo_belo"] == "USDT" and usd["disponible"] == "12480"
        assert usd["rendimiento_anual"] == "10" and usd["valor_pesos"] == "43923859"

    @pytest.mark.parametrize("rango", ["24h", "7d", "30d"])
    def test_rate_ranges(self, cliente, rango):
        """La tasa responde en los tres rangos con serie, promedio y vías de venta."""
        cuerpo = cliente.get("/api/tasa", params={"rango": rango}).json()
        assert cuerpo["serie"] and cuerpo["actual"]["compra"] == "3519.54"
        assert cuerpo["vias_venta"] == [{"via": "proveedor", "tasa": "3437.11"}, {"via": "directo", "tasa": "3406.82"}]
        assert cuerpo["regla_activa"]["tipo"] == "comprar_bajo_promedio"

    def test_rate_invalid_range(self, cliente):
        """Un rango inválido devuelve el error en el formato de la API."""
        _error(cliente.get("/api/tasa", params={"rango": "1y"}), 422)

    def test_coverage(self, cliente):
        """La cobertura trae el excedente del brief y las líneas por moneda."""
        cuerpo = cliente.get("/api/cobertura").json()
        exc = cuerpo["excedente"]
        assert (exc["saldo_pesos"], exc["pagos_pesos"], exc["reserva"], exc["valor"]) == (
            "184600000",
            "98550000",
            "17000000",
            "69050000",
        )
        usd = next(m for m in cuerpo["monedas"] if m["moneda"] == "USD")
        assert usd["cubierta"] and usd["neto"] == "19280"

    def test_activity_and_backtest(self, cliente):
        """Actividad registra la propuesta inicial; la prueba histórica responde."""
        eventos = cliente.get("/api/actividad").json()
        assert eventos[0]["tipo"] == "propuesta"
        prueba = cliente.get("/api/prueba-historica").json()
        assert prueba["monto_por_operacion"] == "23000000"
        assert prueba["conversiones"] == prueba["ganadoras"] + prueba["perdedoras"]

    def test_cors_for_frontend(self, cliente):
        """El frontend de Vite (localhost:5173) puede llamar a la API."""
        r = cliente.options(
            "/api/hoy", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
        )
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"

    def test_not_found_format(self, cliente):
        """Una ruta inexistente responde con el formato de error."""
        _error(cliente.get("/api/no-existe"), 404)


class TestPaymentsAndInflows:
    def test_payments_crud(self, cliente):
        """Crear, listar, editar y borrar un pago."""
        listado = cliente.get("/api/pagos").json()
        assert len(listado) == 5 and listado[0]["nombre"] == "Arriendo bodega"
        assert listado[0]["proximas"][0] == {
            "fecha": "2026-12-01",
            "cubierto": True,
            "estado": "cubierto",
            "depende_de": None,
        }

        nuevo = cliente.post(
            "/api/pagos",
            json={
                "nombre": "Contador",
                "monto": "2500000",
                "moneda": "COP",
                "fecha": "2026-12-05",
                "repeticion": "mensual",
            },
        )
        assert nuevo.status_code == 201
        pago = nuevo.json()
        assert pago["monto"] == "2500000" and pago["repeticion"] == "mensual"

        editado = cliente.put(
            f"/api/pagos/{pago['id']}",
            json={**{k: pago[k] for k in ("nombre", "moneda", "fecha", "repeticion")}, "monto": "2600000.50"},
        )
        assert editado.json()["monto"] == "2600000.5"
        assert cliente.delete(f"/api/pagos/{pago['id']}").status_code == 204
        _error(cliente.delete(f"/api/pagos/{pago['id']}"), 404)

    def test_payment_rejects_float_amount(self, cliente):
        """Un monto como número (no cadena) se rechaza con un mensaje claro."""
        error = _error(
            cliente.post(
                "/api/pagos", json={"nombre": "X", "monto": 2500000.5, "moneda": "COP", "fecha": "2026-12-05"}
            ),
            422,
        )
        assert "monto" in error["mensaje"]

    def test_payment_rejects_zero(self, cliente):
        """Un monto cero es un error de dominio con mensaje en español."""
        error = _error(
            cliente.post("/api/pagos", json={"nombre": "X", "monto": "0", "moneda": "COP", "fecha": "2026-12-05"}), 422
        )
        assert error["mensaje"] == "El monto debe ser mayor que cero."

    def test_inflows_crud_changes_surplus_coverage(self, cliente):
        """Las entradas se crean y afectan la cobertura en su moneda."""
        assert len(cliente.get("/api/entradas").json()) == 2
        r = cliente.post(
            "/api/entradas", json={"nombre": "Anticipo", "monto": "1000", "moneda": "USD", "fecha": "2026-12-02"}
        )
        entrada = r.json()
        usd = next(m for m in cliente.get("/api/cobertura").json()["monedas"] if m["moneda"] == "USD")
        assert usd["neto"] == "20280"
        assert (
            cliente.put(
                f"/api/entradas/{entrada['id']}",
                json={"nombre": "Anticipo", "monto": "1500", "moneda": "USD", "fecha": "2026-12-02"},
            ).json()["monto"]
            == "1500"
        )
        assert cliente.delete(f"/api/entradas/{entrada['id']}").status_code == 204


class TestRules:
    def test_list_seeded_rules(self, cliente):
        """Las 6 reglas del brief, con frase, activaciones y lo que permiten hoy."""
        reglas = cliente.get("/api/reglas").json()
        assert len(reglas) == 6
        compra = next(r for r in reglas if r["tipo"] == "comprar_bajo_promedio")
        assert compra["parametros"] == {"pct": "2", "dias": 7} and compra["veces_30d"] == 1
        proteger = next(r for r in reglas if r["tipo"] == "proteger_pagos")
        assert proteger["permite_hoy"] == "Hoy deja libres $69.050.000 para convertir."

    def test_create_toggle_and_delete(self, cliente):
        """Crear una regla, pausarla y borrarla."""
        r = cliente.post("/api/reglas", json={"tipo": "movimiento_diario", "parametros": {"pct": "1.5"}}).json()
        assert r["frase"] == "Avisarme si el dólar se mueve más de 1,5 % en un día" and r["veces_30d"] == 2
        pausada = cliente.put(f"/api/reglas/{r['id']}", json={"activa": False}).json()
        assert pausada["activa"] is False and pausada["parametros"] == {"pct": "1.5"}
        assert cliente.delete(f"/api/reglas/{r['id']}").status_code == 204

    def test_invalid_rule(self, cliente):
        """Parámetros inválidos dan 422 con mensaje en español."""
        error = _error(cliente.post("/api/reglas", json={"tipo": "comprar_bajo_promedio", "parametros": {}}), 422)
        assert "pct" in error["mensaje"]

    def test_interpret(self, cliente):
        """Interpretar devuelve la regla o los tipos sugeridos."""
        ok = cliente.post("/api/reglas/interpretar", json={"texto": "avísame si baja de 3.450"}).json()
        assert ok["entendida"] and ok["regla"]["parametros"] == {
            "direccion": "baja",
            "tasa": "3450",
            "accion": "avisar",
        }
        no = cliente.post("/api/reglas/interpretar", json={"texto": "hazme rico"}).json()
        assert not no["entendida"] and no["tipos_sugeridos"]

    def test_preview(self, cliente):
        """La vista previa cuenta cruces o dice lo que permite hoy."""
        senal = cliente.post(
            "/api/reglas/vista-previa", json={"tipo": "umbral", "parametros": {"direccion": "baja", "tasa": "3450"}}
        ).json()
        assert senal["veces"] == 1 and len(senal["disparos"]) == 1 and senal["linea_actual"] == "3450"
        limite = cliente.post(
            "/api/reglas/vista-previa", json={"tipo": "por_partes", "parametros": {"fraccion": "1/4"}}
        ).json()
        assert limite["veces"] is None and limite["permite_hoy"] == "Hoy permite hasta ≈ $17.200.000 por vez."


class TestProposals:
    def test_quote_approve_and_complete(self, cliente, reloj):
        """Cotizar (vence en 60 s), aprobar (esperando código) y completar tras unos segundos."""
        [p] = cliente.get("/api/propuestas").json()
        cotizada = cliente.post(f"/api/propuestas/{p['id']}/cotizar").json()
        assert cotizada["estado"] == "cotizada"
        assert cotizada["cotizacion"]["segundos_restantes"] == 60
        assert cotizada["cotizacion"]["monto_destino"] == "6534.94"
        assert cotizada["acciones"] == ["cotizar", "aprobar", "descartar"]

        aprobada = cliente.post(f"/api/propuestas/{p['id']}/aprobar").json()
        assert aprobada["estado"] == "esperando_codigo" and aprobada["id_transaccion"]
        reloj.avanzar(seconds=6)
        final = cliente.get(f"/api/propuestas/{p['id']}").json()
        assert final["estado"] == "completada" and final["acciones"] == []
        tipos = [e["tipo"] for e in cliente.get("/api/actividad").json()]
        assert tipos.count("conversion") == 1
        usd = next(s for s in cliente.get("/api/saldos").json()["saldos"] if s["moneda"] == "USD")
        assert usd["disponible"] == "19014.94"

    def test_approve_without_quote_is_conflict(self, cliente):
        """Aprobar sin cotizar responde 409 y no mueve plata."""
        [p] = cliente.get("/api/propuestas").json()
        error = _error(cliente.post(f"/api/propuestas/{p['id']}/aprobar"), 409)
        assert error["accion"]

    def test_expired_quote(self, cliente, reloj):
        """Con la cotización vencida, aprobar falla y la propuesta vuelve a lista."""
        [p] = cliente.get("/api/propuestas").json()
        cliente.post(f"/api/propuestas/{p['id']}/cotizar")
        reloj.avanzar(seconds=61)
        error = _error(cliente.post(f"/api/propuestas/{p['id']}/aprobar"), 409)
        assert "venció" in error["mensaje"]
        assert cliente.get(f"/api/propuestas/{p['id']}").json()["estado"] == "lista"

    def test_discard(self, cliente):
        """Descartar y luego intentar cotizar responde 409."""
        [p] = cliente.get("/api/propuestas").json()
        assert cliente.post(f"/api/propuestas/{p['id']}/descartar").json()["estado"] == "descartada"
        _error(cliente.post(f"/api/propuestas/{p['id']}/cotizar"), 409)
        assert cliente.get("/api/propuestas", params={"abiertas": True}).json() == []

    def test_unknown_proposal(self, cliente):
        """Una propuesta inexistente da 404 con mensaje claro."""
        assert _error(cliente.get("/api/propuestas/nada"), 404)["mensaje"] == "No encontramos esa propuesta."


class TestSettings:
    def test_read_and_update(self, cliente):
        """Leer y cambiar los ajustes; la reserva se aplica al excedente."""
        assert cliente.get("/api/ajustes").json() == {
            "frecuencia_minutos": 15,
            "reserva": "17000000",
            "avisos": True,
            "horizonte_dias": 15,
            "avisos_push": True,
            "avisos_correo": True,
            "moneda_reporte": "COP",
        }
        nuevos = cliente.put("/api/ajustes", json={"frecuencia_minutos": 5, "reserva": "20000000"}).json()
        assert nuevos["frecuencia_minutos"] == 5 and nuevos["reserva"] == "20000000"
        assert cliente.get("/api/cobertura").json()["excedente"]["valor"] == "66050000"

    def test_invalid_frequency(self, cliente):
        """Una frecuencia fuera de rango se rechaza."""
        _error(cliente.put("/api/ajustes", json={"frecuencia_minutos": 0}), 422)
