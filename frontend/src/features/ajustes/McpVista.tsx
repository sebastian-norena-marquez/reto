import { useState } from 'react'
import { Link } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import { useGenerarTokenMcp, useMcp } from '../../shared/api/consultas'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcVolver } from '../../shared/componentes/Iconos'
import { Segmentado } from '../../shared/componentes/Segmentado'
import v from '../../shared/estilos/vista.module.css'
import { nombreHerramienta } from './ia'
import css from './Ajustes.module.css'

function useCopiar() {
  const avisar = useAvisar()
  return (texto: string, que: string) => {
    navigator.clipboard?.writeText(texto)
      .then(() => avisar(`${que} copiado.`))
      .catch(() => avisar('No pude copiar. Selecciónalo y cópialo a mano.'))
  }
}

/** Con el token recién generado, la configuración HTTP lo lleva puesto en vez del marcador. */
function conToken(config: Record<string, unknown>, token: string | null): string {
  const texto = JSON.stringify(config, null, 2)
  return token ? texto.replace('<TOKEN_DE_KAIRO>', token) : texto
}

/** Enlaza tu IA a Kairo: URL del MCP, token de una sola vez, configuración para pegar y lo que puede ver. */
export function McpVista() {
  const { data, error, isPending, refetch } = useMcp()
  const generar = useGenerarTokenMcp()
  const avisar = useAvisar()
  const copiar = useCopiar()
  // el token solo vive en esta pantalla: al salir, no se vuelve a ver
  const [token, setToken] = useState<string | null>(null)
  const [modo, setModo] = useState<'stdio' | 'http'>('stdio')

  const volver = <Link to="/ajustes" className={v.volver}><IcVolver />Ajustes</Link>
  if (isPending) return <Vista>{volver}<h2 className={v.hVista}>Enlaza tu IA a Kairo</h2><Cargando /></Vista>
  if (error || !data) return <Vista>{volver}<h2 className={v.hVista}>Enlaza tu IA a Kairo</h2><ErrorVista error={error} alReintentar={() => void refetch()} /></Vista>

  const nuevo = () => generar.mutate(undefined, {
    onSuccess: (c) => { setToken(c.token); avisar('Token nuevo. El anterior ya no sirve.') },
    onError: (e) => avisar(textoError(e)),
  })
  const config = modo === 'http' ? conToken(data.config_http, token) : conToken(data.config_stdio, null)

  return (
    <Vista>
      {volver}
      <h2 className={v.hVista}>Enlaza tu IA a Kairo</h2>
      <p className={v.lineaDato}>Para que Claude Desktop o Cursor lean tu tesorería.</p>
      <p className={css.soloLectura}>
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><rect x="3.5" y="8" width="11" height="7.5" rx="2" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M6 8V6a3 3 0 0 1 6 0v2" fill="none" stroke="currentColor" strokeWidth="1.5" /></svg>
        <span>Solo lectura y simulación. <b>No puede mover plata.</b></span>
      </p>

      <div className={css.dato}>
        <small>Dirección</small>
        <div className={css.copiable}>
          <code>{data.url}</code>
          <button type="button" className={css.copiar} onClick={() => copiar(data.url, 'Dirección')}>Copiar</button>
        </div>
      </div>

      <div className={css.dato}>
        <small>Token {data.token_configurado && !token ? '· ya generaste uno' : ''}</small>
        {token ? (
          <div className={css.token} role="status">
            <b>Cópialo ahora: solo se ve esta vez.</b>
            <div className={css.copiable}>
              <code>{token}</code>
              <button type="button" className={css.copiar} onClick={() => copiar(token, 'Token')}>Copiar</button>
            </div>
          </div>
        ) : (
          <p className={css.nota} style={{ marginTop: 0 }}>Se ve una sola vez. Si generas otro, el anterior deja de servir.</p>
        )}
        <button type="button" className={css.btn2} onClick={nuevo} disabled={generar.isPending}>
          {generar.isPending ? 'Generando…' : data.token_configurado || token ? 'Generar otro token' : 'Generar token'}
        </button>
      </div>

      <p className={v.subH}>Configuración para pegar</p>
      <Segmentado className={css.pestanas} variante="compacto" etiqueta="Tipo de conexión" valor={modo}
        opciones={[{ valor: 'stdio', etiqueta: 'En este computador' }, { valor: 'http', etiqueta: 'Por HTTP' }]} alCambiar={setModo} />
      <div className={css.bloque} style={{ marginTop: 12 }}>
        <pre><code>{config}</code></pre>
        <button type="button" className={css.copiar} onClick={() => copiar(config, 'Configuración')}>Copiar</button>
      </div>
      <p className={css.nota}>
        {modo === 'http'
          ? (token ? 'Ya lleva tu token.' : 'Reemplaza <TOKEN_DE_KAIRO> por tu token.')
          : 'Va en el archivo de configuración de Claude Desktop o Cursor.'}
      </p>

      <p className={v.subH}>Lo que tu IA puede ver</p>
      <ul className={css.herramientas}>
        {data.herramientas.map((h) => <li key={h}>{nombreHerramienta(h)[0].toUpperCase() + nombreHerramienta(h).slice(1)}</li>)}
      </ul>
      <p className={css.nota}>{data.nota}</p>
    </Vista>
  )
}
