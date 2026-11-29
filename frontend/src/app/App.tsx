import { RouterProvider } from 'react-router/dom'
import { Proveedores } from './Proveedores'
import { router } from './router'

export function App() {
  return (
    <Proveedores>
      <RouterProvider router={router} />
    </Proveedores>
  )
}
