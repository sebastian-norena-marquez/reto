import { useConexion } from '../api/consultas'

/** "● Conectado a Belo" con el punto menta; gris si se cae la conexión. */
export function EstadoBelo({ className }: { className?: string }) {
  const { data } = useConexion()
  const conectado = data?.conectado ?? true
  return (
    <span className={className} style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 12.5, fontWeight: 500 }}>
      <span className="punto" style={conectado ? undefined : { background: 'var(--txt-3)' }} />
      {conectado ? 'Conectado a Belo' : 'Belo desconectado'}
    </span>
  )
}
