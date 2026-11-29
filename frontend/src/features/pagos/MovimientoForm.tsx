import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import { useCobertura, useEliminarEntrada, useEliminarPago, useEntradas, useGuardarEntrada, useGuardarPago, usePagos, useSimulacion } from '../../shared/api/consultas'
import type { Cobertura, Moneda, Repeticion, Simulacion, SimularMovimiento } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcVolver } from '../../shared/componentes/Iconos'
import { Segmentado } from '../../shared/componentes/Segmentado'
import { comparar } from '../../shared/formato/decimal'
import { fechaCorta, formatoMonto } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import css from './Form.module.css'

type Tipo = 'pago' | 'entrada'

interface Borrador { nombre: string; monto: string; moneda: Moneda; fecha: string; repeticion: Repeticion }

/** Del texto que escribe la persona ("6.500.000" o "8.200,50") a cadena decimal ("6500000", "8200.50"). */
function aDecimal(texto: string): string {
  const limpio = texto.replace(/\./g, '').replace(/\s/g, '')
  const [e, f] = limpio.split(',')
  const entero = (e ?? '').replace(/\D/g, '').replace(/^0+(?=\d)/, '')
  const frac = (f ?? '').replace(/\D/g, '').slice(0, 2)
  if (!entero && !frac) return ''
  return (entero || '0') + (frac ? '.' + frac : '')
}

/** Agrupa miles mientras se escribe, conservando la coma decimal. */
function agrupar(texto: string): string {
  const coma = texto.includes(',')
  const [e, f = ''] = texto.split(',')
  const entero = e.replace(/\D/g, '').replace(/^0+(?=\d)/, '')
  const g = entero.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return coma ? `${g},${f.replace(/\D/g, '').slice(0, 2)}` : g
}

const PREFIJO: Record<Moneda, string> = { COP: '$', USD: 'US$ ', MXN: 'MX$ ' }

/** Estado del pago (o lo que rescata la entrada) según la simulación del backend. */
function estadoDe(sim: Simulacion | undefined, tipo: Tipo, moneda: Moneda): { tono: 'ok' | 'av' | 'neutro'; texto: string } | null {
  if (!sim) return null
  if (tipo === 'entrada') {
    const r = sim.rescata[0]
    return r ? { tono: 'ok', texto: `Cubre ${r.nombre} del ${fechaCorta(r.fecha)}` } : { tono: 'neutro', texto: 'Lo libre cambia cuando la plata llegue a Belo.' }
  }
  if (sim.estado === 'cubierto') return { tono: 'ok', texto: 'Queda cubierto' }
  if (sim.estado === 'depende') return { tono: 'av', texto: sim.depende_de ? `Depende ${/^(cobro|pago)\b/.test(sim.depende_de) ? 'del' : 'de'} ${sim.depende_de}` : 'Depende de plata esperada' }
  if (sim.estado === 'en_riesgo') return { tono: 'av', texto: sim.faltante ? `En riesgo: faltan ${formatoMonto(sim.faltante, moneda)}` : 'En riesgo' }
  return null
}

/** El borrador para simular, con una pausa corta para no pedir en cada tecla. */
function useBorradorSimulado(b: Borrador, tipo: Tipo, id: string | null): SimularMovimiento | null {
  const completo = b.monto && comparar(b.monto, '0') > 0 && b.fecha
  const m: SimularMovimiento | null = completo
    ? { tipo, id, nombre: b.nombre.trim() || (tipo === 'pago' ? 'Pago' : 'Entrada'), monto: b.monto, moneda: b.moneda, fecha: b.fecha, ...(tipo === 'pago' ? { repeticion: b.repeticion } : {}) }
    : null
  const clave = JSON.stringify(m)
  const [listo, setListo] = useState(clave)
  useEffect(() => {
    const t = window.setTimeout(() => setListo(clave), 250)
    return () => window.clearTimeout(t)
  }, [clave])
  return JSON.parse(listo) as SimularMovimiento | null
}

