/**
 * Contrato de la API (prefijo /api), alineado con backend/src/kairo/interfaces/api/esquemas.py.
 * Montos y tasas: cadenas decimales sin ceros sobrantes ("184600000", "3519.54"). Nunca number.
 * Fechas: "AAAA-MM-DD". Instantes: ISO 8601 con zona (-05:00).
 */

export type Decimal = string
export type Fecha = string
export type Instante = string
export type Moneda = 'COP' | 'USD' | 'MXN'

/* ---------- errores ---------- */

export interface CuerpoError {
  error: { mensaje: string; se_movio_plata: boolean; accion: string | null }
}

/* ---------- conexión y saldos ---------- */

export interface Conexion {
  conectado: boolean
  modo: string
  detalle: string
  cuenta: string | null
  /** última cotización leída de Belo con éxito */
  ultimo_dato: Instante | null
  /** primera conexión exitosa con Belo; null si está desconectada */
  conectada_desde: Instante | null
}

export interface InicioConexion {
  /** a dónde mandar el navegador para autorizar en Belo; al volver, el backend redirige a
   * `/?conectado=1` o `/?error=<mensaje>` */
  url_autorizacion: string
}

export interface Saldo {
  moneda: Moneda
  codigo_belo: string
  disponible: Decimal
  rendimiento_anual: Decimal | null
  ganado_mes: Decimal
  valor_pesos: Decimal | null
}

export interface Saldos {
  total_pesos: Decimal
  tasa_compra: Decimal | null
  saldos: Saldo[]
}

/* ---------- cotizaciones y tasa ---------- */

export interface CotizacionMercado {
  instante: Instante
  compra: Decimal
  venta: Decimal
  venta_directo: Decimal | null
  costo_ida_vuelta_pct: Decimal
}

export interface PuntoTasa {
  instante: Instante
  compra: Decimal
  venta: Decimal
  venta_directo: Decimal | null
}

/** Valor de una línea en un instante (null si no hay historia suficiente). */
export interface PuntoLinea {
  instante: Instante
  valor: Decimal | null
}

export interface PuntoCompra {
  instante: Instante
  compra: Decimal
}

export interface Senal {
  regla_id: string | null
  tipo: TipoRegla
  frase: string
  pct: Decimal | null
  cumple: boolean
  /** tasa en la que dispara (promedio × factor) */
  linea: Decimal | null
  referencia: Decimal | null
  brecha_pct: Decimal | null
  faltan: Decimal | null
}

export interface Disparo {
  regla_id: string | null
  instante: Instante
  precio: Decimal
  linea: Decimal | null
}

export interface ViaVenta {
  via: 'proveedor' | 'directo'
  tasa: Decimal
}

export type Rango = '24h' | '7d' | '30d'

export interface Tasa {
  rango: Rango
  actual: CotizacionMercado
  promedio: Decimal | null
  dias_promedio: number
  pico: PuntoTasa | null
  minimo: PuntoTasa | null
  regla_activa: Senal | null
  vias_venta: ViaVenta[]
  disparos: Disparo[]
  serie: PuntoTasa[]
  /** alineados con `serie`; los umbrales vienen en null si no hay regla activa de ese lado */
  promedio_movil: PuntoLinea[]
  umbral_compra_movil: PuntoLinea[] | null
  umbral_venta_movil: PuntoLinea[] | null
}

/* ---------- pagos y entradas ---------- */

export type Repeticion = 'no' | 'quincenal' | 'mensual'

export interface Pago {
  id: string
  nombre: string
  monto: Decimal
  moneda: Moneda
  fecha: Fecha
  repeticion: Repeticion
  proximas: { fecha: Fecha; cubierto: boolean | null; estado: EstadoLineaApi | null; depende_de: string | null }[]
}

/** Pago recurrente detectado en los movimientos de Belo (salidas parecidas cada ~15 o ~30 días). */
export interface PagoSugerido {
  nombre: string
  monto: Decimal
  moneda: Moneda
  repeticion: Repeticion
  fecha_proxima: Fecha
  origen: 'movimientos_belo'
  confianza: 'alta' | 'media'
  /** cuántas veces se vio en los movimientos */
  veces: number
}

export interface PagoNuevo {
  nombre: string
  monto: Decimal
  moneda: Moneda
  fecha: Fecha
  repeticion: Repeticion
}

export interface Entrada {
  id: string
  nombre: string
  monto: Decimal
  moneda: Moneda
  fecha: Fecha
  recibida: boolean
}

export interface EntradaNueva {
  nombre: string
  monto: Decimal
  moneda: Moneda
  fecha: Fecha
}

/* ---------- cobertura ---------- */

export type EstadoLineaApi = 'cubierto' | 'depende' | 'en_riesgo'

