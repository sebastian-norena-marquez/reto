import { Link, useLocation } from 'react-router'
import { useAjustes, useConexion, useHoy, useIniciarConexion, usePropuestas } from '../../shared/api/consultas'
import { textoError } from '../../shared/api/cliente'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import type { Propuesta } from '../../shared/api/tipos'
import { EstadoBelo } from '../../shared/componentes/EstadoBelo'
import { FilaAccion } from '../../shared/componentes/Fila'
import { Sparkline } from '../../shared/componentes/Graficas'
import { IcChulo, IcRiesgo, Logo } from '../../shared/componentes/Iconos'
import { MenuMas } from '../../shared/componentes/Menu'
import { ErrorApi } from '../../shared/api/cliente'
import { ErrorVista } from '../../shared/componentes/Estados'
import { aNumero, redondear } from '../../shared/formato/decimal'
import { fechaCorta, formatoMonto, formatoNumero, formatoPct } from '../../shared/formato/formato'
import { useEscritorio } from '../../shared/hooks/useMedia'
import { ESTADO, tituloPropuesta } from '../propuesta/textos'
import { resumenCobertura, textoEstado } from '../pagos/cobertura'
import { recienCompletada, vueltaDe } from '../propuesta/recientes'
import css from './Hoy.module.css'

const C = 106.8

