import type {
  Ajustes, Conexion, InicioConexion, CuerpoError, Entrada, EntradaNueva, Evento, Hoy, Interpretacion, Pago, PagoNuevo, PagoSugerido,
  Propuesta, PruebaHistorica, Rango, Regla, ReglaCambio, ReglaNueva, Saldos, Tasa, Cobertura, DefinicionRegla,
  VistaPrevia, Conversion, Simulacion, SimularMovimiento, EstadoIA, ConectarIA, TurnoChat, RespuestaIA, Explicacion, ConexionMcp,
} from './tipos'

export const API_SIMULADA = import.meta.env.VITE_API_SIMULADA === '1'

/** Error de la API con el mensaje para la persona. */
export class ErrorApi extends Error {
  readonly estado: number
  readonly seMovioPlata: boolean
  readonly accion: string | null

  constructor(estado: number, cuerpo: CuerpoError['error']) {
    super(cuerpo.mensaje)
    this.name = 'ErrorApi'
    this.estado = estado
    this.seMovioPlata = cuerpo.se_movio_plata
    this.accion = cuerpo.accion
  }
}

/** Mensaje corto para un aviso a partir de un error. */
export function textoError(error: unknown): string {
  if (error instanceof ErrorApi) return [error.message, error.seMovioPlata ? '' : 'No se movió plata.'].filter(Boolean).join(' ')
  return 'Algo salió mal. No se movió plata.'
}

type Metodo = 'GET' | 'POST' | 'PUT' | 'DELETE'

export type Transporte = (metodo: Metodo, ruta: string, cuerpo?: unknown) => Promise<unknown>

/**
 * Clave de la API cuando Kairo no corre en tu máquina.
 *
 * En local no hace falta ninguna. Publicado, el backend exige KAIRO_CLAVE y se
 * pide una vez por pestaña.
 *
 * No se acepta por la URL a propósito: ahí quedaría en los registros de acceso
 * del servidor, en el historial y en cualquier mensaje donde se pegue el
 * enlace. Y en sessionStorage, no en localStorage, para que no se quede
 * guardada en un computador prestado.
 */
const CLAVE = 'kairo.clave'

function guardada(): string {
  try {
    return sessionStorage.getItem(CLAVE) ?? ''
  } catch {
    return ''
  }
}

function pedirla(): string {
  const dada = (window.prompt('Esta instalación de Kairo pide una clave para operar.') ?? '').trim()
  if (dada) {
    try {
      sessionStorage.setItem(CLAVE, dada)
    } catch {
      /* sin almacenamiento: se vuelve a pedir */
    }
  }
  return dada
}

async function enviar(metodo: Metodo, ruta: string, cuerpo: unknown, clave: string): Promise<Response> {
  const cabeceras: Record<string, string> = {}
  if (cuerpo !== undefined) cabeceras['Content-Type'] = 'application/json'
  if (clave) cabeceras['X-Kairo-Clave'] = clave
  return fetch(`/api${ruta}`, {
    method: metodo,
    headers: cabeceras,
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  })
}

const transporteHttp: Transporte = async (metodo, ruta, cuerpo) => {
  let r: Response
  try {
    r = await enviar(metodo, ruta, cuerpo, guardada())
    // la primera vez que el backend pide clave, se pide y se reintenta una vez
    if (r.status === 401) {
      const dada = pedirla()
      if (dada) r = await enviar(metodo, ruta, cuerpo, dada)
    }
  } catch {
    throw new ErrorApi(0, {
      mensaje: 'No pudimos hablar con Kairo. Revisa tu conexión.',
      se_movio_plata: false,
      accion: 'Intenta de nuevo en un momento.',
    })
  }
  if (r.status === 204) return undefined
  const datos: unknown = await r.json().catch(() => null)
  if (!r.ok) {
    const err = (datos as CuerpoError | null)?.error
    throw new ErrorApi(r.status, err ?? { mensaje: 'Algo salió mal.', se_movio_plata: false, accion: null })
  }
  return datos
}

let transporte: Transporte = transporteHttp

/** El modo simulado reemplaza el transporte; se carga solo si VITE_API_SIMULADA=1. */
export async function prepararTransporte(): Promise<void> {
  if (!API_SIMULADA) return
  const { transporteSimulado } = await import('./simulada/servidor')
  transporte = transporteSimulado
}

