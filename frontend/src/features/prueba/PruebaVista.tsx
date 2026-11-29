import { useState, type KeyboardEvent, type PointerEvent } from 'react'
import { usePrueba } from '../../shared/api/consultas'
import type { OperacionHistorica, PruebaHistorica } from '../../shared/api/tipos'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { aNumero, esNegativo } from '../../shared/formato/decimal'
import { formatoMonto, formatoNumero, partes } from '../../shared/formato/formato'
import { useAncho } from '../../shared/hooks/useAncho'
import { useEscritorio } from '../../shared/hooks/useMedia'
import v from '../../shared/estilos/vista.module.css'
import g from '../../shared/componentes/Graficas.module.css'
import css from './Prueba.module.css'

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
const C = { trm: '#5B2FE0', gano: '#00B37E', perdio: '#E8603C', rejilla: '#F3F1F9', eje: '#6E6887' }

/** "28 nov 2025" (el año solo si no es el de la última fecha) */
function fechaPrueba(f: string, anioFinal: number): string {
  const p = partes(f)
  return `${p.dia} ${MESES[p.mes - 1]}${p.anio !== anioFinal ? ` ${p.anio}` : ''}`
}

const dias = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000)

/** Prueba histórica: ¿me habrían servido mis reglas el último año? */
export function PruebaVista() {
  const { data, error, isPending, refetch } = usePrueba()
  const escritorio = useEscritorio()
  return (
    <Vista>
      <h2 className={v.hVista}>Si hubieras usado tus reglas el último año</h2>
      {isPending ? <Cargando texto="Probando tus reglas…" /> : error || !data ? <ErrorVista error={error} alReintentar={() => void refetch()} /> : data.conversiones === 0 ? (
        <p className={v.mensaje}>Con estas reglas no habría convertido nada en el año.</p>
      ) : (
        <Contenido d={data} tablaAbierta={escritorio} />
      )}
    </Vista>
  )
}

