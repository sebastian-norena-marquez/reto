"""La clave compartida: sin ella en local no cambia nada; con ella, la API la exige."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kairo.composicion import Config, construir
from kairo.interfaces.api.app import crear_app

BASE = dict(db=":memory:", vigilar=False, segundos_codigo=5)


def _cliente(reloj, **extra):
    contenedor = construir(Config(**BASE, **extra), reloj=reloj)
    with TestClient(crear_app(contenedor, vigilar=False)) as cliente:
        yield cliente
    contenedor.cerrar()


@pytest.fixture
def cliente(reloj):
    yield from _cliente(reloj)


@pytest.fixture
def con_clave(reloj):
    yield from _cliente(reloj, clave="secreta")


def test_sin_clave_configurada_se_entra_igual(cliente):
    """En local no cambia nada: es el modo para el que Kairo fue pensado."""
    assert cliente.get("/api/hoy").status_code == 200


def test_con_clave_sin_presentarla_no_se_entra(con_clave):
    respuesta = con_clave.get("/api/hoy")
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["mensaje"]


def test_con_clave_equivocada_no_se_entra(con_clave):
    assert con_clave.get("/api/hoy", headers={"X-Kairo-Clave": "otra"}).status_code == 401


@pytest.mark.parametrize("cabeceras", [{"X-Kairo-Clave": "secreta"}, {"Authorization": "Bearer secreta"}])
def test_con_la_clave_se_entra(con_clave, cabeceras):
    assert con_clave.get("/api/hoy", headers=cabeceras).status_code == 200


def test_el_token_del_mcp_no_se_entrega_sin_clave(con_clave):
    """La ruta que más importa: con ese token se opera la cuenta de Belo conectada."""
    assert con_clave.post("/api/mcp/token").status_code == 401
