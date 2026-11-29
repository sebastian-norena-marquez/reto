import { useState } from 'react'
import { Link } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import { useConectarIA, useIA } from '../../shared/api/consultas'
import type { ProveedorIA } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcVolver } from '../../shared/componentes/Iconos'
import v from '../../shared/estilos/vista.module.css'
import { NOMBRE_PROVEEDOR } from './ia'
import css from './Ajustes.module.css'

/** Conecta tu IA: sin IA, Claude en este computador (demo) o Claude con tu clave. La clave nunca vuelve. */
export function IAVista() {
  const { data, error, isPending, refetch } = useIA()
  const conectar = useConectarIA()
  const avisar = useAvisar()
  const [elegido, setElegido] = useState<ProveedorIA | null>(null)
  const [clave, setClave] = useState('')
  const [errorClave, setErrorClave] = useState<string | null>(null)

  const volver = <Link to="/ajustes" className={v.volver}><IcVolver />Ajustes</Link>
  if (isPending) return <Vista>{volver}<h2 className={v.hVista}>Conecta tu IA</h2><Cargando /></Vista>
  if (error || !data) return <Vista>{volver}<h2 className={v.hVista}>Conecta tu IA</h2><ErrorVista error={error} alReintentar={() => void refetch()} /></Vista>

  const actual = data.conectado ? data.proveedor : 'ninguna'
  const marcado = elegido ?? actual

  const aplicar = (p: ProveedorIA) => {
    setErrorClave(null)
    if (p === 'claude_api') { setElegido(p); return }
    setElegido(null)
    if (p === actual) return
    conectar.mutate(p === 'ninguna' ? null : { proveedor: p }, {
      onSuccess: () => avisar(p === 'ninguna' ? 'IA desconectada.' : `Conectada: ${NOMBRE_PROVEEDOR[p]}.`),
      onError: (e) => avisar(textoError(e)),
    })
  }

  const guardarClave = () => {
    setErrorClave(null)
    if (!clave.trim()) { setErrorClave('Pega tu clave de Claude.'); return }
    conectar.mutate({ proveedor: 'claude_api', api_key: clave.trim() }, {
      onSuccess: () => { setClave(''); setElegido(null); avisar('Conectada: Claude con tu clave.') },
      onError: (e) => setErrorClave(textoError(e).replace(' No se movió plata.', '')),
    })
  }

  const opciones: { p: ProveedorIA; t: string; d: string; demo?: boolean }[] = [
    { p: 'ninguna', t: 'Sin IA', d: 'Kairo sigue con sus reglas. No hay chat.' },
    ...(data.disponible_local ? [{ p: 'claude_local' as const, t: NOMBRE_PROVEEDOR.claude_local, d: 'Usa el Claude instalado aquí.', demo: true }] : []),
    { p: 'claude_api', t: NOMBRE_PROVEEDOR.claude_api, d: 'Tu clave de Anthropic. La guardo cifrada y no la vuelvo a mostrar.' },
  ]

  return (
    <Vista>
      {volver}
      <h2 className={v.hVista}>Conecta tu IA</h2>
      <p className={v.lineaDato}>Responde tus preguntas y explica las propuestas. Solo lee: no puede mover plata.</p>
      <div className={css.opciones} role="radiogroup" aria-label="IA de Kairo">
        {opciones.map((o) => (
          <div key={o.p}>
            <button type="button" role="radio" aria-checked={marcado === o.p} className={css.opcion}
              disabled={conectar.isPending} onClick={() => aplicar(o.p)}>
              <span className={css.radio} aria-hidden="true" />
              <span className={css.que}>
                <b>{o.t}{o.demo && <span className={css.etiqueta}>Modo demo</span>}</b>
                <span>{o.p === actual && o.p !== 'ninguna' ? <span className={css.ok}>Conectada{data.modelo ? ` · ${data.modelo}` : ''}</span> : o.d}</span>
              </span>
            </button>
            {o.p === 'claude_api' && marcado === 'claude_api' && actual !== 'claude_api' && (
              <form className={css.clave} onSubmit={(e) => { e.preventDefault(); guardarClave() }}>
                <label className="oculto" htmlFor="ia-clave">Clave de Claude</label>
                <input id="ia-clave" className={css.inp} type="password" autoComplete="off" placeholder="sk-ant-…"
                  value={clave} onChange={(e) => setClave(e.target.value)} autoFocus />
                {errorClave && <p className={css.err} role="alert">{errorClave}</p>}
                <button type="submit" className={css.btn2} disabled={conectar.isPending}>{conectar.isPending ? 'Probando la clave…' : 'Conectar'}</button>
              </form>
            )}
          </div>
        ))}
      </div>
    </Vista>
  )
}
