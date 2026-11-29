# Dirección B: el tiempo de la plata

Idea: la pantalla "Hoy" es un cronograma de caja. Una sola regla de días (del 18/11 al 31/12) atraviesa la tasa del pasado y los saldos del futuro: a la izquierda de "hoy" se lee cómo se movió el dólar; a la derecha, cómo bajan y suben los pesos y los dólares con cada pago y cobro. La propuesta del agente se marca con resaltador amarillo sobre ese calendario: "estos $23.000.000 están quietos hasta el 30/12".

## Plan de tokens

### Color (5 + 1)

| Nombre | Hex | Rol |
|---|---|---|
| Papel de planilla | `#F4F6F2` | Fondo. Gris verdoso frío, como el papel contable; no crema. |
| Tinta | `#1D2B36` | Texto, línea de la tasa, botón principal, marca de "hoy". Azul pizarra, no negro teñido. |
| Lápiz | `#55626D` | Texto secundario, promedio de 7 días, escenarios (contraste 5,6:1 sobre el papel). |
| Pesos | `#2A5FB5` | Serie del saldo en pesos (COLt). |
| Dólares | `#16876B` | Serie del saldo en dólares (USDT); "los verdes" en el habla local. |
| Resaltador | `#F6D24A` | Solo para lo que el agente marcó: la plata quieta, la distancia a la regla, el modo "con la propuesta". |
| Límite | `#C23B57` | Umbrales del dueño (reserva de $17 M, aviso del 3 %), siempre en trazo discontinuo y con etiqueta. |

Neutros de apoyo: hoja `#FCFDFB`, renglón `#D7DDD6`, franja de fin de semana/festivo `#E9EDE7`.

### Tipografía

Una sola familia, **Archivo** (variable, eje de ancho 62–125), usada como instrumento:
- Titulares en ancho 108–114 y peso 640: la respuesta se lee como un rótulo.
- Números de día de la regla en ancho 72 (condensado), como los números de un flexómetro o de una agenda.
- Cuerpo en ancho 100, 16 px, interlineado 1,5. Cifras tabulares en tabla, regla y ejes; proporcionales en las cifras grandes.
- Sin monoespaciada, sin mayúsculas sostenidas.

### Layout

```
┌ Talleres Quimbaya SAS en Belo     Hoy Tasa Propuestas Pagos Reglas…     leído hace 4 min ┐
│ Hoy es sábado 28 de noviembre…                          │ Comprar un dólar hoy cuesta    │
│ LLEGAS CUBIERTO AL 15 Y AL 30 DE DICIEMBRE. (h1)        │ $3.519,54                      │
│ El 30 queda justo… depende del cobro de Bogotá          │ 1,44 % bajo el promedio [■■■□] │
├─ La plata en el calendario ─────────────────── leyenda ── [◯ Ver con la propuesta] ───────┤
│ nov 18 19 … 27 [hoy] 29 30 | dic 1 … [15] … [30] 31                                       │
│ Dólar en pesos  ~~~~pico~~~\●  - - regla 3.499,66 - - - - - - - - -   ● sube 3.650 +853 mil│
│                       venta ●──────────────────────────────────────── ● igual  −539 mil │
│                                - - - aviso 3.334 - - - - - - - - - -  ● baja   −1,1 M   │
│ Pesos $184,6 M        ▇▇▇▇▇┐ ▇▇▇▇▇▇▇▇▇▇┌▇▇▇▇┐▇▇▇▇▇▇┐▇▇▇▇▇▇▇▇┐  ($23 M resaltados)       │
│                            └──────────┘    └──────┘        └───── $19.150.000          │
│                       - - - - - - - - - - reserva $17 M - - - - - - - - - - - - - - -    │
│                        Arriendo   Cliente Bogotá  Nómina  Madera   Nómina y prima        │
│ Dólares US$ 12.480    ────┐______________________________________ US$ 19.280             │
│ Pesos mexicanos MX$ 0  sin cobros previstos                                               │
├───────────────────────────────────────────────┬──────────────────────────────────────────┤
│ $23.000.000 van a estar quietos hasta el 30/12│ Lo que viene (agenda: fecha, en N días,  │
│ ¿Los pones a trabajar en dólares?             │ movimiento, monto, queda)                │
│ Estado de la regla (aún no se cumple)         │                                          │
│ Escenarios: barras divergentes desde cero     │ Tus reglas, hoy (estado de cada una)     │
│ Piso: peor caso llega con $18.042.000         │                                          │
│ [Pedir cotización en Belo] [Verla en el calendario] Ahora no                             │
└───────────────────────────────────────────────┴──────────────────────────────────────────┘
```

Todo alineado a la izquierda; las cifras de tabla, a la derecha. A 390 px el cronograma vive en un contenedor con desplazamiento horizontal que arranca en "hoy" (con los saldos del día escritos encima), y la agenda pasa a filas apiladas: es la versión vertical del mismo calendario.

### Principios

1. **El tiempo es el eje.** Ninguna cifra flota sola: cada saldo está atado a una fecha y cada pago a un escalón.
2. **Un solo color con intención: el resaltador.** Amarillo significa "esto lo marcó el agente". Nada más es amarillo.
3. **Los límites del dueño se dibujan.** La reserva y el aviso del 3 % son líneas en el calendario, no párrafos.
4. **El riesgo al lado de la propuesta**, en el mismo tono que el resto: escenarios, costo, rendimiento perdido y el piso del peor caso.
5. **Lenguaje de finanzas, no de trading**: "lo que queda", "quincena", "prima", "en 17 días".

