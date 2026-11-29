/** Hooks de TanStack Query sobre el cliente tipado. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { SimularMovimiento, ConectarIA, TurnoChat, Ajustes, DefinicionRegla, EntradaNueva, PagoNuevo, Propuesta, Rango, ReglaCambio, ReglaNueva } from './tipos'

export const claves = {
  conexion: ['conexion'] as const,
  hoy: ['hoy'] as const,
  saldos: ['saldos'] as const,
  tasa: (r: Rango) => ['tasa', r] as const,
  pagos: ['pagos'] as const,
  sugeridos: ['pagos-sugeridos'] as const,
  entradas: ['entradas'] as const,
  cobertura: ['cobertura'] as const,
  reglas: ['reglas'] as const,
  vistaPrevia: (r: DefinicionRegla | null) => ['reglas', 'vista-previa', r] as const,
  propuestas: ['propuestas'] as const,
  propuesta: (id: string) => ['propuestas', id] as const,
  actividad: ['actividad'] as const,
  prueba: ['prueba-historica'] as const,
  ajustes: ['ajustes'] as const,
  ia: ['ia'] as const,
  conversiones: ['conversiones'] as const,
  simulacion: (m: SimularMovimiento | null) => ['cobertura', 'simular', m] as const,
  explicacion: (id: string) => ['propuestas', id, 'explicacion'] as const,
  mcp: ['mcp'] as const,
}

export const useConexion = () => useQuery({ queryKey: claves.conexion, queryFn: api.conexion, refetchInterval: 60_000 })
export const useHoy = () => useQuery({ queryKey: claves.hoy, queryFn: api.hoy, refetchInterval: 60_000 })
export const useSaldos = () => useQuery({ queryKey: claves.saldos, queryFn: api.saldos })
export const useTasa = (rango: Rango) =>
  useQuery({ queryKey: claves.tasa(rango), queryFn: () => api.tasa(rango), placeholderData: (prev) => prev })
export const usePagos = () => useQuery({ queryKey: claves.pagos, queryFn: api.pagos })
/** Pagos recurrentes que se ven en los movimientos de Belo (para la bienvenida). */
export const usePagosSugeridos = () => useQuery({ queryKey: claves.sugeridos, queryFn: api.pagosSugeridos, staleTime: 5 * 60_000 })
export const useEntradas = () => useQuery({ queryKey: claves.entradas, queryFn: api.entradas })
export const useCobertura = () => useQuery({ queryKey: claves.cobertura, queryFn: () => api.cobertura() })
export const useReglas = () => useQuery({ queryKey: claves.reglas, queryFn: api.reglas })
/** Todas las propuestas (también las completadas): para el estado después de convertir. */
export const usePropuestas = () => useQuery({ queryKey: claves.propuestas, queryFn: () => api.propuestas() })
export const useActividad = () => useQuery({ queryKey: claves.actividad, queryFn: () => api.actividad() })
export const usePrueba = () => useQuery({ queryKey: claves.prueba, queryFn: api.pruebaHistorica })
export const useAjustes = () => useQuery({ queryKey: claves.ajustes, queryFn: api.ajustes })

export const useVistaPrevia = (regla: DefinicionRegla | null) =>
  useQuery({
    queryKey: claves.vistaPrevia(regla),
    queryFn: () => api.vistaPrevia(regla as DefinicionRegla),
    enabled: regla !== null,
    placeholderData: (prev) => prev,
  })

/** Mientras la propuesta espera el código en Belo, se consulta cada 3 s hasta un estado final. */
export const usePropuesta = (id: string | undefined) =>
  useQuery({
    queryKey: claves.propuesta(id ?? ''),
    queryFn: () => api.propuesta(id as string),
    enabled: Boolean(id),
    refetchInterval: (q) => (q.state.data?.estado === 'esperando_codigo' ? 3_000 : false),
  })

function usePonerPropuesta() {
  const qc = useQueryClient()
  return (p: Propuesta) => {
    // una consulta en vuelo no debe pisar la respuesta de la acción con datos viejos
    void qc.cancelQueries({ queryKey: claves.propuesta(p.id) })
    qc.setQueryData(claves.propuesta(p.id), p)
    void qc.invalidateQueries({ queryKey: claves.hoy })
    void qc.invalidateQueries({ queryKey: claves.propuestas, exact: true })
    void qc.invalidateQueries({ queryKey: claves.actividad })
  }
}

/** Conectar Belo: pide la URL de autorización y manda el navegador allá. */
export function useIniciarConexion() {
  return useMutation({
    mutationFn: api.iniciarConexion,
    onSuccess: (r) => window.location.assign(r.url_autorizacion),
  })
}

export function useDesconectar() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.desconectar,
    onSuccess: (c) => {
      qc.setQueryData(claves.conexion, c)
      void qc.invalidateQueries({ predicate: (q) => q.queryKey[0] !== 'conexion' })
    },
  })
}

