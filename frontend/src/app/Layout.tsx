import { useState, type ReactNode } from 'react'
import { Link, useLocation, useMatches, useNavigate, useOutlet } from 'react-router'
import { EstadoBelo } from '../shared/componentes/EstadoBelo'
import { MenuMas } from '../shared/componentes/Menu'
import { Hoja } from '../shared/componentes/Hoja'
import { IcTabHoy, IcTabPagos, IcTabReglas, IcTabTasa, Logo } from '../shared/componentes/Iconos'
import { useEscritorio } from '../shared/hooks/useMedia'
import { useRetornoConexion } from '../shared/hooks/useRetornoConexion'
import { Hoy } from '../features/hoy/Hoy'
import type { DatosRuta } from './router'
import css from './Layout.module.css'

const SECCIONES = [
  { id: 'hoy', a: '/', nombre: 'Hoy', Icono: IcTabHoy },
  { id: 'tasa', a: '/tasa', nombre: 'Tasa', Icono: IcTabTasa },
  { id: 'pagos', a: '/pagos', nombre: 'Pagos', Icono: IcTabPagos },
  { id: 'reglas', a: '/reglas', nombre: 'Reglas', Icono: IcTabReglas },
] as const

/**
 * Móvil: Hoy de fondo, las demás rutas abren en la hoja inferior y abajo va la barra de pestañas.
 * Escritorio: barra superior, Hoy a la izquierda (400 px) y la ruta en el panel de la derecha.
 */
export function Layout() {
  const escritorio = useEscritorio()
  useRetornoConexion()
  const { pathname } = useLocation()
  const navegar = useNavigate()
  const outlet = useOutlet()
  const matches = useMatches()
  const datos = (matches[matches.length - 1]?.handle as DatosRuta | undefined) ?? { titulo: 'Kairo', seccion: 'hoy' }

  const enRaiz = pathname === '/'
  const abierta = escritorio || !enRaiz
  // al cerrar en móvil, la hoja baja con el contenido que tenía (se guarda al cambiar de ruta)
  const [guardado, setGuardado] = useState<{ ruta: string; el: ReactNode }>({ ruta: pathname, el: outlet })
  if (!enRaiz && guardado.ruta !== pathname) setGuardado({ ruta: pathname, el: outlet })
  const contenido = enRaiz && !escritorio ? guardado.el : outlet

  const seccion = enRaiz && !escritorio ? 'hoy' : datos.seccion

  return (
    <>
      <header className={css.barra}>
        <Link to="/" className={css.logo}><Logo />Kairo</Link>
        <nav className={css.nav} aria-label="Secciones">
          {SECCIONES.map((s) => (
            <Link key={s.id} to={s.a} aria-current={seccion === s.id ? 'page' : undefined}>{s.nombre}</Link>
          ))}
        </nav>
        <EstadoBelo className={css.beloBarra} />
        <MenuMas claro />
      </header>

      <div className={css.app}>
        <main className={css.lista}>
          <Hoy />
        </main>
        <Hoja abierta={abierta} alCerrar={() => navegar('/')} titulo={datos.titulo}>
          {contenido}
        </Hoja>
      </div>

      <nav className={css.tabs} aria-label="Secciones">
        {SECCIONES.map(({ id, a, nombre, Icono }) => (
          <Link key={id} to={a} className={css.tab} aria-current={seccion === id ? 'page' : undefined}>
            <Icono />
            {nombre}
          </Link>
        ))}
      </nav>
    </>
  )
}
