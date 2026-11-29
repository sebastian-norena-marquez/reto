import { ErrorApi } from '../api/cliente'
import v from '../estilos/vista.module.css'

export function Cargando({ texto = 'Cargando…' }: { texto?: string }) {
  return <p className={v.mensaje} role="status">{texto}</p>
}

/** Error para la persona: qué pasó, si se movió plata y qué hacer. */
export function ErrorVista({ error, alReintentar }: { error: unknown; alReintentar?: () => void }) {
  const e = error instanceof ErrorApi ? error : null
  return (
    <div className={v.error} role="alert">
      <b>{e?.message ?? 'No pudimos cargar esto.'}</b>
      <span>{e?.seMovioPlata ? 'Se movió plata: revisa tu cuenta en Belo. ' : 'No se movió plata. '}{e?.accion ?? ''}</span>
      {alReintentar && (
        <div><button type="button" className={v.enlace} onClick={alReintentar}>Intentar de nuevo</button></div>
      )}
    </div>
  )
}
