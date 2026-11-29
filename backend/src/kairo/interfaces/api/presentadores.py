"""Traducción de resultados de los casos de uso a los esquemas de la API."""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from kairo.application.casos_uso.calendario import EntradaVista, PagoVista
from kairo.application.casos_uso.conversiones import VistaConversion
from kairo.application.casos_uso.reglas import VistaPrevia, VistaRegla
from kairo.application.casos_uso.tablero import (
    SaldoValorado,
    Senal,
    VistaCobertura,
    VistaHoy,
    VistaSaldos,
    VistaSimulacion,
    VistaTasa,
)
from kairo.application.puertos import Interpretacion
from kairo.domain.ajustes import Ajustes
from kairo.domain.calendario import Entrada, Pago
from kairo.domain.cotizacion import Cotizacion, PuntoLinea
from kairo.domain.dinero import CODIGO_BELO, Moneda, cadena, redondear, redondear_tasa
from kairo.domain.escenarios import Escenario, Escenarios, moneda_destino
from kairo.domain.evento import Evento
from kairo.domain.propuesta import EstadoPropuesta, Propuesta
from kairo.domain.prueba_historica import ResultadoPrueba
from kairo.domain.recurrencia import PagoSugerido
from kairo.domain.reglas import Disparo, Regla
from kairo.interfaces.api import esquemas as e


def _t(valor: Decimal | None) -> Decimal | None:
    """Tasas y porcentajes con dos decimales."""
    return None if valor is None else redondear_tasa(valor)


def _pct(valor: Decimal | None) -> Decimal | None:
    return None if valor is None else valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _json(valor: object) -> object:
    """Parámetros de reglas listos para JSON (decimales como cadenas)."""
    if isinstance(valor, Decimal):
        return cadena(valor)
    if isinstance(valor, dict):
        return {k: _json(v) for k, v in valor.items()}
    return valor


def saldo(s: SaldoValorado) -> e.SaldoSalida:
    return e.SaldoSalida(
        moneda=s.saldo.moneda,
        codigo_belo=CODIGO_BELO[s.saldo.moneda],
        disponible=s.saldo.disponible,
        rendimiento_anual=s.saldo.rendimiento_anual,
        ganado_mes=s.saldo.ganado_mes,
        valor_pesos=s.valor_pesos,
    )


def saldos(v: VistaSaldos) -> e.SaldosSalida:
    return e.SaldosSalida(
        total_pesos=v.total_pesos,
        tasa_compra=v.tasa.compra if v.tasa else None,
        saldos=[saldo(s) for s in v.saldos],
    )


def cotizacion(c: Cotizacion) -> e.CotizacionSalida:
    return e.CotizacionSalida(
        instante=c.instante,
        compra=c.compra,
        venta=c.venta,
        venta_directo=c.venta_directo,
        costo_ida_vuelta_pct=_pct(c.costo_ida_vuelta_pct),
    )


def punto(c: Cotizacion) -> e.PuntoSalida:
    return e.PuntoSalida(instante=c.instante, compra=c.compra, venta=c.venta, venta_directo=c.venta_directo)


def linea(puntos: list[PuntoLinea] | None) -> list[e.PuntoLineaSalida] | None:
    if puntos is None:
        return None
    return [e.PuntoLineaSalida(instante=x.instante, valor=_t(x.valor)) for x in puntos]


def senal(s: Senal | None) -> e.SenalSalida | None:
    if s is None:
        return None
    return e.SenalSalida(
        regla_id=s.regla.id,
        tipo=s.regla.tipo,
        frase=s.regla.frase(),
        pct=s.regla.parametros.get("pct"),
        cumple=s.estado.cumple,
        linea=_t(s.estado.linea),
        referencia=_t(s.estado.referencia),
        brecha_pct=_pct(s.estado.brecha_pct),
        faltan=_t(s.estado.faltan),
    )


