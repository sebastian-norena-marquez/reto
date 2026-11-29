import { createBrowserRouter } from 'react-router'
import { Layout } from './Layout'
import { PanelInicial } from './PanelInicial'
import { Inicio } from '../features/inicio/Inicio'
import { PropuestaVista } from '../features/propuesta/PropuestaVista'
import { TasaVista } from '../features/tasa/TasaVista'
import { PagosVista } from '../features/pagos/PagosVista'
import { MovimientoForm } from '../features/pagos/MovimientoForm'
import { ReglasLista } from '../features/reglas/ReglasLista'
import { ReglaEditor } from '../features/reglas/ReglaEditor'
import { ActividadVista } from '../features/actividad/ActividadVista'
import { PruebaVista } from '../features/prueba/PruebaVista'
import { AjustesVista } from '../features/ajustes/AjustesVista'
import { IAVista } from '../features/ajustes/IAVista'
import { McpVista } from '../features/ajustes/McpVista'
import { PreguntarVista } from '../features/preguntar/PreguntarVista'

export interface DatosRuta {
  /** nombre accesible de la hoja o panel */
  titulo: string
  /** pestaña marcada */
  seccion: 'hoy' | 'tasa' | 'pagos' | 'reglas' | null
}

const h = (titulo: string, seccion: DatosRuta['seccion']): { handle: DatosRuta } => ({ handle: { titulo, seccion } })

export const router = createBrowserRouter([
  { path: '/inicio', element: <Inicio /> },
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <PanelInicial />, ...h('Propuesta', 'hoy') },
      { path: 'propuestas/:id', element: <PropuestaVista />, ...h('Propuesta', 'hoy') },
      { path: 'tasa', element: <TasaVista />, ...h('Tasa', 'tasa') },
      { path: 'pagos', element: <PagosVista />, ...h('Pagos', 'pagos') },
      { path: 'pagos/nuevo', element: <MovimientoForm tipo="pago" />, ...h('Nuevo pago', 'pagos') },
      { path: 'pagos/:id', element: <MovimientoForm tipo="pago" />, ...h('Editar pago', 'pagos') },
      { path: 'entradas/nueva', element: <MovimientoForm tipo="entrada" />, ...h('Nueva entrada', 'pagos') },
      { path: 'entradas/:id', element: <MovimientoForm tipo="entrada" />, ...h('Editar entrada', 'pagos') },
      { path: 'reglas', element: <ReglasLista />, ...h('Reglas', 'reglas') },
      { path: 'reglas/nueva', element: <ReglaEditor />, ...h('Nueva regla', 'reglas') },
      { path: 'reglas/:id', element: <ReglaEditor />, ...h('Editar regla', 'reglas') },
      { path: 'actividad', element: <ActividadVista />, ...h('Actividad', null) },
      { path: 'prueba', element: <PruebaVista />, ...h('Prueba con el último año', null) },
      { path: 'ajustes', element: <AjustesVista />, ...h('Ajustes', null) },
      { path: 'ajustes/ia', element: <IAVista />, ...h('Conecta tu IA', null) },
      { path: 'ajustes/mcp', element: <McpVista />, ...h('Enlaza tu IA a Kairo', null) },
      { path: 'preguntar', element: <PreguntarVista />, ...h('Pregúntale a Kairo', 'hoy') },
      { path: '*', element: <PanelInicial />, ...h('Propuesta', 'hoy') },
    ],
  },
])
