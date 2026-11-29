/**
 * Cada regla como frase con huecos editables (chips). La frase se arma aquí a partir de
 * tipo + parámetros del contrato, para que lo que se ve y lo que se guarda sean lo mismo.
 */
import type { DefinicionRegla, Fraccion, TipoRegla } from '../../shared/api/tipos'
import { comparar, redondear, sumar } from '../../shared/formato/decimal'
import { formatoMonto, formatoNumero } from '../../shared/formato/formato'

export type ClaveHueco = 'pct' | 'lado' | 'dias' | 'direccion' | 'tasa' | 'reserva' | 'fraccion'

type HuecoNumerico = { tipo: 'num'; paso: string; min: string; max: string; fmt: (v: string) => string; nombre: string }
type HuecoOpciones = { tipo: 'ops'; ops: [string, string][]; nombre: string }
export type Hueco = HuecoNumerico | HuecoOpciones

export const HUECOS: Record<ClaveHueco, Hueco> = {
  pct: { tipo: 'num', paso: '0.5', min: '0.5', max: '10', fmt: (v) => formatoNumero(v) + ' %', nombre: 'porcentaje' },
  lado: { tipo: 'ops', ops: [['debajo', 'por debajo'], ['encima', 'por encima']], nombre: 'dirección' },
  dias: { tipo: 'ops', ops: [['3', '3 días'], ['7', '7 días'], ['14', '14 días']], nombre: 'días del promedio' },
  direccion: { tipo: 'ops', ops: [['baja', 'baja de'], ['sube', 'sube de']], nombre: 'dirección' },
  tasa: { tipo: 'num', paso: '10', min: '3000', max: '4500', fmt: (v) => formatoNumero(v, 0), nombre: 'precio' },
  reserva: { tipo: 'num', paso: '1000000', min: '0', max: '60000000', fmt: (v) => formatoMonto(v), nombre: 'reserva' },
  fraccion: { tipo: 'ops', ops: [['1/4', 'un cuarto'], ['1/3', 'un tercio'], ['1/2', 'la mitad']], nombre: 'fracción' },
}

export type Segmento = string | { hueco: ClaveHueco }

const h = (hueco: ClaveHueco): Segmento => ({ hueco })

export function segmentos(d: DefinicionRegla): Segmento[] {
  switch (d.tipo) {
    case 'comprar_bajo_promedio':
      return ['Comprar dólares si están ', h('pct'), ' ', h('lado'), ' del promedio de ', h('dias')]
    case 'vender_sobre_promedio':
      return ['Vender dólares si están ', h('pct'), ' ', h('lado'), ' del promedio de ', h('dias')]
    case 'umbral':
      return [
        d.parametros.accion === 'proponer'
          ? `Proponerme ${d.parametros.direccion === 'baja' ? 'comprar' : 'vender'} dólares si el dólar `
          : 'Avisarme si el dólar ',
        h('direccion'), ' ', h('tasa'),
      ]
    case 'movimiento_diario':
      return ['Avisarme si el dólar se mueve más de ', h('pct'), ' en un día']
    case 'perdida_maxima':
      return ['Avisarme si compré dólares y caen ', h('pct')]
    case 'proteger_pagos':
      return [`No tocar los pagos de los próximos ${d.parametros.dias} días y dejar `, h('reserva'), ' de reserva']
    case 'por_partes':
      return ['Convertir máximo ', h('fraccion'), ' del excedente por vez']
    case 'ganancia_sobre_costo':
      return ['Solo sugerir si la ganancia supera el costo de ida y vuelta']
  }
}

export function valorHueco(d: DefinicionRegla, k: ClaveHueco): string {
  const p = d.parametros as Record<string, unknown>
  if (k === 'lado') return d.tipo === 'vender_sobre_promedio' ? 'encima' : 'debajo'
  return String(p[k])
}

export function textoHueco(d: DefinicionRegla, k: ClaveHueco): string {
  const hu = HUECOS[k]
  const v = valorHueco(d, k)
  return hu.tipo === 'num' ? hu.fmt(v) : (hu.ops.find((o) => o[0] === v)?.[1] ?? v)
}

export function ponerHueco(d: DefinicionRegla, k: ClaveHueco, valor: string): DefinicionRegla {
  if (k === 'lado' && (d.tipo === 'comprar_bajo_promedio' || d.tipo === 'vender_sobre_promedio')) {
    const p = d.parametros
    return valor === 'encima' ? { tipo: 'vender_sobre_promedio', parametros: p } : { tipo: 'comprar_bajo_promedio', parametros: p }
  }
  const parametros = { ...(d.parametros as Record<string, unknown>) }
  parametros[k] = k === 'dias' ? Number(valor) : k === 'fraccion' ? (valor as Fraccion) : valor
  return { ...d, parametros } as DefinicionRegla
}

/** Un paso de − / + dentro de los límites del hueco. */
export function pasoHueco(d: DefinicionRegla, k: ClaveHueco, direccion: 1 | -1): DefinicionRegla {
  const hu = HUECOS[k]
  if (hu.tipo !== 'num') return d
  const actual = valorHueco(d, k)
  let nuevo = sumar(actual, direccion === 1 ? hu.paso : '-' + hu.paso)
  if (comparar(nuevo, hu.min) < 0) nuevo = hu.min
  if (comparar(nuevo, hu.max) > 0) nuevo = hu.max
  const dec = hu.paso.includes('.') ? hu.paso.split('.')[1].length : 0
  return ponerHueco(d, k, redondear(nuevo, dec).replace(/\.0+$/, ''))
}

export function textoRegla(d: DefinicionRegla): string {
  return segmentos(d).map((s) => (typeof s === 'string' ? s : textoHueco(d, s.hueco))).join('')
}

export const ATAJOS: { tipo: TipoRegla; etiqueta: string; regla: DefinicionRegla }[] = [
  { tipo: 'comprar_bajo_promedio', etiqueta: 'Comprar dólares cuando bajan', regla: { tipo: 'comprar_bajo_promedio', parametros: { pct: '2', dias: 7 } } },
  { tipo: 'vender_sobre_promedio', etiqueta: 'Vender dólares cuando suben', regla: { tipo: 'vender_sobre_promedio', parametros: { pct: '2', dias: 7 } } },
  { tipo: 'movimiento_diario', etiqueta: 'Avisarme si se mueve mucho en un día', regla: { tipo: 'movimiento_diario', parametros: { pct: '1.5' } } },
  { tipo: 'proteger_pagos', etiqueta: 'Proteger los pagos que vienen', regla: { tipo: 'proteger_pagos', parametros: { dias: 30, reserva: '17000000' } } },
  { tipo: 'perdida_maxima', etiqueta: 'Avisarme si pierdo más de…', regla: { tipo: 'perdida_maxima', parametros: { pct: '3' } } },
  { tipo: 'por_partes', etiqueta: 'Convertir por partes', regla: { tipo: 'por_partes', parametros: { fraccion: '1/3' } } },
]
