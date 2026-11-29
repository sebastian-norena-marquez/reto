import { useEffect, useRef, useState, type MouseEvent, type PointerEvent, type ReactNode } from 'react'
import { useAvisar } from './avisoContexto'
import css from './DeslizaParaAprobar.module.css'

const C = 106.8 // circunferencia del arco (r = 17)

function segundosHasta(vence: string) {
  return Math.max(0, Math.ceil((Date.parse(vence) - Date.now()) / 1000))
}

interface PropsReloj {
  vence: string
  total?: number
  alVencer?: () => void
  children?: (segundos: number) => ReactNode
}

/** Cuenta regresiva circular de la cotización. Llama `alVencer` una vez cuando llega a 0. */
export function CuentaRegresiva({ vence, total = 60, alVencer, children }: PropsReloj) {
  const [seg, setSeg] = useState(() => segundosHasta(vence))
  const avisado = useRef(false)
  const alVencerRef = useRef(alVencer)
  useEffect(() => { alVencerRef.current = alVencer })

  useEffect(() => {
    avisado.current = false
    const tic = () => {
      const s = segundosHasta(vence)
      setSeg(s)
      if (s === 0 && !avisado.current) { avisado.current = true; alVencerRef.current?.() }
    }
    tic()
    const t = window.setInterval(tic, 1000)
    return () => window.clearInterval(t)
  }, [vence])

  const s = Math.min(seg, total)
  return (
    <>
      <div className={css.reloj} aria-hidden="true">
        <svg width="40" height="40" viewBox="0 0 40 40">
          <circle cx="20" cy="20" r="17" fill="none" stroke="var(--pista)" strokeWidth="3.5" />
          <circle
            cx="20" cy="20" r="17" fill="none" stroke="var(--morado)" strokeWidth="3.5" strokeLinecap="round"
            strokeDasharray={C} strokeDashoffset={(C * (1 - s / total)).toFixed(1)}
          />
        </svg>
        <span className="num">{s}</span>
      </div>
      {children?.(s)}
    </>
  )
}

interface PropsDesliza {
  /** nombre accesible de la perilla; incluye qué se aprueba */
  ariaLabel: string
  alAprobar: () => void
  etiqueta?: string
  deshabilitado?: boolean
  /** fila superior: precio cotizado con su cuenta regresiva */
  cotizacion?: { precio: ReactNode; vence: string; alVencer?: () => void } | null
  nota?: ReactNode
}

/**
 * Deslizador para aprobar. Con mouse o dedo hay que llevar la perilla hasta el final;
 * con teclado, Enter o Espacio sobre la perilla aprueban.
 */
export function DeslizaParaAprobar({
  ariaLabel, alAprobar, etiqueta = 'Desliza para aprobar', deshabilitado = false, cotizacion, nota,
}: PropsDesliza) {
  const pista = useRef<HTMLDivElement>(null)
  const estado = useRef({ x0: null as number | null, dx: 0, max: 0, movio: false })
  const [dx, setDx] = useState(0)
  const [maximo, setMaximo] = useState(1)
  const [movio, setMovio] = useState(false)
  const [vuelve, setVuelve] = useState(false)
  const [renovada, setRenovada] = useState(false)
  const avisar = useAvisar()
  const venceAnterior = useRef(cotizacion?.vence)

  useEffect(() => {
    if (cotizacion?.vence && venceAnterior.current && cotizacion.vence !== venceAnterior.current) {
      setRenovada(false)
      requestAnimationFrame(() => setRenovada(true))
    }
    venceAnterior.current = cotizacion?.vence
  }, [cotizacion?.vence])

  const max = () => (pista.current?.clientWidth ?? 0) - 62

  const bajar = (e: PointerEvent<HTMLButtonElement>) => {
    if (deshabilitado) return
    estado.current = { x0: e.clientX, dx: 0, max: max(), movio: false }
    setMaximo(estado.current.max || 1)
    setMovio(false)
    setVuelve(false)
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const mover = (e: PointerEvent<HTMLButtonElement>) => {
    const s = estado.current
    if (s.x0 === null) return
    s.dx = Math.max(0, Math.min(s.max, e.clientX - s.x0))
    if (s.dx > 4 && !s.movio) { s.movio = true; setMovio(true) }
    setDx(s.dx)
  }
  const soltar = () => {
    const s = estado.current
    if (s.x0 === null) return
    s.x0 = null
    if (s.dx >= s.max * 0.88) {
      setDx(s.max)
      window.setTimeout(alAprobar, 160)
    } else {
      setVuelve(true)
      setDx(0)
    }
  }
  const clic = (e: MouseEvent<HTMLButtonElement>) => {
    if (movio || deshabilitado) return
    if (e.detail === 0) alAprobar() // teclado
    else avisar('Desliza el botón hasta el final para aprobar')
  }

  return (
    <div className={css.raiz}>
      {cotizacion && (
        <div className={`${css.cotiz} ${renovada ? css.renovada : ''}`}>
          <CuentaRegresiva vence={cotizacion.vence} alVencer={cotizacion.alVencer}>
            {(s) => (
              <div className={`${css.q} num`}>
                {cotizacion.precio}
                <span>{s > 0 ? `El precio se actualizará en ${s} s` : 'Actualizando el precio…'}</span>
              </div>
            )}
          </CuentaRegresiva>
        </div>
      )}
      <div ref={pista} className={`${css.desliza} ${vuelve ? css.vuelve : ''} ${deshabilitado ? css.apagado : ''}`}>
        <div className={css.relleno} style={{ width: 62 + dx }} />
        <div className={css.rotulo} style={{ opacity: Math.max(0, 1 - dx / (maximo * 0.6)) }}>{etiqueta}</div>
        <button
          className={css.perilla}
          type="button"
          style={{ transform: `translateX(${dx}px)` }}
          aria-label={ariaLabel}
          aria-disabled={deshabilitado || undefined}
          onPointerDown={bajar}
          onPointerMove={mover}
          onPointerUp={soltar}
          onPointerCancel={soltar}
          onClick={clic}
        >
          <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
            <path d="m7 4 5 5-5 5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
      {nota && <p className={css.nota}>{nota}</p>}
    </div>
  )
}
