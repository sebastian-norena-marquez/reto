/**
 * API simulada en el navegador (VITE_API_SIMULADA=1). Responde con las mismas formas que el
 * backend (backend/src/kairo/interfaces/api/esquemas.py) usando los datos del brief.
 * El estado vive en memoria: recargar lo reinicia. Aquí se calcula con números para simular;
 * lo que sale son cadenas decimales sin ceros sobrantes.
 *
 * Para ver estados: ?simular=fallida | fallida-saldo | vencida | vender | aprobada | desconectado | sin-sugerencias (en la URL).
 */
import { ErrorApi, type Transporte } from '../cliente'
import type {
  AccionPropuesta, Ajustes, Cobertura, CoberturaMoneda, Conexion, CotizacionMercado, DefinicionRegla, Disparo, Entrada,
  EntradaNueva, EstadoPropuesta, Evento, Escenarios, Hoy, Interpretacion, LineaCobertura, Moneda, OperacionHistorica, Pago,
  PagoNuevo, PagoSugerido, Propuesta, PruebaHistorica, ConexionMcp, Conversion, EstadoIA, PuntoLinea, Simulacion, ProveedorIA, RespuestaIA, TurnoChat, PuntoTasa, Rango, Regla, ReglaNueva, Saldo, Saldos, Senal, Tasa, TipoRegla, VistaPrevia,
} from '../tipos'
import { I30, SERIE, ULTIMA_HORA, dec, instante, maxN, promN } from './serie'

const ahoraIso = () => new Date().toISOString()
const simular = () => new URLSearchParams(window.location.search).get('simular')

/* ---------- datos del brief ---------- */

const HOY = '2026-11-28'
const ULTIMO = SERIE[SERIE.length - 1]
const COMPRA = ULTIMO[1]
const VENTA = ULTIMO[2]
const VENTA_DIRECTO = ULTIMO[3]
const COSTO_PCT = dec(((COMPRA - VENTA) / COMPRA) * 100)
// cambian cuando se completa una conversión
let SALDO_COP = 184600000
let SALDO_USD = 12480
let consecutivo = 100
const nuevoId = () => 'a' + (++consecutivo).toString(16).padStart(11, '0')

let ajustes: Ajustes = { frecuencia_minutos: 20, reserva: '17000000', avisos: true, horizonte_dias: 15, avisos_push: true, avisos_correo: false, moneda_reporte: 'COP' }

let pagos: Pago[] = [
  { id: 'p1', nombre: 'Arriendo bodega', monto: '9800000', moneda: 'COP', fecha: '2026-12-01', repeticion: 'mensual', proximas: [] },
  { id: 'p2', nombre: 'Herrajes Dongguan', monto: '8200', moneda: 'USD', fecha: '2026-12-04', repeticion: 'no', proximas: [] },
  { id: 'p3', nombre: 'Nómina quincena', monto: '61300000', moneda: 'COP', fecha: '2026-12-15', repeticion: 'no', proximas: [] },
  { id: 'p4', nombre: 'Madera Risaralda', monto: '27450000', moneda: 'COP', fecha: '2026-12-20', repeticion: 'no', proximas: [] },
  { id: 'p5', nombre: 'Nómina y prima', monto: '118900000', moneda: 'COP', fecha: '2026-12-30', repeticion: 'no', proximas: [] },
]

let entradas: Entrada[] = [
  { id: 'e1', nombre: 'Cobro distribuidor CDMX', monto: '15000', moneda: 'USD', fecha: '2026-12-04', recibida: false },
  { id: 'e2', nombre: 'Cliente Bogotá', monto: '52000000', moneda: 'COP', fecha: '2026-12-10', recibida: false },
]

/* ---------- cobertura ---------- */

const iso = (a: number, m: number, d: number) => new Date(Date.UTC(a, m - 1, d)).toISOString().slice(0, 10)
const finDeMes = (a: number, m: number) => new Date(Date.UTC(a, m, 0)).getUTCDate()
const sumarDias = (f: string, n: number) => {
  const [a, m, d] = f.split('-').map(Number)
  return iso(a, m, d + n)
}
const corta = (f: string) => { const [, m, d] = f.split('-').map(Number); return `${d}/${m}` }

function siguiente(f: string, rep: Pago['repeticion']): string | null {
  const [a, m, d] = f.split('-').map(Number)
  if (rep === 'mensual') return iso(a, m + 1, Math.min(d, finDeMes(a, m + 1)))
  if (rep === 'quincenal') {
    const ultimo = Math.min(30, finDeMes(a, m))
    if (d < 15) return iso(a, m, 15)
    if (d < ultimo) return iso(a, m, ultimo)
    return iso(a, m + 1, 15)
  }
  return null
}

function ocurrencias(p: Pick<Pago, 'fecha' | 'repeticion'>, hasta: string): string[] {
  const fechas: string[] = []
  let f: string | null = p.fecha
  for (let i = 0; i < 40 && f && f <= hasta; i++) {
    if (f >= HOY) fechas.push(f)
    f = siguiente(f, p.repeticion)
  }
  return fechas
}

const saldoDe = (m: Moneda) => (m === 'COP' ? SALDO_COP : m === 'USD' ? SALDO_USD : 0)

/** Venta de dólares planeada después de una compra (propuesta vender_usd abierta con su compra de origen). */
interface Planeada { fecha: string; usd: number; pesos: number; nombre: string; propuesta_id: string }
function planeadas(): Planeada[] {
  return propuestas
    .filter((p) => p.operacion === 'vender_usd' && p.conversion_origen_id && p.fecha_limite && ['en_espera', 'lista', 'cotizada'].includes(p.estado))
    .map((p) => ({ fecha: p.fecha_limite!, usd: Number(p.monto), pesos: Number(p.escenarios?.recibes ?? 0), nombre: `Volver a pesos US$ ${fmt(Math.round(Number(p.monto)))}`, propuesta_id: p.id }))
}

type Borrador = { tipo: 'pago' | 'entrada'; id?: string | null; nombre: string; monto: string; moneda: Moneda; fecha: string; repeticion?: Pago['repeticion'] }
const ORDEN = { pago: 0, volver_a_pesos: 1, entrada: 2 } as const

/**
 * Como el dominio: por moneda, saldo confirmado (solo Belo) y esperado (más entradas y volver a pesos).
 * Cubierto: alcanza el confirmado; depende: solo el esperado; en riesgo: ni eso (faltante con tope el pago).
 */
