import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { IcFlecha } from './Iconos'
import css from './Fila.module.css'

interface PropsFila {
  /** día del mes a la izquierda (calendario de pagos) */
  dia?: ReactNode
  titulo: ReactNode
  detalle?: ReactNode
  tono?: 'normal' | 'aviso'
  valor?: ReactNode
  valorDetalle?: ReactNode
  /** contenido a la derecha en vez del valor (p. ej. un interruptor) */
  final?: ReactNode
  className?: string
}

/** Fila de datos (monedas, calendario, reglas). Va dentro de <Filas>. */
export function Fila({ dia, titulo, detalle, tono = 'normal', valor, valorDetalle, final, className }: PropsFila) {
  return (
    <li className={`${css.fila} ${className ?? ''}`}>
      {dia !== undefined && <span className={`${css.dia} num`}>{dia}</span>}
      <span className={css.que}>
        {typeof titulo === 'string' ? <b>{titulo}</b> : titulo}
        {detalle && <span className={tono === 'aviso' ? css.av : undefined}>{detalle}</span>}
      </span>
      {valor !== undefined && (
        <span className={`${css.val} num`}>
          {valor}
          {valorDetalle && <small>{valorDetalle}</small>}
        </span>
      )}
      {final}
    </li>
  )
}

export function Filas({ children, etiqueta }: { children: ReactNode; etiqueta?: string }) {
  return <ul className={css.filas} aria-label={etiqueta}>{children}</ul>
}

interface PropsFilaAccion {
  a: string
  icono: ReactNode
  titulo: ReactNode
  estado: ReactNode
  tonoEstado?: 'normal' | 'morado' | 'ok'
  seleccionada?: boolean
  ariaLabel?: string
}

/** Fila tocable de Hoy: icono, título, estado y flecha. Lleva a una ruta. */
export function FilaAccion({ a, icono, titulo, estado, tonoEstado = 'normal', seleccionada, ariaLabel }: PropsFilaAccion) {
  return (
    <li>
      <Link to={a} className={`${css.item} ${seleccionada ? css.sel : ''}`} aria-label={ariaLabel} aria-current={seleccionada ? 'true' : undefined}>
        <span className={css.ic} aria-hidden="true">{icono}</span>
        <span className={css.itemTxt}>
          <span className={css.itemTit}>{titulo}</span>
          <span className={`${css.itemEst} ${tonoEstado !== 'normal' ? css[tonoEstado] : ''}`}>{estado}</span>
        </span>
        <IcFlecha className={css.flecha} />
      </Link>
    </li>
  )
}
