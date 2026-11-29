import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import {
  useConexion, useGuardarPago, useGuardarRegla, useIniciarConexion, usePagos, usePagosSugeridos, useReglas, useSaldos,
} from '../../shared/api/consultas'
import type { Moneda, PagoSugerido, Repeticion } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { IcChulo, Logo } from '../../shared/componentes/Iconos'
import { Interruptor } from '../../shared/componentes/Interruptor'
import { fechaCorta, formatoMonto, partes } from '../../shared/formato/formato'
import { useRetornoConexion } from '../../shared/hooks/useRetornoConexion'
import css from './Inicio.module.css'

type Paso = 1 | 2 | 3

const ORDEN_MONEDAS: Moneda[] = ['COP', 'USD', 'MXN']

/** Próximo 15 o 30 (o fin de febrero) desde hoy, como "AAAA-MM-DD": solo si no hay sugerencia de Belo. */
function proximaQuincena(): string {
  const hoy = new Date()
  const a = hoy.getFullYear(), m = hoy.getMonth(), d = hoy.getDate()
  const fin = Math.min(30, new Date(a, m + 1, 0).getDate())
  const f = d <= 15 ? new Date(a, m, 15) : d <= fin ? new Date(a, m, fin) : new Date(a, m + 1, 15)
  return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, '0')}-${String(f.getDate()).padStart(2, '0')}`
}

const soloDigitos = (s: string) => s.replace(/\D/g, '').replace(/^0+(?=\d)/, '')

/**
 * Bienvenida en tres pasos: conectar Belo, registrar los pagos que se repiten (sugeridos desde los
 * movimientos de Belo) y elegir las reglas recomendadas. `?paso=2` o `?paso=3` abre directamente ese paso.
 */
export function Inicio() {
  const [params] = useSearchParams()
  const pedido = Number(params.get('paso'))
  const [paso, setPaso] = useState<Paso>(pedido === 2 || pedido === 3 ? pedido : 1)
  const [resPagos, setResPagos] = useState<string | null>(pedido === 3 ? 'Pagos registrados' : null)
  const navegar = useNavigate()
  const avisar = useAvisar()
  const titulo = useRef<HTMLHeadingElement>(null)

  useEffect(() => { titulo.current?.focus({ preventScroll: true }) }, [])

  const listo = () => {
    navegar('/')
    avisar('Listo. Ya estoy vigilando el dólar.')
  }

  return (
    <div className={css.inicio}>
      <div className={css.caja}>
        <span className={css.logo}><Logo tam={30} />Kairo</span>
        <h1 className={css.tit} ref={titulo} tabIndex={-1}>Tres pasos y empiezo a vigilar</h1>
        <p className={css.sub}>Te aviso cuándo convertir. Nada se mueve sin tu código.</p>
        <ol className={css.pasos}>
          <PasoItem n={1} actual={paso} titulo="Conecta Belo" resultado={paso > 1 ? 'Conectada' : null}>
            <PasoConectar alSeguir={() => setPaso(2)} />
          </PasoItem>
          <PasoItem n={2} actual={paso} titulo="Registra tus pagos" resultado={paso > 2 ? resPagos : null}>
            <PasoPagos alSeguir={(r) => { setResPagos(r); setPaso(3) }} />
          </PasoItem>
          <PasoItem n={3} actual={paso} titulo="Elige tus reglas" resultado={null}>
            <PasoReglas alTerminar={listo} />
          </PasoItem>
        </ol>
      </div>
    </div>
  )
}

function PasoItem({ n, actual, titulo, resultado, children }: { n: Paso; actual: Paso; titulo: string; resultado: string | null; children: ReactNode }) {
  const hecho = n < actual
  const enCurso = n === actual
  return (
    <li className={`${css.paso} ${hecho ? css.hecho : ''}`} aria-current={enCurso ? 'step' : undefined}>
      <div className={css.pasoCab}>
        <span className={css.pasoN} aria-hidden="true">
          {hecho ? <svg width="14" height="14" viewBox="0 0 14 14"><path d="M3.2 7.3 5.8 9.8 10.8 4.6" fill="none" stroke="#170B33" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg> : n}
        </span>
        <span className={css.pasoT}>{titulo}<span className="oculto">{hecho ? ', hecho' : enCurso ? ', paso actual' : ''}</span></span>
        {resultado && <span className={css.pasoRes}>{resultado}</span>}
      </div>
      {enCurso && <div className={css.pasoCuerpo}>{children}</div>}
    </li>
  )
}

/* ---------- paso 1: conectar Belo ---------- */

function PasoConectar({ alSeguir }: { alSeguir: () => void }) {
  const { data, isPending } = useConexion()
  const iniciar = useIniciarConexion()
  const [error, setError] = useState<string | null>(null)
  useRetornoConexion(useCallback((m: string) => setError(m), []))
  const conectado = data?.conectado === true
  const saldos = useSaldos()
  const siguiente = useRef<HTMLButtonElement>(null)
  useEffect(() => { if (conectado) siguiente.current?.focus({ preventScroll: true }) }, [conectado])

  if (conectado) {
    const leidos = ORDEN_MONEDAS
      .map((m) => saldos.data?.saldos.find((s) => s.moneda === m))
      .filter((s) => s !== undefined)
      .map((s) => formatoMonto(s.disponible, s.moneda))
    return (
      <>
        <p className={css.conectado}><IcChulo />{data.cuenta ?? 'Cuenta Belo'}</p>
        <p className={`${css.saldosLeidos} num`}>{saldos.data ? leidos.join(' · ') : 'Leyendo tus saldos…'}</p>
        <button ref={siguiente} className={css.btn} type="button" onClick={alSeguir}>Siguiente</button>
      </>
    )
  }

  const conectar = () => {
    setError(null)
    iniciar.mutate(undefined, { onError: (e) => setError(textoError(e)) })
  }
  return (
    <>
      <p>Leo tus saldos y cotizo. No puedo mover plata.</p>
      {error && <p className={css.error} role="alert">{error}</p>}
      <button className={css.btn} type="button" onClick={conectar} disabled={iniciar.isPending || isPending}>
        {iniciar.isPending ? <><span className={css.cargando} aria-hidden="true" />Conectando…</> : error ? 'Intentar de nuevo' : 'Conectar Belo'}
      </button>
    </>
  )
}

/* ---------- paso 2: los pagos que se repiten (sugeridos desde los movimientos de Belo) ---------- */

interface FilaPago {
  nombre: string
  moneda: Moneda
  repeticion: Repeticion
  fecha: string
  activa: boolean
  digitos: string
}

/** "Cada 15 y 30" · "Cada mes, el 1" · "Una vez" según la próxima fecha. */
function cadaCuanto(repeticion: Repeticion, fecha: string): string {
  const d = partes(fecha).dia
  if (repeticion === 'quincenal') return d <= 15 ? `Cada ${d} y ${d + 15}` : `Cada ${d - 15} y ${d}`
  if (repeticion === 'mensual') return `Cada mes, el ${d}`
  return 'Una vez'
}

const mismoNombre = (a: string, b: string) => a.trim().toLocaleLowerCase('es') === b.trim().toLocaleLowerCase('es')

function PasoPagos({ alSeguir }: { alSeguir: (resultado: string) => void }) {
  const sugeridos = usePagosSugeridos()
  if (sugeridos.isPending) return <p className={css.notaPaso} role="status">Reviso tus movimientos de Belo…</p>
  // si Belo no responde, se sigue como si no hubiera sugerencias
  return <FormPagos sugeridos={sugeridos.data ?? []} alSeguir={alSeguir} />
}

function FormPagos({ sugeridos, alSeguir }: { sugeridos: PagoSugerido[]; alSeguir: (resultado: string) => void }) {
  const pagos = usePagos()
  const guardar = useGuardarPago()
  const hay = sugeridos.length > 0
  const [filas, setFilas] = useState<FilaPago[]>(() => hay
    ? sugeridos.map((s) => ({ nombre: s.nombre, moneda: s.moneda, repeticion: s.repeticion, fecha: s.fecha_proxima, activa: true, digitos: soloDigitos(s.monto.split('.')[0]) }))
    : [{ nombre: 'Nómina', moneda: 'COP', repeticion: 'quincenal', fecha: proximaQuincena(), activa: true, digitos: '' }])
  const [error, setError] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => { input.current?.focus({ preventScroll: true }) }, [])

  const cambiar = (i: number, c: Partial<FilaPago>) => setFilas((fs) => fs.map((f, j) => (j === i ? { ...f, ...c } : f)))

  const seguir = async () => {
    setError(null)
    const activas = filas.filter((f) => f.activa)
    const vacia = activas.find((f) => !f.digitos || f.digitos === '0')
    if (vacia) { setError(`Escribe el monto de ${vacia.nombre.toLocaleLowerCase('es')} o apágalo.`); return }
    setGuardando(true)
    try {
      for (const f of activas) {
        // si ya está registrado con ese nombre, se actualiza en vez de duplicarlo
        const ya = pagos.data?.find((p) => p.moneda === f.moneda && mismoNombre(p.nombre, f.nombre))
        if (ya && soloDigitos(ya.monto.split('.')[0]) === f.digitos && ya.repeticion === f.repeticion) continue
        await guardar.mutateAsync({ id: ya?.id ?? null, pago: { nombre: f.nombre, monto: f.digitos, moneda: f.moneda, fecha: f.fecha, repeticion: f.repeticion } })
      }
    } catch (e) {
      setError(textoError(e))
      setGuardando(false)
      return
    }
    setGuardando(false)
    alSeguir(activas.length === 0 ? 'Sin pagos aún' : activas.length === 1 ? `${activas[0].nombre} · ${cadaCuanto(activas[0].repeticion, activas[0].fecha).toLocaleLowerCase('es')}` : `${activas.length} pagos que se repiten`)
  }

  return (
    <>
      <p>{hay ? 'Lo vimos en tus movimientos de Belo. Revisa los montos.' : '¿Pagas nómina? Escribe el monto y la tengo en cuenta cada 15 y 30.'}</p>
      {filas.map((f, i) => (
        <div key={f.nombre} className={css.nomina}>
          <Interruptor activo={f.activa} alCambiar={(on) => cambiar(i, { activa: on })} etiqueta={`Registrar ${f.nombre.toLocaleLowerCase('es')}`} />
          <span className={css.que}>
            <b>{f.nombre}</b>
            <span className={css.envuelve}>{cadaCuanto(f.repeticion, f.fecha)}{hay ? ` · próximo ${fechaCorta(f.fecha)}` : ''}</span>
          </span>
          <label className="oculto" htmlFor={`ini-pago-${i}`}>Monto de {f.nombre.toLocaleLowerCase('es')}</label>
          <input
            ref={i === 0 ? input : undefined}
            id={`ini-pago-${i}`}
            className={`${css.inp} num`}
            inputMode="numeric"
            autoComplete="off"
            placeholder="$0"
            disabled={!f.activa}
            value={f.digitos ? formatoMonto(f.digitos, f.moneda) : ''}
            onChange={(e) => cambiar(i, { digitos: soloDigitos(e.target.value) })}
            onKeyDown={(e) => { if (e.key === 'Enter') void seguir() }}
          />
        </div>
      ))}
      <p className={css.notaPaso}>{hay ? 'Proveedores y lo demás los agregas en Pagos.' : 'Arriendo y proveedores los agregas en Pagos.'}</p>
      {error && <p className={css.error} role="alert">{error}</p>}
      <button className={css.btn} type="button" onClick={() => void seguir()} disabled={guardando}>
        {guardando ? 'Guardando…' : 'Siguiente'}
      </button>
    </>
  )
}

/* ---------- paso 3: las reglas recomendadas ---------- */

function PasoReglas({ alTerminar }: { alTerminar: () => void }) {
  const { data, isPending, error } = useReglas()
  const guardar = useGuardarRegla()
  const avisar = useAvisar()
  const [pendiente, setPendiente] = useState<string | null>(null)

  const cambiar = (id: string, activa: boolean) => {
    setPendiente(id)
    guardar.mutate({ id, regla: { activa } }, {
      onError: (e) => avisar(textoError(e)),
      onSettled: () => setPendiente(null),
    })
  }

  return (
    <>
      <p>Estas son las recomendadas. Las cambias cuando quieras.</p>
      {isPending ? <p className={css.notaPaso} role="status">Cargando tus reglas…</p> : error ? (
        <p className={css.error} role="alert">{textoError(error)}</p>
      ) : (
        <ul className={css.reglas}>
          {data?.filter((r) => r.id).map((r) => (
            <li key={r.id}>
              <span>{r.frase}</span>
              <Interruptor activo={r.activa} etiqueta={r.frase} deshabilitado={pendiente === r.id}
                alCambiar={(on) => cambiar(r.id as string, on)} />
            </li>
          ))}
        </ul>
      )}
      <button className={css.btn} type="button" onClick={alTerminar}>Listo</button>
    </>
  )
}