/** Agregar o editar un pago o una entrada esperada, con lo libre recalculado en vivo. */
export function MovimientoForm({ tipo }: { tipo: Tipo }) {
  const { id } = useParams()
  const pagos = usePagos()
  const entradas = useEntradas()
  const cobertura = useCobertura()
  const lista = tipo === 'pago' ? pagos : entradas
  if (!cobertura.data || (id && !lista.data)) return <Vista><Cargando /></Vista>
  const item = id ? (tipo === 'pago' ? pagos.data?.find((p) => p.id === id) : entradas.data?.find((e) => e.id === id)) : undefined
  if (id && !item) return <Vista><h2 className={v.hVista}>Ese {tipo} ya no existe</h2></Vista>
  const original: Borrador | null = item
    ? { nombre: item.nombre, monto: item.monto, moneda: item.moneda, fecha: item.fecha, repeticion: 'repeticion' in item ? item.repeticion : 'no' }
    : null
  return <Form key={id ?? 'nuevo'} tipo={tipo} id={id ?? null} original={original} cobertura={cobertura.data} />
}

function Form({ tipo, id, original, cobertura }: { tipo: Tipo; id: string | null; original: Borrador | null; cobertura: Cobertura }) {
  const navegar = useNavigate()
  const avisar = useAvisar()
  const guardarPago = useGuardarPago()
  const guardarEntrada = useGuardarEntrada()
  const eliminarPago = useEliminarPago()
  const eliminarEntrada = useEliminarEntrada()
  const guardando = guardarPago.isPending || guardarEntrada.isPending
  const [b, setB] = useState<Borrador>(original ?? { nombre: '', monto: '', moneda: 'COP', fecha: '', repeticion: 'no' })
  const [montoTexto, setMontoTexto] = useState(original ? agrupar(original.monto.replace('.', ',')) : '')
  const [error, setError] = useState<string | null>(null)
  const refs = { nombre: useRef<HTMLInputElement>(null), monto: useRef<HTMLInputElement>(null), fecha: useRef<HTMLInputElement>(null) }

  // lo libre y el estado se recalculan en el backend (POST /cobertura/simular), sin guardar
  const sim = useSimulacion(useBorradorSimulado(b, tipo, id))
  const base = sim.data?.libre_antes ?? cobertura.excedente.valor
  const libre = sim.data && b.monto && b.fecha ? sim.data.libre : base
  const estado = b.monto && b.fecha ? estadoDe(sim.data, tipo, b.moneda) : null
  const esPago = tipo === 'pago'

  const guardar = (e: FormEvent) => {
    e.preventDefault()
    const falta = !b.nombre.trim() ? 'nombre' : !b.monto || comparar(b.monto, '0') <= 0 ? 'monto' : !b.fecha ? 'fecha' : null
    if (falta) {
      setError(falta === 'nombre' ? (esPago ? 'Escribe qué es el pago.' : 'Escribe de quién es la entrada.') : falta === 'monto' ? 'Escribe un monto mayor que cero.' : 'Elige la fecha.')
      refs[falta].current?.focus()
      return
    }
    setError(null)
    const datos = { nombre: b.nombre.trim(), monto: b.monto, moneda: b.moneda, fecha: b.fecha }
    const listo = () => {
      avisar(`${esPago ? 'Pago' : 'Entrada'} guardado. Libre para trabajar: ${formatoMonto(libre)}`)
      navegar('/pagos')
    }
    const fallo = (err: unknown) => setError(textoError(err))
    if (esPago) guardarPago.mutate({ id, pago: { ...datos, repeticion: b.repeticion } }, { onSuccess: listo, onError: fallo })
    else guardarEntrada.mutate({ id, entrada: datos }, { onSuccess: listo, onError: fallo })
  }

  const eliminar = () => {
    if (!id) return
    const ok = () => { avisar(esPago ? 'Pago eliminado' : 'Entrada eliminada'); navegar('/pagos') }
    const fallo = (err: unknown) => setError(textoError(err))
    if (esPago) eliminarPago.mutate(id, { onSuccess: ok, onError: fallo })
    else eliminarEntrada.mutate(id, { onSuccess: ok, onError: fallo })
  }

  const cambiaLibre = comparar(libre, base) !== 0
  return (
    <Vista
      pie={
        <>
          <div className={css.impacto}>
            <span>Libre para trabajar</span>
            <b className="num">
              <span className={cambiaLibre ? css.ahora : undefined}>{formatoMonto(libre)}</span>
              {cambiaLibre && <small>antes {formatoMonto(base)}</small>}
            </b>
          </div>
          {estado && <p className={`${css.impEst} ${css[estado.tono]}`} aria-live="polite">{estado.texto}</p>}
          <button className={`${v.btn} ${v.btn1} ${css.guardar}`} type="submit" form="formMovimiento" disabled={guardando}>
            {guardando ? 'Guardando…' : esPago ? 'Guardar pago' : 'Guardar entrada'}
          </button>
          {id && <button className={`${v.btn} ${v.btn2}`} type="button" onClick={eliminar}>{esPago ? 'Eliminar pago' : 'Eliminar entrada'}</button>}
        </>
      }
    >
      <button className={v.volver} type="button" onClick={() => navegar('/pagos')}><IcVolver />Pagos</button>
      <h2 className={v.hVista}>{id ? (esPago ? 'Editar pago' : 'Editar entrada') : esPago ? 'Nuevo pago' : 'Nueva entrada esperada'}</h2>
      <form id="formMovimiento" className={css.form} onSubmit={guardar} noValidate>
        <label className={css.lbl} htmlFor="mNombre">{esPago ? 'Qué es' : 'De quién'}</label>
        <input id="mNombre" ref={refs.nombre} className={css.inp} value={b.nombre} autoComplete="off"
          placeholder={esPago ? 'Ej.: Arriendo bodega' : 'Ej.: Cliente Bogotá'}
          onChange={(e) => setB({ ...b, nombre: e.target.value })} aria-invalid={error !== null && !b.nombre.trim()} />

        <label className={css.lbl} htmlFor="mMonto">Monto</label>
        <div className={css.montoFila}>
          <input id="mMonto" ref={refs.monto} className={`${css.inp} num`} inputMode="decimal" autoComplete="off"
            value={montoTexto ? PREFIJO[b.moneda] + montoTexto : ''}
            placeholder={PREFIJO[b.moneda] + '0'}
            onChange={(e) => {
              const t = agrupar(e.target.value.replace(/^(US|MX)?\$\s?/, ''))
              setMontoTexto(t)
              setB({ ...b, monto: aDecimal(t) })
            }} />
          <Segmentado className={css.mini} etiqueta="Moneda" valor={b.moneda} alCambiar={(m) => setB({ ...b, moneda: m })}
            opciones={[{ valor: 'COP', etiqueta: 'COP' }, { valor: 'USD', etiqueta: 'USD' }, { valor: 'MXN', etiqueta: 'MXN' }]} />
        </div>

        <label className={css.lbl} htmlFor="mFecha">Fecha</label>
        <input id="mFecha" ref={refs.fecha} type="date" className={`${css.inp} num`} value={b.fecha} onChange={(e) => setB({ ...b, fecha: e.target.value })} />

        {esPago && (
          <>
            <span className={css.lbl} id="mRepite">Se repite</span>
            <Segmentado etiqueta="Se repite" valor={b.repeticion} alCambiar={(r) => setB({ ...b, repeticion: r })}
              opciones={[{ valor: 'no', etiqueta: 'No' }, { valor: 'quincenal', etiqueta: 'Cada quincena' }, { valor: 'mensual', etiqueta: 'Cada mes' }]} />
          </>
        )}
        {error && <p className={css.err} role="alert">{error}</p>}
      </form>
    </Vista>
  )
}
