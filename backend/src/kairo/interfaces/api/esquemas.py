"""Esquemas pydantic de la API. Los montos viajan como cadenas decimales, nunca `float`."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

from kairo.domain.calendario import Repeticion
from kairo.domain.dinero import Moneda, cadena
from kairo.domain.escenarios import Operacion
from kairo.domain.evento import TipoEvento
from kairo.domain.propuesta import EstadoPropuesta
from kairo.domain.reglas import TipoRegla

Dinero = Annotated[Decimal, PlainSerializer(cadena, return_type=str)]
"""Decimal que sale en JSON como cadena: `"184600000"`, `"3519.54"`."""

MontoTexto = Annotated[
    str, Field(pattern=r"^\d+(\.\d+)?$", examples=["184600000", "8200.50"], description="Monto como cadena decimal.")
]


class Esquema(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- errores


class DetalleError(BaseModel):
    mensaje: str
    se_movio_plata: bool = False
    accion: str | None = None


class RespuestaError(BaseModel):
    error: DetalleError


# --------------------------------------------------------------------------- conexión y saldos


class ConexionSalida(BaseModel):
    conectado: bool
    modo: str
    detalle: str
    cuenta: str | None = None
    ultimo_dato: datetime | None = Field(default=None, description="Última cotización leída de Belo con éxito.")
    conectada_desde: datetime | None = Field(
        default=None, description="Primera conexión exitosa con Belo (null si está desconectada)."
    )


class InicioConexionSalida(BaseModel):
    url_autorizacion: str


class SaldoSalida(BaseModel):
    moneda: Moneda
    codigo_belo: str
    disponible: Dinero
    rendimiento_anual: Dinero | None
    ganado_mes: Dinero
    valor_pesos: Dinero | None


class SaldosSalida(BaseModel):
    total_pesos: Dinero
    tasa_compra: Dinero | None
    saldos: list[SaldoSalida]


# --------------------------------------------------------------------------- cotizaciones y tasa


class CotizacionSalida(BaseModel):
    instante: datetime
    compra: Dinero
    venta: Dinero
    venta_directo: Dinero | None = None
    costo_ida_vuelta_pct: Dinero


class PuntoSalida(BaseModel):
    instante: datetime
    compra: Dinero
    venta: Dinero
    venta_directo: Dinero | None = None


class SenalSalida(BaseModel):
    regla_id: str | None
    tipo: TipoRegla
    frase: str
    pct: Dinero | None = None
    cumple: bool
    linea: Dinero | None
    referencia: Dinero | None
    brecha_pct: Dinero | None
    faltan: Dinero | None


class DisparoSalida(BaseModel):
    regla_id: str | None
    instante: datetime
    precio: Dinero
    linea: Dinero | None


class ViaSalida(BaseModel):
    via: Literal["proveedor", "directo"]
    tasa: Dinero


class PuntoLineaSalida(BaseModel):
    instante: datetime
    valor: Dinero | None


class PuntoCompraSalida(BaseModel):
    instante: datetime
    compra: Dinero


class TasaSalida(BaseModel):
    rango: str
    actual: CotizacionSalida
    promedio: Dinero | None
    dias_promedio: int
    pico: PuntoSalida | None
    minimo: PuntoSalida | None
    regla_activa: SenalSalida | None
    vias_venta: list[ViaSalida]
    disparos: list[DisparoSalida]
    serie: list[PuntoSalida]
    promedio_movil: list[PuntoLineaSalida] = Field(
        default_factory=list, description="Promedio de `dias_promedio` días en cada punto de `serie`."
    )
    umbral_compra_movil: list[PuntoLineaSalida] | None = Field(
        default=None, description="Línea de la regla de compra en cada punto de `serie` (null sin regla)."
    )
    umbral_venta_movil: list[PuntoLineaSalida] | None = None


# --------------------------------------------------------------------------- pagos y entradas


class PagoEntrada(Esquema):
    nombre: str = Field(min_length=1, max_length=120)
    monto: MontoTexto
    moneda: Moneda
    fecha: date
    repeticion: Repeticion = Repeticion.NO


EstadoLineaTexto = Literal["cubierto", "depende", "en_riesgo"]


class OcurrenciaSalida(BaseModel):
    fecha: date
    cubierto: bool | None
    estado: EstadoLineaTexto | None = None
    depende_de: str | None = None


class PagoSalida(BaseModel):
    id: str
    nombre: str
    monto: Dinero
    moneda: Moneda
    fecha: date
    repeticion: Repeticion
    proximas: list[OcurrenciaSalida] = []


class PagoSugeridoSalida(BaseModel):
    nombre: str
    monto: Dinero
    moneda: Moneda
    repeticion: Repeticion
    fecha_proxima: date
    origen: Literal["movimientos_belo"] = "movimientos_belo"
    confianza: Literal["alta", "media"]
    veces: int = Field(description="Cuántas veces se vio en los movimientos.")


class EntradaEntrada(Esquema):
    nombre: str = Field(min_length=1, max_length=120)
    monto: MontoTexto
    moneda: Moneda
    fecha: date


class EntradaSalida(BaseModel):
    id: str
    nombre: str
    monto: Dinero
    moneda: Moneda
    fecha: date
    recibida: bool = False


# --------------------------------------------------------------------------- cobertura


class LineaSalida(BaseModel):
    fecha: date
    tipo: Literal["pago", "entrada", "volver_a_pesos"]
    nombre: str
    monto: Dinero
    saldo_despues: Dinero
    cubierto: bool
    referencia_id: str | None
    estado: EstadoLineaTexto | None = Field(default=None, description="Solo en pagos.")
    depende_de: str | None = Field(default=None, description="«cobro del 10/12», «volver a pesos el 26/12».")
    se_repite: Repeticion = Repeticion.NO
    faltante: Dinero | None = Field(default=None, description="En riesgo: lo que falta para este pago.")


class CoberturaMonedaSalida(BaseModel):
    moneda: Moneda
    saldo: Dinero
    entradas: Dinero
    pagos: Dinero
    neto: Dinero
    cubierta: bool
    primer_faltante: date | None
    lineas: list[LineaSalida]
    planeado: Dinero = Decimal(0)


class ExcedenteSalida(BaseModel):
    saldo_pesos: Dinero
    pagos_pesos: Dinero
    reserva: Dinero
    dias: int
    valor: Dinero
    convertible: Dinero


class CoberturaSalida(BaseModel):
    desde: date
    hasta: date
    cubierta: bool
    monedas: list[CoberturaMonedaSalida]
    excedente: ExcedenteSalida
    cubierto_hasta: date | None = Field(
        default=None, description="Último pago no recurrente cubierto antes del primero que no alcanza."
    )


class SimularEntrada(Esquema):
    tipo: Literal["pago", "entrada"]
    id: str | None = Field(default=None, description="Al editar: el id del pago o la entrada que reemplaza.")
    nombre: str = Field(min_length=1, max_length=120)
    monto: MontoTexto
    moneda: Moneda
    fecha: date
    repeticion: Repeticion = Repeticion.NO
    dias: int = Field(default=45, ge=1, le=366)


class PagoRescatadoSalida(BaseModel):
    nombre: str
    fecha: date
    moneda: Moneda


class SimulacionSalida(BaseModel):
    libre: Dinero
    libre_antes: Dinero
    estado: EstadoLineaTexto | None
    depende_de: str | None
    faltante: Dinero | None
    rescata: list[PagoRescatadoSalida]
    cobertura: CoberturaSalida


# --------------------------------------------------------------------------- reglas


class ReglaEntrada(Esquema):
    tipo: TipoRegla
    parametros: dict[str, Any] = {}
    activa: bool = True


class ReglaCambio(Esquema):
    tipo: TipoRegla | None = None
    parametros: dict[str, Any] | None = None
    activa: bool | None = None


class ReglaSalida(BaseModel):
    id: str | None
    tipo: TipoRegla
    parametros: dict[str, Any]
    activa: bool
    frase: str
    es_senal: bool
    veces_30d: int | None = None
    permite_hoy: str | None = None


class TextoEntrada(Esquema):
    texto: str = Field(min_length=1, max_length=500)


class InterpretacionSalida(BaseModel):
    entendida: bool
    regla: ReglaSalida | None
    tipos_sugeridos: list[TipoRegla]
    explicacion: str
    fuente: Literal["ia", "patrones"] = "patrones"


class VistaPreviaEntrada(Esquema):
    tipo: TipoRegla
    parametros: dict[str, Any] = {}


class VistaPreviaSalida(BaseModel):
    regla: ReglaSalida
    veces: int | None
    dias: int = 30
    disparos: list[DisparoSalida]
    linea_actual: Dinero | None
    permite_hoy: str | None
    serie: list[PuntoSalida] = Field(default_factory=list, description="Los 30 días evaluados (≤ 1 punto por hora).")
    linea_umbral: list[PuntoLineaSalida] = Field(
        default_factory=list, description="Umbral de la regla en cada punto de `serie` (móvil si es sobre el promedio)."
    )


# --------------------------------------------------------------------------- propuestas


class EscenarioSalida(BaseModel):
    nombre: Literal["sube", "igual", "baja"]
    tasa: Dinero
    vuelves: Dinero
    diferencia: Dinero


class EscenariosSalida(BaseModel):
    precio: Dinero
    recibes: Dinero
    moneda_recibes: Moneda
    sube: EscenarioSalida
    igual: EscenarioSalida
    baja: EscenarioSalida
    costo_ida_vuelta: Dinero
    costo_ida_vuelta_pct: Dinero
    rendimiento_perdido: Dinero
    dias: int
    aviso_en: Dinero | None


class CotizacionVigenteSalida(BaseModel):
    id_transaccion: str
    precio: Dinero
    monto_origen: Dinero
    moneda_origen: Moneda
    monto_destino: Dinero
    moneda_destino: Moneda
    vence: datetime
    segundos_restantes: int


class PagoObjetivoSalida(BaseModel):
    pago_id: str | None
    nombre: str
    fecha: date


class PropuestaSalida(BaseModel):
    id: str
    operacion: Operacion
    estado: EstadoPropuesta
    monto: Dinero
    moneda: Moneda
    moneda_destino: Moneda
    motivo: str
    reglas: list[str]
    creada: datetime
    actualizada: datetime | None
    escenarios: EscenariosSalida | None
    cotizacion: CotizacionVigenteSalida | None
    id_transaccion: str | None
    detalle: str | None
    motivo_falla: Literal["saldo", "belo", "vencida", "rechazada"] | None = None
    acciones: list[Literal["cotizar", "aprobar", "descartar"]]
    fecha_limite: date | None = None
    pago_objetivo: PagoObjetivoSalida | None = None
    conversion_origen_id: str | None = None
    costo_original_pesos: Dinero | None = None
    resultado_vs_costo: Dinero | None = None


class ConversionSalida(BaseModel):
    id_transaccion: str
    propuesta_id: str | None
    operacion: Operacion
    precio: Dinero
    monto_origen: Dinero
    moneda_origen: Moneda
    monto_destino: Dinero
    moneda_destino: Moneda
    instante: datetime
    conversion_origen_id: str | None
    cerrada_por_id: str | None
    costo_original_pesos: Dinero | None
    resultado_pesos: Dinero | None


# --------------------------------------------------------------------------- hoy, actividad, ajustes, prueba


class EventoSalida(BaseModel):
    id: str | None
    tipo: TipoEvento
    titulo: str
    detalle: str | None
    instante: datetime
    propuesta_id: str | None
    datos: dict[str, Any] = {}


class HoySalida(BaseModel):
    saldo_total: Dinero
    saldos: list[SaldoSalida]
    cobertura: CoberturaSalida
    tasa: CotizacionSalida | None
    senal: SenalSalida | None
    propuestas: list[PropuestaSalida]
    avisos: list[EventoSalida]
    serie_7d: list[PuntoCompraSalida] = Field(default_factory=list, description="7 días, ≤ 1 punto por hora.")


class AjustesSalida(BaseModel):
    frecuencia_minutos: int
    reserva: Dinero
    avisos: bool = Field(description="Derivado: avisos_push o avisos_correo.")
    horizonte_dias: int
    avisos_push: bool = True
    avisos_correo: bool = True
    moneda_reporte: Literal["COP", "USD"] = "COP"


class AjustesEntrada(Esquema):
    frecuencia_minutos: int | None = Field(default=None, ge=1, le=1440)
    reserva: MontoTexto | None = None
    avisos: bool | None = Field(default=None, description="Prende o apaga los dos canales a la vez.")
    horizonte_dias: int | None = Field(default=None, ge=1, le=365)
    avisos_push: bool | None = None
    avisos_correo: bool | None = None
    moneda_reporte: Literal["COP", "USD"] | None = None


class OperacionHistoricaSalida(BaseModel):
    compra_fecha: date
    compra_tasa: Dinero
    venta_fecha: date
    venta_tasa: Dinero
    monto: Dinero
    resultado: Dinero
    gano: bool
    cerrada_por: str


class PuntoTrmSalida(BaseModel):
    fecha: date
    trm: Dinero


class PruebaSalida(BaseModel):
    fuente: str
    desde: date | None
    hasta: date | None
    monto_por_operacion: Dinero
    conversiones: int
    ganadoras: int
    perdedoras: int
    neto: Dinero
    operaciones: list[OperacionHistoricaSalida]
    serie: list[PuntoTrmSalida] = Field(default_factory=list, description="TRM diaria del periodo usado.")


# --------------------------------------------------------------------------- IA y MCP

ProveedorTexto = Literal["ninguna", "claude_local", "claude_api"]


class IAEstadoSalida(BaseModel):
    proveedor: ProveedorTexto
    conectado: bool
    modelo: str | None = None
    disponible_local: bool


class IAConectarEntrada(Esquema):
    proveedor: ProveedorTexto
    api_key: str | None = Field(default=None, min_length=1, max_length=300, description="Solo para claude_api.")


class TurnoEntrada(Esquema):
    rol: Literal["usuario", "kairo"]
    texto: str = Field(min_length=1, max_length=4000)


class PreguntaEntrada(Esquema):
    pregunta: str = Field(min_length=1, max_length=2000)
    historial: list[TurnoEntrada] = Field(default_factory=list, max_length=20)


class RespuestaIASalida(BaseModel):
    respuesta: str
    herramientas_usadas: list[str]
    proveedor: ProveedorTexto


class ExplicacionSalida(BaseModel):
    texto: str
    fuente: Literal["ia", "patrones"]


class McpConexionSalida(BaseModel):
    url: str
    token: str | None = Field(description="Solo viene al generarlo (POST /api/mcp/token); luego no se muestra.")
    token_configurado: bool
    herramientas: list[str]
    config_http: dict[str, Any]
    config_stdio: dict[str, Any]
    nota: str