function pedir<T>(metodo: Metodo, ruta: string, cuerpo?: unknown): Promise<T> {
  return transporte(metodo, ruta, cuerpo) as Promise<T>
}

export const api = {
  conexion: () => pedir<Conexion>('GET', '/conexion'),
  iniciarConexion: () => pedir<InicioConexion>('POST', '/conexion/iniciar'),
  desconectar: () => pedir<Conexion>('POST', '/conexion/desconectar'),
  hoy: () => pedir<Hoy>('GET', '/hoy'),
  saldos: () => pedir<Saldos>('GET', '/saldos'),
  tasa: (rango: Rango) => pedir<Tasa>('GET', `/tasa?rango=${rango}`),

  pagos: () => pedir<Pago[]>('GET', '/pagos'),
  pagosSugeridos: () => pedir<PagoSugerido[]>('GET', '/pagos/sugeridos'),
  crearPago: (p: PagoNuevo) => pedir<Pago>('POST', '/pagos', p),
  editarPago: (id: string, p: PagoNuevo) => pedir<Pago>('PUT', `/pagos/${id}`, p),
  eliminarPago: (id: string) => pedir<void>('DELETE', `/pagos/${id}`),

  entradas: () => pedir<Entrada[]>('GET', '/entradas'),
  crearEntrada: (e: EntradaNueva) => pedir<Entrada>('POST', '/entradas', e),
  editarEntrada: (id: string, e: EntradaNueva) => pedir<Entrada>('PUT', `/entradas/${id}`, e),
  eliminarEntrada: (id: string) => pedir<void>('DELETE', `/entradas/${id}`),

  cobertura: (dias = 45) => pedir<Cobertura>('GET', `/cobertura?dias=${dias}`),
  simularCobertura: (m: SimularMovimiento) => pedir<Simulacion>('POST', '/cobertura/simular', m),
  conversiones: () => pedir<Conversion[]>('GET', '/conversiones'),

  reglas: () => pedir<Regla[]>('GET', '/reglas'),
  crearRegla: (r: ReglaNueva) => pedir<Regla>('POST', '/reglas', r),
  editarRegla: (id: string, r: ReglaCambio) => pedir<Regla>('PUT', `/reglas/${id}`, r),
  eliminarRegla: (id: string) => pedir<void>('DELETE', `/reglas/${id}`),
  interpretarRegla: (texto: string) => pedir<Interpretacion>('POST', '/reglas/interpretar', { texto }),
  vistaPrevia: (r: DefinicionRegla) =>
    pedir<VistaPrevia>('POST', '/reglas/vista-previa', { tipo: r.tipo, parametros: r.parametros }),

  propuestas: (abiertas = false) => pedir<Propuesta[]>('GET', `/propuestas${abiertas ? '?abiertas=true' : ''}`),
  propuesta: (id: string) => pedir<Propuesta>('GET', `/propuestas/${id}`),
  cotizar: (id: string) => pedir<Propuesta>('POST', `/propuestas/${id}/cotizar`),
  aprobar: (id: string) => pedir<Propuesta>('POST', `/propuestas/${id}/aprobar`),
  descartar: (id: string) => pedir<Propuesta>('POST', `/propuestas/${id}/descartar`),

  actividad: (limite = 50) => pedir<Evento[]>('GET', `/actividad?limite=${limite}`),
  pruebaHistorica: () => pedir<PruebaHistorica>('GET', '/prueba-historica'),
  ajustes: () => pedir<Ajustes>('GET', '/ajustes'),
  guardarAjustes: (a: Partial<Ajustes>) => pedir<Ajustes>('PUT', '/ajustes', a),

  ia: () => pedir<EstadoIA>('GET', '/ia'),
  conectarIA: (c: ConectarIA) => pedir<EstadoIA>('PUT', '/ia', c),
  desconectarIA: () => pedir<EstadoIA>('DELETE', '/ia'),
  preguntar: (pregunta: string, historial: TurnoChat[]) => pedir<RespuestaIA>('POST', '/ia/preguntar', { pregunta, historial }),
  explicacion: (id: string) => pedir<Explicacion>('GET', `/propuestas/${id}/explicacion`),
  mcp: () => pedir<ConexionMcp>('GET', '/mcp/conexion'),
  generarTokenMcp: () => pedir<ConexionMcp>('POST', '/mcp/token'),
}
