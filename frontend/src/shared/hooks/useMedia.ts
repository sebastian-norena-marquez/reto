import { useSyncExternalStore } from 'react'

/** Una sola MediaQueryList y una sola función de suscripción por consulta. */
const cache = new Map<string, { mql: MediaQueryList; suscribir: (avisar: () => void) => () => void }>()

function entrada(consulta: string) {
  let e = cache.get(consulta)
  if (!e) {
    const mql = window.matchMedia(consulta)
    e = {
      mql,
      suscribir: (avisar) => {
        mql.addEventListener('change', avisar)
        return () => mql.removeEventListener('change', avisar)
      },
    }
    cache.set(consulta, e)
  }
  return e
}

export function useMedia(consulta: string): boolean {
  const e = entrada(consulta)
  return useSyncExternalStore(e.suscribir, () => e.mql.matches, () => false)
}

export const CONSULTA_ESCRITORIO = '(min-width: 1024px)'

/** Vista dividida a partir de 1024 px, como el prototipo. */
export const useEscritorio = () => useMedia(CONSULTA_ESCRITORIO)
export const useMenosMovimiento = () => useMedia('(prefers-reduced-motion: reduce)')