export interface LineaCobertura {
  fecha: Fecha
  /** volver_a_pesos: la venta planeada después de una compra (entran pesos en COP, salen dólares en USD) */
  tipo: 'pago' | 'entrada' | 'volver_a_pesos'
  nombre: string
  monto: Decimal
  saldo_despues: Decimal
  /** alcanza el saldo esperado */
  cubierto: boolean
  referencia_id: string | null
  /** solo en pagos */
  estado: EstadoLineaApi | null
  /** "cobro del 10/12", "volver a pesos el 26/12" */
  depende_de: string | null
  se_repite: Repeticion
  /** en riesgo: lo que falta para este pago */
  faltante: Decimal | null
}

export interface CoberturaMoneda {
  moneda: Moneda
  saldo: Decimal
  entradas: Decimal
  pagos: Decimal
  neto: Decimal
  cubierta: boolean
  primer_faltante: Fecha | null
  lineas: LineaCobertura[]
  /** neto de volver a pesos planeado en esta moneda */
  planeado: Decimal
}

export interface Excedente {
  saldo_pesos: Decimal
  pagos_pesos: Decimal
  reserva: Decimal
  dias: number
  /** libre para trabajar = saldo_pesos − pagos_pesos − reserva */
  valor: Decimal
  convertible: Decimal
}

export interface Cobertura {
  desde: Fecha
  hasta: Fecha
  cubierta: boolean
  monedas: CoberturaMoneda[]
  excedente: Excedente
  /** último pago no recurrente cubierto (o que depende) antes del primero en riesgo */
  cubierto_hasta: Fecha | null
}

export interface SimularMovimiento {
  tipo: 'pago' | 'entrada'
  id?: string | null
  nombre: string
  monto: Decimal
  moneda: Moneda
  fecha: Fecha
  repeticion?: Repeticion
  dias?: number
}

export interface Simulacion {
  libre: Decimal
  libre_antes: Decimal
  estado: EstadoLineaApi | null
  depende_de: string | null
  faltante: Decimal | null
  rescata: { nombre: string; fecha: Fecha; moneda: Moneda }[]
  cobertura: Cobertura
}

/* ---------- reglas ---------- */

export type Fraccion = '1/2' | '1/3' | '1/4'

export interface ParametrosRegla {
  comprar_bajo_promedio: { pct: Decimal; dias: number }
  vender_sobre_promedio: { pct: Decimal; dias: number }
  umbral: { direccion: 'baja' | 'sube'; tasa: Decimal; accion: 'avisar' | 'proponer' }
  movimiento_diario: { pct: Decimal }
  perdida_maxima: { pct: Decimal }
  proteger_pagos: { dias: number; reserva: Decimal }
  por_partes: { fraccion: Fraccion }
  ganancia_sobre_costo: Record<string, never>
}

export type TipoRegla = keyof ParametrosRegla

/** Unión discriminada: { tipo: 'umbral', parametros: {...} } */
export type DefinicionRegla = {
  [T in TipoRegla]: { tipo: T; parametros: ParametrosRegla[T] }
}[TipoRegla]

export type Regla = DefinicionRegla & {
  /** null en una regla interpretada que aún no se guarda */
  id: string | null
  activa: boolean
  frase: string
  /** true si dispara sola (promedio, umbral, movimiento, pérdida) */
  es_senal: boolean
  veces_30d: number | null
  /** para las que no se disparan: lo que permiten hoy */
  permite_hoy: string | null
}

export type ReglaNueva = DefinicionRegla & { activa?: boolean }
export type ReglaCambio = Partial<DefinicionRegla> & { activa?: boolean }

export interface Interpretacion {
  entendida: boolean
  regla: Regla | null
  tipos_sugeridos: TipoRegla[]
  explicacion: string
  /** quién la interpretó: la IA conectada o los patrones de Kairo */
  fuente?: 'ia' | 'patrones'
}

export interface VistaPrevia {
  regla: Regla
  veces: number | null
  dias: number
  disparos: Disparo[]
  linea_actual: Decimal | null
  permite_hoy: string | null
  /** los 30 días evaluados y la línea de la regla en cada punto */
  serie: PuntoTasa[]
  linea_umbral: PuntoLinea[]
}

/* ---------- propuestas ---------- */

export type Operacion = 'comprar_usd' | 'vender_usd'

export type EstadoPropuesta =
  | 'en_espera'
  | 'lista'
  | 'cotizada'
  | 'esperando_codigo'
  | 'completada'
  | 'fallida'
  | 'vencida'
  | 'descartada'

export type AccionPropuesta = 'cotizar' | 'aprobar' | 'descartar'

export interface Escenario {
  nombre: 'sube' | 'igual' | 'baja'
  tasa: Decimal
  vuelves: Decimal
  diferencia: Decimal
}

