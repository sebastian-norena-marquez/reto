import { useEffect, useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router'
import { ErrorApi, textoError } from '../../shared/api/cliente'
import { claves, useAprobar, usePropuestas, useCotizar, useDescartar, useExplicacion, useHoy, usePropuesta } from '../../shared/api/consultas'
import type { Escenario, Escenarios, Propuesta } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { DeslizaParaAprobar } from '../../shared/componentes/DeslizaParaAprobar'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcDesplegar, IcRiesgo } from '../../shared/componentes/Iconos'
import { Segmentado } from '../../shared/componentes/Segmentado'
import { aNumero, esNegativo, multiplicar, restar } from '../../shared/formato/decimal'
import { fechaCorta, formatoMonto, formatoNumero, formatoPct } from '../../shared/formato/formato'
import { vueltaDe } from './recientes'
import { useEscritorio } from '../../shared/hooks/useMedia'
import v from '../../shared/estilos/vista.module.css'
import { GraficaEscenarios } from './GraficaEscenarios'
import { tituloPropuesta } from './textos'
import css from './Propuesta.module.css'

export function PropuestaVista() {
  const { id } = useParams()
  return <PropuestaDetalle id={id ?? ''} />
}

/** "$23.000.000 → US$ 6.535" */
function resumen(p: Propuesta): string {
  const destino = p.cotizacion?.monto_destino ?? p.escenarios?.recibes ?? '0'
  return `${formatoMonto(p.monto, p.moneda)} → ${formatoMonto(destino, p.moneda_destino)}`
}

