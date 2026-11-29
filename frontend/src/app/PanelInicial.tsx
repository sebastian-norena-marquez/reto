import { useHoy } from '../shared/api/consultas'
import { useEscritorio } from '../shared/hooks/useMedia'
import { Vista } from '../shared/componentes/Hoja'
import { Cargando } from '../shared/componentes/Estados'
import { PropuestaDetalle } from '../features/propuesta/PropuestaVista'
import v from '../shared/estilos/vista.module.css'

/** En escritorio, la raíz muestra en el panel la primera propuesta activa. En móvil no hay hoja. */
export function PanelInicial() {
  const escritorio = useEscritorio()
  const { data, isPending } = useHoy()
  if (!escritorio) return null
  if (isPending) return <Vista><Cargando /></Vista>
  const primera = data?.propuestas[0]
  if (primera) return <PropuestaDetalle id={primera.id} />
  return (
    <Vista>
      <h2 className={v.hVista}>Nada que aprobar hoy</h2>
      <p className={v.lineaDato}>El agente sigue vigilando la tasa. Te aviso cuando algo cumpla tus reglas.</p>
    </Vista>
  )
}