export interface Escenarios {
  precio: Decimal
  recibes: Decimal
  moneda_recibes: Moneda
  sube: Escenario
  igual: Escenario
  baja: Escenario
  costo_ida_vuelta: Decimal
  costo_ida_vuelta_pct: Decimal
  rendimiento_perdido: Decimal
  dias: number
  aviso_en: Decimal | null
}

export interface CotizacionVigente {
  id_transaccion: string
  precio: Decimal
  monto_origen: Decimal
  moneda_origen: Moneda
  monto_destino: Decimal
  moneda_destino: Moneda
  vence: Instante
  segundos_restantes: number
}

export type MotivoFalla = 'saldo' | 'belo' | 'vencida' | 'rechazada'

export interface Propuesta {
  id: string
  operacion: Operacion
  estado: EstadoPropuesta
  monto: Decimal
  moneda: Moneda
  moneda_destino: Moneda
  motivo: string
  reglas: string[]
  creada: Instante
  actualizada: Instante | null
  escenarios: Escenarios | null
  cotizacion: CotizacionVigente | null
  id_transaccion: string | null
  /** por qué falló o venció, para la persona */
  detalle: string | null
  /** si quedó fallida, por qué (derivado del resultado de Belo) */
  motivo_falla: MotivoFalla | null
  acciones: AccionPropuesta[]
  /** ventas: antes de cuándo volver a pesos y para qué pago */
  fecha_limite: Fecha | null
  pago_objetivo: { pago_id: string | null; nombre: string; fecha: Fecha } | null
  conversion_origen_id: string | null
  costo_original_pesos: Decimal | null
  resultado_vs_costo: Decimal | null
}

export interface Conversion {
  id_transaccion: string
  propuesta_id: string | null
  operacion: Operacion
  precio: Decimal
  monto_origen: Decimal
  moneda_origen: Moneda
  monto_destino: Decimal
  moneda_destino: Moneda
  instante: Instante
  conversion_origen_id: string | null
  cerrada_por_id: string | null
  costo_original_pesos: Decimal | null
  /** ventas: pesos − costo; compras: el de su venta si ya se cerró */
  resultado_pesos: Decimal | null
}

/* ---------- hoy, actividad, ajustes, prueba ---------- */

export type TipoEvento = 'entrada_detectada' | 'propuesta' | 'conversion' | 'aviso'

export interface Evento {
  id: string | null
  tipo: TipoEvento
  titulo: string
  detalle: string | null
  instante: Instante
  propuesta_id: string | null
  datos: Record<string, unknown>
}

export interface Hoy {
  saldo_total: Decimal
  saldos: Saldo[]
  cobertura: Cobertura
  tasa: CotizacionMercado | null
  senal: Senal | null
  propuestas: Propuesta[]
  avisos: Evento[]
  /** 7 días de compra, máximo un punto por hora */
  serie_7d: PuntoCompra[]
}

export interface Ajustes {
  frecuencia_minutos: number
  reserva: Decimal
  /** derivado: push o correo; al escribirlo prende o apaga los dos */
  avisos: boolean
  horizonte_dias: number
  avisos_push: boolean
  avisos_correo: boolean
  moneda_reporte: 'COP' | 'USD'
}

export interface OperacionHistorica {
  compra_fecha: Fecha
  compra_tasa: Decimal
  venta_fecha: Fecha
  venta_tasa: Decimal
  monto: Decimal
  resultado: Decimal
  gano: boolean
  cerrada_por: string
}

/** Un día de la TRM con la que se probó (para la gráfica). */
export interface PuntoPrueba {
  fecha: Fecha
  trm: Decimal
}

export interface PruebaHistorica {
  fuente: string
  desde: Fecha | null
  hasta: Fecha | null
  monto_por_operacion: Decimal
  conversiones: number
  ganadoras: number
  perdedoras: number
  neto: Decimal
  operaciones: OperacionHistorica[]
  /** la TRM diaria del año usado, un punto por día */
  serie: PuntoPrueba[]
}

/* ---------- IA y MCP ---------- */

export type ProveedorIA = 'ninguna' | 'claude_local' | 'claude_api'

export interface EstadoIA {
  proveedor: ProveedorIA
  conectado: boolean
  modelo: string | null
  /** hay un Claude en este computador (modo demo) */
  disponible_local: boolean
}

export interface ConectarIA {
  proveedor: ProveedorIA
  api_key?: string
}

export interface TurnoChat {
  rol: 'usuario' | 'kairo'
  texto: string
}

export interface RespuestaIA {
  respuesta: string
  herramientas_usadas: string[]
  proveedor: ProveedorIA
}

export interface Explicacion {
  texto: string
  fuente: 'ia' | 'patrones'
}

export interface ConexionMcp {
  url: string
  /** solo viene al generarlo; luego null */
  token: string | null
  token_configurado: boolean
  herramientas: string[]
  config_http: Record<string, unknown>
  config_stdio: Record<string, unknown>
  nota: string
}
