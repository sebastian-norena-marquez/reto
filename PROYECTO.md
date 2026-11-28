# Reparto — qué vamos a construir

Documento de trabajo del equipo CodeLab. Entrega: **domingo 29/11/2026, 12:00 p.m.**

---

## 1. La frase

> La plata se reparte en el momento en que entra, no en el momento en que pagas.

Reparto es el panel y el agente con los que un equipo chico de Latinoamérica administra
una sola cuenta de Belo como si fueran varias.

## 2. A quién le sirve

Un estudio, agencia o colectivo de tres a diez personas, repartido entre países, sin
entidad legal en cada uno. Cobra en dólares o en moneda local y le paga a su gente.

Hoy esa persona mira el saldo, ve un número, y no sabe cuánto de eso es suyo: adentro
están la nómina, los impuestos y lo que ya prometió. No tiene tesorería. Tiene un saldo
y una fecha encima.

## 3. El recorrido completo

1. **Entra plata.** Un depósito llega a la cuenta de Belo. El agente lo detecta leyendo
   el historial de movimientos; no hay que avisarle.
2. **El agente propone el reparto**, aplicando las reglas que el dueño escribió antes:
   cuánto a nómina, cuánto a impuestos, cuánto a reserva, cuánto queda libre.
3. **El dueño aprueba** desde el panel. El reparto se escribe en el ledger: cada peso
   queda con dueño.
4. **La plata rinde quieta.** No hay que moverla: el saldo de Belo acumula rendimiento
   donde está.
5. **Llega el día de pago.** El agente arma la corrida y pide la cotización a Belo.
6. **El dueño confirma en la app de Belo**, con el código que le llega al correo.
7. **Se ejecuta la transferencia** y el ledger descuenta el compromiso.
8. **Cada persona del equipo ve su saldo** en una página propia, sin registrarse en nada.
   Abre Belo solo cuando quiere retirar.

## 4. Lo que decide el agente, y lo que no

El agente **propone**. Nunca ejecuta solo.

Las reglas las escribe el dueño una vez, en lenguaje llano:

```
nómina        45%   repartida entre el equipo activo
impuestos     19%
reserva       20%
libre         el resto

tope por persona por mes     $2.000.000
sobre $500.000 preguntame siempre
nunca dejar la reserva bajo  $1.000.000
```

Si una propuesta choca con una regla, el agente no la hace y dice por qué.

**El agente no mueve plata entre monedas buscando mejor tasa.** Eso no es rendimiento,
es una apuesta cambiaria: ARGt rinde 19% y COLt 14,23%, pero esa diferencia es el precio
del riesgo de devaluación, no plata gratis. Reparto deja cada peso en la moneda en que se
va a necesitar. El rendimiento sale de no dejar la plata quieta sin dueño, no de arbitrar.

## 5. Qué pone Belo y qué ponemos nosotros

| | Quién |
|---|---|
| Saldo por moneda y rendimiento acumulado | Belo |
| Historial de movimientos (así detectamos el depósito) | Belo |
| Cotización y ejecución de la transferencia | Belo |
| Conversión entre monedas | Belo |
| **La aprobación humana de cada movimiento** | **Belo** |
| El ledger de bolsillos y compromisos | Reparto |
| Las reglas y su evaluación | Reparto |
| La propuesta en lenguaje natural | Reparto |
| El panel y la página de cada persona | Reparto |

**La aprobación no la inventamos.** Belo deja cada operación en espera hasta que un humano
la confirma en su app con un código por correo. El requisito de control humano del reto lo
cumple la infraestructura del sponsor, no un botón nuestro.

**Los bolsillos son nuestros por obligación, no por gusto.** Belo tiene alcancías, pero su
MCP las expone solo de lectura: no se puede mover plata hacia adentro ni hacia afuera. Por
eso nómina, impuestos, reserva y libre son un ledger propio sobre un único saldo real.

Eso resulta ser una ventaja: una persona del equipo ve su plata sin abrir cuenta en ningún
lado. Solo necesita Belo para retirar — y ahí es donde Belo gana una cuenta nueva.

## 6. El ledger

Tres tablas. Nada más.

- **bolsillos** — nombre, moneda, saldo comprometido.
- **movimientos** — qué entró o salió, de qué bolsillo, por qué, bajo qué regla, y el id
  de la transacción de Belo cuando la hubo.
- **personas** — nombre, país, belotag, moneda en la que cobra.

El saldo libre es el saldo real de Belo menos todo lo comprometido. Esa resta es el
producto entero.

## 7. La demo

Un minuto, de punta a punta, con plata de verdad y montos chicos:

1. Se ve el panel: saldo real de la cuenta de Belo, bolsillos en cero.
2. Entra un depósito. El agente lo detecta y propone el reparto, explicándolo en una línea.
3. Se aprueba. Los bolsillos se llenan. El saldo libre baja.
4. Se dispara el pago a una persona. El agente pide la cotización a Belo y la muestra:
   destino, monto, comisión, vencimiento.
5. Se aprueba en el celular, en la app de Belo.
6. La transferencia se ejecuta. El panel lo refleja y queda el recibo en español.

**Ensayarla antes.** La cotización vence a los 15 minutos y el paso del celular no se puede
automatizar.

## 8. Alcance de las 28 horas

**Entra**

- Ledger y panel del dueño.
- Reglas y motor que las evalúa.
- Propuesta de reparto en lenguaje natural.
- Detección del depósito.
- Una transferencia real por belotag, de punta a punta.
- Página de solo lectura para una persona del equipo.

**No entra, y lo decimos**

- Telegram y WhatsApp. La aprobación ya vive en la app de Belo; un bot no agrega nada
  esencial y cuesta horas.
- Cobro con link de pago y PSE. **El MCP de Belo no lo tiene**: sus propias instrucciones
  dicen que cobrar con links de checkout no es parte del servidor. Lo único para recibir
  es una dirección de depósito cripto, que un cliente colombiano no va a usar.
- Multiusuario, login, móvil, conversión automática de monedas.

## 9. Cómo se construye

El agente es un cliente MCP ya conectado a Belo. No construimos OAuth propio: el MCP ya
está autenticado y nos quedan 28 horas.

Reparto es un servicio local chico — ledger en SQLite, un panel web, y las reglas — que el
agente lee y escribe. Las operaciones de plata las hace el agente contra el MCP de Belo.

## 10. Lo que nos van a preguntar

**"¿Esto no es custodia?"**
No. Los bolsillos son compromiso contable dentro de la cuenta del dueño. La plata no se
mueve hasta que alguien cobra, y cuando se mueve va a su propia cuenta de Belo.

**"Deel ya hace esto."**
Deel es para empresas con entidad legal en cada país. Esto es para un estudio de cinco
personas que no tiene ninguna, pagando en moneda local, con un agente que propone el
reparto en vez de un formulario que alguien llena.

**"¿Y si el agente se equivoca?"**
No puede ejecutar. Propone, la regla filtra, el dueño aprueba en el panel, y Belo pide una
segunda confirmación con código. Son tres puertas antes de que se mueva un peso.

**"¿Belo podría llevarlo a producto?"**
Usa solo lo que su MCP ya expone. La pieza que le falta —poder mover plata hacia una
alcancía— es justo la que convertiría nuestro ledger en algo nativo de Belo.

---

> Comisiones, mínimos y tasas leídos de una cuenta real el 28/11/2026. Cambian.