export function useCotizar() {
  const poner = usePonerPropuesta()
  return useMutation({ mutationFn: api.cotizar, onSuccess: poner })
}

export function useAprobar() {
  const poner = usePonerPropuesta()
  return useMutation({
    mutationFn: (id: string) => api.aprobar(id),
    onSuccess: poner,
  })
}

export function useDescartar() {
  const poner = usePonerPropuesta()
  return useMutation({ mutationFn: api.descartar, onSuccess: poner })
}

function useInvalidarReglas() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: claves.reglas })
    void qc.invalidateQueries({ queryKey: claves.hoy })
    void qc.invalidateQueries({ queryKey: ['tasa'] })
  }
}

export function useGuardarRegla() {
  const invalidar = useInvalidarReglas()
  return useMutation({
    mutationFn: (v: { id: string | null; regla: ReglaNueva | ReglaCambio }) =>
      v.id ? api.editarRegla(v.id, v.regla) : api.crearRegla(v.regla as ReglaNueva),
    onSuccess: invalidar,
  })
}

export function useEliminarRegla() {
  const invalidar = useInvalidarReglas()
  return useMutation({ mutationFn: api.eliminarRegla, onSuccess: invalidar })
}

export function useInterpretarRegla() {
  return useMutation({ mutationFn: api.interpretarRegla })
}

export function useGuardarAjustes() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (a: Partial<Ajustes>) => api.guardarAjustes(a),
    onSuccess: (a) => {
      qc.setQueryData(claves.ajustes, a)
      void qc.invalidateQueries({ queryKey: claves.cobertura })
      void qc.invalidateQueries({ queryKey: claves.hoy })
    },
  })
}

/** Pagos y entradas: al guardar cambian la cobertura, lo libre y Hoy. */
function useInvalidarCobertura() {
  const qc = useQueryClient()
  return () => {
    for (const k of [claves.pagos, claves.entradas, claves.cobertura, claves.hoy, claves.propuestas]) void qc.invalidateQueries({ queryKey: k })
  }
}

export function useGuardarPago() {
  const invalidar = useInvalidarCobertura()
  return useMutation({
    mutationFn: (v: { id: string | null; pago: PagoNuevo }) => (v.id ? api.editarPago(v.id, v.pago) : api.crearPago(v.pago)),
    onSuccess: invalidar,
  })
}

export function useEliminarPago() {
  const invalidar = useInvalidarCobertura()
  return useMutation({ mutationFn: api.eliminarPago, onSuccess: invalidar })
}

export function useGuardarEntrada() {
  const invalidar = useInvalidarCobertura()
  return useMutation({
    mutationFn: (v: { id: string | null; entrada: EntradaNueva }) =>
      v.id ? api.editarEntrada(v.id, v.entrada) : api.crearEntrada(v.entrada),
    onSuccess: invalidar,
  })
}

export function useEliminarEntrada() {
  const invalidar = useInvalidarCobertura()
  return useMutation({ mutationFn: api.eliminarEntrada, onSuccess: invalidar })
}

/* ---------- IA y MCP ---------- */

export const useIA = () => useQuery({ queryKey: claves.ia, queryFn: api.ia })

/** El "por qué" de una propuesta; si no hay, la hoja usa el motivo. */
export const useExplicacion = (id: string | undefined) =>
  useQuery({ queryKey: claves.explicacion(id ?? ''), queryFn: () => api.explicacion(id as string), enabled: Boolean(id), retry: false, staleTime: 5 * 60_000 })

export const useMcp = () => useQuery({ queryKey: claves.mcp, queryFn: api.mcp })

export function useConectarIA() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (c: ConectarIA | null) => (c && c.proveedor !== 'ninguna' ? api.conectarIA(c) : api.desconectarIA()),
    onSuccess: (e) => qc.setQueryData(claves.ia, e),
  })
}

export function usePreguntar() {
  return useMutation({ mutationFn: (v: { pregunta: string; historial: TurnoChat[] }) => api.preguntar(v.pregunta, v.historial) })
}

export function useGenerarTokenMcp() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.generarTokenMcp,
    // el token no se guarda en la caché: solo se muestra en pantalla esta vez
    onSuccess: (c) => qc.setQueryData(claves.mcp, { ...c, token: null }),
  })
}

export const useConversiones = () => useQuery({ queryKey: claves.conversiones, queryFn: api.conversiones })

/** Recalcula la cobertura con un borrador de pago o entrada, sin guardarlo. */
export const useSimulacion = (m: SimularMovimiento | null) =>
  useQuery({
    queryKey: claves.simulacion(m),
    queryFn: () => api.simularCobertura(m as SimularMovimiento),
    enabled: m !== null,
    placeholderData: (prev) => prev,
    retry: false,
  })