def disparo(d: Disparo) -> e.DisparoSalida:
    return e.DisparoSalida(regla_id=d.regla_id, instante=d.instante, precio=d.precio, linea=_t(d.linea))


def tasa(v: VistaTasa) -> e.TasaSalida:
    return e.TasaSalida(
        rango=v.rango,
        actual=cotizacion(v.actual),
        promedio=_t(v.promedio),
        dias_promedio=v.dias_promedio,
        pico=punto(v.pico) if v.pico else None,
        minimo=punto(v.minimo) if v.minimo else None,
        regla_activa=senal(v.senal),
        vias_venta=[e.ViaSalida(via=via, tasa=t) for via, t in v.vias],  # type: ignore[arg-type]
        disparos=[disparo(d) for d in v.disparos],
        serie=[punto(c) for c in v.serie],
        promedio_movil=linea(v.promedio_movil) or [],
        umbral_compra_movil=linea(v.umbral_compra_movil),
        umbral_venta_movil=linea(v.umbral_venta_movil),
    )


def pago(p: Pago | PagoVista) -> e.PagoSalida:
    proximas = []
    if isinstance(p, PagoVista):
        proximas = [
            e.OcurrenciaSalida(
                fecha=o.fecha,
                cubierto=o.cubierto,
                estado=o.estado.value if o.estado else None,
                depende_de=o.depende_de,
            )
            for o in p.proximas
        ]
        p = p.pago
    return e.PagoSalida(
        id=p.id or "",
        nombre=p.nombre,
        monto=p.monto,
        moneda=p.moneda,
        fecha=p.fecha,
        repeticion=p.repeticion,
        proximas=proximas,
    )


def entrada(x: Entrada | EntradaVista) -> e.EntradaSalida:
    recibida = False
    if isinstance(x, EntradaVista):
        recibida, x = x.recibida, x.entrada
    return e.EntradaSalida(
        id=x.id or "", nombre=x.nombre, monto=x.monto, moneda=x.moneda, fecha=x.fecha, recibida=recibida
    )


def cobertura(v: VistaCobertura) -> e.CoberturaSalida:
    exc = v.excedente
    return e.CoberturaSalida(
        desde=v.desde,  # type: ignore[arg-type]
        hasta=v.hasta,  # type: ignore[arg-type]
        cubierta=v.cubierta,
        monedas=[
            e.CoberturaMonedaSalida(
                moneda=c.moneda,
                saldo=c.saldo,
                entradas=c.entradas,
                pagos=c.pagos,
                neto=c.neto,
                cubierta=c.cubierta,
                primer_faltante=c.primer_faltante,
                planeado=c.planeado,
                lineas=[
                    e.LineaSalida(
                        fecha=li.fecha,
                        tipo=li.tipo.value,
                        nombre=li.nombre,
                        monto=li.monto,  # type: ignore[arg-type]
                        saldo_despues=li.saldo_despues,
                        cubierto=li.cubierto,
                        referencia_id=li.referencia_id,
                        estado=li.estado.value if li.estado else None,
                        depende_de=li.depende_de,
                        se_repite=li.se_repite,
                        faltante=li.faltante,
                    )
                    for li in c.lineas
                ],
            )
            for c in v.monedas
        ],
        excedente=e.ExcedenteSalida(
            saldo_pesos=exc.saldo_pesos,
            pagos_pesos=exc.pagos_pesos,
            reserva=exc.reserva,
            dias=exc.dias,
            valor=exc.valor,
            convertible=exc.convertible,
        ),
        cubierto_hasta=v.cubierto_hasta,
    )


def simulacion(v: VistaSimulacion) -> e.SimulacionSalida:
    return e.SimulacionSalida(
        libre=v.libre,
        libre_antes=v.libre_antes,
        estado=v.estado.value if v.estado else None,
        depende_de=v.depende_de,
        faltante=v.faltante,
        rescata=[e.PagoRescatadoSalida(nombre=r.nombre, fecha=r.fecha, moneda=r.moneda) for r in v.rescata],  # type: ignore[arg-type]
        cobertura=cobertura(v.cobertura),
    )