function Contenido({ d, tablaAbierta }: { d: PruebaHistorica; tablaAbierta: boolean }) {
  const anio = partes(d.hasta ?? d.operaciones[d.operaciones.length - 1].venta_fecha).anio
  return (
    <>
      <div className={css.resultado}>
        <span className={`${css.res} ${esNegativo(d.neto) ? css.neg : css.pos} num`}>{formatoMonto(d.neto, 'COP', { signo: true, aMiles: true })}</span>
        <span>neto, después de costos</span>
      </div>
      <p className={css.conteo}>
        {d.conversiones} {d.conversiones === 1 ? 'conversión' : 'conversiones'} · {d.ganadoras} {d.ganadoras === 1 ? 'ganó' : 'ganaron'} · {d.perdedoras} {d.perdedoras === 1 ? 'perdió' : 'perdieron'}
      </p>
      <div className={g.leyenda}>
        <span><i className={g.lk} style={{ background: C.trm }} />Dólar (TRM)</span>
        <span><i className={css.pt} style={{ background: '#fff', boxShadow: `inset 0 0 0 2.5px ${C.trm}` }} />Compra</span>
        <span><i className={css.pt} style={{ background: C.gano }} />Venta que ganó</span>
        <span><i className={css.pt} style={{ background: C.perdio }} />Venta que perdió</span>
      </div>
      <GraficaPrueba d={d} anio={anio} />
      <p className={css.nota}>
        Fuente: {d.fuente}. No son datos de Belo. Cada conversión: {formatoMonto(d.monto_por_operacion)}, con el costo de ida y vuelta y el rendimiento que dejas en pesos.
      </p>
      <details className={css.tabla} open={tablaAbierta || undefined}>
        <summary>Ver las {d.conversiones} conversiones</summary>
        <table>
          <thead><tr><th>Compra</th><th>Venta</th><th>Resultado</th></tr></thead>
          <tbody className="num">
            {d.operaciones.map((o) => (
              <tr key={o.compra_fecha + o.venta_fecha}>
                <td>{fechaPrueba(o.compra_fecha, anio)} · {formatoNumero(o.compra_tasa, 2)}</td>
                <td>{fechaPrueba(o.venta_fecha, anio)} · {formatoNumero(o.venta_tasa, 2)}</td>
                <td className={o.gano ? css.pos : css.neg}>{formatoMonto(o.resultado, 'COP', { signo: true, aMiles: true })}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  )
}

/**
 * TRM diaria del año con cada conversión encima: tramo resaltado de la compra a la venta, compra hueca
 * y venta en verde (ganó) o coral (perdió), las dos sobre la línea en su fecha.
 */
function GraficaPrueba({ d, anio }: { d: PruebaHistorica; anio: number }) {
  const [caja, W] = useAncho<HTMLDivElement>()
  const [idx, setIdx] = useState<number | null>(null)
  const H = 210, L = 4, R = 44, T = 12, B = 26

  const puntos = d.serie.map((p) => ({ f: p.fecha, v: aNumero(p.trm) }))
  const trmDe = new Map(puntos.map((p) => [p.f, p.v]))
  const n = puntos.length
  let contenido = null
  if (W > 0 && n > 1) {
    const f0 = puntos[0].f
    const total = Math.max(1, dias(f0, puntos[n - 1].f))
    const vals = puntos.map((p) => p.v)
    let mn = Math.min(...vals), mx = Math.max(...vals)
    const pad = (mx - mn) * 0.08
    mn -= pad; mx += pad
    const X = (f: string) => L + (dias(f0, f) / total) * (W - L - R)
    const Y = (x: number) => T + ((mx - x) / (mx - mn)) * (H - T - B)
    const camino = (ps: { f: string; v: number }[]) => ps.map((p, i) => `${i ? 'L' : 'M'}${X(p.f).toFixed(1)} ${Y(p.v).toFixed(1)}`).join('')
    const rejilla: number[] = []
    for (let r = Math.ceil(mn / 100) * 100; r <= mx; r += 100) rejilla.push(r)
    // eje x: el 1 de cada trimestre
    const marcas = puntos.filter((p) => { const q = partes(p.f); return q.dia === 1 && (q.mes - 1) % 3 === 0 })
      .map((p) => { const q = partes(p.f); return { x: X(p.f), t: MESES[q.mes - 1] + (q.mes === 1 ? ` ${String(q.anio).slice(2)}` : '') } })
      .filter((m) => m.x > 14 && m.x < W - R - 14)
    const tramo = (o: OperacionHistorica) => puntos.filter((p) => p.f >= o.compra_fecha && p.f <= o.venta_fecha)
    // la marca va sobre la línea (la TRM de ese día); la tasa con margen está en la tabla
    const enLinea = (f: string, tasa: string) => Y(trmDe.get(f) ?? aNumero(tasa))
    const sel = idx === null ? null : puntos[idx]
    const cerca = (f: string | undefined, campo: 'compra_fecha' | 'venta_fecha') => f ? d.operaciones.find((o) => Math.abs(dias(o[campo], f)) <= 2) : undefined
    const compraSel = cerca(sel?.f, 'compra_fecha')
    const ventaSel = cerca(sel?.f, 'venta_fecha')
    const xs = puntos.map((p) => X(p.f))
    const mover = (e: PointerEvent<HTMLDivElement>) => {
      const r = e.currentTarget.getBoundingClientRect()
      const px = e.clientX - r.left + L
      let b = 0, bd = Infinity
      xs.forEach((x, i) => { const dd = Math.abs(x - px); if (dd < bd) { bd = dd; b = i } })
      setIdx(b)
    }
    contenido = (
      <>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Dólar del último año con ${d.conversiones} conversiones sugeridas. La tabla de conversiones está debajo.`}>
          {rejilla.map((r) => (
            <g key={r}>
              <line x1={L} x2={W - R} y1={Y(r)} y2={Y(r)} stroke={C.rejilla} />
              <text x={W - R + 6} y={Y(r) + 4} fontSize="11" fill={C.eje}>{formatoNumero(String(r))}</text>
            </g>
          ))}
          {marcas.map((m) => <text key={m.x} x={m.x} y={H - 8} fontSize="11" fill={C.eje} textAnchor="middle">{m.t}</text>)}
          <path d={camino(puntos)} fill="none" stroke={C.trm} strokeWidth="2" strokeLinejoin="round" />
          {d.operaciones.map((o) => {
            const col = o.gano ? C.gano : C.perdio
            return (
              <g key={o.compra_fecha + o.venta_fecha}>
                <path d={camino(tramo(o))} fill="none" stroke={col} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                <circle cx={X(o.compra_fecha)} cy={enLinea(o.compra_fecha, o.compra_tasa)} r="5" fill="#fff" stroke={C.trm} strokeWidth="2.5" />
                <circle cx={X(o.venta_fecha)} cy={enLinea(o.venta_fecha, o.venta_tasa)} r="5" fill={col} stroke="#fff" strokeWidth="2" />
              </g>
            )
          })}
          {sel && (
            <g>
              <line x1={X(sel.f)} x2={X(sel.f)} y1={T} y2={H - B} stroke="#170B33" />
              <circle cx={X(sel.f)} cy={Y(sel.v)} r="5" fill={C.trm} stroke="#fff" strokeWidth="2" />
            </g>
          )}
        </svg>
        <div
          className={g.area}
          style={{ left: L, top: T, width: W - L - R, height: H - T - B }}
          tabIndex={0}
          role="slider"
          aria-label="Explorar el año con las flechas"
          aria-valuemin={0}
          aria-valuemax={n - 1}
          aria-valuenow={idx ?? n - 1}
          aria-valuetext={sel ? `${fechaPrueba(sel.f, anio)}: ${formatoNumero(String(sel.v), 2)}` : undefined}
          onPointerMove={mover}
          onPointerDown={mover}
          onPointerLeave={(e) => { if (e.pointerType === 'mouse') setIdx(null) }}
          onFocus={() => setIdx((i) => i ?? n - 1)}
          onBlur={() => setIdx(null)}
          onKeyDown={(e: KeyboardEvent) => {
            const paso = e.shiftKey ? 30 : 1
            if (e.key === 'ArrowRight') { setIdx((i) => Math.min(n - 1, (i ?? n - 1) + paso)); e.preventDefault() }
            if (e.key === 'ArrowLeft') { setIdx((i) => Math.max(0, (i ?? n - 1) - paso)); e.preventDefault() }
          }}
        />
        {sel && (
          <div className={g.tip} style={{ left: X(sel.f) > W - 150 ? X(sel.f) - 140 : X(sel.f) + 12, top: 8 }} aria-hidden="true">
            <div className={g.tipH}>{fechaPrueba(sel.f, anio)}</div>
            <div className={`${g.tipV} num`}>{formatoNumero(String(sel.v), 2)}</div>
            {compraSel && <div>Compra sugerida</div>}
            {ventaSel && <div className="num">Venta: {formatoMonto(ventaSel.resultado, 'COP', { signo: true, aMiles: true })}</div>}
          </div>
        )}
      </>
    )
  }
  return <div ref={caja} className={g.tGraf} style={{ height: H, marginTop: 14 }}>{contenido}</div>
}
