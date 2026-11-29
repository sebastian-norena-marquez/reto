"""Conversión de entidades del dominio a JSON (montos como cadenas) y de vuelta."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from kairo.domain.ajustes import Ajustes
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.dinero import Moneda, cadena
from kairo.domain.escenarios import Escenario, Escenarios, Operacion
from kairo.domain.evento import Evento, TipoEvento
from kairo.domain.propuesta import Conversion, CotizacionVigente, PagoObjetivo, Propuesta, motivo_de_falla
from kairo.domain.reglas import Regla


def _d(valor: Decimal | None) -> str | None:
    return None if valor is None else cadena(valor)


def _dec(valor: Any) -> Decimal | None:
    return None if valor is None else Decimal(str(valor))


def _fecha_hora(valor: str | None) -> datetime | None:
    return datetime.fromisoformat(valor) if valor else None


def a_json(valor: Any) -> Any:
    """Serializa valores sueltos (parámetros de reglas, datos de eventos)."""
    if isinstance(valor, Decimal):
        return cadena(valor)
    if isinstance(valor, datetime | date):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {k: a_json(v) for k, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [a_json(v) for v in valor]
    return valor


# --------------------------------------------------------------------------- calendario


def pago_a_dict(p: Pago) -> dict[str, Any]:
    return {
        "nombre": p.nombre,
        "monto": _d(p.monto),
        "moneda": p.moneda.value,
        "fecha": p.fecha.isoformat(),
        "repeticion": p.repeticion.value,
    }


def pago_de_dict(id: str, d: dict[str, Any]) -> Pago:
    return Pago(
        d["nombre"],
        Decimal(d["monto"]),
        Moneda(d["moneda"]),
        date.fromisoformat(d["fecha"]),
        d.get("repeticion", "no"),
        id,
    )


def entrada_a_dict(e: Entrada) -> dict[str, Any]:
    return {"nombre": e.nombre, "monto": _d(e.monto), "moneda": e.moneda.value, "fecha": e.fecha.isoformat()}


def entrada_de_dict(id: str, d: dict[str, Any]) -> Entrada:
    return Entrada(d["nombre"], Decimal(d["monto"]), Moneda(d["moneda"]), date.fromisoformat(d["fecha"]), id)


# --------------------------------------------------------------------------- reglas


def regla_a_dict(r: Regla) -> dict[str, Any]:
    return {"tipo": r.tipo.value, "parametros": a_json(r.parametros), "activa": r.activa}


def regla_de_dict(id: str, d: dict[str, Any]) -> Regla:
    return Regla(d["tipo"], d.get("parametros") or {}, bool(d.get("activa", True)), id)


# --------------------------------------------------------------------------- propuestas


def _escenario_a_dict(e: Escenario) -> dict[str, Any]:
    return {"nombre": e.nombre, "tasa": _d(e.tasa), "vuelves": _d(e.vuelves), "diferencia": _d(e.diferencia)}


def _escenario_de_dict(d: dict[str, Any]) -> Escenario:
    return Escenario(d["nombre"], Decimal(d["tasa"]), Decimal(d["vuelves"]), Decimal(d["diferencia"]))


def escenarios_a_dict(e: Escenarios | None) -> dict[str, Any] | None:
    if e is None:
        return None
    return {
        "operacion": e.operacion.value,
        "monto": _d(e.monto),
        "precio": _d(e.precio),
        "recibes": _d(e.recibes),
        "sube": _escenario_a_dict(e.sube),
        "igual": _escenario_a_dict(e.igual),
        "baja": _escenario_a_dict(e.baja),
        "costo_ida_vuelta": _d(e.costo_ida_vuelta),
        "costo_ida_vuelta_pct": _d(e.costo_ida_vuelta_pct),
        "rendimiento_perdido": _d(e.rendimiento_perdido),
        "dias": e.dias,
        "aviso_en": _d(e.aviso_en),
    }


def escenarios_de_dict(d: dict[str, Any] | None) -> Escenarios | None:
    if not d:
        return None
    return Escenarios(
        Operacion(d["operacion"]),
        Decimal(d["monto"]),
        Decimal(d["precio"]),
        Decimal(d["recibes"]),
        _escenario_de_dict(d["sube"]),
        _escenario_de_dict(d["igual"]),
        _escenario_de_dict(d["baja"]),
        Decimal(d["costo_ida_vuelta"]),
        Decimal(d["costo_ida_vuelta_pct"]),
        Decimal(d["rendimiento_perdido"]),
        int(d["dias"]),
        _dec(d.get("aviso_en")),
    )


def _cotizacion_a_dict(c: CotizacionVigente | None) -> dict[str, Any] | None:
    if c is None:
        return None
    return {
        "id_transaccion": c.id_transaccion,
        "precio": _d(c.precio),
        "monto_origen": _d(c.monto_origen),
        "moneda_origen": c.moneda_origen.value,
        "monto_destino": _d(c.monto_destino),
        "moneda_destino": c.moneda_destino.value,
        "vence": c.vence.isoformat(),
    }


def _cotizacion_de_dict(d: dict[str, Any] | None) -> CotizacionVigente | None:
    if not d:
        return None
    return CotizacionVigente(
        d["id_transaccion"],
        Decimal(d["precio"]),
        Decimal(d["monto_origen"]),
        Moneda(d["moneda_origen"]),
        Decimal(d["monto_destino"]),
        Moneda(d["moneda_destino"]),
        datetime.fromisoformat(d["vence"]),
    )


def propuesta_a_dict(p: Propuesta) -> dict[str, Any]:
    return {
        "operacion": p.operacion.value,
        "monto": _d(p.monto),
        "motivo": list(p.motivo),
        "creada": p.creada.isoformat(),
        "reglas": list(p.reglas),
        "escenarios": escenarios_a_dict(p.escenarios),
        "estado": p.estado.value,
        "actualizada": p.actualizada.isoformat() if p.actualizada else None,
        "cotizacion": _cotizacion_a_dict(p.cotizacion),
        "id_transaccion": p.id_transaccion,
        "detalle": p.detalle,
        "motivo_falla": p.motivo_falla.value if p.motivo_falla else None,
        "fecha_limite": p.fecha_limite.isoformat() if p.fecha_limite else None,
        "pago_objetivo": (
            {
                "pago_id": p.pago_objetivo.pago_id,
                "nombre": p.pago_objetivo.nombre,
                "fecha": p.pago_objetivo.fecha.isoformat(),
            }
            if p.pago_objetivo
            else None
        ),
        "conversion_origen_id": p.conversion_origen_id,
        "costo_original_pesos": _d(p.costo_original_pesos),
    }


def propuesta_de_dict(id: str, d: dict[str, Any]) -> Propuesta:
    return Propuesta(
        Operacion(d["operacion"]),
        Decimal(d["monto"]),
        list(d.get("motivo") or []),
        datetime.fromisoformat(d["creada"]),
        list(d.get("reglas") or []),
        escenarios_de_dict(d.get("escenarios")),
        d["estado"],
        _fecha_hora(d.get("actualizada")),
        _cotizacion_de_dict(d.get("cotizacion")),
        d.get("id_transaccion"),
        d.get("detalle"),
        id,
        motivo_falla=d.get("motivo_falla") or (motivo_de_falla(d.get("detalle")) if d["estado"] == "fallida" else None),
        fecha_limite=date.fromisoformat(d["fecha_limite"]) if d.get("fecha_limite") else None,
        pago_objetivo=(
            PagoObjetivo(
                d["pago_objetivo"].get("pago_id"),
                d["pago_objetivo"]["nombre"],
                date.fromisoformat(d["pago_objetivo"]["fecha"]),
            )
            if d.get("pago_objetivo")
            else None
        ),
        conversion_origen_id=d.get("conversion_origen_id"),
        costo_original_pesos=_dec(d.get("costo_original_pesos")),
    )


def conversion_a_dict(c: Conversion) -> dict[str, Any]:
    return {
        "propuesta_id": c.propuesta_id,
        "operacion": c.operacion.value,
        "precio": _d(c.precio),
        "monto_origen": _d(c.monto_origen),
        "moneda_origen": c.moneda_origen.value,
        "monto_destino": _d(c.monto_destino),
        "moneda_destino": c.moneda_destino.value,
        "instante": c.instante.isoformat(),
    }


def conversion_de_dict(id_tx: str, d: dict[str, Any]) -> Conversion:
    return Conversion(
        id_tx,
        d.get("propuesta_id"),
        Operacion(d["operacion"]),
        Decimal(d["precio"]),
        Decimal(d["monto_origen"]),
        Moneda(d["moneda_origen"]),
        Decimal(d["monto_destino"]),
        Moneda(d["moneda_destino"]),
        datetime.fromisoformat(d["instante"]),
    )


# --------------------------------------------------------------------------- eventos y ajustes


def evento_a_dict(e: Evento) -> dict[str, Any]:
    return {
        "tipo": e.tipo.value,
        "titulo": e.titulo,
        "instante": e.instante.isoformat(),
        "detalle": e.detalle,
        "propuesta_id": e.propuesta_id,
        "datos": a_json(e.datos),
    }


def evento_de_dict(id: str, d: dict[str, Any]) -> Evento:
    return Evento(
        TipoEvento(d["tipo"]),
        d["titulo"],
        datetime.fromisoformat(d["instante"]),
        d.get("detalle"),
        d.get("propuesta_id"),
        d.get("datos") or {},
        id,
    )


def ajustes_a_dict(a: Ajustes) -> dict[str, Any]:
    return {
        "frecuencia_minutos": a.frecuencia_minutos,
        "reserva": _d(a.reserva),
        "avisos": a.avisos,
        "horizonte_dias": a.horizonte_dias,
        "avisos_push": a.avisos_push,
        "avisos_correo": a.avisos_correo,
        "moneda_reporte": a.moneda_reporte.value,
    }


def ajustes_de_dict(d: dict[str, Any]) -> Ajustes:
    return Ajustes(
        int(d["frecuencia_minutos"]),
        Decimal(d["reserva"]),
        bool(d["avisos"]),
        int(d["horizonte_dias"]),
        d.get("avisos_push"),
        d.get("avisos_correo"),
        Moneda(d.get("moneda_reporte") or "COP"),
    )