/** Hoja de aprobación y los estados después de deslizar. */
export function PropuestaDetalle({ id }: { id: string }) {
  const { data: datos, dataUpdatedAt, error, isPending, refetch } = usePropuesta(id)
  // el vencimiento se calcula con segundos_restantes y el reloj local, para no depender de que
  // el reloj del servidor y el del navegador coincidan
  const p = useMemo(() => (datos && datos.cotizacion
    ? { ...datos, cotizacion: { ...datos.cotizacion, vence: new Date(dataUpdatedAt + datos.cotizacion.segundos_restantes * 1000).toISOString() } }
    : datos), [datos, dataUpdatedAt])
  const cotizar = useCotizar()
  const aprobar = useAprobar()
  const descartar = useDescartar()
  const avisar = useAvisar()
  const navegar = useNavigate()
  const qc = useQueryClient()

  // al completarse, cambian los saldos, la cobertura y la lista de propuestas
  const estadoPrevio = useRef(p?.estado)
  useEffect(() => {
    if (p?.estado === 'completada' && estadoPrevio.current && estadoPrevio.current !== 'completada') {
      for (const k of [claves.hoy, claves.saldos, claves.cobertura, claves.actividad, claves.conversiones]) void qc.invalidateQueries({ queryKey: k })
      void qc.invalidateQueries({ queryKey: claves.propuestas, exact: true })
    }
    estadoPrevio.current = p?.estado
  }, [p?.estado, qc])

  // pedir cotización al abrir la propuesta (si se puede) y cada vez que vence
  const pedida = useRef<string | null>(null)
  const intentos = useRef(0)
  const abierta = p && (p.estado === 'en_espera' || p.estado === 'lista' || p.estado === 'cotizada')
  useEffect(() => {
    if (!p || !abierta || !p.acciones.includes('cotizar') || cotizar.isPending) return
    if (p.cotizacion && Date.parse(p.cotizacion.vence) > Date.now()) return
    const clave = p.cotizacion?.id_transaccion ?? `sin-${p.estado}`
    if (pedida.current === clave || intentos.current > 5) return
    pedida.current = clave
    intentos.current++
    cotizar.mutate(p.id, {
      onSuccess: (n) => { pedida.current = n.cotizacion?.id_transaccion ?? null },
      onError: (e) => avisar(textoError(e)),
    })
  }, [p, abierta, cotizar, avisar])

  if (isPending) return <Vista><Cargando /></Vista>
  if (error || !p) return <Vista><ErrorVista error={error} alReintentar={() => void refetch()} /></Vista>

  const renovar = () => {
    if (cotizar.isPending) return
    intentos.current = 0
    cotizar.mutate(p.id, {
      onSuccess: (n) => { pedida.current = n.cotizacion?.id_transaccion ?? null },
      onError: (e) => avisar(textoError(e)),
    })
  }

  const alAprobar = () =>
    aprobar.mutate(p.id, {
      onError: (e) => {
        avisar(textoError(e))
        if (e instanceof ErrorApi && e.estado === 409) renovar()
      },
    })

  const cancelar = () =>
    descartar.mutate(p.id, {
      onSuccess: () => { avisar('Cancelada. No se movió plata.'); navegar('/') },
      onError: (e) => avisar(textoError(e)),
    })

  const venta = p.operacion === 'vender_usd'
  const verbo = venta ? 'vender' : 'convertir'

  if (p.estado === 'esperando_codigo') {
    return (
      <Vista>
        <div className={css.estado}>
          <AnilloEspera vence={p.cotizacion?.vence ?? null} />
          <h3 className={css.estH}>Esperando tu código en Belo</h3>
          <p className={css.estP}>Confirma en la app de Belo. Hasta entonces no se mueve plata.</p>
          <p className={`${css.estResumen} num`}>{resumen(p)}</p>
          {p.cotizacion && <NotaPrecio precio={p.cotizacion.precio} vence={p.cotizacion.vence} />}
          <button className={`${v.btn} ${v.btn1} ${css.estBtn}`} type="button" onClick={() => avisar('Abre la app de Belo en tu celular y pon tu código.')}>Abrir Belo</button>
          <button className={`${v.btn} ${v.btn2}`} type="button" onClick={cancelar} disabled={descartar.isPending}>Cancelar</button>
        </div>
      </Vista>
    )
  }

  if (p.estado === 'completada') {
    return (
      <Vista>
        <div className={css.estado} role="status">
          <div className={css.chulo}>
            <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true"><path d="M11 20.5 17.5 27 29.5 14" fill="none" stroke="#170B33" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </div>
          <h3 className={css.exitoH}>{venta ? 'Listo, vendiste' : 'Listo, convertiste'}</h3>
          <p className={`${css.estResumen} num`}>{resumen(p)}</p>
          <p className={css.estP} style={{ marginTop: 6 }}>
            {venta
              ? 'La plata quedó en pesos: el pago hazlo desde Belo.'
              : <>A {formatoNumero(p.cotizacion?.precio ?? p.escenarios?.precio ?? '0', 2)}. <AvisoVuelta compra={p} /></>}
          </p>
          <button className={`${v.btn} ${v.btn1} ${css.estBtn} ${css.soloMovil}`} type="button" onClick={() => navegar('/')}>Volver a Hoy</button>
          <Link className={`${v.btn} ${v.btn2}`} to="/actividad">Ver en actividad</Link>
        </div>
      </Vista>
    )
  }

  if (p.estado === 'vencida' || p.estado === 'fallida') {
    const vencida = p.estado === 'vencida'
    const sinSaldo = p.motivo_falla === 'saldo'
    if (sinSaldo) {
      return (
        <Vista>
          <div className={css.estado}>
            <div className={css.iconoNeutro} aria-hidden="true">
              <svg width="32" height="32" viewBox="0 0 32 32"><path d="M16 8.5v10" stroke="#6E6887" strokeWidth="2.6" strokeLinecap="round" /><circle cx="16" cy="23.5" r="1.7" fill="#6E6887" /></svg>
            </div>
            <h3 className={css.estH}>No se pudo {verbo}</h3>
            <ul className={css.hechos}>
              <li><small>Qué pasó</small><b>Tu saldo en {venta ? 'dólares' : 'pesos'} ya no alcanza: salió plata de Belo mientras aprobabas.</b></li>
              <li><small>¿Se movió plata?</small><b>No. Tus saldos siguen igual.</b></li>
              <li><small>Qué hacer</small><b>Revisa tus pagos y te propongo un monto nuevo.</b></li>
            </ul>
            <Link className={`${v.btn} ${v.btn1} ${css.estBtn}`} to="/pagos">Revisar pagos</Link>
            <button className={`${v.btn} ${v.btn2}`} type="button" onClick={() => navegar('/')}>Ahora no</button>
          </div>
        </Vista>
      )
    }
    return (
      <Vista>
        <div className={css.estado}>
          <div className={css.iconoNeutro} aria-hidden="true">
            {vencida ? (
              <svg width="32" height="32" viewBox="0 0 32 32"><circle cx="16" cy="16" r="11" fill="none" stroke="#6E6887" strokeWidth="2.2" /><path d="M16 10v6.5l4 2.5" fill="none" stroke="#6E6887" strokeWidth="2.2" strokeLinecap="round" /></svg>
            ) : (
              <svg width="32" height="32" viewBox="0 0 32 32"><path d="M16 8.5v10" stroke="#6E6887" strokeWidth="2.6" strokeLinecap="round" /><circle cx="16" cy="23.5" r="1.7" fill="#6E6887" /></svg>
            )}
          </div>
          <h3 className={css.estH}>{vencida ? 'La cotización venció' : `No se pudo ${verbo}`}</h3>
          <ul className={css.hechos}>
            <li><small>Qué pasó</small><b>{p.detalle ?? (vencida ? 'No llegó tu código en 60 s.' : 'Belo no respondió a tiempo.')}</b></li>
            <li><small>¿Se movió plata?</small><b>No. Tus saldos siguen igual.</b></li>
            {vencida ? <PrecioNuevo /> : <li><small>Qué hacer</small><b>Inténtalo de nuevo en un momento.</b></li>}
          </ul>
          {p.acciones.includes('cotizar') && (
            <button className={`${v.btn} ${v.btn1} ${css.estBtn}`} type="button" onClick={renovar} disabled={cotizar.isPending}>
              {vencida ? 'Actualizar precio' : 'Intentar de nuevo'}
            </button>
          )}
          <button className={`${v.btn} ${v.btn2}`} type="button" onClick={() => navegar('/')}>Ahora no</button>
        </div>
      </Vista>
    )
  }

  if (p.estado === 'descartada' || !p.escenarios) {
    return (
      <Vista>
        <h2 className={v.hVista}>{tituloPropuesta(p)}</h2>
        <p className={v.lineaDato}>{p.estado === 'descartada' ? 'Descartaste esta propuesta.' : (p.detalle ?? 'Esta propuesta ya no está activa.')} No se movió plata.</p>
        <button className={`${v.btn} ${v.btn1}`} type="button" onClick={() => navegar('/')}>Volver a Hoy</button>
      </Vista>
    )
  }

  const c = p.cotizacion
  return (
    <Vista
      pie={
        <DeslizaParaAprobar
          etiqueta={venta ? 'Desliza para vender' : 'Desliza para aprobar'}
          ariaLabel={`${venta ? 'Vender' : 'Aprobar la conversión de'} ${formatoMonto(p.monto, p.moneda)}${venta ? ' a pesos' : ' a dólares'}. También con Enter.`}
          alAprobar={alAprobar}
          deshabilitado={!c || !p.acciones.includes('aprobar') || cotizar.isPending || aprobar.isPending}
          cotizacion={c ? { precio: <>1 USDT = {formatoNumero(c.precio, 2)} COP</>, vence: c.vence, alVencer: renovar } : null}
          nota={c ? 'Terminas en la app de Belo con tu código.' : 'Pidiendo el precio a Belo…'}
        />
      }
    >
      {venta ? <ContenidoVenta p={p} esc={p.escenarios} /> : <ContenidoCompra p={p} esc={p.escenarios} />}
    </Vista>
  )
}

