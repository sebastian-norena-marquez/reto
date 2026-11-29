import type { Propuesta } from '../../shared/api/tipos'

const DIA = 86_400_000
const momento = (p: Propuesta) => Date.parse(p.actualizada ?? p.creada)

/** La conversión completada en las últimas 24 h, si hay: se queda en Hoy con su chulo. */
export function recienCompletada(propuestas: Propuesta[] | undefined): Propuesta | null {
  const u = (propuestas ?? []).filter((p) => p.estado === 'completada').sort((a, b) => momento(b) - momento(a))[0]
  return u && Date.now() - momento(u) < DIA ? u : null
}

/** La venta planeada para volver a pesos después de esta compra (la crea el backend al completarse). */
export function vueltaDe(compra: Propuesta, propuestas: Propuesta[] | undefined): Propuesta | null {
  return (propuestas ?? []).find((p) => p.operacion === 'vender_usd' && p.conversion_origen_id !== null
    && (p.conversion_origen_id === compra.id_transaccion || p.conversion_origen_id === compra.cotizacion?.id_transaccion)) ?? null
}
