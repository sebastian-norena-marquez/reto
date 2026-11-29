import { useActividad, useConversiones } from '../../shared/api/consultas'
import type { Conversion, Evento, Moneda } from '../../shared/api/tipos'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { esDecimal, esNegativo } from '../../shared/formato/decimal'
import { fechaDiaMes, formatoMonto, hora, partes } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import css from './Actividad.module.css'

/** Iconos del prototipo: conversión, aviso (tendencia), entrada (descarga) y sistema (Belo). */
const ICONOS = {
  conv: <path d="M5 8.5h11.5l-3-3M17 13.5H5.5l3 3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />,
  aviso: <path d="M3 15.5 8 10l3.5 3.5L19 6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />,
  entrada: <>
    <path d="M11 3.5v10M7 9.5l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    <path d="M4 14.5v2.5a1.5 1.5 0 0 0 1.5 1.5h11a1.5 1.5 0 0 0 1.5-1.5v-2.5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
  </>,
  sistema: <><circle cx="8" cy="11" r="4.5" fill="none" stroke="currentColor" strokeWidth="1.7" /><circle cx="14" cy="11" r="4.5" fill="none" stroke="currentColor" strokeWidth="1.7" /></>,
}

function icono(e: Evento) {
  if (e.tipo === 'conversion') return ICONOS.conv
  if (e.tipo === 'entrada_detectada') return ICONOS.entrada
  if ((e.tipo as string) === 'sistema' || (e.tipo as string) === 'conexion') return ICONOS.sistema
  return ICONOS.aviso
}

const MONEDAS = new Set(['COP', 'USD', 'MXN'])
const texto = (x: unknown) => (typeof x === 'string' && esDecimal(x) ? x : null)

/**
 * Monto a la derecha: lo que entró; en una venta, su resultado contra lo que costaron los dólares
 * (verde o coral, de GET /conversiones); en una compra, los pesos que salieron.
 */
function valor(e: Evento, conv: Conversion | undefined): { t: string; tono?: 'pos' | 'neg' } | null {
  if (conv) {
    if (conv.operacion === 'vender_usd' && conv.resultado_pesos) {
      return { t: formatoMonto(conv.resultado_pesos, 'COP', { signo: true, aMiles: true }), tono: esNegativo(conv.resultado_pesos) ? 'neg' : 'pos' }
    }
    if (conv.operacion === 'comprar_usd') return { t: formatoMonto(conv.monto_origen, conv.moneda_origen, { aMiles: conv.moneda_origen === 'COP' }) }
    return { t: formatoMonto(conv.monto_destino, conv.moneda_destino) }
  }
  const d = e.datos
  const moneda = (typeof d.moneda === 'string' && MONEDAS.has(d.moneda) ? d.moneda : 'COP') as Moneda
  const resultado = texto(d.resultado)
  if (resultado) return { t: formatoMonto(resultado, 'COP', { signo: true, aMiles: true }), tono: esNegativo(resultado) ? 'neg' : 'pos' }
  const monto = texto(d.monto)
  if (!monto) return null
  if (e.tipo === 'entrada_detectada') return { t: formatoMonto(monto, moneda, { signo: true }) }
  if (e.tipo === 'conversion') return { t: formatoMonto(monto, moneda) }
  return null
}

const clave = (iso: string) => { const p = partes(iso); return `${p.anio}-${p.mes}-${p.dia}` }

function nombreDia(iso: string): string {
  const hoy = new Date()
  if (clave(iso) === clave(hoy.toISOString())) return 'Hoy'
  if (clave(iso) === clave(new Date(hoy.getTime() - 86_400_000).toISOString())) return 'Ayer'
  return fechaDiaMes(iso)
}

/** Actividad: ¿qué pasó? Eventos agrupados por día, como en el prototipo ("Lo que pasó"). */
export function ActividadVista() {
  const { data, error, isPending, refetch } = useActividad()
  const conversiones = useConversiones()
  const porPropuesta = new Map((conversiones.data ?? []).filter((c) => c.propuesta_id).map((c) => [c.propuesta_id as string, c]))
  const porTransaccion = new Map((conversiones.data ?? []).map((c) => [c.id_transaccion, c]))
  const conversionDe = (e: Evento) => e.tipo !== 'conversion' ? undefined
    : (typeof e.datos.id_transaccion === 'string' ? porTransaccion.get(e.datos.id_transaccion) : undefined) ?? (e.propuesta_id ? porPropuesta.get(e.propuesta_id) : undefined)
  const dias = new Map<string, Evento[]>()
  data?.forEach((e) => { const k = nombreDia(e.instante); dias.set(k, [...(dias.get(k) ?? []), e]) })
  return (
    <Vista>
      <h2 className={v.hVista}>Lo que pasó</h2>
      {isPending ? <Cargando /> : error || !data ? <ErrorVista error={error} alReintentar={() => void refetch()} /> : data.length === 0 ? (
        <p className={v.mensaje}>Aquí verás lo que haga el agente.</p>
      ) : (
        [...dias.entries()].map(([dia, eventos]) => (
          <section key={dia}>
            <p className={css.diaH}>{dia}</p>
            <ul>
              {eventos.map((e, i) => {
                const val = valor(e, conversionDe(e))
                return (
                  <li key={e.id ?? i} className={css.evento}>
                    <span className={css.ic} aria-hidden="true"><svg width="22" height="22" viewBox="0 0 22 22">{icono(e)}</svg></span>
                    <span className={css.t}>
                      <b>{e.titulo}</b>
                      <span className="num">{hora(e.instante)}{e.detalle ? ` · ${e.detalle}` : ''}</span>
                    </span>
                    {val && <span className={`${css.v} num ${val.tono ? css[val.tono] : ''}`}>{val.t}</span>}
                  </li>
                )
              })}
            </ul>
          </section>
        ))
      )}
    </Vista>
  )
}