def regla(r: Regla | VistaRegla) -> e.ReglaSalida:
    veces = permite = None
    if isinstance(r, VistaRegla):
        veces, permite, r = r.veces_30d, r.permite_hoy, r.regla
    return e.ReglaSalida(
        id=r.id,
        tipo=r.tipo,
        parametros=_json(r.parametros),
        activa=r.activa,
        frase=r.frase(),
        es_senal=r.es_senal,
        veces_30d=veces,
        permite_hoy=permite,
    )


def interpretacion(i: Interpretacion) -> e.InterpretacionSalida:
    return e.InterpretacionSalida(
        entendida=i.regla is not None,
        regla=regla(i.regla) if i.regla else None,
        tipos_sugeridos=i.tipos_sugeridos,
        explicacion=i.explicacion,
    )


def vista_previa(v: VistaPrevia) -> e.VistaPreviaSalida:
    return e.VistaPreviaSalida(
        regla=regla(v.regla),
        veces=v.veces,
        disparos=[disparo(d) for d in v.disparos],
        linea_actual=_t(v.linea_actual),
        permite_hoy=v.permite_hoy,
        serie=[punto(c) for c in v.serie],
        linea_umbral=linea(v.linea_umbral) or [],
    )


def _escenario(x: Escenario) -> e.EscenarioSalida:
    return e.EscenarioSalida(nombre=x.nombre, tasa=x.tasa, vuelves=x.vuelves, diferencia=x.diferencia)  # type: ignore[arg-type]


def escenarios(x: Escenarios | None) -> e.EscenariosSalida | None:
    if x is None:
        return None
    return e.EscenariosSalida(
        precio=x.precio,
        recibes=x.recibes,
        moneda_recibes=x.moneda_destino,
        sube=_escenario(x.sube),
        igual=_escenario(x.igual),
        baja=_escenario(x.baja),
        costo_ida_vuelta=x.costo_ida_vuelta,
        costo_ida_vuelta_pct=_pct(x.costo_ida_vuelta_pct),
        rendimiento_perdido=x.rendimiento_perdido,
        dias=x.dias,
        aviso_en=x.aviso_en,
    )


def propuesta(p: Propuesta, ahora: datetime) -> e.PropuestaSalida:
    cot = None
    if p.cotizacion is not None:
        c = p.cotizacion
        cot = e.CotizacionVigenteSalida(
            id_transaccion=c.id_transaccion,
            precio=c.precio,
            monto_origen=c.monto_origen,
            moneda_origen=c.moneda_origen,
            monto_destino=c.monto_destino,
            moneda_destino=c.moneda_destino,
            vence=c.vence,
            segundos_restantes=max(0, int((c.vence - ahora).total_seconds())),
        )
    acciones: list = []
    if p.puede_pasar_a(EstadoPropuesta.COTIZADA):
        acciones.append("cotizar")
    if p.estado == EstadoPropuesta.COTIZADA and p.cotizacion and not p.cotizacion.vencida(ahora):
        acciones.append("aprobar")
    if p.puede_pasar_a(EstadoPropuesta.DESCARTADA):
        acciones.append("descartar")
    return e.PropuestaSalida(
        id=p.id or "",
        operacion=p.operacion,
        estado=p.estado,
        monto=p.monto,
        moneda=p.moneda,
        moneda_destino=moneda_destino(p.operacion),
        motivo=" ".join(p.motivo),
        reglas=p.reglas,
        creada=p.creada,
        actualizada=p.actualizada,
        escenarios=escenarios(p.escenarios),
        cotizacion=cot,
        id_transaccion=p.id_transaccion,
        detalle=p.detalle,
        motivo_falla=p.motivo_falla.value if p.motivo_falla else None,
        acciones=acciones,
        fecha_limite=p.fecha_limite,
        pago_objetivo=(
            e.PagoObjetivoSalida(
                pago_id=p.pago_objetivo.pago_id, nombre=p.pago_objetivo.nombre, fecha=p.pago_objetivo.fecha
            )
            if p.pago_objetivo
            else None
        ),
        conversion_origen_id=p.conversion_origen_id,
        costo_original_pesos=p.costo_original_pesos,
        resultado_vs_costo=p.resultado_vs_costo,
    )


