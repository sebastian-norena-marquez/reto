import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { ErrorApi } from '../shared/api/cliente'
import { ProveedorAviso } from '../shared/componentes/Aviso'

export function Proveedores({ children }: { children: ReactNode }) {
  const [cliente] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            // los 4xx son respuestas, no fallas de red: no se reintentan
            retry: (n, e) => !(e instanceof ErrorApi && e.estado >= 400 && e.estado < 500) && n < 2,
          },
          mutations: { retry: false },
        },
      }),
  )
  return (
    <QueryClientProvider client={cliente}>
      <ProveedorAviso>{children}</ProveedorAviso>
    </QueryClientProvider>
  )
}