/* ---------- compra ---------- */

const ORDEN: Escenario['nombre'][] = ['sube', 'igual', 'baja']

function etiquetaEscenario(e: Escenario): string {
  if (e.nombre === 'igual') return 'Se queda'
  return `${e.nombre === 'sube' ? 'Sube' : 'Baja'} a ${formatoNumero(e.tasa, 0)}`
}

function ContenidoCompra({ p, esc }: { p: Propuesta; esc: Escenarios }) {
  const escritorio = useEscritorio()
  const lista = ORDEN.map((k) => esc[k])
  const [clave, setClave] = useState<Escenario['nombre'] | null>('sube')
  const [tasaVenta, setTasaVenta] = useState<string>(esc.sube.tasa)
  // en escritorio "Ver cómo cambia" arranca abierto porque sobra alto
  const [abierto, setAbierto] = useState(escritorio)
  const [escritorioPrevio, setEscritorioPrevio] = useState(escritorio)
  if (escritorioPrevio !== escritorio) {
    setEscritorioPrevio(escritorio)
    if (escritorio) setAbierto(true)
  }

  const elegido = clave ? esc[clave] : null
  // resultado exacto con aritmética decimal: dólares × tasa − pesos
  const resultado = elegido ? elegido.diferencia : restar(multiplicar(esc.recibes, tasaVenta), p.monto)
  const textoRes = formatoMonto(resultado, p.moneda, { signo: true, aMiles: true })
  const negativo = esNegativo(resultado)

  const empate = aNumero(p.monto) / aNumero(esc.recibes)
  const tasas = [...lista.map((e) => aNumero(e.tasa)), ...(esc.aviso_en ? [aNumero(esc.aviso_en)] : []), empate]
  const desde = Math.floor((Math.min(...tasas) - 34) / 100) * 100
  const hasta = Math.ceil((Math.max(...tasas) + 50) / 100) * 100

  return (
    <>
      <p className={v.et}>Conviertes</p>
      <p className={css.monto}>{formatoMonto(p.monto, p.moneda)}</p>
      <p className={css.recibes}>≈ {formatoMonto(esc.recibes, esc.moneda_recibes)} <span>recibes</span></p>

      <Segmentado
        className={css.segm}
        etiqueta="Si el dólar se mueve"
        opciones={lista.map((e) => ({ valor: e.nombre, etiqueta: etiquetaEscenario(e) }))}
        valor={clave}
        alCambiar={(k) => { setClave(k); setTasaVenta(esc[k].tasa) }}
      />
      <div className={css.resultado} aria-live="polite">
        <span className={`${css.res} ${negativo ? css.neg : css.pos} num`}>{textoRes}</span>
        <span>al volver a pesos</span>
      </div>

      <details className={css.mas} open={abierto} onToggle={(e) => setAbierto(e.currentTarget.open)}>
        <summary>Ver cómo cambia <IcDesplegar /></summary>
        {abierto && (
          <GraficaEscenarios
            usd={aNumero(esc.recibes)}
            monto={aNumero(p.monto)}
            empate={empate}
            aviso={esc.aviso_en ? aNumero(esc.aviso_en) : null}
            desde={desde}
            hasta={hasta}
            valor={aNumero(tasaVenta)}
            textoValor={`Venta ${formatoNumero(tasaVenta, 0)}: ${textoRes}`}
            alCambiar={(n) => {
              setTasaVenta(String(n))
              setClave(lista.find((e) => Math.abs(aNumero(e.tasa) - n) < 1)?.nombre ?? null)
            }}
          />
        )}
        <ul className={css.costos}>
          <li>Costo de ida y vuelta <b className="num">{formatoPct(esc.costo_ida_vuelta_pct)}</b></li>
          <li>Rendimiento que dejas en {esc.dias} días <b className="num">≈ {formatoMonto(esc.rendimiento_perdido, p.moneda, { aMiles: true })}</b></li>
        </ul>
      </details>

      {esc.aviso_en && (
        <p className={css.riesgo}>
          <IcRiesgo />
          <span>Si baja a <b className="num">{formatoNumero(esc.aviso_en, 0)}</b> te aviso para volver a pesos.</span>
        </p>
      )}
      <PorQue p={p} />
    </>
  )
}