def conversion(v: VistaConversion) -> e.ConversionSalida:
    c = v.conversion
    return e.ConversionSalida(
        id_transaccion=c.id_transaccion,
        propuesta_id=c.propuesta_id,
        operacion=c.operacion,
        precio=c.precio,
        monto_origen=c.monto_origen,
        moneda_origen=c.moneda_origen,
        monto_destino=c.monto_destino,
        moneda_destino=c.moneda_destino,
        instante=c.instante,
        conversion_origen_id=v.conversion_origen_id,
        cerrada_por_id=v.cerrada_por_id,
        costo_original_pesos=None if v.costo_original_pesos is None else redondear(v.costo_original_pesos, Moneda.COP),
        resultado_pesos=None if v.resultado_pesos is None else redondear(v.resultado_pesos, Moneda.COP),
    )


def evento(x: Evento) -> e.EventoSalida:
    return e.EventoSalida(
        id=x.id,
        tipo=x.tipo,
        titulo=x.titulo,
        detalle=x.detalle,
        instante=x.instante,
        propuesta_id=x.propuesta_id,
        datos=x.datos,
    )


def hoy(v: VistaHoy, ahora: datetime) -> e.HoySalida:
    return e.HoySalida(
        saldo_total=v.saldos.total_pesos,
        saldos=[saldo(s) for s in v.saldos.saldos],
        cobertura=cobertura(v.cobertura),
        tasa=cotizacion(v.tasa) if v.tasa else None,
        senal=senal(v.senal),
        propuestas=[propuesta(p, ahora) for p in v.propuestas],
        avisos=[evento(a) for a in v.avisos],
        serie_7d=[e.PuntoCompraSalida(instante=c.instante, compra=c.compra) for c in v.serie_7d],
    )


def ajustes(a: Ajustes) -> e.AjustesSalida:
    return e.AjustesSalida(
        frecuencia_minutos=a.frecuencia_minutos,
        reserva=a.reserva,
        avisos=a.avisos,
        horizonte_dias=a.horizonte_dias,
        avisos_push=bool(a.avisos_push),
        avisos_correo=bool(a.avisos_correo),
        moneda_reporte=a.moneda_reporte.value,  # type: ignore[arg-type]
    )


def prueba(r: ResultadoPrueba, fuente: str) -> e.PruebaSalida:
    return e.PruebaSalida(
        fuente=fuente,
        desde=r.desde,
        hasta=r.hasta,
        monto_por_operacion=r.monto_por_operacion,
        conversiones=r.conversiones,
        ganadoras=r.ganadoras,
        perdedoras=r.perdedoras,
        neto=r.neto,
        operaciones=[
            e.OperacionHistoricaSalida(
                compra_fecha=o.compra_fecha,
                compra_tasa=o.compra_tasa,
                venta_fecha=o.venta_fecha,
                venta_tasa=o.venta_tasa,
                monto=o.monto,
                resultado=o.resultado,
                gano=o.gano,
                cerrada_por=o.cerrada_por,
            )
            for o in r.operaciones
        ],
        serie=[e.PuntoTrmSalida(fecha=f, trm=v) for f, v in r.serie],
    )


def pago_sugerido(s: PagoSugerido) -> e.PagoSugeridoSalida:
    return e.PagoSugeridoSalida(
        nombre=s.nombre,
        monto=s.monto,
        moneda=s.moneda,
        repeticion=s.repeticion,
        fecha_proxima=s.fecha_proxima,
        confianza=s.confianza.value,
        veces=s.veces,
    )