function cobertura(dias = 45, borrador?: Borrador): Cobertura {
  const hasta = sumarDias(HOY, dias)
  const ps: Pago[] = borrador?.tipo === 'pago'
    ? [...pagos.filter((p) => p.id !== borrador.id), { id: borrador.id ?? '__borrador__', nombre: borrador.nombre, monto: borrador.monto, moneda: borrador.moneda, fecha: borrador.fecha, repeticion: borrador.repeticion ?? 'no', proximas: [] }]
    : pagos
  const es: Entrada[] = borrador?.tipo === 'entrada'
    ? [...entradas.filter((e) => e.id !== borrador.id), { id: borrador.id ?? '__borrador__', nombre: borrador.nombre, monto: borrador.monto, moneda: borrador.moneda, fecha: borrador.fecha, recibida: false }]
    : entradas
  const plan = planeadas()
  const monedas: CoberturaMoneda[] = (['COP', 'USD', 'MXN'] as Moneda[]).map((moneda) => {
    const base = { saldo_despues: '0', cubierto: true, estado: null, depende_de: null, faltante: null } as const
    const lineas: LineaCobertura[] = []
    ps.filter((p) => p.moneda === moneda).forEach((p) =>
      ocurrencias(p, hasta).forEach((f) => lineas.push({ ...base, fecha: f, tipo: 'pago', nombre: p.nombre, monto: p.monto, referencia_id: p.id, se_repite: p.repeticion })))
    es.filter((e) => e.moneda === moneda && !e.recibida && e.fecha >= HOY && e.fecha <= hasta).forEach((e) =>
      lineas.push({ ...base, fecha: e.fecha, tipo: 'entrada', nombre: e.nombre, monto: e.monto, referencia_id: e.id, se_repite: 'no' }))
    let planeado = 0
    plan.forEach((v) => {
      if (moneda === 'COP') { lineas.push({ ...base, fecha: v.fecha, tipo: 'volver_a_pesos', nombre: v.nombre, monto: dec(v.pesos, 0), referencia_id: v.propuesta_id, se_repite: 'no' }); planeado += v.pesos }
      if (moneda === 'USD') { lineas.push({ ...base, fecha: v.fecha, tipo: 'volver_a_pesos', nombre: v.nombre, monto: dec(v.usd), referencia_id: v.propuesta_id, se_repite: 'no' }); planeado -= v.usd }
    })
    lineas.sort((a, b) => a.fecha.localeCompare(b.fecha) || ORDEN[a.tipo] - ORDEN[b.tipo])
    let confirmado = saldoDe(moneda), esperado = confirmado
    let pag = 0, ent = 0
    let ultima: string | null = null
    let faltante: string | null = null
    lineas.forEach((l) => {
      const m = Number(l.monto)
      if (l.tipo === 'entrada') { esperado += m; ent += m; ultima = `cobro del ${corta(l.fecha)}` }
      else if (l.tipo === 'volver_a_pesos') {
        if (moneda === 'COP') { esperado += m; ultima = `volver a pesos el ${corta(l.fecha)}` } else { esperado -= m; confirmado -= m }
      } else {
        confirmado -= m; esperado -= m; pag += m
        if (confirmado >= 0) l.estado = 'cubierto'
        else if (esperado >= 0) { l.estado = 'depende'; l.depende_de = ultima }
        else { l.estado = 'en_riesgo'; l.faltante = dec(Math.min(m, -esperado)) }
      }
      l.saldo_despues = dec(esperado)
      l.cubierto = l.tipo !== 'pago' || esperado >= 0
      if (!l.cubierto && !faltante) faltante = l.fecha
    })
    return {
      moneda, saldo: dec(saldoDe(moneda)), entradas: dec(ent), pagos: dec(pag), neto: dec(saldoDe(moneda) + ent - pag + planeado),
      cubierta: faltante === null, primer_faltante: faltante, lineas, planeado: dec(planeado),
    }
  })
  // cubierto hasta: último pago no recurrente cubierto (o que depende) antes del primero en riesgo
  const pagosOrd = monedas.flatMap((m) => m.lineas).filter((l) => l.tipo === 'pago').sort((a, b) => a.fecha.localeCompare(b.fecha))
  const iRiesgo = pagosOrd.findIndex((l) => l.estado === 'en_riesgo')
  const antes = iRiesgo < 0 ? pagosOrd : pagosOrd.slice(0, iRiesgo)
  const unicos = antes.filter((l) => l.se_repite === 'no')
  const cubiertoHasta = (unicos.length ? unicos : antes).at(-1)?.fecha ?? null
  const limite30 = sumarDias(HOY, 30)
  const pagosPesos = ps.filter((p) => p.moneda === 'COP').flatMap((p) => ocurrencias(p, limite30).map(() => Number(p.monto))).reduce((a, b) => a + b, 0)
  const valor = SALDO_COP - pagosPesos - Number(ajustes.reserva)
  return {
    desde: HOY, hasta, cubierta: monedas.every((m) => m.cubierta), monedas, cubierto_hasta: cubiertoHasta,
    excedente: {
      saldo_pesos: dec(SALDO_COP), pagos_pesos: dec(pagosPesos), reserva: ajustes.reserva, dias: 30,
      valor: dec(valor), convertible: dec(Math.max(0, valor)),
    },
  }
}

const GRAVEDAD = { cubierto: 0, depende: 1, en_riesgo: 2 } as const

/** Recalcula con el borrador sin guardar nada: lo libre, el peor estado del pago o los pagos que rescata la entrada. */
function simularCobertura(b: Borrador & { dias?: number }): Simulacion {
  validar(b)
  const antes = cobertura(b.dias ?? 45)
  const despues = cobertura(b.dias ?? 45, { ...b, monto: dec(Number(b.monto)) })
  const id = b.id ?? '__borrador__'
  let peor: LineaCobertura | null = null
  if (b.tipo === 'pago') {
    despues.monedas.flatMap((m) => m.lineas).filter((l) => l.tipo === 'pago' && l.referencia_id === id && l.estado)
      .forEach((l) => { if (!peor || GRAVEDAD[l.estado!] > GRAVEDAD[peor.estado!]) peor = l })
  }
  const riesgoAntes = new Set(antes.monedas.flatMap((m) => m.lineas).filter((l) => l.estado === 'en_riesgo').map((l) => `${l.referencia_id}|${l.fecha}`))
  const rescata = b.tipo === 'entrada'
    ? despues.monedas.flatMap((m) => m.lineas.filter((l) => l.tipo === 'pago' && l.estado !== 'en_riesgo' && riesgoAntes.has(`${l.referencia_id}|${l.fecha}`)).map((l) => ({ nombre: l.nombre, fecha: l.fecha, moneda: m.moneda })))
    : []
  const p = peor as LineaCobertura | null
  return {
    libre: despues.excedente.valor, libre_antes: antes.excedente.valor,
    estado: p?.estado ?? null, depende_de: p?.depende_de ?? null, faltante: p?.faltante ?? null, rescata, cobertura: despues,
  }
}

function conProximas(p: Pago): Pago {
  const lineas = cobertura(366).monedas.flatMap((m) => m.lineas).filter((l) => l.tipo === 'pago' && l.referencia_id === p.id)
  return { ...p, proximas: lineas.slice(0, 6).map((l) => ({ fecha: l.fecha, cubierto: l.cubierto, estado: l.estado, depende_de: l.depende_de })) }
}

/* ---------- reglas ---------- */

interface Prueba { veces: number; pts: number[]; linea: ((i: number) => number) | null }

const num = (v: unknown) => Number(v)

function probar(d: DefinicionRegla): Prueba | null {
  let cond: (i: number) => boolean
  let linea: ((i: number) => number) | null = null
  switch (d.tipo) {
    case 'comprar_bajo_promedio':
    case 'vender_sobre_promedio': {
      const abajo = d.tipo === 'comprar_bajo_promedio'
      const f = abajo ? 1 - num(d.parametros.pct) / 100 : 1 + num(d.parametros.pct) / 100
      const dias = d.parametros.dias
      const l = (i: number) => promN(i, dias) * f
      linea = l
      cond = (i) => (abajo ? SERIE[i][1] < l(i) : SERIE[i][1] > l(i))
      break
    }
    case 'umbral': {
      const nivel = num(d.parametros.tasa)
      const baja = d.parametros.direccion === 'baja'
      linea = () => nivel
      cond = (i) => (baja ? SERIE[i][1] < nivel : SERIE[i][1] > nivel)
      break
    }
    case 'movimiento_diario': {
      const pct = num(d.parametros.pct) / 100
      cond = (i) => Math.abs(SERIE[i][1] / SERIE[i - 12][1] - 1) > pct
      break
    }
    case 'perdida_maxima': {
      const f = 1 - num(d.parametros.pct) / 100
      const l = (i: number) => maxN(i, 84) * f
      linea = l
      cond = (i) => SERIE[i][1] < l(i)
      break
    }
    default:
      return null
  }
  let veces = 0
  let prev = false
  const pts: number[] = []
  for (let i = I30; i < SERIE.length; i++) {
    const v = cond(i)
    if (v && !prev) { veces++; pts.push(i) }
    prev = v
  }
  return { veces, pts, linea }
}

const fmtN = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 })
const fmt = (v: number) => fmtN.format(v)
const FRACCIONES = { '1/2': 'la mitad', '1/3': 'un tercio', '1/4': 'un cuarto' } as const

