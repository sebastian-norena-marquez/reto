import { useLayoutEffect, useRef, useState } from 'react'

/** Ancho en píxeles de un contenedor; las gráficas SVG se dibujan a ese ancho exacto. */
export function useAncho<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [ancho, setAncho] = useState(0)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setAncho(Math.round(e.contentRect.width)))
    ro.observe(el)
    setAncho(Math.round(el.getBoundingClientRect().width))
    return () => ro.disconnect()
  }, [])
  return [ref, ancho] as const
}
