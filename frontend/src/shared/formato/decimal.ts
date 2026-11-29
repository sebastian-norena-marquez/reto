/**
 * Aritmética mínima sobre cadenas decimales con BigInt.
 * Los montos llegan como "184600000" o "3519.54" y nunca pasan por float
 * cuando se van a mostrar. `aNumero` existe solo para geometría de gráficas.
 */

export interface Dec {
  /** valor entero escalado: 3519.54 → 351954n con escala 2 */
  n: bigint
  escala: number
}

const PATRON = /^([+-])?(\d+)(?:\.(\d+))?$/

export function parsear(valor: string): Dec {
  const limpio = valor.trim()
  const m = PATRON.exec(limpio)
  if (!m) throw new Error(`Decimal inválido: "${valor}"`)
  const frac = m[3] ?? ''
  const n = BigInt(m[2] + frac) * (m[1] === '-' ? -1n : 1n)
  return { n, escala: frac.length }
}

export function esDecimal(valor: string): boolean {
  return PATRON.test(valor.trim())
}

function alinear(a: Dec, b: Dec): [bigint, bigint, number] {
  const escala = Math.max(a.escala, b.escala)
  return [a.n * 10n ** BigInt(escala - a.escala), b.n * 10n ** BigInt(escala - b.escala), escala]
}

export function aCadena(d: Dec): string {
  const neg = d.n < 0n
  const abs = (neg ? -d.n : d.n).toString().padStart(d.escala + 1, '0')
  const entero = d.escala ? abs.slice(0, -d.escala) : abs
  const frac = d.escala ? abs.slice(-d.escala) : ''
  return (neg ? '-' : '') + entero + (frac ? '.' + frac : '')
}

export function sumar(a: string, b: string): string {
  const [x, y, escala] = alinear(parsear(a), parsear(b))
  return aCadena({ n: x + y, escala })
}

export function restar(a: string, b: string): string {
  const [x, y, escala] = alinear(parsear(a), parsear(b))
  return aCadena({ n: x - y, escala })
}

export function multiplicar(a: string, b: string): string {
  const x = parsear(a)
  const y = parsear(b)
  return aCadena({ n: x.n * y.n, escala: x.escala + y.escala })
}

export function comparar(a: string, b: string): -1 | 0 | 1 {
  const [x, y] = alinear(parsear(a), parsear(b))
  return x < y ? -1 : x > y ? 1 : 0
}

export function esNegativo(a: string): boolean {
  return parsear(a).n < 0n
}

export function absoluto(a: string): string {
  const d = parsear(a)
  return aCadena({ n: d.n < 0n ? -d.n : d.n, escala: d.escala })
}

/** Redondeo half-up (lejos del cero) a `decimales` posiciones. Acepta negativos: -3 redondea a miles. */
export function redondear(valor: string, decimales: number): string {
  const d = parsear(valor)
  const quitar = d.escala - decimales
  if (quitar <= 0) {
    if (decimales < 0) return aCadena(d)
    return aCadena({ n: d.n * 10n ** BigInt(-quitar), escala: decimales })
  }
  const f = 10n ** BigInt(quitar)
  const neg = d.n < 0n
  const abs = neg ? -d.n : d.n
  let q = abs / f
  if ((abs % f) * 2n >= f) q += 1n
  if (decimales < 0) q *= 10n ** BigInt(-decimales)
  return aCadena({ n: neg ? -q : q, escala: Math.max(decimales, 0) })
}

/** Solo para posicionar cosas en una gráfica. Nunca para mostrar un monto. */
export function aNumero(valor: string): number {
  return Number(valor)
}
