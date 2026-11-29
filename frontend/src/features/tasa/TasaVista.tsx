import { useState } from 'react'
import { useConexion, useSaldos, useTasa } from '../../shared/api/consultas'
import type { PuntoLinea, Rango } from '../../shared/api/tipos'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { GraficaTasa, LeyendaTasa } from '../../shared/componentes/Graficas'
import { Vista } from '../../shared/componentes/Hoja'
import { IcChulo } from '../../shared/componentes/Iconos'
import { Segmentado } from '../../shared/componentes/Segmentado'
import { aNumero, comparar, multiplicar, restar } from '../../shared/formato/decimal'
import { fechaDiaSemana, formatoMonto, formatoNumero, hora, partes } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import css from './Tasa.module.css'

const RANGOS: { valor: Rango; etiqueta: string }[] = [
  { valor: '24h', etiqueta: '24 h' },
  { valor: '7d', etiqueta: '7 días' },
  { valor: '30d', etiqueta: '30 días' },
]

const NOMBRE_VIA = { proveedor: 'Vía proveedor', directo: 'Directo a tu banco' } as const

/** Línea del backend ({instante, valor}) como números para la gráfica. */
const aSerie = (l: PuntoLinea[] | null | undefined) => l?.map((p) => (p.valor === null ? null : aNumero(p.valor)))

/** Tasa: ¿cómo viene el dólar? Precio, rango, gráfica, distancia a la regla y "Si vendes hoy". */
export function TasaVista() {
  const [rango, setRango] = useState<Rango>('7d')
  const { data, error, isPending, refetch } = useTasa(rango)
  const saldos = useSaldos()
  const conexion = useConexion()

  if (isPending) return <Vista><h2 className={v.hVista}>Dólar en pesos</h2><div className={css.esqGraf} /><Cargando /></Vista>
  if (error || !data) return <Vista><h2 className={v.hVista}>Dólar en pesos</h2><ErrorVista error={error} alReintentar={() => void refetch()} /></Vista>

  const r = data.regla_activa
  const vias = [...data.vias_venta].sort((a, b) => comparar(b.tasa, a.tasa))
  const usd = saldos.data?.saldos.find((s) => s.moneda === 'USD')?.disponible
  const dif = vias.length > 1 ? restar(vias[0].tasa, vias[1].tasa) : null
  const ultimo = data.serie[data.serie.length - 1]
  // promedio y umbrales punto a punto, alineados con la serie (del backend)
  const prom = aSerie(data.promedio_movil)
  const compraMovil = aSerie(data.umbral_compra_movil)
  const ventaMovil = aSerie(data.umbral_venta_movil)
  // como el prototipo, una sola línea: la del lado de la regla activa
  const linea = (r?.tipo === 'vender_sobre_promedio' || (r?.tipo === 'umbral' && !compraMovil) ? ventaMovil : compraMovil) ?? ventaMovil
  const desconectado = conexion.data && !conexion.data.conectado && conexion.data.ultimo_dato
  const t0 = data.serie.length ? Date.parse(data.serie[0].instante) : 0
  const hayDisparos = data.disparos.some((x) => Date.parse(x.instante) >= t0)

  return (
    <Vista>
      <h2 className={v.hVista}>Dólar en pesos</h2>
      {desconectado && <p className={v.et} style={{ marginTop: 10 }}>Belo desconectado: datos hasta las {hora(conexion.data!.ultimo_dato!)}.</p>}
      <p className={`${css.valor} num`}>{formatoNumero(data.actual.compra, 2)}</p>
      <p className={v.et}>
        Compra hoy{data.promedio ? <>. Promedio de {data.dias_promedio} días: <span className="num">{formatoNumero(data.promedio, 0)}</span></> : '.'}
      </p>
      <Segmentado className={css.rango} variante="compacto" etiqueta="Rango de tiempo" opciones={RANGOS} valor={rango} alCambiar={setRango} />
      <LeyendaTasa conRegla={Boolean(linea)} conDisparos={hayDisparos} />
      <GraficaTasa puntos={data.serie} rango={rango} promedio={prom} regla={linea} disparos={data.disparos} />
      {r?.linea && r.faltan && (
        <p className={v.lineaDato}>
          {r.cumple
            ? <>Tu regla ya cumple: compra en <b className="num">{formatoNumero(r.linea, 2)}</b>.</>
            : <>Tu regla {r.tipo === 'vender_sobre_promedio' ? 'vende' : 'compra'} en <b className="num">{formatoNumero(r.linea, 2)}</b>, faltan <b className="num">{formatoNumero(r.faltan, 2)}</b>.</>}
        </p>
      )}
      <details className={css.tabla}>
        <summary>Ver como tabla</summary>
        <table>
          <thead><tr><th>Día</th><th>Compra</th><th>Venta prov.</th><th>Venta banco</th></tr></thead>
          <tbody className="num">
            {data.serie
              .filter((p, i) => i === data.serie.length - 1 || (rango === '24h' ? partes(p.instante).hora % 4 === 0 : partes(p.instante).hora % 12 === 10))
              .filter((p, i, arr) => arr.findIndex((x) => x.instante.slice(0, 13) === p.instante.slice(0, 13)) === i)
              .map((p) => (
                <tr key={p.instante}>
                  <td>{fechaDiaSemana(p.instante)}, {hora(p.instante)}</td>
                  <td>{formatoNumero(p.compra, 2)}</td>
                  <td>{formatoNumero(p.venta, 2)}</td>
                  <td>{p.venta_directo ? formatoNumero(p.venta_directo, 2) : '—'}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </details>

      {vias.length > 0 && (
        <>
          <p className={v.subH}>Si vendes hoy</p>
          <ul>
            {vias.map((via, i) => (
              <li key={via.via} className={css.via}>
                <span className={css.viaN}>
                  {NOMBRE_VIA[via.via]}
                  {i === 0 && vias.length > 1 && <span className={css.mejor}><IcChulo tam={16} />Mejor</span>}
                </span>
                <b className={`num ${i > 0 ? css.peor : ''}`}>{formatoNumero(via.tasa, 2)}</b>
              </li>
            ))}
          </ul>
          {dif && (
            <p className={v.lineaDato}>
              {NOMBRE_VIA[vias[0].via]} recibes <b className="num">{formatoMonto(dif, 'COP', { decimales: 2 })}</b> más por dólar
              {usd && comparar(usd, '0') > 0 && <>: con tus {formatoMonto(usd, 'USD')}, <b className="num">≈ {formatoMonto(multiplicar(usd, dif), 'COP', { aMiles: true })}</b></>}.
              {' '}El retiro lo haces en la app de Belo.
            </p>
          )}
        </>
      )}
      {ultimo && <p className={css.fuente}>Datos hasta las {hora(ultimo.instante)}</p>}
    </Vista>
  )
}
