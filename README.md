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

## Belo y Twin

Herramientas del MCP de Belo que usa el producto:

- `account.balances` — saldo disponible contra saldo comprometido
- `account.yields` — lo que no sale todavía, rinde
- `exchange.fx` — conversión a la moneda de destino
- `Approve transaction` — la aprobación humana de cada corrida
- Fiat ⇄ Crypto Ramp — entrada y salida en cada país

Pagos en moneda local con las **Twin Stablecoins** (`COLt`, `ARGt`, `MEXt`), ERC-20 de
transferencia permissionless sobre Arbitrum, con pools de Curve contra USDT0 para cotizar.

## Estado

Esto es un proyecto de hackathon en curso. A la fecha:

- [x] Propuesta, arquitectura y pitch
- [x] Video de pitch — `video/definitivos/pitch-reparto.mp4`
- [ ] Panel web
- [ ] Reparto automático al recibir fondos
- [ ] Aprobación y recibo
- [ ] Demo de punta a punta

## Este repositorio

```
video/
  guiones/      guiones de los videos
  pitch/        escenas y guion del pitch de Reparto
  historia/     versión anterior del concepto
  definitivos/  los .mp4 finales
```

El audio intermedio no se versiona: se regenera desde los `script.json`.