function frase(d: DefinicionRegla): string {
  switch (d.tipo) {
    case 'comprar_bajo_promedio': return `Comprar dólares si están ${fmt(num(d.parametros.pct))} % por debajo del promedio de ${d.parametros.dias} días`
    case 'vender_sobre_promedio': return `Vender dólares si están ${fmt(num(d.parametros.pct))} % por encima del promedio de ${d.parametros.dias} días`
    case 'umbral': {
      const verbo = d.parametros.direccion === 'baja' ? 'baja de' : 'sube de'
      return d.parametros.accion === 'proponer'
        ? `Proponerme ${d.parametros.direccion === 'baja' ? 'comprar' : 'vender'} dólares si el dólar ${verbo} ${fmt(num(d.parametros.tasa))}`
        : `Avisarme si el dólar ${verbo} ${fmt(num(d.parametros.tasa))}`
    }
    case 'movimiento_diario': return `Avisarme si el dólar se mueve más de ${fmt(num(d.parametros.pct))} % en un día`
    case 'perdida_maxima': return `Avisarme si compré dólares y caen ${fmt(num(d.parametros.pct))} %`
    case 'proteger_pagos': return `No tocar los pagos de los próximos ${d.parametros.dias} días y dejar $${fmt(num(d.parametros.reserva))} de reserva`
    case 'por_partes': return `Convertir máximo ${FRACCIONES[d.parametros.fraccion]} del excedente por vez`
    case 'ganancia_sobre_costo': return 'Solo sugerir si la ganancia supera el costo de ida y vuelta'
  }
}

function permiteHoy(d: DefinicionRegla): string | null {
  const e = cobertura().excedente
  if (d.tipo === 'proteger_pagos') return `Hoy deja libres $${fmt(Number(e.saldo_pesos) - Number(e.pagos_pesos) - num(d.parametros.reserva))} para convertir.`
  if (d.tipo === 'por_partes') {
    const den = Number(d.parametros.fraccion.split('/')[1])
    return `Hoy permite hasta ≈ $${fmt(Math.round(Number(e.valor) / den / 1e6) * 1e6)} por vez.`
  }
  if (d.tipo === 'ganancia_sobre_costo') return `Hoy frena lo que no supere el costo de ida y vuelta, ${fmt(Number(COSTO_PCT))} %.`
  return null
}

const ES_SENAL = new Set<TipoRegla>(['comprar_bajo_promedio', 'vender_sobre_promedio', 'umbral', 'movimiento_diario', 'perdida_maxima'])

function normalizar(d: DefinicionRegla): DefinicionRegla {
  const p = { ...(d.parametros as Record<string, unknown>) }
  for (const k of ['pct', 'tasa', 'reserva']) if (k in p) p[k] = dec(Number(p[k]))
  if (d.tipo === 'umbral' && !p.accion) p.accion = 'avisar'
  return { tipo: d.tipo, parametros: p } as DefinicionRegla
}

function salidaRegla(d: DefinicionRegla, id: string | null, activa: boolean): Regla {
  const n = normalizar(d)
  return {
    ...n, id, activa, frase: frase(n), es_senal: ES_SENAL.has(n.tipo),
    veces_30d: id ? (probar(n)?.veces ?? null) : null,
    permite_hoy: permiteHoy(n),
  }
}

let reglas: { id: string; activa: boolean; d: DefinicionRegla }[] = ([
  { tipo: 'proteger_pagos', parametros: { dias: 30, reserva: '17000000' } },
  { tipo: 'comprar_bajo_promedio', parametros: { pct: '2', dias: 7 } },
  { tipo: 'vender_sobre_promedio', parametros: { pct: '2', dias: 7 } },
  { tipo: 'ganancia_sobre_costo', parametros: {} },
  { tipo: 'por_partes', parametros: { fraccion: '1/3' } },
  { tipo: 'perdida_maxima', parametros: { pct: '3' } },
] as DefinicionRegla[]).map((d, i) => ({ id: `r${i + 1}`, activa: true, d }))

const listarReglas = () => reglas.map((r) => salidaRegla(r.d, r.id, r.activa))

function disparo(i: number, pr: Prueba, reglaId: string | null): Disparo {
  return { regla_id: reglaId, instante: instante(SERIE[i][0]), precio: dec(SERIE[i][1]), linea: pr.linea ? dec(pr.linea(i)) : null }
}

function vistaPrevia(d: DefinicionRegla): VistaPrevia {
  const n = normalizar(d)
  const pr = probar(n)
  return {
    regla: salidaRegla(n, null, true),
    veces: pr ? pr.veces : null,
    dias: 30,
    disparos: pr ? pr.pts.map((i) => disparo(i, pr, null)) : [],
    linea_actual: pr?.linea ? dec(pr.linea(SERIE.length - 1)) : null,
    permite_hoy: pr ? null : permiteHoy(n),
    serie: SERIE.slice(I30).map((_, k) => punto(I30 + k)),
    linea_umbral: SERIE.slice(I30).map((_, k) => ({ instante: instante(SERIE[I30 + k][0]), valor: pr?.linea ? dec(pr.linea(I30 + k)) : null })),
  }
}

const TODOS: TipoRegla[] = ['comprar_bajo_promedio', 'vender_sobre_promedio', 'movimiento_diario', 'proteger_pagos', 'perdida_maxima', 'por_partes']

function interpretar(texto: string): Interpretacion {
  const s = ' ' + texto.toLowerCase().replace(/(\d)\.(\d{3})/g, '$1$2').replace(/(\d),(\d)/g, '$1.$2') + ' '
  const pm = s.match(/(\d+(?:\.\d+)?)\s*(?:%|por ?ciento)/)
  const pct = pm ? dec(Math.min(10, Math.max(0.5, Math.round(+pm[1] * 2) / 2)), 1) : null
  const dm = s.match(/promedio de (?:los )?(?:[uú]ltimos )?(\d+)\s*d[ií]as/)
  const dias = dm ? [3, 7, 14].reduce((a, b) => (Math.abs(b - +dm[1]) < Math.abs(a - +dm[1]) ? b : a)) : 7
  const vende = /(sub|encima|vend|sobre)/.test(s)
  const compra = /(baj|debajo|compr)/.test(s)
  const ok = (d: DefinicionRegla): Interpretacion => {
    const regla = salidaRegla(d, null, true)
    return { entendida: true, regla, tipos_sugeridos: [], explicacion: `Entendí: ${regla.frase}.`, fuente: iaConectada() ? 'ia' : 'patrones' }
  }
  const promedio = (p: string) => ok(vende && !compra
    ? { tipo: 'vender_sobre_promedio', parametros: { pct: p, dias } }
    : { tipo: 'comprar_bajo_promedio', parametros: { pct: p, dias } })
  const acota = (n: string) => String(Math.min(4500, Math.max(3000, +n)))
  const accion = /(prop[oó]n|sugi[eé]r)/.test(s) ? 'proponer' : 'avisar'
  let m: RegExpMatchArray | null
  if (!pm) {
    if ((m = s.match(/(?:baja|baje|bajar|cae|caiga|debajo)\s+(?:de\s+|a\s+)?\$?\s?(\d{4})/)))
      return ok({ tipo: 'umbral', parametros: { direccion: 'baja', tasa: acota(m[1]), accion } })
    if ((m = s.match(/(?:sube|suba|subir|pasa|pase|supera|encima)\s+(?:de\s+|a\s+)?\$?\s?(\d{4})/)))
      return ok({ tipo: 'umbral', parametros: { direccion: 'sube', tasa: acota(m[1]), accion } })
  }
  if (pct !== null) {
    if (/promedio/.test(s)) return promedio(pct)
    if (/(un d[ií]a|el d[ií]a|diario|al d[ií]a)/.test(s)) return ok({ tipo: 'movimiento_diario', parametros: { pct } })
    if (/(pierd|caen|cae |p[eé]rdida)/.test(s)) return ok({ tipo: 'perdida_maxima', parametros: { pct } })
    if (compra || vende) return promedio(pct)
  }
  if (dm) return promedio('2')
  if (/(reserva|pagos)/.test(s)) {
    m = s.match(/(\d{1,2})\s*(?:millones|m\b)/)
    return ok({ tipo: 'proteger_pagos', parametros: { dias: 30, reserva: m ? String(+m[1] * 1e6) : '17000000' } })
  }
  if (/(tercio|cuarto|mitad|por partes)/.test(s))
    return ok({ tipo: 'por_partes', parametros: { fraccion: /cuarto/.test(s) ? '1/4' : /mitad/.test(s) ? '1/2' : '1/3' } })
  return { entendida: false, regla: null, tipos_sugeridos: TODOS, explicacion: 'No entendí la regla. Elige un tipo y la ajustamos.', fuente: iaConectada() ? 'ia' : 'patrones' }
}

