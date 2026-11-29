import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ErrorApi } from '../../shared/api/cliente'
import { useIA, usePreguntar } from '../../shared/api/consultas'
import type { TurnoChat } from '../../shared/api/tipos'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcEnviar } from '../../shared/componentes/Iconos'
import v from '../../shared/estilos/vista.module.css'
import { nombreHerramienta } from '../ajustes/ia'
import css from './Preguntar.module.css'

const EJEMPLOS = [
  '¿Cuánto me sobra para mover?',
  '¿Llego a la prima si el cliente de Bogotá paga tarde?',
  '¿Qué pasa si la nómina sube 10 %?',
]

interface Turno extends TurnoChat {
  herramientas?: string[]
  error?: boolean
}

// la conversación sobrevive a cerrar y abrir la hoja (no a recargar)
let guardada: Turno[] = []

/** Pregúntale a Kairo: chat con la IA conectada, que solo lee y simula. */
export function PreguntarVista() {
  const ia = useIA()
  const preguntar = usePreguntar()
  const [turnos, setTurnosEstado] = useState<Turno[]>(guardada)
  const [texto, setTexto] = useState('')
  const fin = useRef<HTMLDivElement>(null)
  const setTurnos = (f: (t: Turno[]) => Turno[]) => setTurnosEstado((t) => (guardada = f(t)))

  useEffect(() => { fin.current?.scrollIntoView({ block: 'end', behavior: 'smooth' }) }, [turnos.length, preguntar.isPending])

  if (ia.isPending) return <Vista><h2 className={v.hVista}>Pregúntale a Kairo</h2><Cargando /></Vista>
  if (ia.error || !ia.data) return <Vista><h2 className={v.hVista}>Pregúntale a Kairo</h2><ErrorVista error={ia.error} alReintentar={() => void ia.refetch()} /></Vista>

  if (!ia.data.conectado || ia.data.proveedor === 'ninguna') {
    return (
      <Vista>
        <h2 className={v.hVista}>Pregúntale a Kairo</h2>
        <p className={v.lineaDato}>Conecta una IA y pregúntame por tus pagos, el dólar o tus reglas. Solo lee: no puede mover plata.</p>
        <Link to="/ajustes/ia" className={`${v.btn} ${v.btn1}`}>Conectar una IA</Link>
      </Vista>
    )
  }

  const enviar = (pregunta: string) => {
    const q = pregunta.trim()
    if (!q || preguntar.isPending) return
    const historial = turnos.filter((t) => !t.error).slice(-20).map(({ rol, texto: tx }) => ({ rol, texto: tx }))
    setTurnos((t) => [...t, { rol: 'usuario', texto: q }])
    setTexto('')
    preguntar.mutate({ pregunta: q, historial }, {
      onSuccess: (r) => setTurnos((t) => [...t, { rol: 'kairo', texto: r.respuesta, herramientas: r.herramientas_usadas }]),
      onError: (e) => setTurnos((t) => [...t, {
        rol: 'kairo', error: true,
        texto: e instanceof ErrorApi ? [e.message, e.accion].filter(Boolean).join(' ') : 'No pude responder. Intenta de nuevo.',
      }]),
    })
  }

  return (
    <Vista
      pie={
        <form className={css.campo} onSubmit={(e) => { e.preventDefault(); enviar(texto) }}>
          <label className="oculto" htmlFor="preguntar-texto">Tu pregunta</label>
          <textarea id="preguntar-texto" rows={1} placeholder="Escribe tu pregunta" value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviar(texto) } }} />
          <button className={css.enviar} type="submit" aria-label="Preguntar" disabled={preguntar.isPending || !texto.trim()}><IcEnviar /></button>
        </form>
      }
    >
      <h2 className={v.hVista}>Pregúntale a Kairo</h2>
      {turnos.length === 0 && (
        <>
          <p className={v.lineaDato}>Respondo con tus datos de Belo y tus pagos. Solo leo: no puedo mover plata.</p>
          <p className={css.etEjemplos}>Por ejemplo</p>
          <ul className={css.ejemplos}>
            {EJEMPLOS.map((q) => (
              <li key={q}><button type="button" onClick={() => enviar(q)}>{q}</button></li>
            ))}
          </ul>
        </>
      )}
      <div className={css.chat} aria-live="polite">
        {turnos.map((t, i) => t.rol === 'usuario' ? (
          <p key={i} className={css.usuario}>{t.texto}</p>
        ) : (
          <div key={i} className={css.kairo}>
            <p className={t.error ? css.fallo : undefined}>{t.texto}</p>
            {t.herramientas && t.herramientas.length > 0 && (
              <p className={css.fuentes}>Consulté: {[...new Set(t.herramientas.map(nombreHerramienta))].join(' · ')}</p>
            )}
          </div>
        ))}
        {preguntar.isPending && (
          <div className={css.pensando} role="status">
            <span className={css.puntos} aria-hidden="true"><i /><i /><i /></span>Revisando tus datos…
          </div>
        )}
      </div>
      <div ref={fin} />
    </Vista>
  )
}
