import css from './Interruptor.module.css'

interface Props {
  activo: boolean
  alCambiar: (v: boolean) => void
  etiqueta: string
  deshabilitado?: boolean
}

/** Interruptor con role="switch". */
export function Interruptor({ activo, alCambiar, etiqueta, deshabilitado }: Props) {
  return (
    <button
      type="button"
      role="switch"
      className={css.interruptor}
      aria-checked={activo}
      aria-label={etiqueta}
      disabled={deshabilitado}
      onClick={() => alCambiar(!activo)}
    />
  )
}