/* ---------- tasa ---------- */

function punto(i: number): PuntoTasa {
  const f = SERIE[i]
  return { instante: instante(f[0]), compra: dec(f[1]), venta: dec(f[2]), venta_directo: dec(f[3]) }
}

/** Línea de las reglas activas de un lado (compra o venta), punto a punto; null si no hay regla de ese lado. */
function umbralMovil(idx: number[], lado: 'compra' | 'venta'): PuntoLinea[] | null {
  const r = reglas.find((x) => x.activa && (lado === 'compra'
    ? x.d.tipo === 'comprar_bajo_promedio' || (x.d.tipo === 'umbral' && x.d.parametros.direccion === 'baja')
    : x.d.tipo === 'vender_sobre_promedio' || (x.d.tipo === 'umbral' && x.d.parametros.direccion === 'sube')))
  const pr = r ? probar(r.d) : null
  if (!pr?.linea) return null
  return idx.map((i) => ({ instante: instante(SERIE[i][0]), valor: dec(pr.linea!(i)) }))
}

const cotizacionMercado = (): CotizacionMercado => ({
  instante: instante(ULTIMA_HORA), compra: dec(COMPRA), venta: dec(VENTA), venta_directo: dec(VENTA_DIRECTO), costo_ida_vuelta_pct: COSTO_PCT,
})

function senal(): Senal | null {
  const r = reglas.find((x) => x.activa && x.d.tipo === 'comprar_bajo_promedio')
  if (!r || r.d.tipo !== 'comprar_bajo_promedio') return null
  const ref = promN(SERIE.length - 1, r.d.parametros.dias)
  const linea = ref * (1 - num(r.d.parametros.pct) / 100)
  return {
    regla_id: r.id, tipo: r.d.tipo, frase: frase(r.d), pct: r.d.parametros.pct, cumple: COMPRA < linea,
    linea: dec(linea), referencia: dec(ref), brecha_pct: dec(((ref - COMPRA) / ref) * 100), faltan: dec(COMPRA - linea),
  }
}

function tasa(rango: Rango): Tasa {
  const horas = rango === '24h' ? 24 : rango === '7d' ? 168 : 720
  const idx = SERIE.map((_, i) => i).filter((i) => SERIE[i][0] >= ULTIMA_HORA - horas)
  const dentro = new Set(idx)
  const pico = idx.reduce((a, b) => (SERIE[b][1] > SERIE[a][1] ? b : a))
  const minimo = idx.reduce((a, b) => (SERIE[b][1] < SERIE[a][1] ? b : a))
  const disparos: Disparo[] = []
  reglas.filter((r) => r.activa).forEach((r) => {
    const pr = probar(r.d)
    pr?.pts.filter((i) => dentro.has(i)).forEach((i) => disparos.push(disparo(i, pr, r.id)))
  })
  return {
    rango,
    actual: cotizacionMercado(),
    promedio: dec(promN(SERIE.length - 1, 7)),
    dias_promedio: 7,
    pico: punto(pico),
    minimo: punto(minimo),
    regla_activa: senal(),
    vias_venta: [{ via: 'proveedor', tasa: dec(VENTA) }, { via: 'directo', tasa: dec(VENTA_DIRECTO) }],
    disparos,
    serie: idx.map(punto),
    promedio_movil: idx.map((i) => ({ instante: instante(SERIE[i][0]), valor: dec(promN(i, 7)) })),
    umbral_compra_movil: umbralMovil(idx, 'compra'),
    umbral_venta_movil: umbralMovil(idx, 'venta'),
  }
}

/* ---------- propuestas ---------- */

function escenarios(operacion: Propuesta['operacion'], monto: number, precioVenta = 3594.2, costoPesos?: number): Escenarios {
  if (operacion === 'comprar_usd') {
    const recibes = Math.floor((monto / COMPRA) * 100) / 100
    const esc = (nombre: 'sube' | 'igual' | 'baja', t: number) => {
      const vuelves = Math.round(recibes * t)
      return { nombre, tasa: dec(t), vuelves: dec(vuelves, 0), diferencia: dec(vuelves - monto, 0) }
    }
    const igual = esc('igual', VENTA)
    return {
      precio: dec(COMPRA), recibes: dec(recibes), moneda_recibes: 'USD',
      sube: esc('sube', 3650), igual, baja: esc('baja', 3350),
      costo_ida_vuelta: dec(-Number(igual.diferencia), 0), costo_ida_vuelta_pct: COSTO_PCT,
      rendimiento_perdido: '39982', dias: 15, aviso_en: '3334',
    }
  }
  // vender: monto en USD; la diferencia se mide contra lo que costaron (compra a 3.519,54)
  const costo = Math.round(costoPesos ?? monto * COMPRA)
  const esc = (nombre: 'sube' | 'igual' | 'baja', t: number) => {
    const vuelves = Math.round(monto * t)
    return { nombre, tasa: dec(t), vuelves: dec(vuelves, 0), diferencia: dec(vuelves - costo, 0) }
  }
  const igual = esc('igual', precioVenta)
  return {
    precio: dec(precioVenta), recibes: igual.vuelves, moneda_recibes: 'COP',
    sube: esc('sube', precioVenta === 3594.2 ? 3680 : precioVenta + 120), igual, baja: esc('baja', precioVenta === 3594.2 ? 3480 : precioVenta - 120),
    costo_ida_vuelta: dec(costo, 0), costo_ida_vuelta_pct: COSTO_PCT,
    rendimiento_perdido: '0', dias: 0, aviso_en: null,
  }
}

const ACCIONES: Record<EstadoPropuesta, AccionPropuesta[]> = {
  en_espera: ['cotizar', 'descartar'],
  lista: ['cotizar', 'descartar'],
  cotizada: ['cotizar', 'aprobar', 'descartar'],
  esperando_codigo: ['descartar'],
  completada: [],
  fallida: ['cotizar', 'descartar'],
  vencida: ['cotizar', 'descartar'],
  descartada: [],
}

type CotizacionInterna = Omit<NonNullable<Propuesta['cotizacion']>, 'segundos_restantes'>
interface PropuestaInterna extends Omit<Propuesta, 'acciones' | 'cotizacion' | 'resultado_vs_costo'> { cotizacion: CotizacionInterna | null }
const SIN_VENTA = { fecha_limite: null, pago_objetivo: null, conversion_origen_id: null, costo_original_pesos: null } as const

let propuestas: PropuestaInterna[] = [
  simular() === 'vender'
    ? {
        id: 'pr2', operacion: 'vender_usd', estado: 'lista', monto: '6534.94', moneda: 'USD', moneda_destino: 'COP',
        motivo: 'El dólar está 2,1 % sobre el promedio de 7 días.', reglas: ['r3'],
        creada: '2026-11-28T08:00:00-05:00', actualizada: null, escenarios: escenarios('vender_usd', 6534.94),
        cotizacion: null, id_transaccion: null, detalle: null, motivo_falla: null,
        fecha_limite: '2026-12-26', pago_objetivo: { pago_id: 'p5', nombre: 'Nómina y prima', fecha: '2026-12-30' },
        conversion_origen_id: null, costo_original_pesos: '23000000',
      }
    : simular() === 'aprobada'
    ? {
        id: 'pr1', operacion: 'comprar_usd', estado: 'completada', monto: '23000000', moneda: 'COP', moneda_destino: 'USD',
        motivo: 'El dólar está 1,44 % bajo el promedio de 7 días; tu regla compra al 2 %.', reglas: ['r2', 'r5'],
        creada: '2026-11-28T08:00:00-05:00', actualizada: ahoraIso(), escenarios: escenarios('comprar_usd', 23000000),
        cotizacion: {
          id_transaccion: 'sim-aprobada', precio: dec(COMPRA), monto_origen: '23000000', moneda_origen: 'COP',
          monto_destino: escenarios('comprar_usd', 23000000).recibes, moneda_destino: 'USD', vence: ahoraIso(),
        },
        id_transaccion: 'sim-aprobada', detalle: null, motivo_falla: null, ...SIN_VENTA,
      }
    : {
        id: 'pr1', operacion: 'comprar_usd', estado: 'en_espera', monto: '23000000', moneda: 'COP', moneda_destino: 'USD',
        motivo: 'El dólar está 1,44 % bajo el promedio de 7 días; tu regla compra al 2 %.', reglas: ['r2', 'r5'],
        creada: '2026-11-28T08:00:00-05:00', actualizada: null, escenarios: escenarios('comprar_usd', 23000000),
        cotizacion: null, id_transaccion: null, detalle: null, motivo_falla: null, ...SIN_VENTA,
      },
]

