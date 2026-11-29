# Kairo

**Hackathon 30X · Reto Belo · Banca agéntica** — Equipo **CodeLab**

> Tu plata, en la moneda correcta el día que la necesitas.

Kairo es la tesorería de una empresa chica conectada a su cuenta de **Belo**. Un agente vigila la
tasa dólar/peso varias veces por hora, la compara con las reglas del dueño y con el calendario de
pagos (proveedores y nómina), y **propone** cuándo convertir la plata que sobra. Nunca ejecuta
solo: el dueño aprueba la cotización y la confirma en la app de Belo con su código.

## Cómo funciona

- **Pagos**: lo que la empresa debe — qué, cuánto, cuándo y en qué moneda. La nómina se repite sola.
- **Reglas**: el criterio para la plata que sobra. Se escriben como uno las diría
  (*"si el dólar baja de 3.450, avísame para comprar"*); el agente las traduce a una regla que el
  dueño revisa antes de guardar, con cuántas veces se habría activado en los últimos 30 días.
- **Excedente** = saldo − pagos de los próximos 30 días − reserva. Solo eso puede moverse.
- Cuando una regla se cumple, Kairo propone la conversión con sus escenarios (si el dólar sube, se
  queda o baja), el costo de ida y vuelta y el rendimiento que se deja de ganar. Antes de la fecha
  de pago propone volver a pesos.

## Los tres obligatorios del reto

| Requisito | Cómo se resuelve |
|---|---|
| **Reglas claras** | Reglas escritas en lenguaje llano, visibles y editables, con su historial de activaciones. |
| **Control humano** | El agente propone; el dueño desliza para aprobar y Belo pide su código para confirmar. |
| **Transparencia** | Cada propuesta muestra por qué, qué regla la disparó, escenarios, costo y riesgo. |

## Qué pone Belo

Leído de una cuenta real con su MCP el 28/11/2026:

| | |
|---|---|
| Saldos y rendimiento por moneda | COLt 14,23 % · USDT 10 % · MEXt 4,50 % … |
| Cotizar un cambio (no mueve plata) | 1 USDT = 3.519,54 COP al comprar |
| Confirmar el cambio | queda esperando el código del usuario en la app de Belo |
| Historial de movimientos | para detectar la plata que entra |

Lo que Belo **no** expone por MCP y por eso Kairo no promete: links de cobro, historial de tasas
(lo armamos cotizando cada pocos minutos) y retiros a bancos colombianos (se hacen desde la app).

## Repositorio

```
frontend/    React + Vite + TypeScript
backend/     Python 3.13 + uv + FastAPI, arquitectura limpia
prototipos/  diseño aprobado (ronda-3/kairo-minimal) y brief
docs/        arquitectura y contrato de la API
```

Detalle en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md). Cómo correr cada parte, en
`backend/README.md` y `frontend/README.md`.