## Revisión contra el brief y los defaults de IA (qué cambié y por qué)

- **Primer impulso: una regla tipo flexómetro amarilla** (por la carpintería de la empresa) como pieza memorable. La cambié: el amarillo competía con el resaltador y la cinta métrica era decoración temática. Me quedé con un solo amarillo con significado (lo que el agente marcó) y una regla de días sobria, con los días 15 y 30 enmarcados porque son la pregunta.
- **Primer impulso: tarjetas de saldo por moneda arriba (KPI row).** Es el kit SaaS. Lo reemplacé por los saldos escritos dentro de cada carril del cronograma, en el espacio vacío del pasado, junto a la línea que esos saldos van a recorrer.
- **Tasa en un gráfico aparte.** Habría sido la dirección A. La metí en el mismo eje de tiempo: el pasado de la tasa a la izquierda de "hoy" y el abanico de escenarios a la derecha, terminando el 29/12, el día de volver a pesos. Así la tasa se lee contra la fecha en que importa.
- **Colores de ganancia/pérdida verde/rojo en los escenarios.** El verde chocaba con la serie de dólares (un color de serie usado como estado es un antipatrón). Las barras de escenarios son neutras (tinta para ganancia, lápiz para pérdida) y el signo y la posición respecto al cero cargan la polaridad.
- **Fondo crema / negro con acento ácido / líneas finas de periódico**: descartados. Papel frío verdoso con una sola hoja de cronograma con borde; el resto del contenido va directo sobre el papel, sin cajas repetidas.
- **Etiquetas en mayúsculas, puntos medios, flechas en botones, monoespaciada en datos**: ninguna. Los botones dicen lo que hacen ("Pedir cotización en Belo").
- **Propuesta como "sugerencia activa".** La regla del 2 % aún no se cumple (1,44 %), así que el agente presenta la propuesta como "todavía no es una sugerencia" con los números de hoy, para no contradecir las reglas del dueño.

## Autocrítica con capturas (rondas)

1. Ronda 1: el día 30 de noviembre salía enmarcado como si fuera la prima; la etiqueta "US$ 19.280" chocaba con el eje "US$ 20 mil"; "reserva $17 M" se pegaba al saldo final; los textos del abanico quedaban grises de más por la opacidad del grupo; el resaltador en dólares sin propuesta confundía. Corregido: solo se enmarcan el 15 y el 30 de diciembre, los ejes pasan al lado izquierdo de "hoy", la reserva baja, el abanico va siempre a opacidad completa y el resaltador de dólares solo aparece con la propuesta.
2. Ronda 2: Chrome sin interfaz no baja de 500 px de ancho, así que la captura móvil se hace con un iframe de 390 px. A 390 px el gráfico arrancaba en el pasado; ahora arranca en "hoy" y los saldos del día van escritos encima. Las etiquetas de la tasa se cruzaban con las líneas del abanico: se les agregó un halo del color de la hoja. El subtítulo "lo que cuesta ir y volver" se cortaba en móvil: ahora se ajusta.
3. Ronda 3: el halo dejaba ilegible la etiqueta blanca de "hoy" sobre la tinta; se le quitó.

## Validador de paleta (dataviz)

```
node validate_palette.js "#2A5FB5,#16876B" --mode light --surface "#F4F6F2"
  [PASS] Lightness band, Chroma floor, CVD separation (ΔE 18,2 protan), Normal-vision floor (ΔE 18,9), Contrast vs surface
  → ALL CHECKS PASS

node validate_palette.js "#2A5FB5,#C23B57" --mode light --surface "#F4F6F2"   (pesos contra la línea de reserva)
  → ALL CHECKS PASS (CVD ΔE 15,4)
```

La primera propuesta (`#2F5D8C,#1F8A70,#B93A4A`) falló: el azul quedaba bajo el piso de croma (se leía gris) y carmín contra verde daba ΔE 5,8 en deuteranopia. Se subió el croma del azul y el carmín nunca comparte carril con el verde de los dólares; además va siempre discontinuo y etiquetado (codificación secundaria). Sin modo oscuro en esta versión.

## Datos ajustados o inventados

- Serie diaria de compra del 12/11 al 28/11 inventada para que el pico sea 3.612 el 25/11 y el promedio de 7 días dé 3.571,08. Con eso la distancia real es **1,44 %** (el brief redondea a 1,5 %) y el gatillo del 2 % cae en 3.499,66.
- Venta = compra × 0,9766 (vía proveedor) y × 0,9680 (directo), proporciones de las tasas reales de hoy.
- El cobro del distribuidor de CDMX entra en dólares (US$ 15.000), como dice la tabla; MEXt queda en MX$ 0 sin movimientos.
- El brief da el rendimiento perdido "por 15 días" (≈ $40.000); se muestra como "por cada 15 días", porque la plata quedaría en dólares hasta el 29/12.
- Saldo en pesos el 30/12 tras la prima: $19.150.000 (depende del cobro del 10/12). Con la propuesta: $18.611.000 si el dólar no se mueve, $18.042.000 si baja a 3.350.
- Festivos colombianos marcados: 8/12 y 25/12. El pago a Madera Risaralda cae domingo 20/12 (se avisa, no se mueve).
