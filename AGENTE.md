# El agente

Reparto no habla con Belo. El agente sí.

El contenedor guarda el ledger y aplica las reglas; quien tiene la conexión con Belo es
un agente con el MCP de Belo conectado (Claude Code, Codex, Cursor, el que sea). Eso es a
propósito: construir nuestro propio OAuth contra Belo no cabía en el tiempo del hackathon,
y el MCP ya resuelve la autenticación y, sobre todo, **la aprobación humana**.

- Panel: `http://localhost:8099`
- MCP de Belo: `https://b2b.belo.app/mcp`

---

## El bucle

### 1. Leer el estado de la cuenta

Pide los saldos a Belo, toma la moneda de la nómina (`COLt`) y pásaselos a Reparto:

```
POST /api/belo
{"saldo": "5000000",
 "rendimiento": {"total": "38420", "hoy": "1950", "mes": "38420"}}
```

El `available` de la moneda y su `earned` van tal cual. **Son cadenas decimales: no las
conviertas a número en ningún punto del camino.**

### 2. Buscar depósitos nuevos

Pide el historial filtrando depósitos. Por cada uno:

```
POST /api/deposito
{"belo_tx": "<id del movimiento>", "monto": "<lo que entró>"}
```

Reparto lleva la cuenta de lo que ya procesó. Si el depósito es nuevo devuelve la
propuesta de reparto; si ya lo vio, devuelve `{"nuevo": false}` y no toca nada. **Puedes
releer el historial cuantas veces quieras.** Sin el `belo_tx` lo rechaza.

El depósito queda como propuesta pendiente. **No la apruebes tú**: la aprueba el dueño en
el panel.

### 3. El día de pago

Pregúntale a Reparto si el pago cabe en las reglas:

```
POST /api/pagar
{"persona": "Ana", "monto": "1200000"}
```

Si alguna regla lo impide, devuelve el motivo en español y ahí se acaba. Si pasa, crea el
pago en estado `planeado` y devuelve su `id`. Mantén ese `id`: todo lo demás va contra él,
y el panel muestra el estado en vivo mientras tanto.

Entonces, contra Belo:

1. Mira primero qué redes admite la moneda y con qué mínimo. Para `COLt` por belotag no
   hay mínimo y la comisión es cero.
2. Pide la **cotización** de la transferencia. Una cotización no debita nada.
3. **Muéstrale al humano el destino, el monto, la comisión, el cambio si lo hay, cuándo
   vence la cotización y de qué saldo sale.** Sin eso no confirmas. Una aprobación anterior
   no vale para una cotización nueva.
4. Confirma solo con su visto bueno explícito **sobre esa cotización**.
5. La confirmación queda esperando a que la persona apruebe en la app de Belo con el código
   que le llega al correo. Consulta la transacción hasta que termine en éxito o fallo.

Ve contándoselo a Reparto por el camino, para que el dueño lo vea en el panel:

```
POST /api/pago-cotizado   {"id": 1, "comision": "0", "vence": "12:04"}
POST /api/pago-estado     {"id": 1, "estado": "esperando"}
POST /api/pago-estado     {"id": 1, "estado": "pagado", "belo_tx": "<id de Belo>"}
```

El estado `pagado` es el único que toca el ledger: descuenta el compromiso de nómina y baja
el saldo. Si Belo falló, manda `fallido` con una `nota` y el compromiso se queda donde está.

Reparto no deja saltarse pasos. No se puede dar por pagado algo que nunca se cotizó, ni
reabrir un pago cerrado, ni tener dos pagos abiertos a la misma persona. Y si el `belo_tx`
ya estaba registrado, lo rechaza: un reintento no paga dos veces.

Los estados son: `planeado` → `cotizado` → `esperando` → `pagado`, o `fallido`.

---

## Lo que el agente no hace

**No ejecuta nada por su cuenta.** Propone. El dueño aprueba en el panel, y Belo pide una
segunda confirmación en su app. Son tres puertas antes de que se mueva un peso.

**No mueve plata entre monedas buscando mejor tasa.** `ARGt` rinde 19% y `COLt` 14,23%,
pero esa diferencia es el precio del riesgo de devaluación, no rendimiento. Cada peso se
queda en la moneda en que se va a necesitar.

**No inventa destinos.** Paga al belotag que Reparto devuelve en el plan, no a uno que
encontró en la libreta de contactos. Si un nombre coincide con más de un contacto,
pregunta en vez de elegir.

**No convierte cantidades a número.** Cadenas decimales de punta a punta. Un `float` en
medio pierde plata.

---

## Por qué esto cumple el reto

| Lo que pide el brief | Dónde está |
|---|---|
| Reglas claras | `reglas.json`, y el motor las aplica antes de cada movimiento |
| Control humano | El panel aprueba el reparto; **Belo aprueba el pago en su app** |
| Transparencia | Cada propuesta trae su explicación en español y cada movimiento su regla |
