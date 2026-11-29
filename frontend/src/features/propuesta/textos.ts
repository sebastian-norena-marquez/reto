import type { EstadoPropuesta, Propuesta } from '../../shared/api/tipos'
import { formatoMonto } from '../../shared/formato/formato'

/** "Convertir $23.000.000 a dólares" o "Vender US$ 6.535 a pesos" */
export function tituloPropuesta(p: Pick<Propuesta, 'operacion' | 'monto' | 'moneda' | 'moneda_destino'>): string {
  if (p.operacion === 'vender_usd') return `Vender ${formatoMonto(p.monto, p.moneda)} a pesos`
  const destino = p.moneda_destino === 'USD' ? 'dólares' : p.moneda_destino === 'MXN' ? 'pesos mexicanos' : 'pesos'
  return `Convertir ${formatoMonto(p.monto, p.moneda)} a ${destino}`
}

export const ESTADO: Record<EstadoPropuesta, { texto: string; tono: 'morado' | 'ok' | 'normal' }> = {
  en_espera: { texto: 'En espera', tono: 'morado' },
  lista: { texto: 'Lista para aprobar', tono: 'morado' },
  cotizada: { texto: 'Lista para aprobar', tono: 'morado' },
  esperando_codigo: { texto: 'Esperando tu código en Belo', tono: 'morado' },
  completada: { texto: 'Convertida en Belo', tono: 'ok' },
  fallida: { texto: 'No se pudo. No se movió plata', tono: 'normal' },
  vencida: { texto: 'La cotización venció', tono: 'morado' },
  descartada: { texto: 'Descartada', tono: 'normal' },
}
