import { Link } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import {
  useAjustes, useCobertura, useConexion, useDesconectar, useGuardarAjustes, useIA, useIniciarConexion, useMcp,
} from '../../shared/api/consultas'
import type { Ajustes } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando, ErrorVista } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcFlecha } from '../../shared/componentes/Iconos'
import { Interruptor } from '../../shared/componentes/Interruptor'
import { Segmentado } from '../../shared/componentes/Segmentado'
import { comparar, restar, sumar } from '../../shared/formato/decimal'
import { fechaCorta, formatoMonto } from '../../shared/formato/formato'
import v from '../../shared/estilos/vista.module.css'
import { NOMBRE_PROVEEDOR } from './ia'
import css from './Ajustes.module.css'

const FRECUENCIAS = [
  { valor: 10, etiqueta: 'Cada 10 min' },
  { valor: 20, etiqueta: 'Cada 20 min' },
  { valor: 60, etiqueta: 'Cada hora' },
]
const PASO = '1000000'

/** Ajustes: cuenta Belo, cada cuánto revisa el agente, avisos, reserva, moneda de reporte e IA. */
export function AjustesVista() {
  const { data, error, isPending, refetch } = useAjustes()
  const conexion = useConexion()
  const cobertura = useCobertura()
  const guardar = useGuardarAjustes()
  const desconectar = useDesconectar()
  const iniciar = useIniciarConexion()
  const avisar = useAvisar()

  const cambiar = (a: Partial<Ajustes>, mensaje: string) =>
    guardar.mutate(a, { onSuccess: () => avisar(mensaje), onError: (e) => avisar(textoError(e)) })

  const c = conexion.data
  return (
    <Vista>
      <h2 className={v.hVista}>Ajustes</h2>
      {isPending ? <Cargando /> : error || !data ? <ErrorVista error={error} alReintentar={() => void refetch()} /> : (
        <>
          <div className={css.aj}>
            <div className={css.cab}>
              <span className={css.que}>
                <b>Cuenta Belo</b>
                <span>{!c ? '…' : c.conectado ? `${c.cuenta ?? 'Tu cuenta'} · ${c.conectada_desde ? `conectada desde el ${fechaCorta(c.conectada_desde)}` : 'conectada'}` : 'Desconectada. El agente está en pausa.'}</span>
              </span>
              {c?.conectado ? (
                <button type="button" className={css.txtBtn} disabled={desconectar.isPending}
                  onClick={() => desconectar.mutate(undefined, { onSuccess: () => avisar('Belo desconectado. El agente queda en pausa.'), onError: (e) => avisar(textoError(e)) })}>
                  {desconectar.isPending ? 'Desconectando…' : 'Desconectar'}
                </button>
              ) : c ? (
                <button type="button" className={`${css.txtBtn} ${css.morado}`} disabled={iniciar.isPending}
                  onClick={() => iniciar.mutate(undefined, { onError: (e) => avisar(textoError(e)) })}>
                  {iniciar.isPending ? 'Conectando…' : 'Conectar'}
                </button>
              ) : null}
            </div>
          </div>

          <div className={css.aj}>
            <div className={css.cab}><span className={css.que}><b id="aj-rev">El agente revisa la tasa</b></span></div>
            <Segmentado className={css.segm} etiqueta="El agente revisa la tasa" opciones={FRECUENCIAS} valor={data.frecuencia_minutos}
              alCambiar={(m) => cambiar({ frecuencia_minutos: m }, m === 60 ? 'Reviso la tasa cada hora.' : `Reviso la tasa cada ${m} minutos.`)} />
          </div>

          <div className={css.aj}>
            <div className={css.cab}>
              <span className={css.que}><b>Avisos en el celular</b></span>
              <Interruptor activo={data.avisos_push} etiqueta="Avisos en el celular" deshabilitado={guardar.isPending}
                alCambiar={(on) => cambiar({ avisos_push: on }, on ? 'Avisos en el celular: activados' : 'Avisos en el celular: apagados')} />
            </div>
            <div className={`${css.cab} ${css.segunda}`}>
              <span className={css.que}><b>Avisos por correo</b><span>Al correo de la cuenta</span></span>
              <Interruptor activo={data.avisos_correo} etiqueta="Avisos por correo" deshabilitado={guardar.isPending}
                alCambiar={(on) => cambiar({ avisos_correo: on }, on ? 'Avisos por correo: activados' : 'Avisos por correo: apagados')} />
            </div>
          </div>

          <div className={css.aj}>
            <div className={css.cab}>
              <span className={css.que}>
                <b>Reserva mínima</b>
                <span>{cobertura.data ? `Libre para trabajar: ${formatoMonto(cobertura.data.excedente.valor)}` : 'Nunca se toca.'}</span>
              </span>
            </div>
            <div className={css.pasoNum}>
              <button type="button" aria-label="Menos reserva" disabled={guardar.isPending || comparar(data.reserva, PASO) < 0}
                onClick={() => cambiar({ reserva: restar(data.reserva, PASO) }, 'Reserva guardada')}>−</button>
              <output className={`${css.valor} num`} aria-live="polite">{formatoMonto(data.reserva)}</output>
              <button type="button" aria-label="Más reserva" disabled={guardar.isPending}
                onClick={() => cambiar({ reserva: sumar(data.reserva, PASO) }, 'Reserva guardada')}>+</button>
            </div>
          </div>

          <div className={css.aj}>
            <div className={css.cab}><span className={css.que}><b>Moneda de reporte</b></span></div>
            <Segmentado className={css.segm} etiqueta="Moneda de reporte" valor={data.moneda_reporte}
              opciones={[{ valor: 'COP', etiqueta: 'Pesos' }, { valor: 'USD', etiqueta: 'Dólares' }]}
              alCambiar={(m) => cambiar({ moneda_reporte: m }, m === 'USD' ? 'Reporto en dólares.' : 'Reporto en pesos.')} />
          </div>

          <SeccionIA />
        </>
      )}
    </Vista>
  )
}

function SeccionIA() {
  const ia = useIA()
  const mcp = useMcp()
  const estadoIA = !ia.data ? (ia.error ? 'No pude leer el estado' : '…')
    : ia.data.conectado ? `${NOMBRE_PROVEEDOR[ia.data.proveedor]}${ia.data.modelo ? ` · ${ia.data.modelo}` : ''}` : 'Sin IA'
  const estadoMcp = !mcp.data ? (mcp.error ? 'No pude leer el estado' : '…')
    : mcp.data.token_configurado ? 'Token generado · solo lectura' : 'Para Claude Desktop o Cursor · solo lectura'
  return (
    <section aria-labelledby="aj-ia">
      <p className={v.subH} id="aj-ia">IA</p>
      <ul>
        <li>
          <Link to="/ajustes/ia" className={css.fila}>
            <span className={css.que}><b>Conecta tu IA</b><span>{estadoIA}</span></span>
            <IcFlecha className={css.flecha} />
          </Link>
        </li>
        <li>
          <Link to="/ajustes/mcp" className={css.fila}>
            <span className={css.que}><b>Enlaza tu IA a Kairo</b><span>{estadoMcp}</span></span>
            <IcFlecha className={css.flecha} />
          </Link>
        </li>
      </ul>
    </section>
  )
}
