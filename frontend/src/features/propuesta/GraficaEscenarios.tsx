import type { KeyboardEvent, PointerEvent } from 'react'
import { useId, useRef } from 'react'
import { useAncho } from '../../shared/hooks/useAncho'
import { formatoNumero } from '../../shared/formato/formato'
import css from './Propuesta.module.css'

interface Props {
  /** dólares que recibes */
  usd: number
  /** pesos que conviertes */
  monto: number
  empate: number
  aviso: number | null
  desde: number
  hasta: number
  /** tasa de venta marcada */
  valor: number
  alCambiar: (v: number) => void
  /** texto del resultado para lectores de pantalla */
  textoValor: string
}

const H = 184
const L = 4, R = 4, T = 24, B = 22

/**
 * Resultado al volver a pesos según la tasa de venta: verde arriba del empate, coral abajo.
 * El punto se mueve arrastrando o con las flechas (pasos de 10).
 */
export function GraficaEscenarios({ usd, monto, empate, aviso, desde, hasta, valor, alCambiar, textoValor }: Props) {
  const [caja, W] = useAncho<HTMLDivElement>()
  const arrastrando = useRef(false)
  const f = (v: number) => usd * v - monto
  const y0 = Math.min(f(desde), 0) * 1.05
  const y1 = Math.max(f(hasta), 0) * 1.1
  const X = (v: number) => L + ((v - desde) / (hasta - desde)) * (W - L - R)
  const Y = (r: number) => T + ((y1 - r) / (y1 - y0)) * (H - T - B)

  const desdePuntero = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    const px = (e.clientX - r.left) * (W / r.width)
    const v = desde + ((px - L) / (W - L - R)) * (hasta - desde)
    alCambiar(Math.round(Math.max(desde, Math.min(hasta, v)) / 5) * 5)
  }
  const teclas = (e: KeyboardEvent) => {
    const paso = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 10 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -10 : 0
    if (!paso) return
    e.preventDefault()
    alCambiar(Math.max(desde, Math.min(hasta, Math.round(valor) + paso)))
  }

  const r = f(valor)
  const col = r >= 0 ? '#00B37E' : '#E8603C'
  const medio = Math.round((desde + hasta) / 200) * 100
  const linea = `M${X(desde)} ${Y(f(desde))}L${X(hasta)} ${Y(f(hasta))}`
  const area = `${linea}L${X(hasta)} ${Y(0)}L${X(desde)} ${Y(0)}Z`
  const id = 'e' + useId().replace(/[^a-zA-Z0-9]/g, '')

  return (
    <div ref={caja} className={css.escGraf}>
      {W > 0 && (
        <svg
          width={W} height={H} viewBox={`0 0 ${W} ${H}`}
          role="slider" tabIndex={0}
          aria-label="Dólar de venta al volver a pesos. Usa las flechas"
          aria-valuemin={desde} aria-valuemax={hasta} aria-valuenow={Math.round(valor)} aria-valuetext={textoValor}
          onPointerDown={(e) => { arrastrando.current = true; e.currentTarget.setPointerCapture(e.pointerId); desdePuntero(e) }}
          onPointerMove={(e) => { if (arrastrando.current) desdePuntero(e) }}
          onPointerUp={() => { arrastrando.current = false }}
          onPointerCancel={() => { arrastrando.current = false }}
          onKeyDown={teclas}
        >
          <defs>
            <clipPath id={`${id}a`}><rect x="0" y="0" width={W} height={Y(0)} /></clipPath>
            <clipPath id={`${id}b`}><rect x="0" y={Y(0)} width={W} height={H} /></clipPath>
          </defs>
          {[desde, medio, hasta].map((v) => (
            <text key={v} x={Math.min(Math.max(X(v), 16), W - 16)} y={H - 5} fontSize="11" fill="#6E6887" textAnchor="middle">{formatoNumero(String(v))}</text>
          ))}
          <path d={area} fill="rgba(0,179,126,.14)" clipPath={`url(#${id}a)`} />
          <path d={area} fill="rgba(232,96,60,.12)" clipPath={`url(#${id}b)`} />
          <line x1={L} x2={W - R} y1={Y(0)} y2={Y(0)} stroke="#E2DEF0" />
          {aviso !== null && (
            <g>
              <line x1={X(aviso)} x2={X(aviso)} y1={T - 6} y2={H - B} stroke="#EEEBF6" />
              <text x={X(aviso) - 3} y={T - 10} fontSize="11" fill="#6E6887">aviso {formatoNumero(String(aviso))}</text>
            </g>
          )}
          <line x1={X(empate)} x2={X(empate)} y1={T - 6} y2={H - B} stroke="#EEEBF6" />
          <text x={X(empate)} y={T - 10} fontSize="11" fill="#6E6887" textAnchor="middle">empate {formatoNumero(String(Math.round(empate)))}</text>
          <path d={linea} stroke="#00B37E" strokeWidth="2.5" fill="none" clipPath={`url(#${id}a)`} />
          <path d={linea} stroke="#E8603C" strokeWidth="2.5" fill="none" clipPath={`url(#${id}b)`} />
          {/* "ganas" dentro del triángulo verde, "pierdes" dentro del coral */}
          <text x={X(empate + (hasta - empate) * 0.3)} y={Y(0) - 6} fontSize="11" fill="#007A55" fontWeight="600">ganas</text>
          <text x={X(desde + (empate - desde) * 0.3)} y={Y(0) + 15} fontSize="11" fill="#B5401F" fontWeight="600">pierdes</text>
          <line x1={X(valor)} x2={X(valor)} y1={Y(r)} y2={Y(0)} stroke={col} strokeWidth="2" />
          <circle cx={X(valor)} cy={Y(r)} r="7" fill={col} stroke="#fff" strokeWidth="2.5" />
        </svg>
      )}
    </div>
  )
}
