/**
 * Lecturas de la cobertura que devuelve el backend (estado, depende_de y faltante por línea, y
 * cubierto_hasta), para mostrarlas como en el prototipo.
 */
import type { Cobertura, LineaCobertura, Moneda } from '../../shared/api/tipos'
import { formatoMonto } from '../../shared/formato/formato'

export type EstadoLinea =
  | { tipo: 'cubierto' }
  | { tipo: 'depende'; de: string | null }
  | { tipo: 'riesgo'; faltan: string | null }
  | { tipo: 'entrada' }
  | { tipo: 'vuelta'; pesos: string }

/** Estado de una línea según el backend. */
export function estadoLinea(l: LineaCobertura): EstadoLinea {
  if (l.tipo === 'entrada') return { tipo: 'entrada' }
  if (l.tipo === 'volver_a_pesos') return { tipo: 'vuelta', pesos: l.monto }
  if (l.estado === 'en_riesgo') return { tipo: 'riesgo', faltan: l.faltante }
  if (l.estado === 'depende') return { tipo: 'depende', de: l.depende_de }
  return { tipo: 'cubierto' }
}

/** "cobro del 10/12" → "Depende del cobro del 10/12"; "volver a pesos el 26/12" → "Depende de volver a pesos el 26/12" */
function depende(de: string | null): string {
  if (!de) return 'Depende de una entrada'
  return /^(cobro|pago)\b/.test(de) ? `Depende del ${de}` : `Depende de ${de}`
}

export function textoEstado(e: EstadoLinea, moneda: Moneda): string {
  switch (e.tipo) {
    case 'cubierto': return 'Cubierto'
    case 'depende': return depende(e.de)
    case 'riesgo': return e.faltan ? `En riesgo: faltan ${formatoMonto(e.faltan, moneda)}` : 'En riesgo'
    case 'entrada': return 'Entrada esperada'
    case 'vuelta': return `Planeado, ≈ ${formatoMonto(e.pesos, 'COP', { aMiles: true })}`
  }
}

export interface LineaConEstado { l: LineaCobertura; e: EstadoLinea; moneda: Moneda }

/**
 * Resumen para Hoy y el título de Pagos: el primer pago en riesgo, los que dependen de plata
 * esperada y hasta cuándo están cubiertos (`cubierto_hasta` del backend).
 */
export function resumenCobertura(c: Cobertura) {
  const lineas: LineaConEstado[] = c.monedas.flatMap((m) => m.lineas.map((l) => ({ l, e: estadoLinea(l), moneda: m.moneda })))
  lineas.sort((a, b) => a.l.fecha.localeCompare(b.l.fecha))
  const pagos = lineas.filter((x) => x.l.tipo === 'pago')
  const riesgo = pagos.find((x) => x.e.tipo === 'riesgo')
  const depende = pagos.filter((x) => x.e.tipo === 'depende' && (!c.cubierto_hasta || x.l.fecha <= c.cubierto_hasta))
  return { riesgo, depende, hasta: c.cubierto_hasta, lineas }
}
