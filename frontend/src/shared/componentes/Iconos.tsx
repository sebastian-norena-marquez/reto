/** Iconos del prototipo (trazo, sin fondos). */
interface P { tam?: number; className?: string }

export const IcFlecha = ({ tam = 18, className }: P) => (
  <svg className={className} width={tam} height={tam} viewBox="0 0 18 18" aria-hidden="true">
    <path d="m7 4 5 5-5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export const IcVolver = ({ tam = 16 }: P) => (
  <svg width={tam} height={tam} viewBox="0 0 18 18" aria-hidden="true">
    <path d="m11 4-5 5 5 5" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export const IcCerrar = () => (
  <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
    <path d="m3 3 8 8M11 3l-8 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
  </svg>
)

export const IcRiesgo = ({ tam = 18 }: P) => (
  <svg width={tam} height={tam} viewBox="0 0 18 18" aria-hidden="true">
    <path d="M9 2.5 16 15H2z" fill="none" stroke="var(--ambar-osc)" strokeWidth="1.5" strokeLinejoin="round" />
    <path d="M9 7.2v3.6" stroke="var(--ambar-osc)" strokeWidth="1.6" strokeLinecap="round" />
    <circle cx="9" cy="12.9" r=".9" fill="var(--ambar-osc)" />
  </svg>
)

export const IcChulo = ({ tam = 18, trazo = 1.9 }: P & { trazo?: number }) => (
  <svg width={tam} height={tam} viewBox="0 0 18 18" aria-hidden="true">
    <circle cx="9" cy="9" r="9" fill="var(--menta)" />
    <path d="M5.2 9.3 7.7 11.7 12.8 6.4" fill="none" stroke="var(--indigo)" strokeWidth={trazo} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export const IcMas = () => (
  <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
    <path d="M7 2v10M2 7h10" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
  </svg>
)

export const IcEnviar = () => (
  <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
    <path d="M9 14V4M4.5 8.5 9 4l4.5 4.5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export const IcDesplegar = () => (
  <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
    <path d="m3 4.5 3 3 3-3" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

/** Logo de Kairo: en el encabezado morado va invertido. */
export const Logo = ({ invertido = false, tam = 30 }: { invertido?: boolean; tam?: number }) => (
  <svg width={tam} height={tam} viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="10" fill={invertido ? '#fff' : 'var(--morado)'} />
    <circle cx="13" cy="16" r="6.5" fill={invertido ? 'var(--morado)' : '#fff'} />
    <circle cx="19.5" cy="16" r="6.5" fill="var(--menta)" style={{ mixBlendMode: 'multiply' }} />
  </svg>
)

export const IcTabHoy = () => (
  <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M4 9.5 11 4l7 5.5V18a1 1 0 0 1-1 1h-3.5v-5h-5v5H5a1 1 0 0 1-1-1z" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" /></svg>
)
export const IcTabTasa = () => (
  <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M3 15.5 8 10l3.5 3.5L19 6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
)
export const IcTabPagos = () => (
  <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><rect x="3.5" y="5" width="15" height="13.5" rx="3" fill="none" stroke="currentColor" strokeWidth="1.7" /><path d="M3.5 9.5h15M8 3v4M14 3v4" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>
)
export const IcTabReglas = () => (
  <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M5 7h12M5 15h12" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /><circle cx="9" cy="7" r="2.3" fill="#fff" stroke="currentColor" strokeWidth="1.7" /><circle cx="14" cy="15" r="2.3" fill="#fff" stroke="currentColor" strokeWidth="1.7" /></svg>
)
