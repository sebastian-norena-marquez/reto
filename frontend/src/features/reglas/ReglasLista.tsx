import { useEffect, useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import { useGuardarRegla, useReglas } from '../../shared/api/consultas'
import type { Regla } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Fila, Filas } from '../../shared/componentes/Fila'
import { Vista } from '../../shared/componentes/Hoja'
import { IcMas } from '../../shared/componentes/Iconos'
import { Interruptor } from '../../shared/componentes/Interruptor'
import { veces } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import { textoRegla } from './frases'
import css from './Reglas.module.css'

export interface EstadoNavReglas {
  /** id de la regla recién guardada: va resaltada y con el foco */
  nueva?: string
}

/** Reglas: ¿qué vigila el agente? Cada regla como frase, con interruptor. */
export function ReglasLista() {
  const { data, error, isPending, refetch } = useReglas()
  const guardar = useGuardarRegla()
  const avisar = useAvisar()
  const navegar = useNavigate()
  const { state } = useLocation() as { state: EstadoNavReglas | null }
  const lista = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!state?.nueva || !data) return
    const b = lista.current?.querySelector<HTMLButtonElement>(`[data-regla="${state.nueva}"]`)
    b?.focus({ preventScroll: true })
  }, [state?.nueva, data])

  const alternar = (r: Regla) => {
    const { id, activa } = r
    if (!id) return
    guardar.mutate(
      { id, regla: { activa: !activa } },
      { onSuccess: () => avisar(!activa ? 'Regla activada' : 'Regla pausada'), onError: (e) => avisar(textoError(e)) },
    )
  }

  return (
    <Vista>
      <h2 className={v.hVista}>Tus reglas</h2>
      {isPending ? <Cargando /> : error || !data ? <ErrorVista error={error} alReintentar={() => void refetch()} /> : (
        <div ref={lista}>
          <Filas>
            {data.map((r) => {
              const texto = r.frase || textoRegla(r)
              const nueva = state?.nueva === r.id
              const pendiente = guardar.isPending && guardar.variables?.id === r.id
              return (
                <Fila
                  key={r.id ?? texto}
                  className={nueva ? css.nueva : undefined}
                  titulo={
                    <button type="button" className={css.reglaAbrir} data-regla={r.id} aria-label={`Editar: ${texto}`} onClick={() => navegar(`/reglas/${r.id}`)}>
                      <b>{texto}</b>
                      {r.veces_30d !== null && (
                        <span>{nueva ? 'Se habría activado ' : 'Se activó '}{veces(r.veces_30d)} en 30 días</span>
                      )}
                    </button>
                  }
                  final={
                    <Interruptor
                      activo={pendiente && guardar.variables ? Boolean(guardar.variables.regla.activa) : r.activa}
                      etiqueta={`Activa: ${texto}`}
                      alCambiar={() => alternar(r)}
                      deshabilitado={pendiente}
                    />
                  }
                />
              )
            })}
          </Filas>
          <Link to="/reglas/nueva" className={css.agregar}>
            <span className={css.masIc} aria-hidden="true"><IcMas /></span>
            Agregar regla
          </Link>
        </div>
      )}
    </Vista>
  )
}
