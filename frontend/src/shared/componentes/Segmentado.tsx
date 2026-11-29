import css from './Segmentado.module.css'

export interface Opcion<T extends string | number> {
  valor: T
  etiqueta: string
}

interface Props<T extends string | number> {
  opciones: Opcion<T>[]
  /** null: ninguna marcada (p. ej. el escenario se movió a mano en la gráfica) */
  valor: T | null
  alCambiar: (v: T) => void
  etiqueta: string
  /** ancho: ocupa toda la fila (escenarios, editor de huecos). compacto: rango de tiempo */
  variante?: 'ancho' | 'compacto' | 'editor'
  className?: string
}

/** Selector segmentado con botones `aria-pressed`, como en el prototipo. */
export function Segmentado<T extends string | number>({ opciones, valor, alCambiar, etiqueta, variante = 'ancho', className }: Props<T>) {
  return (
    <div className={`${css[variante]} ${className ?? ''}`} role="group" aria-label={etiqueta}>
      {opciones.map((o) => (
        <button key={String(o.valor)} type="button" aria-pressed={o.valor === valor} onClick={() => alCambiar(o.valor)}>
          {o.etiqueta}
        </button>
      ))}
    </div>
  )
}