/* ---------- venta (volver a pesos) ---------- */

function ContenidoVenta({ p, esc }: { p: Propuesta; esc: Escenarios }) {
  const recibes = p.cotizacion?.monto_destino ?? esc.recibes
  // lo que costaron esos dólares y el resultado contra ese costo vienen del backend
  const costo = p.costo_original_pesos ?? restar(esc.igual.vuelves, esc.igual.diferencia)
  const resultado = p.resultado_vs_costo ?? restar(recibes, costo)
  const objetivo = p.pago_objetivo
  const nombreObjetivo = objetivo ? objetivo.nombre[0].toLowerCase() + objetivo.nombre.slice(1) : ''
  return (
    <>
      <p className={v.et}>Vendes</p>
      <p className={css.monto}>{formatoMonto(p.monto, p.moneda, { aMiles: false })}</p>
      <p className={css.recibes}>≈ {formatoMonto(recibes, 'COP', { aMiles: true })} <span>recibes</span></p>
      <div className={css.resultado}>
        <span className={`${css.res} ${esNegativo(resultado) ? css.neg : css.pos} num`}>{formatoMonto(resultado, 'COP', { signo: true, aMiles: true })}</span>
        <span className={css.frente}>frente a<br />{formatoMonto(costo, 'COP', { aMiles: true })}</span>
      </div>
      <p className={css.limite}>
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><rect x="2.5" y="3.5" width="13" height="12" rx="2.5" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M2.5 7.5h13M6 2v3M12 2v3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>
        <span>
          {p.fecha_limite
            ? <>Antes del <b className="num">{fechaCorta(p.fecha_limite)}</b>{objetivo ? <>, para {nombreObjetivo} del {fechaCorta(objetivo.fecha)}.</> : '.'}</>
            : p.motivo}
        </span>
      </p>
      <p className={css.riesgo}>
        <IcRiesgo />
        <span>Si esperas y vuelve a <b className="num">{formatoNumero(esc.baja.tasa, 0)}</b>, quedas en <b className="num">{formatoMonto(esc.baja.diferencia, 'COP', { aMiles: true })}</b>.</span>
      </p>
      <PorQue p={p} soloIA />
    </>
  )
}

