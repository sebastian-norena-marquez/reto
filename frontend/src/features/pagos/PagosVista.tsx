import { Link, useNavigate } from 'react-router'
import { useCobertura, useSaldos } from '../../shared/api/consultas'
import type { Cobertura, Moneda, Saldo } from '../../shared/api/tipos'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcMas, IcRiesgo } from '../../shared/componentes/Iconos'
import { aNumero, comparar, restar, sumar } from '../../shared/formato/decimal'
import { formatoMillones, formatoMonto, formatoPct, nombreMes, nombreMoneda, partes } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import { resumenCobertura, textoEstado } from './cobertura'
import css from './Pagos.module.css'

const DIAS = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb']
const MORADO = 'var(--morado)', LAVANDA = 'var(--lavanda)', MENTA = 'var(--menta)'

const IcRepite = () => (
  <svg className={css.repite} width="12" height="12" viewBox="0 0 14 14" aria-hidden="true">
    <path d="M11.5 5.5A4.8 4.8 0 0 0 3 4.6M2.5 8.5A4.8 4.8 0 0 0 11 9.4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    <path d="M3 1.8v2.9h2.9M11 12.2V9.3H8.1" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

function Barra({ partes: ps, etiqueta }: { partes: [string, string][]; etiqueta: string }) {
  return (
    <div className={css.seg} role="img" aria-label={etiqueta}>
      {ps.map(([valor, color], i) => <span key={i} style={{ flexGrow: Math.max(0, aNumero(valor)), background: color }} />)}
    </div>
  )
}

function Leyenda({ items }: { items: [string, string, string][] }) {
  return (
    <div className={css.ley}>
      {items.map(([color, t, valor]) => <span key={t}><i style={{ background: color }} />{t} <b className="num">{valor}</b></span>)}
    </div>
  )
}

/** Pagos de los próximos 30 días por moneda (desde las líneas de la cobertura). */
function pagos30(c: Cobertura, moneda: Moneda): string {
  const [a, m, d] = c.desde.split('-').map(Number)
  const limite = new Date(Date.UTC(a, m - 1, d + 30)).toISOString().slice(0, 10)
  const mon = c.monedas.find((x) => x.moneda === moneda)
  return (mon?.lineas ?? []).filter((l) => l.tipo === 'pago' && l.fecha <= limite).reduce((t, l) => sumar(t, l.monto), '0')
}

function Moneda_({ s, c }: { s: Saldo; c: Cobertura }) {
  const cab = (
    <div className={css.monCab}>
      <b>{nombreMoneda(s.moneda)}</b>
      {s.rendimiento_anual && <small>{formatoPct(s.rendimiento_anual, s.rendimiento_anual.includes('.') ? 2 : 0)} al año</small>}
      <span className="num">{formatoMonto(s.disponible, s.moneda)}</span>
    </div>
  )
  if (s.moneda === 'COP') {
    const e = c.excedente
    const libre = comparar(e.valor, '0') > 0 ? e.valor : '0'
    return (
      <div className={css.mon}>
        {cab}
        <Barra partes={[[e.pagos_pesos, MORADO], [e.reserva, LAVANDA], [libre, MENTA]]}
          etiqueta={`Pesos: pagos de ${e.dias} días ${formatoMillones(e.pagos_pesos)}, reserva ${formatoMillones(e.reserva)}, libre ${formatoMillones(libre)}`} />
        <Leyenda items={[[MORADO, `Pagos ${e.dias} días`, formatoMillones(e.pagos_pesos)], [LAVANDA, 'Reserva', formatoMillones(e.reserva)], [MENTA, 'Libre', formatoMillones(libre)]]} />
        {comparar(e.valor, '0') < 0 && <p className={`${css.monNota} ${css.av}`}>Faltan {formatoMonto(restar('0', e.valor))} para respetar la reserva.</p>}
      </div>
    )
  }
  const p30 = pagos30(c, s.moneda)
  if (comparar(p30, '0') === 0) return <div className={css.mon}>{cab}<p className={css.monNota}>Sin pagos</p></div>
  const libre = restar(s.disponible, p30)
  const libreV = comparar(libre, '0') > 0 ? libre : '0'
  return (
    <div className={css.mon}>
      {cab}
      <Barra partes={[[p30, MORADO], [libreV, MENTA]]} etiqueta={`${nombreMoneda(s.moneda)}: pagos de 30 días ${formatoMonto(p30, s.moneda)}, libre ${formatoMonto(libreV, s.moneda)}`} />
      <Leyenda items={[[MORADO, 'Pagos 30 días', formatoMonto(p30, s.moneda)], [MENTA, 'Libre', formatoMonto(libreV, s.moneda)]]} />
    </div>
  )
}

/** Pagos: ¿llego cubierto? Cobertura por moneda y la lista cronológica con su estado. */
export function PagosVista() {
  const cobertura = useCobertura()
  const saldos = useSaldos()
  const navegar = useNavigate()
  const error = cobertura.error ?? saldos.error

  if (error) return <Vista><ErrorVista error={error} alReintentar={() => { void cobertura.refetch(); void saldos.refetch() }} /></Vista>
  if (!cobertura.data || !saldos.data) return <Vista><h2 className={v.hVista}>Pagos</h2><div className={css.esqBarra} /><div className={css.esqBarra} /><Cargando /></Vista>

  const c = cobertura.data
  const r = resumenCobertura(c)
  const titulo = r.riesgo ? `Revisa el pago del ${partes(r.riesgo.l.fecha).dia}/${partes(r.riesgo.l.fecha).mes}`
    : r.hasta ? `Pagos cubiertos hasta el ${partes(r.hasta).dia}/${partes(r.hasta).mes}` : 'Aún no tienes pagos'
  const nRiesgo = r.lineas.filter((x) => x.l.tipo === 'pago' && x.e.tipo === 'riesgo').length
  const sub = [
    nRiesgo ? (nRiesgo === 1 ? '1 pago en riesgo' : `${nRiesgo} pagos en riesgo`) : '',
    r.depende.length ? (r.depende.some((x) => x.l.depende_de?.startsWith('volver'))
      ? (r.depende.length === 1 ? '1 depende de volver a pesos' : `${r.depende.length} dependen de volver a pesos`)
      : (r.depende.length === 1 ? '1 depende de una entrada' : `${r.depende.length} dependen de entradas`)) : '',
  ].filter(Boolean).join(' · ')

  // "volver a pesos" llega en las dos monedas (entran pesos, salen dólares): una sola fila, con los dólares
  const usdVuelta = new Map(c.monedas.find((m) => m.moneda === 'USD')?.lineas
    .filter((l) => l.tipo === 'volver_a_pesos').map((l) => [`${l.referencia_id}|${l.fecha}`, l.monto]) ?? [])
  const ORDEN = { pago: 0, volver_a_pesos: 1, entrada: 2 }
  const filas = r.lineas
    .filter(({ l, moneda }) => !(l.tipo === 'volver_a_pesos' && moneda !== 'COP'))
    .map(({ l, moneda, e }) => ({ l, m: moneda, e }))
    .sort((a, b) => a.l.fecha.localeCompare(b.l.fecha) || ORDEN[a.l.tipo] - ORDEN[b.l.tipo])
  const meses = new Map<string, typeof filas>()
  filas.forEach((f) => meses.set(f.l.fecha.slice(0, 7), [...(meses.get(f.l.fecha.slice(0, 7)) ?? []), f]))

  return (
    <Vista>
      <h2 className={v.hVista}>{titulo}</h2>
      {sub && <p className={v.et}>{sub}</p>}
      {saldos.data.saldos.map((s) => <Moneda_ key={s.moneda} s={s} c={c} />)}

      {filas.length === 0 && <p className={v.mensaje}>Aún no tienes pagos.</p>}
      {[...meses.entries()].map(([k, lista]) => (
        <section key={k}>
          <p className={v.subH}>{nombreMes(lista[0].l.fecha)}{k.slice(0, 4) !== c.desde.slice(0, 4) ? ` ${k.slice(0, 4)}` : ''}</p>
          <ul className={css.filas}>
            {lista.map(({ l, m, e }, i) => {
              const p = partes(l.fecha)
              const esVuelta = l.tipo === 'volver_a_pesos'
              const usd = esVuelta ? usdVuelta.get(`${l.referencia_id}|${l.fecha}`) : undefined
              const valor = usd ? formatoMonto(usd, 'USD')
                : formatoMonto(l.monto, m, { signo: l.tipo === 'entrada', decimales: m === 'COP' ? 0 : undefined })
              const est = textoEstado(e, m)
              const ruta = !l.referencia_id ? null : esVuelta ? `/propuestas/${l.referencia_id}`
                : `/${l.tipo === 'pago' ? 'pagos' : 'entradas'}/${l.referencia_id}`
              const rep = l.se_repite
              return (
                <li key={`${l.referencia_id}-${l.fecha}-${i}`}>
                  <button
                    type="button"
                    className={css.pago}
                    disabled={!ruta}
                    onClick={() => ruta && navegar(ruta)}
                    aria-label={`${esVuelta ? '' : l.tipo === 'entrada' ? 'Entrada ' : 'Pago '}${l.nombre}, ${p.dia}/${p.mes}, ${valor}${rep !== 'no' ? `, se repite cada ${rep === 'quincenal' ? 'quincena' : 'mes'}` : ''}. ${est}.${esVuelta ? ' Ver la propuesta' : ' Editar'}`}
                  >
                    <span className={`${css.dia} num`}>{p.dia}<small>{DIAS[p.semana]}</small></span>
                    <span className={css.que}>
                      <b>{l.nombre}{rep !== 'no' && <> <IcRepite /></>}</b>
                      <span className={e.tipo === 'cubierto' ? css.ok : e.tipo === 'entrada' || e.tipo === 'vuelta' ? undefined : css.av}>
                        {e.tipo === 'riesgo' && <IcRiesgo tam={13} />} {est}
                      </span>
                    </span>
                    <span className={`${css.val} num`}>{valor}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        </section>
      ))}

      <Link to="/pagos/nuevo" className={css.agregar}><span className={css.masIc} aria-hidden="true"><IcMas /></span>Agregar pago</Link>
      <Link to="/entradas/nueva" className={css.agregar}><span className={css.masIc} aria-hidden="true"><IcMas /></span>Agregar entrada esperada</Link>
    </Vista>
  )
}
