import { useEffect, useEffectEvent, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { textoError } from '../../shared/api/cliente'
import { useEliminarRegla, useGuardarRegla, useInterpretarRegla, useReglas, useVistaPrevia } from '../../shared/api/consultas'
import type { DefinicionRegla, TipoRegla, VistaPrevia } from '../../shared/api/tipos'
import { useAvisar } from '../../shared/componentes/avisoContexto'
import { Cargando } from '../../shared/componentes/Estados'
import { Vista } from '../../shared/componentes/Hoja'
import { IcEnviar, IcFlecha, IcVolver } from '../../shared/componentes/Iconos'
import { Segmentado } from '../../shared/componentes/Segmentado'
import { aNumero } from '../../shared/formato/decimal'
import { fechaDiaMes, formatoNumero, veces } from '../../shared/formato/formato'
import { useAncho } from '../../shared/hooks/useAncho'
import v from '../../shared/estilos/vista.module.css'
import { ATAJOS, HUECOS, pasoHueco, ponerHueco, segmentos, textoHueco, valorHueco, type ClaveHueco } from './frases'
import type { EstadoNavReglas } from './ReglasLista'
import css from './Reglas.module.css'

function useDiferido<T>(valor: T, ms = 220): T {
  const [d, setD] = useState(valor)
  useEffect(() => {
    const t = window.setTimeout(() => setD(valor), ms)
    return () => window.clearTimeout(t)
  }, [valor, ms])
  return d
}

/**
 * Nueva regla o edición. Paso 1: escribirla o elegir un tipo. Paso 2: "Así la entendí" con
 * huecos editables, vista previa de 30 días y guardar.
 */
export function ReglaEditor() {
  const { id } = useParams()
  const [busqueda] = useSearchParams()
  const reglas = useReglas()
  if (id && reglas.isPending) return <Vista><Cargando /></Vista>
  const existente = id ? reglas.data?.find((r) => r.id === id) : undefined
  if (id && !existente) {
    return (
      <Vista>
        <h2 className={v.hVista}>Esa regla ya no existe</h2>
        <p className={v.lineaDato}>Puede que la hayas eliminado.</p>
      </Vista>
    )
  }
  const inicial = existente ? ({ tipo: existente.tipo, parametros: existente.parametros } as DefinicionRegla) : null
  return <Editor key={id ?? `nueva-${busqueda.get('texto') ?? ''}`} id={id ?? null} inicial={inicial} activa={existente?.activa ?? true} />
}

function Editor({ id, inicial, activa }: { id: string | null; inicial: DefinicionRegla | null; activa: boolean }) {
  const editando = id !== null
  const navegar = useNavigate()
  const avisar = useAvisar()
  const [busqueda] = useSearchParams()
  const interpretar = useInterpretarRegla()
  const guardar = useGuardarRegla()
  const eliminar = useEliminarRegla()

  const [regla, setRegla] = useState<DefinicionRegla | null>(inicial)
  const [dicho, setDicho] = useState<string | null>(null)
  const [texto, setTexto] = useState(busqueda.get('texto') ?? '')
  const [noEntendi, setNoEntendi] = useState<TipoRegla[] | null>(null)
  const [abierto, setAbierto] = useState<ClaveHueco | null>(null)

  const campo = useRef<HTMLTextAreaElement>(null)
  const asi = useRef<HTMLParagraphElement>(null)
  const tipos = useRef<HTMLUListElement>(null)
  const frase = useRef<HTMLParagraphElement>(null)
  const editor = useRef<HTMLDivElement>(null)
  const enfocar = useRef<'asi' | 'tipos' | 'campo' | { hueco: ClaveHueco } | { boton: string } | null>(null)

  useEffect(() => {
    const f = enfocar.current
    if (!f) return
    enfocar.current = null
    if (f === 'asi') asi.current?.focus()
    else if (f === 'tipos') tipos.current?.querySelector<HTMLButtonElement>('button')?.focus()
    else if (f === 'campo') campo.current?.focus()
    else if ('hueco' in f) frase.current?.querySelector<HTMLButtonElement>(`[data-k="${f.hueco}"]`)?.focus()
    else editor.current?.querySelector<HTMLButtonElement>(`.${f.boton}`)?.focus()
  })

  // enfoque inicial en el campo (escritorio enseguida; en móvil, después de que sube la hoja)
  // ?texto=... llega ya escrita y se interpreta sola (enlaces directos y demo)
  const autoEnviado = useRef(false)
  const alMontar = useEffectEvent(() => {
    if (editando) return
    const inicialTexto = busqueda.get('texto')
    if (inicialTexto && !autoEnviado.current) {
      autoEnviado.current = true
      enviar(inicialTexto)
      return
    }
    const t = window.setTimeout(() => campo.current?.focus({ preventScroll: true }), 380)
    return () => window.clearTimeout(t)
  })
  useEffect(() => alMontar(), [])

  function enviar(t: string) {
    const limpio = t.trim()
    if (!limpio) { campo.current?.focus(); return }
    interpretar.mutate(limpio, {
      onSuccess: (r) => {
        if (r.entendida && r.regla) {
          setRegla({ tipo: r.regla.tipo, parametros: r.regla.parametros } as DefinicionRegla)
          setDicho(limpio)
          setAbierto(null)
          enfocar.current = 'asi'
        } else {
          setNoEntendi(r.tipos_sugeridos.length ? r.tipos_sugeridos : ATAJOS.map((a) => a.tipo))
          enfocar.current = 'tipos'
        }
      },
      onError: (e) => avisar(textoError(e)),
    })
  }

  const alEnviar = (e: FormEvent) => { e.preventDefault(); enviar(texto) }

  const alGuardar = () => {
    if (!regla) return
    guardar.mutate(
      { id, regla: { ...regla, activa } as DefinicionRegla & { activa: boolean } },
      {
        onSuccess: (r) => {
          avisar('Regla guardada')
          navegar('/reglas', { state: (editando || !r.id ? {} : { nueva: r.id }) satisfies EstadoNavReglas })
        },
        onError: (e) => avisar(textoError(e)),
      },
    )
  }

  const alEliminar = () => {
    if (!id) return
    eliminar.mutate(id, {
      onSuccess: () => { avisar('Regla eliminada'); navegar('/reglas') },
      onError: (e) => avisar(textoError(e)),
    })
  }

  const paso = regla ? 2 : 1
  const atajos = noEntendi ? ATAJOS.filter((a) => noEntendi.includes(a.tipo)) : ATAJOS

  return (
    <Vista
      pie={paso === 2 ? (
        <>
          <button className={`${v.btn} ${v.btn1} ${css.guardar}`} type="button" onClick={alGuardar} disabled={guardar.isPending}>
            {guardar.isPending ? 'Guardando…' : 'Guardar regla'}
          </button>
          {editando && (
            <button className={`${v.btn} ${v.btn2}`} type="button" onClick={alEliminar} disabled={eliminar.isPending}>Eliminar regla</button>
          )}
        </>
      ) : undefined}
    >
      <button className={v.volver} type="button" onClick={() => navegar('/reglas')}><IcVolver />Reglas</button>
      <h2 className={v.hVista}>{editando ? 'Editar regla' : 'Nueva regla'}</h2>

      {paso === 1 && (
        <>
          <form className={css.campo} onSubmit={alEnviar}>
            <label className="oculto" htmlFor="reglaTexto">Escribe la regla como la dirías</label>
            <textarea
              id="reglaTexto"
              ref={campo}
              rows={3}
              value={texto}
              placeholder="Ej.: si el dólar baja de 3.450, avísame para comprar"
              onChange={(e) => { setTexto(e.target.value); setNoEntendi(null) }}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviar(texto) } }}
            />
            <button className={css.enviar} type="submit" aria-label="Interpretar la regla" disabled={interpretar.isPending}><IcEnviar /></button>
          </form>
          {noEntendi && <p className={css.noEntendi} role="status">No la entendí del todo. Elige un tipo:</p>}
          <p className={css.etTipos}>O elige un tipo</p>
          <ul ref={tipos}>
            {atajos.map((a) => (
              <li key={a.tipo}>
                <button
                  type="button"
                  className={css.tipo}
                  onClick={() => { setRegla(a.regla); setDicho(null); setAbierto(null); enfocar.current = 'asi' }}
                >
                  <span>{a.etiqueta}</span>
                  <IcFlecha tam={16} />
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      {paso === 2 && regla && (
        <>
          {dicho && <p className={css.dicho}>“{dicho}”</p>}
          <p className={css.asi} ref={asi} tabIndex={-1}>
            {dicho ? 'Así la entendí' : 'Así queda tu regla'}
            {dicho && interpretar.data?.fuente && <span className={css.fuente}>{interpretar.data.fuente === 'ia' ? 'con tu IA' : 'sin IA'}</span>}
          </p>
          <p className={css.frase} ref={frase}>
            {segmentos(regla).map((s, i) =>
              typeof s === 'string' ? (
                <span key={i}>{s}</span>
              ) : (
                <button
                  key={s.hueco}
                  type="button"
                  className={`${css.hueco} num`}
                  data-k={s.hueco}
                  aria-expanded={abierto === s.hueco}
                  aria-controls="reglaEditorHueco"
                  aria-label={`Cambiar ${HUECOS[s.hueco].nombre}: ${textoHueco(regla, s.hueco)}`}
                  onClick={() => { setAbierto(abierto === s.hueco ? null : s.hueco); enfocar.current = { hueco: s.hueco } }}
                >
                  {textoHueco(regla, s.hueco)}
                </button>
              ),
            )}
          </p>

          <div id="reglaEditorHueco" ref={editor} hidden={!abierto}>
            {abierto && <EditorHueco
              regla={regla}
              clave={abierto}
              alCambiar={(r, foco) => { setRegla(r); if (foco) enfocar.current = { boton: foco } }}
              alCerrar={() => { const k = abierto; setAbierto(null); enfocar.current = { hueco: k } }}
              alElegir={(r) => { const k = abierto; setRegla(r); setAbierto(null); enfocar.current = { hueco: k } }}
            />}
          </div>

          <Previa regla={regla} />

          {!editando && (
            <button className={css.otra} type="button" onClick={() => { setRegla(null); setDicho(null); enfocar.current = 'campo' }}>
              Escribir otra
            </button>
          )}
        </>
      )}
    </Vista>
  )
}

interface PropsEditorHueco {
  regla: DefinicionRegla
  clave: ClaveHueco
  alCambiar: (r: DefinicionRegla, foco?: string) => void
  alCerrar: () => void
  alElegir: (r: DefinicionRegla) => void
}

function EditorHueco({ regla, clave, alCambiar, alCerrar, alElegir }: PropsEditorHueco) {
  const h = HUECOS[clave]
  if (h.tipo === 'num') {
    return (
      <div className={css.editor}>
        <button type="button" className={css.menos} aria-label={`Menos ${h.nombre}`} onClick={() => alCambiar(pasoHueco(regla, clave, -1), css.menos)}>−</button>
        <output className={`${css.valor} num`} aria-live="polite">{h.fmt(valorHueco(regla, clave))}</output>
        <button type="button" className={css.mas} aria-label={`Más ${h.nombre}`} onClick={() => alCambiar(pasoHueco(regla, clave, 1), css.mas)}>+</button>
        <button type="button" className={css.listo} onClick={alCerrar}>Listo</button>
      </div>
    )
  }
  return (
    <div className={css.editor}>
      <Segmentado
        variante="editor"
        etiqueta={h.nombre}
        opciones={h.ops.map(([valor, etiqueta]) => ({ valor, etiqueta }))}
        valor={valorHueco(regla, clave)}
        alCambiar={(valor) => alElegir(ponerHueco(regla, clave, valor))}
      />
    </div>
  )
}

/** "Con los datos de los últimos 30 días se habría activado N veces", con la mini gráfica. */
function Previa({ regla }: { regla: DefinicionRegla }) {
  const diferida = useDiferido(regla)
  const { data, isError } = useVistaPrevia(diferida)
  const [caja, W] = useAncho<HTMLDivElement>()

  const dispara = data ? data.veces !== null : false
  let texto: ReactNode = 'Calculando con los últimos 30 días…'
  if (isError) texto = 'No pude calcular la vista previa ahora.'
  else if (data && !dispara) texto = data.permite_hoy ?? data.regla.permite_hoy ?? 'Esta regla no se dispara sola.'
  else if (data && data.veces) texto = <>Con los datos de los últimos {data.dias} días se habría activado <b>{veces(data.veces)}</b>.</>
  else if (data) texto = `Con los datos de los últimos ${data.dias} días no se habría activado.`

  return (
    <div className={css.previa} ref={caja}>
      <p aria-live="polite">{texto}</p>
      {data && dispara && W > 0 && <MiniGrafica previa={data} ancho={W} />}
    </div>
  )
}

/** La serie evaluada y la línea de la regla en cada punto vienen en la vista previa del backend. */
function MiniGrafica({ previa, ancho: W }: { previa: VistaPrevia; ancho: number }) {
  const puntos = previa.serie
  const H = 128, L = 2, R = 2, T = 10, B = 22
  const serie = puntos.map((p) => aNumero(p.compra))
  const ts = puntos.map((p) => Date.parse(p.instante))
  const N = serie.length
  if (N < 2) return null
  const umbral = previa.linea_umbral.map((p) => (p.valor === null ? null : aNumero(p.valor)))
  const hayUmbral = umbral.some((x) => x !== null)
  const vals = [...serie, ...umbral.filter((x) => x !== null), ...previa.disparos.map((d) => aNumero(d.precio))] as number[]
  let mn = Math.min(...vals), mx = Math.max(...vals)
  const pd = (mx - mn) * 0.08
  mn -= pd; mx += pd
  const X = (t: number) => L + ((t - ts[0]) / (ts[N - 1] - ts[0])) * (W - L - R)
  const Y = (val: number) => T + ((mx - val) / (mx - mn)) * (H - T - B)
  const camino = (arr: number[]) => arr.map((val, j) => `${j ? 'L' : 'M'}${X(ts[j]).toFixed(1)} ${Y(val).toFixed(1)}`).join('')
  const puntosD = previa.disparos.filter((d) => { const t = Date.parse(d.instante); return t >= ts[0] && t <= ts[N - 1] })
  const etiqueta = `Dólar de los últimos 30 días con ${veces(previa.veces ?? 0)} en que la regla se habría activado${puntosD.length ? ': ' + puntosD.map((d) => fechaDiaMes(d.instante)).join(', ') : ''}`

  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={etiqueta}>
      {hayUmbral && <path d={umbral.map((val, j) => (val === null ? '' : `${j && umbral[j - 1] !== null ? 'L' : 'M'}${X(ts[j]).toFixed(1)} ${Y(val).toFixed(1)}`)).join('')} fill="none" stroke="#00B37E" strokeWidth="1.5" strokeDasharray="5 4" />}
      <path d={camino(serie)} fill="none" stroke="#5B2FE0" strokeWidth="2" strokeLinejoin="round" />
      {puntosD.map((d) => {
        const x = X(Date.parse(d.instante)), y = Y(aNumero(d.precio))
        return (
          <g key={d.instante}>
            <circle cx={x} cy={y} r="12" fill="transparent" />
            <circle cx={x} cy={y} r="5" fill="#00B37E" stroke="#fff" strokeWidth="2" />
            <title>{fechaDiaMes(d.instante)}: {formatoNumero(d.precio, 2)}</title>
          </g>
        )
      })}
      <text x={L} y={H - 5} fontSize="11" fill="#6E6887">{fechaDiaMes(puntos[0].instante)}</text>
      <text x={W - R} y={H - 5} fontSize="11" fill="#6E6887" textAnchor="end">{fechaDiaMes(puntos[N - 1].instante)}</text>
    </svg>
  )
}
