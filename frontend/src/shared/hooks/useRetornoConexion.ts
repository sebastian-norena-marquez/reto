import { useEffect, useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useAvisar } from '../componentes/avisoContexto'

/**
 * Al volver de autorizar en Belo, el backend redirige con `?conectado=1` o `?error=<mensaje>`.
 * Se anuncia el resultado, se recargan los datos y se limpia la URL. Devuelve el error, si hubo.
 */
export function useRetornoConexion(alError?: (mensaje: string) => void) {
  const avisar = useAvisar()
  const qc = useQueryClient()
  const hecho = useRef(false)
  useEffect(() => {
    if (hecho.current) return
    const q = new URLSearchParams(window.location.search)
    const conectado = q.get('conectado')
    const error = q.get('error')
    if (!conectado && !error) return
    hecho.current = true
    q.delete('conectado')
    q.delete('error')
    const resto = q.toString()
    window.history.replaceState(window.history.state, '', window.location.pathname + (resto ? `?${resto}` : '') + window.location.hash)
    if (conectado === '1') {
      avisar('Belo conectado. Vuelvo a vigilar.')
      void qc.invalidateQueries()
    } else if (error) {
      avisar(`No pude conectar Belo: ${error} No se movió plata.`)
      alError?.(error)
    }
  }, [avisar, qc, alError])
}