/** El "por qué": la explicación del backend (de la IA, si hay) o el motivo de la propuesta. */
function PorQue({ p, soloIA = false }: { p: Propuesta; soloIA?: boolean }) {
  const { data } = useExplicacion(p.id)
  const ia = data?.fuente === 'ia'
  if (soloIA && !ia) return null
  const texto = data?.texto ?? p.motivo
  if (!texto) return null
  return (
    <p className={css.porque}>
      {texto}
      {ia && <span className={css.deIA}>Escrito por tu IA</span>}
    </p>
  )
}

/** "Te aviso antes del 26/12 para volver a pesos." con la fecha de la vuelta planeada. */
function AvisoVuelta({ compra }: { compra: Propuesta }) {
  const { data } = usePropuestas()
  const vuelta = vueltaDe(compra, data)
  return <>{vuelta?.fecha_limite ? `Te aviso antes del ${fechaCorta(vuelta.fecha_limite)} para volver a pesos.` : 'Te aviso cuando convenga volver a pesos.'}</>
}

/* ---------- piezas de los estados ---------- */

function useSegundos(vence: string | null) {
  const calc = () => (vence ? Math.max(0, Math.ceil((Date.parse(vence) - Date.now()) / 1000)) : 0)
  const [s, setS] = useState(calc)
  useEffect(() => {
    if (!vence) return
    const t = window.setInterval(() => setS(Math.max(0, Math.ceil((Date.parse(vence) - Date.now()) / 1000))), 1000)
    return () => window.clearInterval(t)
  }, [vence])
  return s
}

function AnilloEspera({ vence }: { vence: string | null }) {
  const s = Math.min(60, useSegundos(vence))
  const C = 238.8
  return (
    <div className={css.anillo} aria-hidden="true">
      <svg width="88" height="88" viewBox="0 0 88 88">
        <circle cx="44" cy="44" r="38" fill="none" stroke="var(--pista)" strokeWidth="6" />
        <circle cx="44" cy="44" r="38" fill="none" stroke="var(--morado)" strokeWidth="6" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={(C * (1 - s / 60)).toFixed(1)} />
      </svg>
      <span className="num">{s}</span>
    </div>
  )
}

function NotaPrecio({ precio, vence }: { precio: string; vence: string }) {
  const s = useSegundos(vence)
  return <p className={`${css.nota} num`}>{s > 0 ? `El precio de ${formatoNumero(precio, 2)} se mantiene ${s} s` : 'El precio ya venció'}</p>
}

function PrecioNuevo() {
  const { data } = useHoy()
  return (
    <li><small>Precio nuevo</small><b className="num">{data?.tasa ? `1 USDT = ${formatoNumero(data.tasa.compra, 2)} COP` : '—'}</b></li>
  )
}
