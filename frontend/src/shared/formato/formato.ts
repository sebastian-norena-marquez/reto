/**
 * Formato es-CO a partir de cadenas decimales. Se agrupa y se redondea sobre
 * la cadena; nunca se convierte a float para mostrar.
 *   formatoNumero("3519.54", 2)   → "3.519,54"
 *   formatoMonto("184600000")     → "$184.600.000"
 *   formatoMonto("12480", "USD")  → "US$ 12.480"
 *   formatoMonto("853000", "COP", { signo: true }) → "+$853.000"
 */
import { absoluto, esNegativo, parsear, redondear } from './decimal'

export type CodigoMoneda = 'COP' | 'USD' | 'MXN'

export const MENOS = '−' // signo menos tipográfico, como en el prototipo

const PREFIJO: Record<CodigoMoneda, string> = { COP: '$', USD: 'US$ ', MXN: 'MX$ ' }
const NOMBRE: Record<CodigoMoneda, string> = { COP: 'Pesos', USD: 'Dólares', MXN: 'Pesos mexicanos' }

export function nombreMoneda(m: CodigoMoneda): string {
  return NOMBRE[m]
}

function agrupar(entero: string): string {
  return entero.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/**
 * Número con separador de miles "." y decimal ",".
 * `decimales` fija cuántos se muestran (se rellena o se redondea);
 * sin `decimales`, se recortan los ceros de la derecha.
 */
export function formatoNumero(valor: string, decimales?: number): string {
  let s = decimales === undefined ? valor : redondear(valor, decimales)
  const neg = s.startsWith('-')
  if (neg || s.startsWith('+')) s = s.slice(1)
  let [entero, frac = ''] = s.split('.')
  entero = entero.replace(/^0+(?=\d)/, '')
  if (decimales === undefined) frac = frac.replace(/0+$/, '')
  const cuerpo = agrupar(entero) + (frac ? ',' + frac : '')
  const esCero = /^0(,0*)?$/.test(cuerpo)
  return (neg && !esCero ? MENOS : '') + cuerpo
}

interface OpcionesMonto {
  /** decimales a mostrar; por defecto 0 en COP/MXN y 0 en USD salvo que se pida */
  decimales?: number
  /** antepone "+" a los positivos */
  signo?: boolean
  /** redondea a esta potencia de 10 antes de mostrar (3 = miles) */
  aMiles?: boolean
}

export function formatoMonto(valor: string, moneda: CodigoMoneda = 'COP', op: OpcionesMonto = {}): string {
  const dec = op.decimales ?? 0
  let v = op.aMiles ? redondear(valor, -3) : valor
  v = redondear(v, dec)
  const neg = esNegativo(v) && parsear(v).n !== 0n
  const cuerpo = formatoNumero(absoluto(v), dec)
  const signo = neg ? MENOS : op.signo && parsear(v).n !== 0n ? '+' : ''
  return signo + PREFIJO[moneda] + cuerpo
}

/** "1.44" → "1,44 %" */
export function formatoPct(valor: string, decimales?: number): string {
  return formatoNumero(valor, decimales) + ' %'
}

/** "98550000" → "$98,6 M" (millones con un decimal, sin ",0") */
export function formatoMillones(valor: string, moneda: CodigoMoneda = 'COP'): string {
  const neg = esNegativo(valor)
  const millones = redondear(absoluto(valor), -5) // a décimas de millón
  const d = parsear(millones)
  const entero = d.n / 1_000_000n
  const decima = (d.n % 1_000_000n) / 100_000n
  const cuerpo = agrupar(entero.toString()) + (decima ? ',' + decima.toString() : '')
  return (neg ? MENOS : '') + PREFIJO[moneda] + cuerpo + ' M'
}

/* ---------- fechas (zona de Colombia) ---------- */

const ZONA = 'America/Bogota'
const DIAS = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb']
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
const MESES_LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

interface Partes { anio: number; mes: number; dia: number; hora: number; minuto: number; semana: number }

const fmtPartes = new Intl.DateTimeFormat('en-US', {
  timeZone: ZONA, year: 'numeric', month: 'numeric', day: 'numeric',
  hour: 'numeric', minute: 'numeric', hourCycle: 'h23', weekday: 'short',
})
const SEMANA: Record<string, number> = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 }

/** Fecha "2026-12-30" (sin hora) se interpreta como día calendario, no como UTC. */
export function partes(fecha: string): Partes {
  if (/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
    const [anio, mes, dia] = fecha.split('-').map(Number)
    const semana = new Date(Date.UTC(anio, mes - 1, dia)).getUTCDay()
    return { anio, mes, dia, hora: 0, minuto: 0, semana }
  }
  const p = Object.fromEntries(fmtPartes.formatToParts(new Date(fecha)).map((x) => [x.type, x.value]))
  return {
    anio: Number(p.year), mes: Number(p.month), dia: Number(p.day),
    hora: Number(p.hour), minuto: Number(p.minute), semana: SEMANA[p.weekday] ?? 0,
  }
}

/** "30/12" */
export function fechaCorta(fecha: string): string {
  const p = partes(fecha)
  return `${p.dia}/${p.mes}`
}

/** "28 nov" */
export function fechaDiaMes(fecha: string): string {
  const p = partes(fecha)
  return `${p.dia} ${MESES[p.mes - 1]}`
}

/** "sáb 21" */
export function fechaDiaSemana(fecha: string): string {
  const p = partes(fecha)
  return `${DIAS[p.semana]} ${p.dia}`
}

/** "2:00 p. m." */
export function hora(fecha: string): string {
  const p = partes(fecha)
  const ap = p.hora < 12 ? 'a. m.' : 'p. m.'
  return `${p.hora % 12 || 12}:${String(p.minuto).padStart(2, '0')} ${ap}`
}

/** "Diciembre" */
export function nombreMes(fecha: string): string {
  const m = MESES_LARGOS[partes(fecha).mes - 1]
  return m[0].toUpperCase() + m.slice(1)
}

export function veces(n: number): string {
  return n === 1 ? '1 vez' : `${n} veces`
}
