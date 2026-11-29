import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import css from './Menu.module.css'

const OPCIONES = [
  { a: '/actividad', t: 'Actividad', d: 'M4 5h10M4 9h10M4 13h6' },
  { a: '/prueba', t: 'Prueba histórica', d: 'M3 14 7 9l3 3 5-7' },
  { a: '/ajustes', t: 'Ajustes', d: 'M9 6.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2M3.7 3.7l1.4 1.4M12.9 12.9l1.4 1.4M3.7 14.3l1.4-1.4M12.9 5.1l1.4-1.4' },
]

/** Botón `···` con menú (Actividad, Prueba histórica, Ajustes). Flechas, Escape y foco de vuelta al botón. */
export function MenuMas({ claro = false }: { claro?: boolean }) {
  const [abierto, setAbierto] = useState(false)
  const [pos, setPos] = useState({ top: 0, right: 0 })
  const boton = useRef<HTMLButtonElement>(null)
  const menu = useRef<HTMLDivElement>(null)
  const navegar = useNavigate()

  useEffect(() => {
    if (!abierto) return
    menu.current?.querySelector<HTMLButtonElement>('button')?.focus()
    const fuera = (e: PointerEvent) => {
      if (!menu.current?.contains(e.target as Node) && !boton.current?.contains(e.target as Node)) setAbierto(false)
    }
    document.addEventListener('pointerdown', fuera)
    return () => document.removeEventListener('pointerdown', fuera)
  }, [abierto])

  const abrir = () => {
    const r = boton.current!.getBoundingClientRect()
    setPos({ top: r.bottom + 8, right: Math.max(12, window.innerWidth - r.right) })
    setAbierto((x) => !x)
  }
  const cerrar = () => { setAbierto(false); boton.current?.focus() }
  const teclas = (e: KeyboardEvent) => {
    const items = [...(menu.current?.querySelectorAll<HTMLButtonElement>('button') ?? [])]
    const i = items.indexOf(document.activeElement as HTMLButtonElement)
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cerrar() }
    if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length]?.focus() }
    if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length]?.focus() }
    if (e.key === 'Tab') setAbierto(false)
  }

  return (
    <>
      <button
        ref={boton}
        type="button"
        className={`${css.boton} ${claro ? css.claro : ''}`}
        aria-haspopup="menu"
        aria-expanded={abierto}
        aria-label="Más: actividad, prueba histórica y ajustes"
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); abrir() }}
      >
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
          <circle cx="3.5" cy="9" r="1.6" fill="currentColor" /><circle cx="9" cy="9" r="1.6" fill="currentColor" /><circle cx="14.5" cy="9" r="1.6" fill="currentColor" />
        </svg>
      </button>
      {abierto && (
        <div ref={menu} className={css.menu} role="menu" style={{ top: pos.top, right: pos.right }} onKeyDown={teclas}>
          {OPCIONES.map((o) => (
            <button key={o.a} type="button" role="menuitem" onClick={() => { setAbierto(false); navegar(o.a) }}>
              <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d={o.d} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
              {o.t}
            </button>
          ))}
        </div>
      )}
    </>
  )
}
