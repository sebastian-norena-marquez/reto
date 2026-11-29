"""Herramientas de Kairo para una IA: solo lectura y simulación.

Una sola implementación que se expone por el servidor MCP de Kairo y se entrega al adaptador de
Claude por API (Tool Runner). Cada herramienta llama a un caso de uso existente y devuelve JSON
(texto) con los montos como cadenas decimales. Ninguna cotiza, aprueba, confirma, guarda ni borra.
"""

import functools
import json
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import Field

from kairo.application.errores import ErrorKairo
from kairo.domain.calendario import Pago
from kairo.domain.dinero import Moneda
from kairo.domain.errores import ErrorDominio
from kairo.interfaces.api import presentadores as p

Herramienta = Callable[..., Awaitable[str]]

TipoRegla = Literal[
    "comprar_bajo_promedio",
    "vender_sobre_promedio",
    "umbral",
    "movimiento_diario",
    "perdida_maxima",
    "proteger_pagos",
    "por_partes",
    "ganancia_sobre_costo",
]
MontoDecimal = Annotated[
    str, Field(pattern=r"^\d+(\.\d+)?$", description="Monto como cadena decimal, p. ej. '9800000'.")
]

#: Las herramientas que una IA puede usar. Si alguna vez aparece una que escriba, las pruebas fallan.
NOMBRES = (
    "kairo_resumen_hoy",
    "kairo_cobertura",
    "kairo_listar_pagos",
    "kairo_listar_entradas",
    "kairo_tasa",
    "kairo_listar_reglas",
    "kairo_listar_propuestas",
    "kairo_ver_propuesta",
    "kairo_actividad",
    "kairo_prueba_historica",
    "kairo_simular_escenario",
    "kairo_vista_previa_regla",
    "kairo_proponer_regla",
)


def _json(datos: Any) -> str:
    return json.dumps(datos, ensure_ascii=False, default=str)


def _dump(modelo: Any) -> Any:
    if isinstance(modelo, list):
        return [_dump(m) for m in modelo]
    return modelo.model_dump(mode="json")


def _sin_lineas(cobertura: dict) -> dict:
    """Cobertura sin el detalle día a día (para respuestas cortas)."""
    for moneda in cobertura.get("monedas", []):
        moneda.pop("lineas", None)
    return cobertura


def _segura(fn: Herramienta) -> Herramienta:
    """Los errores de Kairo vuelven a la IA como JSON legible, sin romper la conversación."""

    @functools.wraps(fn)
    async def envuelta(*args: Any, **kwargs: Any) -> str:
        try:
            return await fn(*args, **kwargs)
        except (ErrorKairo, ErrorDominio) as error:
            return _json({"error": error.mensaje, "accion": error.accion, "se_movio_plata": False})

    return envuelta


