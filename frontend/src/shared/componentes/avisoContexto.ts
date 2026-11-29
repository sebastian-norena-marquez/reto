import { createContext, useContext } from 'react'

export type Avisar = (mensaje: string) => void

export const ContextoAviso = createContext<Avisar>(() => {})

/** Muestra un aviso corto abajo de la pantalla ("Regla guardada"). */
export const useAvisar = () => useContext(ContextoAviso)
