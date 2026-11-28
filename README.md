# Reparto

**Hackathon 30X · Reto Belo · Banca agéntica**
Equipo **CodeLab**

> La plata se reparte en el momento en que entra, no en el momento en que pagas.

---

## El problema

Tienes un equipo de cinco personas en tres países. Abres la cuenta, ves un número, y no
sabes cuánto de eso es tuyo: ahí adentro están la nómina, el IVA y lo que ya prometiste.

Quien tiene un equipo chico no tiene tesorería. Tiene un saldo y una fecha encima.

## Qué hace Reparto

Cargas la wallet una vez y **ningún peso queda sin dueño**. Cada peso entra asignado a una
persona, a una tarea, a impuestos o a reserva.

Cuando entra plata, el agente propone el reparto:

```
Entraron $5.000.000
  Nómina · 5 personas   $2.400.000
  IVA                     $950.000
  Reserva               $1.000.000
  Libre                   $650.000
```

Tú apruebas una vez, desde el teléfono. Lo que no sale hasta la fecha de pago se queda
rindiendo. El día del pago, cada persona cobra en la moneda de su país.

## Los tres obligatorios del reto

| Requisito del brief | Cómo se resuelve |
|---|---|
| **Reglas claras** | La política de reparto se escribe una vez: topes por categoría, por persona y por periodo. |
| **Control humano** | El agente **propone**; nada se ejecuta sin una aprobación explícita. |
| **Transparencia** | El panel es la explicación: de quién es cada peso, por qué y bajo qué regla. |

## Cuentas internas, no custodia

Una persona del equipo **no necesita abrir nada para ver su plata**. Su saldo es un
compromiso contable dentro de la cuenta del pagador. Abre Belo solo cuando quiere retirar,
y ahí sí el dinero se mueve de verdad.

Eso quita la fricción de onboarding que mata a los productos de este tipo — y para Belo
significa que cada retiro es una cuenta nueva.

## Cómo se apoya en Belo

Reparto habla con la cuenta de Belo a través de su MCP. Lo que de verdad usa:

| Qué necesita Reparto | Cómo lo resuelve Belo |
|---|---|
| Saber qué hay | Saldo por moneda, con lo que lleva rendido: total, hoy y mes |
| Pagarle a una persona | Transferencia en dos pasos: cotización y confirmación |
| Cambiar de moneda | Swap, también en dos pasos |
| La aprobación humana | La confirmación queda en espera hasta que la persona aprueba **en la app de Belo** |
| La libreta del equipo | Los contactos de la cuenta |

**La aprobación no la inventamos nosotros.** Nada se ejecuta hasta que un humano confirma
en Belo con un código que le llega al correo. El requisito de control humano del reto lo
cumple la infraestructura del propio sponsor.

### Por qué los frascos son nuestros y no alcancías de Belo

Belo tiene alcancías, pero su MCP las expone **solo de lectura**: no se puede mover plata
hacia adentro ni hacia afuera. Por eso los bolsillos de Reparto — nómina, IVA, reserva,
libre — son un **ledger propio** sobre un único saldo de Belo. Cada peso queda comprometido
contablemente, y el movimiento real solo ocurre cuando alguien cobra.

Eso es, además, lo que permite que una persona del equipo vea su plata sin registrarse.

### Pagar en pesos colombianos no cuesta nada

Transferencia de cuenta a cuenta de Belo, por belotag:

```
COLt → BELOTAG         comisión 0, sin mínimo
COLt → BASE            comisión 0, mínimo 3.519
COLt → ARBITRUM_ONE    comisión 0, mínimo 3.519
```

### Y el saldo rinde quieto

```
ARGt 19,00%   BRAt 17,30%   COLt 14,23%   USDT 10,00%   MEXt 4,50%
```

Rinde donde está, sin moverlo a ninguna parte. *"Lo que no sale hasta el día de pago se
queda rindiendo"* no hay que construirlo: ocurre solo.

Las monedas locales son las **Twin Stablecoins** (`COLt`, `ARGt`, `MEXt`, `BRAt`, `CHLt`,
`PERt`, `BOLt`), ERC-20 de transferencia permissionless sobre Arbitrum y Base.

> Comisiones, mínimos y tasas leídos de la cuenta el 28/11/2026. Cambian.

## Cómo correrlo

```bash
docker compose up --build
```

El panel queda en `http://localhost:8099`. La prueba del motor de reglas corre dentro del
build: si la lógica del reparto está rota, la imagen no se construye.

Sin Docker, no hay nada que instalar — solo librería estándar de Python:

```bash
python3 reparto.py init && python3 panel.py
```

Las reglas se editan en `reglas.json` sin reconstruir nada.

El panel escucha solo en loopback: el ledger no queda expuesto en el wifi del evento.

Cómo el agente conecta esto con Belo está en [AGENTE.md](AGENTE.md).

## Estado

Esto es un proyecto de hackathon en curso. A la fecha:

- [x] Propuesta, arquitectura y pitch
- [x] Video de pitch — `video/definitivos/pitch-reparto.mp4`
- [x] Video de la demo, sobre el panel real — `video/definitivos/demo-reparto.mp4`
- [x] Ledger de bolsillos y motor de reglas, con prueba
- [x] Panel del dueño, en Docker
- [x] Leer el saldo y el rendimiento desde el MCP de Belo
- [x] Detectar el depósito que entra, sin repartirlo dos veces
- [x] Página privada de cada persona del equipo
- [x] Corrida de pagos con sus estados, de planeado a pagado
- [x] Modo ensayo: `python3 reparto.py ensayo` deja el ledger listo para la demo
- [ ] Una transferencia real de punta a punta (falta fondear la cuenta)
- [x] Recorrido completo grabado
- [ ] Ensayar la demo en vivo

## Este repositorio

```
video/
  guiones/      guiones de los videos
  pitch/        escenas y guion del pitch de Reparto
  historia/     versión anterior del concepto
  definitivos/  los .mp4 finales
```

El audio intermedio no se versiona: se regenera desde los `script.json`.