function actualizar(p: PropuestaInterna, cambios: Partial<PropuestaInterna>): PropuestaInterna {
  const n = { ...p, ...cambios, actualizada: ahoraIso() }
  propuestas = propuestas.map((x) => (x.id === p.id ? n : x))
  return n
}

function salidaPropuesta(p: PropuestaInterna): Propuesta {
  // cotizada → lista cuando vence la cotización
  if (p.estado === 'cotizada' && p.cotizacion && Date.parse(p.cotizacion.vence) <= Date.now()) {
    p = actualizar(p, { estado: 'lista', cotizacion: null })
  }
  const c = p.cotizacion
  const recibes = c?.monto_destino ?? p.escenarios?.recibes
  return {
    ...p,
    resultado_vs_costo: p.operacion === 'vender_usd' && p.costo_original_pesos && recibes ? dec(Number(recibes) - Number(p.costo_original_pesos), 0) : null,
    cotizacion: c ? { ...c, segundos_restantes: Math.max(0, Math.round((Date.parse(c.vence) - Date.now()) / 1000)) } : null,
    acciones: ACCIONES[p.estado],
  }
}

function buscar(id: string): PropuestaInterna {
  const p = propuestas.find((x) => x.id === id)
  if (!p) throw new ErrorApi(404, { mensaje: 'No encontramos esa propuesta.', se_movio_plata: false, accion: 'Vuelve a Hoy.' })
  return p
}

let conversiones: Conversion[] = [
  { id_transaccion: 'h-venta', propuesta_id: 'h2', operacion: 'vender_usd', precio: '3565.64', monto_origen: '4300', moneda_origen: 'USD', monto_destino: '15332252', moneda_destino: 'COP', instante: '2026-11-17T10:12:00-05:00', conversion_origen_id: 'h-compra', cerrada_por_id: null, costo_original_pesos: '14890556', resultado_pesos: '441696' },
  { id_transaccion: 'h-compra', propuesta_id: 'h1', operacion: 'comprar_usd', precio: '3462.92', monto_origen: '14890556', moneda_origen: 'COP', monto_destino: '4300', moneda_destino: 'USD', instante: '2026-11-08T12:30:00-05:00', conversion_origen_id: null, cerrada_por_id: 'h-venta', costo_original_pesos: null, resultado_pesos: '441696' },
]

let eventos: Evento[] = [
  { id: 'ev1', tipo: 'propuesta', titulo: 'Propuesta: convertir $23.000.000', detalle: 'dólar 1,44 % bajo el promedio', instante: '2026-11-28T10:00:00-05:00', propuesta_id: 'pr1', datos: { estado: 'en_espera' } },
  { id: 'ev2', tipo: 'entrada_detectada', titulo: 'Llegó Muebles Andinos', detalle: 'detectada en Belo', instante: '2026-11-28T08:40:00-05:00', propuesta_id: null, datos: { monto: '8400000', moneda: 'COP' } },
  { id: 'ev3', tipo: 'aviso', titulo: 'Herrajes del 4/12, cubierto', detalle: 'con tus dólares', instante: '2026-11-27T16:15:00-05:00', propuesta_id: null, datos: {} },
  { id: 'ev4', tipo: 'aviso', titulo: 'Dólar en 3.612, pico del mes', detalle: 'ninguna regla se activó', instante: '2026-11-25T10:00:00-05:00', propuesta_id: null, datos: {} },
  { id: 'ev5', tipo: 'entrada_detectada', titulo: 'Llegó distribuidor CDMX', detalle: 'detectada en Belo', instante: '2026-11-20T11:30:00-05:00', propuesta_id: null, datos: { monto: '3000', moneda: 'USD' } },
  { id: 'ev6', tipo: 'conversion', titulo: 'Vendiste US$ 4.300', detalle: 'a 3.565,64', instante: '2026-11-17T10:12:00-05:00', propuesta_id: 'h2', datos: { monto: '15332252', moneda: 'COP' } },
  { id: 'ev7', tipo: 'propuesta', titulo: 'Propuesta: vender dólares', detalle: '2 % sobre el promedio', instante: '2026-11-16T08:00:00-05:00', propuesta_id: null, datos: {} },
  { id: 'ev8', tipo: 'conversion', titulo: 'Compraste US$ 4.300', detalle: 'a 3.462,92', instante: '2026-11-08T12:30:00-05:00', propuesta_id: 'h1', datos: { monto: '4300', moneda: 'USD' } },
  { id: 'ev9', tipo: 'propuesta', titulo: 'Propuesta: comprar dólares', detalle: '2 % bajo el promedio', instante: '2026-11-08T12:00:00-05:00', propuesta_id: null, datos: {} },
]

function evento(e: Pick<Evento, 'tipo' | 'titulo' | 'detalle' | 'propuesta_id'> & { datos?: Evento['datos'] }) {
  eventos = [{ id: nuevoId(), instante: ahoraIso(), datos: {}, ...e }, ...eventos]
}

function cotizar(id: string): Propuesta {
  const p = buscar(id)
  if (!['en_espera', 'lista', 'cotizada', 'vencida', 'fallida'].includes(p.estado))
    throw new ErrorApi(409, { mensaje: 'Esta propuesta ya no se puede cotizar.', se_movio_plata: false, accion: null })
  const esc = p.escenarios!
  return salidaPropuesta(actualizar(p, {
    estado: 'cotizada',
    detalle: null,
    cotizacion: {
      id_transaccion: crypto.randomUUID(), precio: esc.precio, monto_origen: p.monto, moneda_origen: p.moneda,
      monto_destino: esc.recibes, moneda_destino: p.moneda_destino, vence: new Date(Date.now() + 60_000).toISOString(),
    },
  }))
}

function aprobar(id: string): Propuesta {
  const p = buscar(id)
  if (p.estado !== 'cotizada' || !p.cotizacion)
    throw new ErrorApi(409, { mensaje: 'La cotización ya no está vigente.', se_movio_plata: false, accion: 'Pide un precio nuevo y vuelve a deslizar.' })
  if (Date.parse(p.cotizacion.vence) <= Date.now())
    throw new ErrorApi(409, { mensaje: 'La cotización venció.', se_movio_plata: false, accion: 'Pide un precio nuevo y vuelve a deslizar.' })
  const modo = simular()
  const c = p.cotizacion
  if (modo === 'fallida')
    return salidaPropuesta(actualizar(p, { estado: 'fallida', detalle: 'Belo no pudo completar la conversión.', motivo_falla: 'belo', id_transaccion: c.id_transaccion }))
  if (modo === 'fallida-saldo')
    return salidaPropuesta(actualizar(p, { estado: 'fallida', detalle: 'Cuando ibas a confirmar ya no alcanzaba el saldo. No se movió plata.', motivo_falla: 'saldo', id_transaccion: c.id_transaccion }))
  // El código se pone en la app de Belo; aquí llega a los 25 s (o vence a los 8 con ?simular=vencida).
  setTimeout(() => {
    const actual = propuestas.find((x) => x.id === id)
    if (actual?.estado !== 'esperando_codigo') return
    if (modo === 'vencida') {
      actualizar(actual, { estado: 'vencida', detalle: 'No llegó tu código antes de que venciera el precio.' })
      return
    }
    actualizar(actual, { estado: 'completada' })
    completar(actual, c)
    evento({ tipo: 'conversion', titulo: actual.operacion === 'comprar_usd' ? 'Convertiste a dólares' : 'Volviste a pesos', detalle: null, propuesta_id: id, datos: { monto: c.monto_destino, moneda: c.moneda_destino } })
  }, modo === 'vencida' ? 8_000 : 25_000)
  evento({ tipo: 'propuesta', titulo: 'Aprobaste la conversión', detalle: 'Falta tu código en Belo', propuesta_id: id })
  return salidaPropuesta(actualizar(p, { estado: 'esperando_codigo', id_transaccion: c.id_transaccion }))
}