def crear_herramientas(obtener: Callable[[], Any]) -> list[Herramienta]:
    """Arma las herramientas sobre el contenedor que devuelve `obtener()` (se resuelve en cada llamada)."""

    async def kairo_resumen_hoy() -> str:
        """Resumen de hoy: saldo total en pesos, saldos por moneda, cobertura de pagos (45 días), excedente,
        tasa actual, señal de la regla activa, propuestas abiertas y avisos. Úsala primero para preguntas
        generales como «¿cómo estoy?» o «¿cuánto excedente tengo?»."""
        c = obtener()
        datos = _dump(p.hoy(await c.tablero.hoy(), c.deps.reloj.ahora()))
        _sin_lineas(datos["cobertura"])
        return _json(datos)

    async def kairo_cobertura(
        dias: Annotated[int, Field(ge=1, le=366, description="Días hacia adelante (1 a 366).")] = 45,
    ) -> str:
        """Cobertura por moneda en los próximos días: saldo, entradas esperadas, pagos, neto, si está cubierta,
        primer faltante y el detalle fecha a fecha; y el excedente convertible en pesos. Úsala cuando pregunten
        si alcanzan los pagos o cuánto sobra.

        Args:
            dias: Días hacia adelante (1 a 366).
        """
        c = obtener()
        return _json(_dump(p.cobertura(await c.tablero.cobertura(dias))))

    async def kairo_listar_pagos() -> str:
        """Pagos de la empresa (nombre, monto, moneda, fecha, repetición) con sus próximas fechas y si cada una
        está cubierta. Úsala para preguntas sobre lo que hay que pagar."""
        c = obtener()
        return _json(_dump([p.pago(v) for v in await c.calendario.listar_pagos()]))

    async def kairo_listar_entradas() -> str:
        """Entradas de plata esperadas (nombre, monto, moneda, fecha, id) y si ya pasó su fecha. Úsala para
        preguntas sobre cobros o para obtener el id de una entrada antes de simular un atraso."""
        c = obtener()
        return _json(_dump([p.entrada(v) for v in c.calendario.listar_entradas()]))

    async def kairo_tasa(
        rango: Annotated[Literal["24h", "7d", "30d"], Field(description="Ventana: 24h, 7d o 30d.")] = "7d",
    ) -> str:
        """Tasa USDT/COP: compra y venta actuales, promedio, pico y mínimo del rango, estado de la regla activa
        (línea, brecha, cuánto falta) y veces que las reglas se dispararon. Úsala para preguntas sobre el dólar.

        Args:
            rango: Ventana: 24h, 7d o 30d.
        """
        c = obtener()
        datos = _dump(p.tasa(await c.tablero.tasa(rango)))
        datos["puntos_en_serie"] = len(datos.pop("serie", []))
        return _json(datos)

    async def kairo_listar_reglas() -> str:
        """Reglas del dueño: tipo, parámetros, si está activa, la frase en lenguaje llano, veces que se habría
        activado en 30 días o lo que permite hoy. Úsala para explicar por qué Kairo propone o frena algo."""
        c = obtener()
        return _json(_dump([p.regla(v) for v in await c.reglas.listar()]))

    async def kairo_listar_propuestas(
        abiertas: Annotated[bool, Field(description="true para ver solo las que siguen abiertas.")] = False,
    ) -> str:
        """Propuestas de conversión del agente con su estado, monto, motivo y escenarios.

        Args:
            abiertas: true para ver solo las que siguen abiertas.
        """
        c = obtener()
        ahora = c.deps.reloj.ahora()
        return _json(_dump([p.propuesta(x, ahora) for x in await c.propuestas.listar(solo_abiertas=abiertas)]))

    async def kairo_ver_propuesta(
        id: Annotated[str, Field(min_length=1, max_length=64, description="Id de la propuesta.")],
    ) -> str:
        """Detalle de una propuesta: operación, monto, motivo, reglas que la dispararon, escenarios (si sube,
        igual, baja), costo de ida y vuelta y estado. Solo lectura: aprobar se hace en la app.

        Args:
            id: Id de la propuesta.
        """
        c = obtener()
        return _json(_dump(p.propuesta(await c.propuestas.obtener(id), c.deps.reloj.ahora())))

    async def kairo_actividad(
        limite: Annotated[int, Field(ge=1, le=100, description="Cuántos eventos (1 a 100).")] = 20,
    ) -> str:
        """Lo que pasó recientemente: entradas detectadas, propuestas, conversiones y avisos.

        Args:
            limite: Cuántos eventos (1 a 100).
        """
        c = obtener()
        return _json(_dump([p.evento(x) for x in c.actividad.recientes(limite)]))

    async def kairo_prueba_historica() -> str:
        """Cómo les habría ido a las reglas activas sobre la TRM del último año: conversiones, ganadoras,
        perdedoras y resultado neto. Úsala cuando pregunten si las reglas funcionan."""
        c = obtener()
        resultado, fuente = await c.prueba.ejecutar()
        datos = _dump(p.prueba(resultado, fuente))
        datos["operaciones"] = datos["operaciones"][:20]
        datos.pop("serie", None)  # 366 puntos solo sirven para la gráfica
        return _json(datos)

    async def kairo_simular_escenario(
        dias: Annotated[int, Field(ge=1, le=366, description="Días hacia adelante (1 a 366).")] = 45,
        pago_extra_monto: Annotated[
            MontoDecimal | None, Field(description="Monto de un pago extra hipotético.")
        ] = None,
        pago_extra_moneda: Annotated[Literal["COP", "USD"], Field(description="Moneda del pago extra.")] = "COP",
        pago_extra_fecha: Annotated[date | None, Field(description="Fecha del pago extra (AAAA-MM-DD).")] = None,
        pago_extra_nombre: Annotated[str, Field(max_length=120, description="Nombre del pago extra.")] = "Pago extra",
        entrada_id: Annotated[str | None, Field(description="Id de una entrada esperada que se atrasa.")] = None,
        dias_atraso: Annotated[int, Field(ge=0, le=366, description="Días que se atrasa esa entrada.")] = 0,
    ) -> str:
        """Simula sin guardar nada: cobertura y excedente actuales frente a los que quedarían con un pago extra
        y/o una entrada que se atrasa. Úsala para preguntas «¿y si…?». Para atrasar una entrada, primero lee su
        id con kairo_listar_entradas.

        Args:
            dias: Días hacia adelante (1 a 366).
            pago_extra_monto: Monto de un pago extra hipotético, como cadena decimal.
            pago_extra_moneda: Moneda del pago extra (COP o USD).
            pago_extra_fecha: Fecha del pago extra (AAAA-MM-DD); por defecto hoy.
            pago_extra_nombre: Nombre del pago extra.
            entrada_id: Id de una entrada esperada que se atrasa.
            dias_atraso: Días que se atrasa esa entrada.
        """
        c = obtener()
        extra = None
        if pago_extra_monto:
            extra = Pago(
                pago_extra_nombre, pago_extra_monto, Moneda(pago_extra_moneda), pago_extra_fecha or c.deps.reloj.hoy()
            )
        actual, simulada = await c.tablero.simular(dias, extra, entrada_id, dias_atraso)
        return _json(
            {
                "nota": "Simulación: no se guardó nada.",
                "actual": _sin_lineas(_dump(p.cobertura(actual))),
                "simulada": _sin_lineas(_dump(p.cobertura(simulada))),
            }
        )

    async def kairo_vista_previa_regla(
        tipo: Annotated[TipoRegla, Field(description="Tipo de regla.")],
        parametros: Annotated[
            dict[str, str],
            Field(
                description="Parámetros como texto, p. ej. {'pct': '2', 'dias': '7'} o {'direccion': 'baja', "
                "'tasa': '3450', 'accion': 'avisar'}."
            ),
        ],
    ) -> str:
        """Sin guardar: cuántas veces se habría activado una regla en los últimos 30 días y cuándo, o lo que
        permitiría hoy si es un límite.

        Args:
            tipo: Tipo de regla.
            parametros: Parámetros como texto, p. ej. {"pct": "2", "dias": "7"}.
        """
        c = obtener()
        return _json(_dump(p.vista_previa(await c.reglas.vista_previa(tipo, parametros))))

    async def kairo_proponer_regla(
        texto: Annotated[str, Field(min_length=1, max_length=500, description="La regla como la diría el dueño.")],
    ) -> str:
        """Interpreta una regla escrita en lenguaje llano y devuelve la regla entendida SIN guardarla (o tipos
        sugeridos si no la entiende). Guardarla lo hace la persona en la app de Kairo.

        Args:
            texto: La regla como la diría el dueño, p. ej. «avísame si baja de 3.450».
        """
        c = obtener()
        datos = _dump(p.interpretacion(await c.reglas.interpretar(texto)))
        datos["guardada"] = False
        return _json(datos)

    herramientas = [
        kairo_resumen_hoy,
        kairo_cobertura,
        kairo_listar_pagos,
        kairo_listar_entradas,
        kairo_tasa,
        kairo_listar_reglas,
        kairo_listar_propuestas,
        kairo_ver_propuesta,
        kairo_actividad,
        kairo_prueba_historica,
        kairo_simular_escenario,
        kairo_vista_previa_regla,
        kairo_proponer_regla,
    ]
    return [_segura(h) for h in herramientas]
