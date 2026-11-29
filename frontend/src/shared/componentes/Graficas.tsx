import { useState, type KeyboardEvent, type PointerEvent } from 'react'
import { useAncho } from '../hooks/useAncho'
import { aNumero } from '../formato/decimal'
import { fechaDiaSemana, formatoNumero, hora, partes } from '../formato/formato'
import type { Decimal, Disparo, PuntoTasa, Rango } from '../api/tipos'
import css from './Graficas.module.css'

const COLOR = { compra: '#5B2FE0', venta: '#0099FF', promedio: '#9C97AE', regla: '#00B37E', rejilla: '#F3F1F9', eje: '#6E6887' }

/** Camino que se corta donde no hay valor. */
const tramos = (xs: number[], vs: (number | null)[], Y: (v: number) => number) => {
  let d = '', abierto = false
  vs.forEach((v, i) => {
    if (v === null) { abierto = false; return }
    d += `${abierto ? 'L' : 'M'}${xs[i].toFixed(1)} ${Y(v).toFixed(1)}`
    abierto = true
  })
  return d
}

const camino = (xs: number[], ys: number[]) => xs.map((x, i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${ys[i].toFixed(1)}`).join('')

/** Mini gráfica de la compra de los últimos días (Hoy). Decorativa: el dato va en texto al lado. */
export function Sparkline({ valores, ancho = 104, alto = 52 }: { valores: Decimal[]; ancho?: number; alto?: number }) {
  if (valores.length < 2) return null
  const v = valores.map(aNumero)
  const p = 5
  const mn = Math.min(...v) - 4
  const mx = Math.max(...v) + 4
  const xs = v.map((_, i) => p + (i / (v.length - 1)) * (ancho - 2 * p))
  const ys = v.map((q) => p + ((mx - q) / (mx - mn)) * (alto - 2 * p))
  return (
    <svg className={css.spark} width={ancho} height={alto} aria-hidden="true">
      <path d={camino(xs, ys)} fill="none" stroke={COLOR.compra} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={xs[xs.length - 1]} cy={ys[ys.length - 1]} r="4" fill={COLOR.compra} stroke="#fff" strokeWidth="2" />
    </svg>
  )
}

interface PropsTasa {
  puntos: PuntoTasa[]
  rango: Rango
  /** promedio móvil, un valor por punto (null donde no hay historia suficiente) */
  promedio?: (number | null)[]
  /** tasa en la que dispara la regla activa, punto a punto (línea punteada menta) */
  regla?: (number | null)[]
  /** la de la regla de venta, si hay otra activa */
  reglaVenta?: (number | null)[]
  /** momentos en que una regla se activó */
  disparos?: Disparo[]
  alto?: number
}

/**
 * Compra y venta del dólar en el tiempo, con promedio y la línea de la regla.
 * Se explora con el puntero o con las flechas (el área es enfocable); el detalle sale en un globo.
 */
export function GraficaTasa({ puntos, rango, promedio, regla, reglaVenta, disparos = [], alto = 250 }: PropsTasa) {
  const [caja, W] = useAncho<HTMLDivElement>()
  const [idx, setIdx] = useState<number | null>(null)
  const H = alto
  const L = 4, R = 44, T = 12, B = 26
  const D = puntos
  const n = D.length

  let contenido = null
  if (W > 0 && n > 1) {
    const t = D.map((d) => Date.parse(d.instante))
    const compra = D.map((d) => aNumero(d.compra))
    const venta = D.map((d) => aNumero(d.venta))
    const prom = promedio ?? []
    const reg = regla ?? []
    const regV = reglaVenta ?? []
    const vals = [...compra, ...venta, ...[...prom, ...reg, ...regV].filter((x) => x !== null)] as number[]
    let mn = Math.min(...vals), mx = Math.max(...vals)
    const pad = (mx - mn) * 0.08
    mn -= pad; mx += pad
    const X = (ms: number) => L + ((ms - t[0]) / (t[n - 1] - t[0])) * (W - L - R)
    const Y = (v: number) => T + ((mx - v) / (mx - mn)) * (H - T - B)
    const xs = t.map(X)

    const paso = mx - mn > 260 ? 100 : mx - mn > 150 ? 50 : 25
    const rejilla = []
    for (let g = Math.ceil(mn / paso) * paso; g <= mx; g += paso) rejilla.push(g)

    // etiquetas del eje x: medianoche (o cada 6 h en 24 h), separadas al menos 56 px
    const etiquetas: { x: number; t: string }[] = []
    D.forEach((d, i) => {
      const p = partes(d.instante)
      const es = rango === '24h' ? p.hora % 6 === 0 && p.minuto === 0 : p.hora === 0 && p.minuto === 0
      if (!es) return
      const x = xs[i]
      if (x < 16 || x > W - R - 8) return
      if (etiquetas.length && x - etiquetas[etiquetas.length - 1].x < 56) return
      etiquetas.push({ x, t: rango === '24h' ? hora(d.instante).replace(':00', '') : fechaDiaSemana(d.instante) })
    })

    const sel = idx === null ? null : D[idx]
    // un disparo a menos de un punto de distancia del seleccionado
    const paso_ms = n > 1 ? (t[n - 1] - t[0]) / (n - 1) : 0
    const disparoSel = idx !== null && disparos.some((d) => Math.abs(Date.parse(d.instante) - t[idx]) <= paso_ms * 1.01)
    contenido = (
      <>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Dólar en pesos, compra y venta. Hay una tabla con los valores debajo.">
          {rejilla.map((g) => (
            <g key={g}>
              <line x1={L} x2={W - R} y1={Y(g)} y2={Y(g)} stroke={COLOR.rejilla} />
              <text x={W - R + 6} y={Y(g) + 4} fontSize="11" fill={COLOR.eje}>{formatoNumero(String(g))}</text>
            </g>
          ))}
          {etiquetas.map((e) => <text key={e.x} x={e.x} y={H - 8} fontSize="11" fill={COLOR.eje} textAnchor="middle">{e.t}</text>)}
          <path d={`${camino(xs, compra.map(Y))}L${[...xs].reverse().map((x, i) => `${x.toFixed(1)} ${Y(venta[n - 1 - i]).toFixed(1)}`).join('L')}Z`} fill="rgba(91,47,224,.09)" />
          {prom.length > 0 && <path d={tramos(xs, prom, Y)} fill="none" stroke={COLOR.promedio} />}
          {reg.length > 0 && <path d={tramos(xs, reg, Y)} fill="none" stroke={COLOR.regla} strokeWidth="1.5" strokeDasharray="5 4" />}
          {regV.length > 0 && <path d={tramos(xs, regV, Y)} fill="none" stroke={COLOR.regla} strokeWidth="1.5" strokeDasharray="5 4" />}
          <path d={camino(xs, venta.map(Y))} fill="none" stroke={COLOR.venta} strokeWidth="2" strokeLinejoin="round" />
          <path d={camino(xs, compra.map(Y))} fill="none" stroke={COLOR.compra} strokeWidth="2" strokeLinejoin="round" />
          <circle cx={xs[n - 1]} cy={Y(compra[n - 1])} r="5" fill={COLOR.compra} stroke="#fff" strokeWidth="2" />
          {disparos.filter((d) => Date.parse(d.instante) >= t[0]).map((d) => (
            <circle key={d.instante + d.regla_id} cx={X(Date.parse(d.instante))} cy={Y(aNumero(d.precio))} r="5" fill={COLOR.regla} stroke="#fff" strokeWidth="2" />
          ))}
          {idx !== null && (
            <g>
              <line x1={xs[idx]} x2={xs[idx]} y1={T} y2={H - B} stroke="#170B33" />
              <circle cx={xs[idx]} cy={Y(compra[idx])} r="5" fill={COLOR.compra} stroke="#fff" strokeWidth="2" />
              <circle cx={xs[idx]} cy={Y(venta[idx])} r="5" fill={COLOR.venta} stroke="#fff" strokeWidth="2" />
            </g>
          )}
        </svg>
        <div
          className={css.area}
          style={{ left: L, top: T, width: W - L - R, height: H - T - B }}
          tabIndex={0}
          role="slider"
          aria-label="Explorar valores con las flechas"
          aria-valuemin={0}
          aria-valuemax={n - 1}
          aria-valuenow={idx ?? n - 1}
          aria-valuetext={sel ? `${fechaDiaSemana(sel.instante)}, ${hora(sel.instante)}: compra ${formatoNumero(sel.compra, 2)}, venta ${formatoNumero(sel.venta, 2)}` : undefined}
          onPointerMove={(e: PointerEvent<HTMLDivElement>) => setIdx(cercano(e, xs, L))}
          onPointerDown={(e: PointerEvent<HTMLDivElement>) => setIdx(cercano(e, xs, L))}
          onPointerLeave={(e) => { if (e.pointerType === 'mouse') setIdx(null) }}
          onFocus={() => setIdx((i) => i ?? n - 1)}
          onBlur={() => setIdx(null)}
          onKeyDown={(e: KeyboardEvent) => {
            if (e.key === 'ArrowRight') { setIdx((i) => Math.min(n - 1, (i ?? n - 1) + 1)); e.preventDefault() }
            if (e.key === 'ArrowLeft') { setIdx((i) => Math.max(0, (i ?? n - 1) - 1)); e.preventDefault() }
          }}
        />
        {sel && idx !== null && (
          <div className={css.tip} style={{ left: xs[idx] > W - 170 ? xs[idx] - 160 : xs[idx] + 12, top: 8 }} aria-hidden="true">
            <div className={css.tipH}>{fechaDiaSemana(sel.instante)}, {hora(sel.instante)}</div>
            <div className={css.tipR}><i style={{ background: COLOR.compra }} /><span className={`${css.tipV} num`}>{formatoNumero(sel.compra, 2)}</span><span>compra</span></div>
            <div className={css.tipR}><i style={{ background: COLOR.venta }} /><span className={`${css.tipV} num`}>{formatoNumero(sel.venta, 2)}</span><span>venta</span></div>
            <div className={css.tipH} style={{ margin: '2px 0 0' }}>Costo {formatoNumero(String(((compra[idx] - venta[idx]) / compra[idx]) * 100), 1)} %</div>
            {disparoSel && <div className={css.tipH} style={{ color: '#7EF2C8' }}>Se activó tu regla</div>}
          </div>
        )}
      </>
    )
  }

  return <div ref={caja} className={css.tGraf} style={{ height: H }}>{contenido}</div>
}

function cercano(e: PointerEvent<HTMLDivElement>, xs: number[], L: number) {
  const r = e.currentTarget.getBoundingClientRect()
  const px = e.clientX - r.left + L
  let b = 0, bd = Infinity
  xs.forEach((x, i) => { const d = Math.abs(x - px); if (d < bd) { bd = d; b = i } })
  return b
}

/** Leyenda con muestras de línea (Compra, Venta, Promedio, Tu regla). */
export function LeyendaTasa({ conRegla = true, conDisparos = false }: { conRegla?: boolean; conDisparos?: boolean }) {
  return (
    <div className={css.leyenda}>
      <span><i className={css.lk} style={{ background: COLOR.compra }} />Compra</span>
      <span><i className={css.lk} style={{ background: COLOR.venta }} />Venta</span>
      <span><i className={css.lk} style={{ background: 'rgba(91,47,224,.16)', height: 8 }} />Costo</span>
      <span><i className={css.lk} style={{ background: COLOR.promedio, height: 1 }} />Promedio 7 días</span>
      {conRegla && <span><i className={css.lk} style={{ background: `repeating-linear-gradient(90deg,${COLOR.regla} 0 4px,transparent 4px 7px)` }} />Tu regla</span>}
      {conDisparos && <span><i className={css.pt} />Se activó</span>}
    </div>
  )
}