/** Al completarse: cambian los saldos, queda la conversión y, si fue una compra, se planea volver a pesos. */
function completar(p: PropuestaInterna, c: CotizacionInterna) {
  aplicarConversion(p.operacion, Number(c.monto_origen), Number(c.monto_destino))
  const origen = p.conversion_origen_id ? conversiones.find((x) => x.id_transaccion === p.conversion_origen_id) : null
  const resultado = p.operacion === 'vender_usd' && p.costo_original_pesos ? Number(c.monto_destino) - Number(p.costo_original_pesos) : null
  conversiones = [{
    id_transaccion: c.id_transaccion, propuesta_id: p.id, operacion: p.operacion, precio: c.precio, monto_origen: c.monto_origen,
    moneda_origen: c.moneda_origen, monto_destino: c.monto_destino, moneda_destino: c.moneda_destino, instante: ahoraIso(),
    conversion_origen_id: p.conversion_origen_id, cerrada_por_id: null, costo_original_pesos: p.costo_original_pesos,
    resultado_pesos: resultado === null ? null : dec(resultado, 0),
  }, ...conversiones.map((x) => (x === origen ? { ...x, cerrada_por_id: c.id_transaccion, resultado_pesos: resultado === null ? null : dec(resultado, 0) } : x))]
  if (p.operacion === 'comprar_usd') planearVuelta(c.id_transaccion, Number(c.monto_destino), Number(c.monto_origen))
}

/** Venta en espera con los dólares comprados, 4 días antes del primer pago en pesos que Belo ya no cubre. */
function planearVuelta(origen: string, usd: number, costo: number) {
  const objetivo = cobertura(45).monedas.find((m) => m.moneda === 'COP')!.lineas.find((l) => l.tipo === 'pago' && l.estado !== 'cubierto')
  const limite = objetivo ? sumarDias(objetivo.fecha, -4) : sumarDias(HOY, 30)
  const fecha = limite < HOY ? HOY : limite
  const esc = escenarios('vender_usd', usd, VENTA, costo)
  propuestas = [...propuestas, {
    id: nuevoId(), operacion: 'vender_usd', estado: 'en_espera', monto: dec(usd), moneda: 'USD', moneda_destino: 'COP',
    motivo: objetivo ? `Para ${objetivo.nombre.toLowerCase()} del ${corta(objetivo.fecha)}.` : 'Para tus pagos en pesos.', reglas: [],
    creada: ahoraIso(), actualizada: null, escenarios: esc, cotizacion: null, id_transaccion: null, detalle: null, motivo_falla: null,
    fecha_limite: fecha, pago_objetivo: objetivo ? { pago_id: objetivo.referencia_id, nombre: objetivo.nombre, fecha: objetivo.fecha } : null,
    conversion_origen_id: origen, costo_original_pesos: dec(costo, 0),
  }]
}

/** Como Belo: al completarse, los saldos cambian. */
function aplicarConversion(operacion: Propuesta['operacion'], origen: number, destino: number) {
  if (operacion === 'comprar_usd') { SALDO_COP -= origen; SALDO_USD += destino } else { SALDO_USD -= origen; SALDO_COP += destino }
}
if (simular() === 'aprobada') completar(propuestas[0], propuestas[0].cotizacion!)

function descartar(id: string): Propuesta {
  const p = buscar(id)
  if (p.estado === 'completada' || p.estado === 'descartada')
    throw new ErrorApi(409, { mensaje: 'Esta propuesta ya no se puede descartar.', se_movio_plata: p.estado === 'completada', accion: null })
  return salidaPropuesta(actualizar(p, { estado: 'descartada', cotizacion: null }))
}

/* ---------- vistas compuestas ---------- */

const saldos = (): Saldo[] => [
  { moneda: 'COP', codigo_belo: 'COLt', disponible: dec(SALDO_COP), rendimiento_anual: '14.23', ganado_mes: '0', valor_pesos: dec(SALDO_COP) },
  { moneda: 'USD', codigo_belo: 'USDT', disponible: dec(SALDO_USD), rendimiento_anual: '10', ganado_mes: '0', valor_pesos: dec(Math.round(SALDO_USD * COMPRA), 0) },
  { moneda: 'MXN', codigo_belo: 'MEXt', disponible: '0', rendimiento_anual: '4.5', ganado_mes: '0', valor_pesos: '0' },
]
const total = () => dec(saldos().reduce((a, s) => a + Number(s.valor_pesos ?? 0), 0), 0)

const ABIERTAS = new Set<EstadoPropuesta>(['en_espera', 'lista', 'cotizada', 'esperando_codigo'])

function hoy(): Hoy {
  return {
    saldo_total: total(),
    saldos: saldos(),
    cobertura: cobertura(),
    tasa: cotizacionMercado(),
    senal: senal(),
    propuestas: propuestas.map(salidaPropuesta).filter((p) => ABIERTAS.has(p.estado)),
    avisos: [],
    serie_7d: SERIE.filter((f) => f[0] >= ULTIMA_HORA - 168).map((f) => ({ instante: instante(f[0]), compra: dec(f[1]) })),
  }
}

/* La conexión sobrevive a la redirección de vuelta de Belo (que recarga la página). */
const CLAVE_CONEXION = 'kairo-simulado-conectado'
function leerConectado(): boolean {
  try {
    const v = sessionStorage.getItem(CLAVE_CONEXION)
    if (v !== null) return v === '1'
  } catch { /* sin almacenamiento: se usa el valor por defecto */ }
  return simular() !== 'desconectado'
}
function ponerConectado(v: boolean) {
  try { sessionStorage.setItem(CLAVE_CONEXION, v ? '1' : '0') } catch { /* sin almacenamiento */ }
}
const estaConectado = () => leerConectado()

const conexion = (): Conexion => estaConectado()
  ? { conectado: true, modo: 'simulado', detalle: 'Cuenta de demostración, sin plata real.', cuenta: 'Talleres Quimbaya SAS', ultimo_dato: instante(ULTIMA_HORA), conectada_desde: CONECTADA_DESDE }
  : { conectado: false, modo: 'simulado', detalle: 'Belo no está conectado.', cuenta: null, ultimo_dato: instante(ULTIMA_HORA), conectada_desde: null }

/** La cuenta de demostración se conectó a Kairo el 1/11 (igual que el backend simulado). */
const CONECTADA_DESDE = '2026-11-01T09:00:00-05:00'

/** Lo que el backend ve en los movimientos de Belo del brief; ?simular=sin-sugerencias no ve nada. */
const sugeridos = (): PagoSugerido[] => simular() === 'sin-sugerencias' ? [] : [
  { nombre: 'Nómina quincena', monto: '61300000', moneda: 'COP', repeticion: 'quincenal', fecha_proxima: '2026-11-30', origen: 'movimientos_belo', confianza: 'alta', veces: 8 },
  { nombre: 'Arriendo bodega', monto: '9800000', moneda: 'COP', repeticion: 'mensual', fecha_proxima: '2026-12-01', origen: 'movimientos_belo', confianza: 'alta', veces: 4 },
]

/**
 * Prueba histórica con la TRM de ejemplo del prototipo (un año diario, semilla fija): compra 2 % bajo el
 * promedio de 7 días; vende 2 % sobre el promedio, si cae 3 % o a los 30 días (el pago).
 */