function IconoPropuesta({ p, avance }: { p: Propuesta; avance: number }) {
  if (p.estado === 'completada') return <IcChulo tam={28} trazo={1.7} />
  const a = p.estado === 'en_espera' ? Math.min(1, Math.max(0, avance)) : 1
  return (
    <svg width="40" height="40" viewBox="0 0 40 40">
      <circle cx="20" cy="20" r="17" fill="none" stroke="var(--pista)" strokeWidth="3.5" />
      <circle cx="20" cy="20" r="17" fill="none" stroke="var(--morado)" strokeWidth="3.5" strokeLinecap="round"
        strokeDasharray={C} strokeDashoffset={(C * (1 - a)).toFixed(1)} transform="rotate(-90 20 20)" />
      <path d="M14 17h11l-3-3M26 23H15l3 3" fill="none" stroke="var(--indigo)" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/** Hoy: ¿estoy cubierto y hay algo que mover? Saldo, cobertura, dólar y máximo 2 filas. */
export function Hoy() {
  const { data, error, refetch } = useHoy()
  const conexion = useConexion()
  const todas = usePropuestas()
  const ajustes = useAjustes()
  const { pathname } = useLocation()
  const escritorio = useEscritorio()

  const desconectado = conexion.data?.conectado === false || (error instanceof ErrorApi && error.estado === 502)
  if (desconectado) return <HoyDesconectado detalle={conexion.data?.detalle} />
  if (error && !data) return <div className={css.errorHoy}><ErrorVista error={error} alReintentar={() => void refetch()} /></div>

  // en dólares: saldo total / compra de hoy, redondeado a centenas (es una referencia, no un monto a mover)
  const saldo = !data ? null : ajustes.data?.moneda_reporte === 'USD' && data.tasa
    ? formatoMonto(String(Math.round(aNumero(data.saldo_total) / aNumero(data.tasa.compra) / 100) * 100), 'USD')
    : formatoMonto(redondear(data.saldo_total, -5)) // como el prototipo: a cientos de miles
  const resumen = data ? resumenCobertura(data.cobertura) : null
  const cobertura = !resumen
    ? null
    : resumen.riesgo
      ? `Revisa el pago del ${fechaCorta(resumen.riesgo.l.fecha)}`
      : resumen.hasta ? `Pagos cubiertos hasta el ${fechaCorta(resumen.hasta)}` : 'No tienes pagos registrados'

  const t = data?.tasa
  const s = data?.senal
  const contexto = s?.brecha_pct
    ? `${formatoPct(s.brecha_pct)} ${aNumero(s.referencia ?? '0') >= aNumero(t?.compra ?? '0') ? 'bajo' : 'sobre'} el promedio`
    : ''
  const avance = s?.brecha_pct && s.pct ? aNumero(s.brecha_pct) / aNumero(s.pct) : 0

  // la conversión recién completada se queda en Hoy (con su chulo) hasta el día siguiente; mientras
  // tanto, su "volver a pesos" se ve en la fila del pago que depende de él
  const reciente = recienCompletada(todas.data)
  const vuelta = reciente ? vueltaDe(reciente, todas.data) : null
  const abiertas = (data?.propuestas ?? []).filter((p) => p.id !== reciente?.id && p.id !== vuelta?.id)
  const propuestas = [...(reciente ? [reciente] : []), ...abiertas].slice(0, 2)
  const filaPago = resumen?.riesgo ?? resumen?.depende[0]
  const primera = propuestas[0]?.id

  return (
    <>
      <div className={css.hero}>
        <span className={css.marca}>
          <span className={css.logo}><Logo invertido tam={28} />Kairo</span>
          <EstadoBelo className={css.belo} />
          <MenuMas />
        </span>
        <Link to="/pagos" className={css.heroEnlace} aria-label={saldo ? `Saldo total ${saldo}. ${cobertura}. Ver pagos y monedas` : 'Cargando saldo'}>
          <span className={css.saldoEt}>Saldo total</span>
          {saldo ? <span className={css.saldo}>{saldo}</span> : <span className={`${css.saldo} ${css.esqueleto}`} aria-hidden="true" />}
          <span className={css.estado}>
            {!resumen ? <span className={css.esqLinea} /> : resumen.riesgo ? <IcRiesgo /> : <IcChulo />}
            {cobertura}
          </span>
        </Link>
      </div>

      <Link
        to="/tasa"
        className={css.tasa}
        aria-label={t ? `Dólar ${formatoNumero(t.compra, 2)} pesos${contexto ? ', ' + contexto : ''}. El agente está vigilando. Ver la tasa` : 'Ver la tasa'}
      >
        <span>
          <span className={css.tasaEt}>Dólar {t && <span className={css.vig}><span className="punto" />Vigilando</span>}</span>
          <span className={`${css.tasaValor} num`}>{t ? formatoNumero(t.compra, 2) : '—'}</span>
          <span className={css.tasaCtx}>{contexto}</span>
        </span>
        {data && data.serie_7d.length > 1 && <Sparkline valores={data.serie_7d.map((p) => p.compra)} />}
      </Link>

      <ul className={css.feed}>
        {propuestas.map((p) => (
          <FilaAccion
            key={p.id}
            a={`/propuestas/${p.id}`}
            icono={<IconoPropuesta p={p} avance={avance} />}
            titulo={p.estado === 'completada' ? `Convertiste ${formatoMonto(p.monto, p.moneda)}` : tituloPropuesta(p)}
            estado={p.estado === 'completada'
              ? `${formatoMonto(p.cotizacion?.monto_destino ?? p.escenarios?.recibes ?? '0', p.moneda_destino)} a ${formatoNumero(p.cotizacion?.precio ?? p.escenarios?.precio ?? '0', 2)}`
              : p.operacion === 'vender_usd' && p.estado === 'en_espera' && p.fecha_limite ? `Antes del ${fechaCorta(p.fecha_limite)}`
              : (p.estado === 'cotizada' || p.estado === 'lista') && s && !s.cumple && p.operacion === 'comprar_usd' ? 'En espera' : ESTADO[p.estado].texto}
            tonoEstado={ESTADO[p.estado].tono}
            seleccionada={escritorio && (pathname === `/propuestas/${p.id}` || (pathname === '/' && p.id === primera))}
          />
        ))}
        {propuestas.length < 2 && filaPago && (
          <FilaAccion
            a="/pagos"
            icono={<IcRiesgo tam={22} />}
            titulo={`${filaPago.l.nombre} del ${fechaCorta(filaPago.l.fecha)}`}
            estado={textoEstado(filaPago.e, filaPago.moneda)}
          />
        )}
        {propuestas.length < 2 && !filaPago && data?.avisos[0] && (
          <FilaAccion a="/actividad" icono={<IcRiesgo tam={22} />} titulo={data.avisos[0].titulo} estado={data.avisos[0].detalle ?? ''} />
        )}
      </ul>

      <Link to="/preguntar" className={css.preguntar} aria-current={pathname === '/preguntar' ? 'true' : undefined}>
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M3 4.5A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5v6a1.5 1.5 0 0 1-1.5 1.5H8l-3.5 3v-3h0A1.5 1.5 0 0 1 3 10.5z" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" /></svg>
        Pregúntale a Kairo
      </Link>
    </>
  )
}

function HoyDesconectado({ detalle }: { detalle?: string }) {
  const iniciar = useIniciarConexion()
  const avisar = useAvisar()
  return (
    <>
      <div className={css.hero}>
        <span className={css.marca}>
          <span className={css.logo}><Logo invertido tam={28} />Kairo</span>
          <EstadoBelo className={css.belo} />
          <MenuMas />
        </span>
        <p className={css.offTit}>Belo está desconectado</p>
        <p className={css.offTxt}>No veo tu saldo ni el dólar. El agente está en pausa.</p>
        <button type="button" className={css.btnBlanco} disabled={iniciar.isPending}
          onClick={() => iniciar.mutate(undefined, { onError: (e) => avisar(textoError(e)) })}>
          {iniciar.isPending ? 'Conectando…' : 'Volver a conectar'}
        </button>
      </div>
      <p className={css.offNota}>{detalle ? detalle + ' ' : ''}Tus pagos y reglas siguen guardados; nada se mueve sin ti.</p>
    </>
  )
}
