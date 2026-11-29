import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './shared/estilos/tokens.css'
import './shared/estilos/base.css'
import { prepararTransporte } from './shared/api/cliente'
import { App } from './app/App'

await prepararTransporte()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