function generarPrueba(): PruebaHistorica {
  const K = [[0,3660],[25,3690],[33,3545],[46,3750],[60,3680],[85,3665],[92,3530],[106,3720],[125,3660],[150,3640],[160,3700],[168,3585],[180,3690],[205,3650],[230,3640],[246,3580],[252,3660],[262,3660],[270,3520],[284,3700],[300,3640],[320,3590],[332,3540],[340,3612],[352,3600],[365,3478]]
  let semilla = 5
  const azar = () => { semilla = (semilla * 16807) % 2147483647; return semilla / 2147483647 - 0.5 }
  const T: number[] = []
  let n = 0
  for (let d = 0; d <= 365; d++) {
    let k = 0
    while (K[k + 1] && K[k + 1][0] <= d) k++
    const a = K[k], z = K[k + 1] ?? a
    const t = z === a ? 0 : (d - a[0]) / (z[0] - a[0]), e = (1 - Math.cos(Math.PI * t)) / 2
    n = 0.85 * n + azar() * 50
    const f = Math.min(1, (365 - d) / 6)
    T.push(+(a[1] + (z[1] - a[1]) * e + n * f).toFixed(2))
  }
  const M = 23e6
  const dia = (i: number) => iso(2025, 11, 28 + i)
  const ops: OperacionHistorica[] = []
  let h: { i: number; t: number; usd: number } | null = null
  for (let i = 7; i < T.length; i++) {
    let sm = 0
    for (let j = i - 7; j < i; j++) sm += T[j]
    const av = sm / 7
    if (!h) { if (T[i] < av * 0.98) h = { i, t: T[i], usd: M / (T[i] * 1.012) }; continue }
    const d = i - h.i
    const por = T[i] > av * 1.02 ? 'regla_venta' : T[i] < h.t * 0.97 ? 'perdida_maxima' : d >= 30 ? 'pago' : null
    if (!por) continue
    const res = Math.round(h.usd * T[i] * 0.988 - M - (M * 0.0423 * d) / 365)
    ops.push({ compra_fecha: dia(h.i), compra_tasa: dec(h.t), venta_fecha: dia(i), venta_tasa: dec(T[i]), monto: '23000000', resultado: dec(res, 0), gano: res > 0, cerrada_por: por })
    h = null
  }
  const neto = ops.reduce((a, o) => a + Number(o.resultado), 0)
  const ganadoras = ops.filter((o) => o.gano).length
  return {
    fuente: 'TRM de ejemplo (simulada)', desde: dia(0), hasta: dia(365), monto_por_operacion: '23000000',
    conversiones: ops.length, ganadoras, perdedoras: ops.length - ganadoras, neto: dec(neto, 0), operaciones: ops,
    serie: T.map((v, i) => ({ fecha: dia(i), trm: dec(v) })),
  }
}
const prueba = generarPrueba()

/* ---------- IA y MCP ---------- */

// ?simular=sin-ia arranca sin IA conectada
let proveedorIA: ProveedorIA = simular() === 'sin-ia' ? 'ninguna' : 'claude_local'
function iaConectada() { return proveedorIA !== 'ninguna' }
const estadoIA = (): EstadoIA => ({
  proveedor: proveedorIA, conectado: iaConectada(), disponible_local: true,
  modelo: proveedorIA === 'ninguna' ? null : proveedorIA === 'claude_local' ? 'claude (local)' : 'claude-sonnet',
})

function conectarIA(c: { proveedor?: ProveedorIA; api_key?: string }): EstadoIA {
  if (c.proveedor === 'claude_api' && !(c.api_key ?? '').startsWith('sk-ant-'))
    throw new ErrorApi(422, { mensaje: 'Esa clave no funcionó.', se_movio_plata: false, accion: 'Revisa que la copiaste completa (empieza por sk-ant-).' })
  proveedorIA = c.proveedor ?? 'ninguna'
  return estadoIA()
}

function responder(pregunta: string, _historial: TurnoChat[]): RespuestaIA {
  if (!iaConectada()) throw new ErrorApi(503, { mensaje: 'No hay una IA conectada.', se_movio_plata: false, accion: 'Conéctala en Ajustes.' })
  if (simular() === 'ia-falla') throw new ErrorApi(503, { mensaje: 'Tu IA no respondió.', se_movio_plata: false, accion: 'Intenta de nuevo en un momento.' })
  const q = pregunta.toLowerCase()
  const e = cobertura().excedente
  if (/sobra|mover|libre/.test(q))
    return { respuesta: `Hoy te quedan libres $${fmt(Number(e.valor))} para trabajar: tienes $${fmt(Number(e.saldo_pesos))} en pesos, $${fmt(Number(e.pagos_pesos))} se van en pagos de los próximos ${e.dias} días y $${fmt(Number(e.reserva))} quedan de reserva. Tu regla de por partes deja mover un tercio por vez, unos $${fmt(Math.round(Number(e.valor) / 3 / 1e6) * 1e6)}.`, herramientas_usadas: ['kairo_resumen_hoy', 'kairo_cobertura', 'kairo_listar_reglas'], proveedor: proveedorIA }
  if (/prima|tarde|bogot/.test(q))
    return { respuesta: 'Si el cliente de Bogotá paga después del 30/12, la nómina y prima de ese día queda corta por unos $3.850.000. Con lo que tienes en dólares lo cubres: vender US$ 1.100 antes del 26/12 alcanza.', herramientas_usadas: ['kairo_cobertura', 'kairo_listar_entradas', 'kairo_simular_escenario'], proveedor: proveedorIA }
  if (/n[oó]mina|sube|10/.test(q))
    return { respuesta: 'Si la nómina sube 10 %, cada quincena pagas $6.130.000 más. Hasta el 30/12 sigues cubierto, pero lo libre para trabajar baja a unos $56.800.000.', herramientas_usadas: ['kairo_listar_pagos', 'kairo_simular_escenario'], proveedor: proveedorIA }
  return { respuesta: 'Tus pagos están cubiertos hasta el 30/12 y el dólar está 1,44 % bajo el promedio de 7 días. Por ahora no hay nada urgente.', herramientas_usadas: ['kairo_resumen_hoy'], proveedor: proveedorIA }
}

let tokenMcp = false
function conexionMcp(token: string | null): ConexionMcp {
  const url = 'http://localhost:8000/mcp'
  return {
    url, token, token_configurado: tokenMcp,
    herramientas: ['kairo_resumen_hoy', 'kairo_cobertura', 'kairo_listar_pagos', 'kairo_listar_entradas', 'kairo_tasa', 'kairo_listar_reglas', 'kairo_listar_propuestas', 'kairo_ver_propuesta', 'kairo_actividad', 'kairo_prueba_historica', 'kairo_simular_escenario', 'kairo_vista_previa_regla', 'kairo_proponer_regla'],
    config_http: { mcpServers: { kairo: { type: 'http', url, headers: { Authorization: `Bearer ${token ?? '<TOKEN_DE_KAIRO>'}` } } } },
    config_stdio: { mcpServers: { kairo: { command: 'uv', args: ['run', '--directory', '/ruta/a/kairo/backend', 'kairo-mcp'], env: { KAIRO_BELO: 'simulado' } } } },
    nota: 'Solo lectura y simulación: ninguna IA puede cotizar, aprobar ni confirmar movimientos desde aquí. El token se muestra una sola vez; si lo pierdes, genera otro (el anterior deja de servir).',
  }
}

function explicacion(id: string) {
  const p = buscar(id)
  return iaConectada()
    ? { texto: p.operacion === 'vender_usd' && p.conversion_origen_id ? `Compraste estos dólares para cuidar la plata mientras llegaba ${p.pago_objetivo ? `el pago del ${corta(p.pago_objetivo.fecha)}` : 'tu próximo pago'}. Te aviso antes del ${corta(p.fecha_limite ?? HOY)} para volver a pesos a tiempo.` : p.operacion === 'comprar_usd' ? 'El dólar está 1,44 % por debajo de su promedio de la semana y te sobran pesos después de cubrir los pagos del mes. Convertir un tercio ahora deja el resto por si baja más.' : 'El dólar subió 2,1 % sobre su promedio y la nómina del 30/12 se paga en pesos: vender ahora asegura la ganancia.', fuente: 'ia' as const }
    : { texto: p.motivo, fuente: 'patrones' as const }
}

/* ---------- validación (422) ---------- */

