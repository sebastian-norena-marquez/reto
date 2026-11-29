# F: móvil primero, el agente trabaja por ti

**Producto:** Tino (de "tener tino": acertar con criterio). Logo: dos monedas que se cruzan, peso y dólar, en morado y menta. Dice "Conectado a Belo" en el encabezado (móvil) y en la barra superior (escritorio).

**La idea:** una app que se abre como la de un banco. Arriba el saldo sobre morado Belo, con la respuesta a "¿tengo cubiertos los pagos?". Debajo, una lista corta de lo que el agente hizo o propone. Al tocar una propuesta se abre una hoja inferior con escenarios, riesgo, cotización con cuenta regresiva y "Desliza para aprobar".

## Tokens

### Color
| Token | Hex | Rol |
|---|---|---|
| Morado Belo | `#5B2FE0` | Superficie del saldo, botón deslizante, selección, serie "compra" |
| Índigo | `#170B33` | Texto principal, tooltips, icono del agente |
| Menta | `#00E5A0` | "Libre / excedente", conectado, chulo de aprobada (solo como superficie o marca, nunca como texto sobre blanco) |
| Menta oscuro | `#007A55` | Texto positivo ("Aprobada", "+$853.000"), contraste 5,4:1 |
| Fondo lavanda | `#F3F1FA` | Fondo de la app |
| Superficie | `#FFFFFF` | Widget de tasa, propuesta principal, hoja y panel |
| Lavanda suave | `#F9F8FC` / `#EEE9FD` / `#E7E3F7` | Filas agrupadas, pistas de anillos y del deslizador, separadores |
| Texto 2 | `#6E6887` | Secundario (5,3:1). El `#9C97AE` de Belo solo para texto terciario e iconos inactivos |
| Ámbar | `#9C6200` sobre `#FFF4E0` | Avisos de riesgo, sin tono alarmista |
| Azul | `#0099FF` (serie) / `#0072C2` (texto) | Entradas de plata y serie "venta por proveedor" |
| Coral | `#E8603C` / `#B5401F` | Solo el lado de pérdida en el gráfico de escenarios |

Gráficos: compra `#5B2FE0`, venta `#0099FF`, ganancia `#00B37E`, pérdida `#E8603C`. Banda de costo = morado al 10 %. Promedio = `#9C97AE` en línea de 1 px.

### Tipografía
- **Sofia Sans Extra Condensed 700**: solo para las dos cifras protagonistas (saldo total y monto a convertir) y la palabra "Aprobada". Es la voz de titular de Belo, usada como objeto gráfico.
- **Inter 400–700**: todo lo demás. Cifras de tabla y ejes con `tabular-nums`.
- Escala: 68/60 (cifra protagonista), 27–30 (tasa y resultado), 19 (secciones), 15 (cuerpo), 13 (estados), 11 (ejes).

### Layout
Móvil (390 px):
```
┌──────────────────────────────┐  ← morado, radio 32 abajo
│ (o) Tino   ● Conectado a Belo TQ│
│ Saldo total, en pesos        │
│ $228.500.000                 │
│ ✓ Pagos de 30 días cubiertos │
│ [████████|▒▒|██████ menta]    │
│ (COP $184,6 M)(US$ 12.480)(MX$│  ← carrusel de píldoras
│ ┌──────────────────────────┐ │
└─│ ● Dólar hoy   3.519,54 ~~~│─┘  ← widget blanco que monta el encabezado
  │ Tu regla ▬▬▬▬▬▭ faltan 19,96│
  └──────────────────────────┘
  ✦ Tu agente          Vigilando
  31 revisiones hoy  ▮▮▮▮▮▮▮▮▮▮      ← pulso: cercanía a la regla en cada revisión
  ┌──────────────────────────┐
  │ ◔ Convertir $23.000.000 › │      ← principal: superficie blanca y anillo
  └──────────────────────────┘
    ⚠ Nómina y prima del 30/12 ›    ← secundarias: sin tarjeta, solo icono de estado
    ✓ Apartar US$ 8.200       ›
    ↓ Cobro distribuidor CDMX ›
[ Hoy | Tasa | Pagos | Reglas ]      ← barra de pestañas
```
Hoja de aprobación: estado (anillo 1,44 de 2 %), "Conviertes $23.000.000", "Recibes ≈ US$ 6.535", escenarios con selector segmentado y gráfico arrastrable, costos agrupados, aviso de riesgo, y un pie fijo con la cotización (reloj circular de 60 s) y "Desliza para aprobar".

