"""Historial de conversiones hechas en Belo, con el resultado de cada ciclo compra → venta."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from kairo.application.casos_uso.contexto import Dependencias
from kairo.application.errores import NoEncontrado
from kairo.domain.escenarios import Operacion
from kairo.domain.propuesta import Conversion, resultado_ciclo


@dataclass(frozen=True)
class VistaConversion:
    conversion: Conversion
    conversion_origen_id: str | None  # en ventas: la compra que cierra
    cerrada_por_id: str | None  # en compras: la venta que la cerró (None: los dólares siguen ahí)
    costo_original_pesos: Decimal | None  # en ventas: lo que costaron esos dólares
    resultado_pesos: Decimal | None  # pesos de la venta − costo; en compras, el de su venta si ya se cerró


class CasosConversiones:
    def __init__(self, deps: Dependencias) -> None:
        self.deps = deps

    def listar(self) -> list[VistaConversion]:
        """Las conversiones, de la más reciente a la más vieja."""
        conversiones = self.deps.conversiones.listar()
        por_id = {c.id_transaccion: c for c in conversiones}
        origen_de_propuesta = {
            p.id: p.conversion_origen_id for p in self.deps.propuestas.listar() if p.conversion_origen_id
        }
        cierre: dict[str, Conversion] = {}  # compra → venta que la cierra
        origen: dict[str, Conversion] = {}  # venta → compra que cierra
        for c in conversiones:
            id_compra = origen_de_propuesta.get(c.propuesta_id or "")
            compra = por_id.get(id_compra or "")
            if c.operacion == Operacion.VENDER_USD and compra and compra.operacion == Operacion.COMPRAR_USD:
                origen[c.id_transaccion] = compra
                cierre.setdefault(compra.id_transaccion, c)

        vistas = []
        for c in conversiones:
            if c.id_transaccion in origen:
                compra = origen[c.id_transaccion]
                costo = compra.monto_origen * c.monto_origen / compra.monto_destino
                vistas.append(VistaConversion(c, compra.id_transaccion, None, costo, resultado_ciclo(compra, c)))
            elif c.id_transaccion in cierre:
                venta = cierre[c.id_transaccion]
                vistas.append(VistaConversion(c, None, venta.id_transaccion, None, resultado_ciclo(c, venta)))
            else:
                vistas.append(VistaConversion(c, None, None, None, None))
        return sorted(vistas, key=lambda v: v.conversion.instante, reverse=True)

    def obtener(self, id_transaccion: str) -> VistaConversion:
        for v in self.listar():
            if v.conversion.id_transaccion == id_transaccion:
                return v
        raise NoEncontrado("No encontramos esa conversión.", accion="Revisa el historial de conversiones.")