function validar(x: { nombre?: string; monto?: string; fecha?: string }) {
  if (!x.nombre?.trim()) throw new ErrorApi(422, { mensaje: 'Falta el nombre.', se_movio_plata: false, accion: 'Escribe a quién le pagas.' })
  if (!x.monto || !/^\d+(\.\d+)?$/.test(x.monto) || Number(x.monto) <= 0) throw new ErrorApi(422, { mensaje: 'El monto no es válido.', se_movio_plata: false, accion: 'Escribe un monto mayor que cero.' })
  if (!x.fecha) throw new ErrorApi(422, { mensaje: 'Falta la fecha.', se_movio_plata: false, accion: null })
}

/* ---------- enrutador ---------- */

function noEncontrado(): never {
  throw new ErrorApi(404, { mensaje: 'No encontramos eso.', se_movio_plata: false, accion: null })
}

function resolver(metodo: string, ruta: string, cuerpo: unknown): unknown {
  const [camino, query = ''] = ruta.split('?')
  const q = new URLSearchParams(query)
  const s = camino.split('/').filter(Boolean)
  const fija = /^(interpretar|vista-previa|iniciar|desconectar|preguntar|conexion|token|simular|sugeridos)$/
  const clave = `${metodo} /${s[0] ?? ''}${s.length > 1 ? '/' + (fija.test(s[1]) ? s[1] : ':id') : ''}${s[2] ? '/' + s[2] : ''}`
  const id = s[1]

  if (!estaConectado() && ['GET /hoy', 'GET /tasa', 'GET /saldos', 'GET /cobertura'].includes(clave))
    throw new ErrorApi(502, { mensaje: 'Belo no responde.', se_movio_plata: false, accion: 'Vuelve a conectar Belo.' })

  switch (clave) {
    case 'GET /conexion': return conexion()
    case 'POST /conexion/iniciar': {
      // como el backend simulado: la "autorización" vuelve sola, conectada (o con error si ?simular=error-conexion)
      if (simular() === 'error-conexion') return { url_autorizacion: '/inicio?error=' + encodeURIComponent('Belo rechazó la autorización.') }
      ponerConectado(true)
      return { url_autorizacion: '/?conectado=1' }
    }
    case 'POST /conexion/desconectar': ponerConectado(false); return conexion()
    case 'GET /hoy': return hoy()
    case 'GET /saldos': return { total_pesos: total(), tasa_compra: dec(COMPRA), saldos: saldos() } satisfies Saldos
    case 'GET /tasa': {
      const r = (q.get('rango') ?? '7d') as Rango
      if (!['24h', '7d', '30d'].includes(r)) throw new ErrorApi(422, { mensaje: 'Rango no válido.', se_movio_plata: false, accion: null })
      return tasa(r)
    }
    case 'GET /cobertura': return cobertura(Number(q.get('dias') ?? 45))

    case 'GET /pagos': return pagos.map(conProximas)
    case 'GET /pagos/sugeridos': return sugeridos()
    case 'POST /pagos': { const c = cuerpo as PagoNuevo; validar(c); const p: Pago = { ...c, monto: dec(Number(c.monto)), id: nuevoId(), proximas: [] }; pagos = [...pagos, p]; return conProximas(p) }
    case 'PUT /pagos/:id': { const b = pagos.find((p) => p.id === id) ?? noEncontrado(); const c = cuerpo as PagoNuevo; validar(c); const p = { ...b, ...c, monto: dec(Number(c.monto)) }; pagos = pagos.map((x) => (x.id === id ? p : x)); return conProximas(p) }
    case 'DELETE /pagos/:id': if (!pagos.some((p) => p.id === id)) noEncontrado(); pagos = pagos.filter((p) => p.id !== id); return undefined

    case 'GET /entradas': return entradas
    case 'POST /entradas': { const c = cuerpo as EntradaNueva; validar(c); const e: Entrada = { ...c, monto: dec(Number(c.monto)), id: nuevoId(), recibida: false }; entradas = [...entradas, e]; return e }
    case 'PUT /entradas/:id': { const b = entradas.find((e) => e.id === id) ?? noEncontrado(); const c = cuerpo as EntradaNueva; validar(c); const e = { ...b, ...c, monto: dec(Number(c.monto)) }; entradas = entradas.map((x) => (x.id === id ? e : x)); return e }
    case 'DELETE /entradas/:id': if (!entradas.some((e) => e.id === id)) noEncontrado(); entradas = entradas.filter((e) => e.id !== id); return undefined

    case 'GET /reglas': return listarReglas()
    case 'POST /reglas': {
      const c = cuerpo as ReglaNueva
      const r = { id: nuevoId(), activa: c.activa ?? true, d: normalizar(c) }
      reglas = [r, ...reglas]
      return salidaRegla(r.d, r.id, r.activa)
    }
    case 'PUT /reglas/:id': {
      const b = reglas.find((r) => r.id === id) ?? noEncontrado()
      const c = cuerpo as Partial<ReglaNueva>
      const r = { id: b.id, activa: c.activa ?? b.activa, d: c.tipo ? normalizar({ tipo: c.tipo, parametros: c.parametros } as DefinicionRegla) : b.d }
      reglas = reglas.map((x) => (x.id === id ? r : x))
      return salidaRegla(r.d, r.id, r.activa)
    }
    case 'DELETE /reglas/:id': if (!reglas.some((r) => r.id === id)) noEncontrado(); reglas = reglas.filter((r) => r.id !== id); return undefined
    case 'POST /reglas/interpretar': return interpretar(String((cuerpo as { texto?: string })?.texto ?? ''))
    case 'POST /reglas/vista-previa': return vistaPrevia(cuerpo as DefinicionRegla)

    case 'GET /propuestas': {
      const todas = propuestas.map(salidaPropuesta)
      return q.get('abiertas') === 'true' ? todas.filter((p) => ABIERTAS.has(p.estado)) : todas
    }
    case 'GET /propuestas/:id': return salidaPropuesta(buscar(id))
    case 'POST /propuestas/:id/cotizar': return cotizar(id)
    case 'POST /propuestas/:id/aprobar': return aprobar(id)
    case 'POST /propuestas/:id/descartar': return descartar(id)

    case 'GET /propuestas/:id/explicacion': return explicacion(id)
    case 'GET /ia': return estadoIA()
    case 'PUT /ia': return conectarIA((cuerpo ?? {}) as { proveedor?: ProveedorIA; api_key?: string })
    case 'DELETE /ia': proveedorIA = 'ninguna'; return estadoIA()
    case 'POST /ia/preguntar': { const c = cuerpo as { pregunta: string; historial?: TurnoChat[] }; return responder(c.pregunta, c.historial ?? []) }
    case 'GET /mcp/conexion': return conexionMcp(null)
    case 'POST /mcp/token': { tokenMcp = true; return conexionMcp('kairo_' + crypto.randomUUID().split('-').join('')) }

    case 'GET /actividad': return eventos.slice(0, Number(q.get('limite') ?? 50))
    case 'GET /prueba-historica': return prueba
    case 'GET /ajustes': return ajustes
    case 'PUT /ajustes': {
      const c = cuerpo as Partial<Ajustes>
      ajustes = { ...ajustes, ...c, ...(c.avisos !== undefined ? { avisos_push: c.avisos, avisos_correo: c.avisos } : {}) }
      ajustes.avisos = ajustes.avisos_push || ajustes.avisos_correo
      return ajustes
    }
    case 'POST /cobertura/simular': return simularCobertura(cuerpo as Borrador & { dias?: number })
    case 'GET /conversiones': return conversiones
    case 'GET /conversiones/:id': return conversiones.find((c) => c.id_transaccion === id) ?? noEncontrado()
    default: return noEncontrado()
  }
}

const esperar = (ms: number) => new Promise((r) => setTimeout(r, ms))

export const transporteSimulado: Transporte = async (metodo, ruta, cuerpo) => {
  // la IA tarda como la de verdad (5 a 8 s); con ?simular=ia-rapida, 1 s
  await esperar(ruta.startsWith('/ia/preguntar') ? (simular() === 'ia-rapida' ? 1000 : 5000 + Math.random() * 3000) : 80 + Math.random() * 120)
  const r = resolver(metodo, ruta, cuerpo === undefined ? undefined : structuredClone(cuerpo))
  return r === undefined ? undefined : structuredClone(r)
}
