import { useEffect, useRef, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { useEscritorio } from '../hooks/useMedia'
import { IcCerrar } from './Iconos'
import css from './Hoja.module.css'

interface PropsHoja {
  abierta: boolean
  alCerrar: () => void
  /** nombre accesible del diálogo */
  titulo: string
  children: ReactNode
}

const ENFOCABLES = 'a[href],button:not([disabled]),textarea,input,select,[tabindex]:not([tabindex="-1"])'

/**
 * Hoja inferior en móvil (diálogo modal con velo, asa para arrastrar y Escape) y
 * panel de detalle fijo en escritorio (≥ 1024 px). El contenido es el mismo.
 */
export function Hoja({ abierta, alCerrar, titulo, children }: PropsHoja) {
  const escritorio = useEscritorio()
  const hoja = useRef<HTMLDivElement>(null)
  const cerrar = useRef<HTMLButtonElement>(null)
  const focoPrevio = useRef<HTMLElement | null>(null)
  const arrastre = useRef<{ y0: number; dy: number } | null>(null)
  const modal = !escritorio && abierta

  useEffect(() => {
    if (!modal) return
    focoPrevio.current = document.activeElement as HTMLElement | null
    document.body.style.overflow = 'hidden'
    const t = window.setTimeout(() => {
      if (!hoja.current?.contains(document.activeElement)) cerrar.current?.focus({ preventScroll: true })
    }, 380)
    return () => {
      window.clearTimeout(t)
      document.body.style.overflow = ''
      focoPrevio.current?.focus?.({ preventScroll: true })
    }
  }, [modal])

  const teclas = (e: KeyboardEvent) => {
    if (!modal) return
    if (e.key === 'Escape') { e.stopPropagation(); alCerrar(); return }
    if (e.key !== 'Tab' || !hoja.current) return
    const lista = [...hoja.current.querySelectorAll<HTMLElement>(ENFOCABLES)].filter((x) => x.offsetParent !== null)
    if (!lista.length) return
    const [primero, ultimo] = [lista[0], lista[lista.length - 1]]
    if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus() }
    else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus() }
  }

  const bajar = (e: PointerEvent<HTMLDivElement>) => {
    arrastre.current = { y0: e.clientY, dy: 0 }
    e.currentTarget.setPointerCapture(e.pointerId)
    if (hoja.current) hoja.current.style.transition = 'none'
  }
  const mover = (e: PointerEvent<HTMLDivElement>) => {
    const a = arrastre.current
    if (!a || !hoja.current) return
    a.dy = Math.max(0, e.clientY - a.y0)
    hoja.current.style.transform = `translateY(${a.dy}px)`
  }
  const soltar = () => {
    const a = arrastre.current
    if (!a || !hoja.current) return
    hoja.current.style.transition = ''
    hoja.current.style.transform = ''
    arrastre.current = null
    if (a.dy > 110) alCerrar()
  }

  return (
    <aside className={`${css.detalle} ${abierta ? css.abierta : ''}`} aria-hidden={!escritorio && !abierta} inert={!escritorio && !abierta}>
      <div className={css.velo} onClick={alCerrar} />
      <div
        ref={hoja}
        className={css.hoja}
        role={escritorio ? 'region' : 'dialog'}
        aria-modal={modal || undefined}
        aria-label={titulo}
        onKeyDown={teclas}
      >
        <div className={css.asa} onPointerDown={bajar} onPointerMove={mover} onPointerUp={soltar} onPointerCancel={soltar}>
          <span />
        </div>
        <button ref={cerrar} className={css.cerrar} type="button" onClick={alCerrar} aria-label="Cerrar">
          <IcCerrar />
        </button>
        {children}
      </div>
    </aside>
  )
}

interface PropsVista {
  children: ReactNode
  /** pie fijo (cotización y deslizador, o "Guardar regla") */
  pie?: ReactNode
  className?: string
}

/** Contenido de una vista dentro de la hoja: cuerpo con desplazamiento y pie fijo opcional. */
export function Vista({ children, pie, className }: PropsVista) {
  return (
    <div className={css.vista}>
      <div className={css.scroll}>
        <div className={`${css.cuerpo} ${className ?? ''}`}>{children}</div>
      </div>
      {pie && (
        <div className={css.pie}>
          <div className={css.pieIn}>{pie}</div>
        </div>
      )}
    </div>
  )
}
