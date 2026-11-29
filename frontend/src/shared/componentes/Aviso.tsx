import { useCallback, useRef, useState, type ReactNode } from 'react'
import { ContextoAviso } from './avisoContexto'
import css from './Aviso.module.css'

/** Proveedor del aviso (toast). Se anuncia con role="status". */
export function ProveedorAviso({ children }: { children: ReactNode }) {
  const [mensaje, setMensaje] = useState('')
  const [visible, setVisible] = useState(false)
  const t = useRef<number | undefined>(undefined)

  const avisar = useCallback((m: string) => {
    setMensaje(m)
    setVisible(true)
    window.clearTimeout(t.current)
    t.current = window.setTimeout(() => setVisible(false), 2600)
  }, [])

  return (
    <ContextoAviso.Provider value={avisar}>
      {children}
      <div className={`${css.aviso} ${visible ? css.ver : ''}`} role="status" aria-live="polite">
        {mensaje}
      </div>
    </ContextoAviso.Provider>
  )
}