Escritorio (1440 px): la misma app en vista dividida. Barra superior con las pestañas (no hay navegación lateral, que es la dirección D), columna izquierda de 440 px igual a la pantalla móvil, y a la derecha la hoja convertida en panel fijo: escenarios a la izquierda, costos y riesgo a la derecha, cotización y deslizador abajo.

Alineación a la izquierda en todo, salvo el estado de éxito, que se centra porque es un momento.

### Principios
1. **Una superficie protagonista.** El morado solo vive en el saldo y en la acción de aprobar. Así el ojo va del "¿estoy cubierto?" al "¿apruebo?".
2. **El agente habla en una línea.** Cada aviso tiene un título y un estado con color propio: en espera (morado), aprobada (menta), aviso (ámbar), entrada (azul).
3. **Jerarquía por tratamiento, no por tarjetas iguales.** Solo la propuesta accionable tiene tarjeta. Lo demás va sobre el fondo.
4. **Los iconos llevan datos.** El anillo de la propuesta es la cercanía real a la regla (1,44 de 2 % = 72 %). El reloj de la cotización es el tiempo que queda.
5. **Nada se mueve sin el dueño.** El deslizador prepara la conversión. El texto siempre dice que se termina en Belo con el código.

## Revisión contra los defaults de IA y contra la ronda 1
- **Píldoras de monedas en vez de tarjetas.** Descarté una fila de tres tarjetas iguales (COP, USD, MXN) bajo el saldo, que es el kit de SaaS. Ahora son píldoras en carrusel sobre el morado, y en escritorio pasan a una cuadrícula de tres.
- **El saldo no va solo.** Descarté el "número grande + etiqueta + degradado" como encabezado: el saldo va con la barra de cobertura, que contesta la pregunta del brief. El morado es plano, sin degradado.
- **Sin etiquetas en mayúsculas, sin "A · B · C", sin "→" en botones, sin monoespaciada.** Los estados son palabras en color, en minúscula de oración.
- **Contra el "periódico" de la ronda 1:** no hay reglas finas entre columnas ni tablas como elemento principal (la tabla queda escondida en "Ver como tabla"). La prosa se volvió frases de una línea. Las superficies tienen radios distintos según su jerarquía (32 encabezado y hoja, 24 widget, 22 propuesta, 18 filas) y la sombra es índigo, no gris.
- **Lo que cambié al revisar las capturas:**
  1. El widget de tasa se salía del borde a 390 px. Acorté el chip y la línea de la regla, y cambié "72 %" por "faltan 19,96", que se entiende mejor.
  2. En el gráfico de escenarios chocaban las etiquetas "aviso", "hoy" y "empate". Ahora van en dos alturas, y "ganas" y "pierdes" quedan en las esquinas vacías.
  3. En escritorio el pie de la cotización flotaba a mitad del panel. Ahora va anclado abajo.
  4. Las píldoras quedaban recortadas por el radio del encabezado. En escritorio pasaron a una cuadrícula de tres y quité el nombre de la moneda (la bandera ya lo dice).

## Validador de paleta (dataviz)
`node validate_palette.js "#5B2FE0,#0099FF,#00B37E,#E8603C" --mode light`
- Franja de luminosidad: pasa. Croma mínimo: pasa.
- Separación para daltonismo: pasa (peor par #E8603C↔#00B37E, ΔE 8,3 deutan).
- Visión normal: pasa (peor ΔE 22,6).
- Aviso de contraste contra el fondo: #0099FF (3:1) y #00B37E (2,7:1). Se compensa con etiquetas directas ("ganas", "pierdes", leyenda), la tabla de la tasa y los colores oscuros para texto (#0072C2 y #007A55).

## Datos inventados o ajustados
- Total ≈ $228.500.000 (184,6 M + 43,9 M del brief).
- 31 revisiones hoy: cada 20 min desde las 0:12 hasta las 10:12. Las barras del pulso interpolan la serie de la ronda 1.
- Serie de 7 días: la misma de la ronda 1 (cierra en 3.519,54 / 3.437,11 / 3.406,82). Brecha con el promedio = 1,44 % (el brief redondea a 1,5 %).
- "Apartar US$ 8.200 para Herrajes, aprobada" y los conteos de las reglas ("se activó 1 vez", "frenó 3 sugerencias") son inventados.
- La propuesta está en espera porque la regla aún no se cruza, pero se puede aprobar antes. El estado "Aprobada" aparece al deslizar (o con `#aprobada` en la URL).
- Atajos de URL: `#aprobar`, `#tasa`, `#pagos`, `#reglas`, `#aprobada`.
