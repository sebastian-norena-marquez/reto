# Brief de diseño — tesorería multimoneda con agente

## Qué es

Una herramienta para que una **empresa chica de Colombia** (10–40 personas) decida en qué moneda
tener su plata mientras llega la fecha de pagarle a proveedores y a su nómina. Funciona sobre una
cuenta de **Belo** (billetera con pesos, dólares digitales y otras monedas de la región).

Un agente vigila la tasa de cambio dólar/peso varias veces por hora, la compara con las reglas que
escribió el dueño y con el calendario de pagos, y **sugiere** convertir (pesos → dólares o al
revés). Nunca ejecuta solo: el dueño revisa la cotización y confirma en la app de Belo.

**El trabajo principal de la pantalla:** responder en segundos *"¿tengo cubiertos los pagos que
vienen, y hay algo que me convenga mover hoy?"*

**Quién la usa:** el dueño o la persona de finanzas. No es trader. Entiende de plata, no de
gráficos de velas. Le habla en pesos colombianos.

## Lo que el producto sabe hacer (y lo que no)

- Lee saldos por moneda y lo que cada uno rinde al año.
- Cotiza cambios entre monedas en tiempo real (la cotización vence en ~1 minuto, no mueve plata).
- Guarda su propio historial de cotizaciones y calcula señales con reglas fijas.
- Prepara la conversión; el dueño la confirma en la app de Belo con un código.
- **No** puede retirar a un banco colombiano: eso lo hace el dueño desde la app. El producto sí
  le dice por qué vía le sale mejor la tasa.
- **No** predice el mercado. Habla de señales y escenarios, siempre con el riesgo visible.

## Datos reales (cuenta real, 28/11/2026)

| Dato | Valor |
|---|---|
| Comprar dólares (USDT) con pesos | 1 USDT = **3.519,54 COP** |
| Vender dólares, retiro directo a banco | 1 USDT ≈ **3.406,82 COP** |
| Vender dólares, retiro vía proveedor | 1 USDT ≈ **3.437,11 COP** |
| Costo de ida y vuelta | **2,4 % – 3,3 %** (el dólar debe subir eso solo para empatar) |
| Rendimiento anual COLt (peso digital) | 14,23 % |
| Rendimiento anual USDT | 10,00 % (3,32 % base + 6,67 % de campaña temporal) |
| Rendimiento MEXt / ARGt / BRAt | 4,50 % / 19,00 % / 17,30 % |
| Envío entre cuentas Belo en pesos | sin comisión, sin mínimo |

## Contenido de ejemplo (empresa ficticia)

**Talleres Quimbaya SAS** — fábrica de muebles en Pereira, 22 personas. Le entra plata de clientes
en pesos y de un distribuidor en Ciudad de México en dólares. Le paga a un proveedor de herrajes
en China en dólares y a todo lo demás en pesos.

Saldos hoy:
- Pesos (COLt): **$184.600.000**
- Dólares (USDT): **US$ 12.480** (≈ $43.900.000)
- Pesos mexicanos (MEXt): **MX$ 0** (cobro esperado el 4/12)

Pagos que vienen:
| Fecha | Qué | Moneda | Monto |
|---|---|---|---|
| 1/12 | Arriendo bodega | COP | $9.800.000 |
| 4/12 | Herrajes Dongguan (proveedor) | USD | US$ 8.200 |
| 15/12 | Nómina quincena | COP | $61.300.000 |
| 20/12 | Madera Risaralda (proveedor) | COP | $27.450.000 |
| 30/12 | Nómina quincena + prima | COP | $118.900.000 |

Entradas esperadas: 4/12 cobro distribuidor CDMX US$ 15.000 · 10/12 cliente Bogotá $52.000.000.

Reglas que escribió el dueño (lenguaje llano):
- La plata de los pagos de los próximos 30 días no se toca, y siempre queda una reserva de $17.000.000.
- Sugiéreme comprar dólares si están 2 % por debajo del promedio de los últimos 7 días.
- Sugiéreme vender dólares si están 2 % por encima del promedio de 7 días.
- Solo sugiere si la ganancia esperada supera el costo de ida y vuelta.
- Convierte por partes: máximo un tercio del excedente por vez.
- Si compré dólares y caen 3 %, avísame para volver a pesos antes de la fecha de pago.

La señal de hoy (ejemplo para la demo): el dólar viene de un pico de 3.612 hace 3 días y está en
3.519,54 (compra). Promedio 7 días: 3.571. Está **1,5 % por debajo**: aún no cruza la regla del
2 %, pero se acerca. Excedente convertible: $184.600.000 − $98.550.000 (pagos en pesos de los
próximos 30 días) − $17.000.000 de reserva ≈ **$69.000.000**. El pago en dólares del 4/12 ya está
cubierto con los US$ 12.480.

Escenarios para una propuesta de convertir $23.000.000 (un tercio del excedente) a USDT, que no se necesitan antes del 30/12:
- Recibes ≈ US$ 6.535.
- Si el dólar de venta sube a 3.650 → vuelves a $23.853.000 (**+$853.000**).
- Si se queda igual → vuelves a $22.461.000 (**−$539.000**, el costo de ida y vuelta).
- Si baja a 3.350 → $21.892.000 (**−$1.108.000**); la regla del 3 % avisaría en ≈ 3.334.
- Rendimiento que dejas de ganar por 15 días (14,23 % vs 10 %): ≈ $40.000.

## Pantallas del producto (orden de importancia)

1. **Hoy** — cobertura de pagos por moneda, la tasa con su señal, la propuesta del agente si hay.
2. **Tasa** — historial dólar/peso con precio de compra y de venta (la banda entre ambos es el
   costo), promedio de 7 días, pico reciente y los momentos en que una regla se disparó.
3. **Propuesta** — qué convertir, por qué (en una frase), escenarios de ganancia y pérdida,
   costo, rendimiento que se deja de ganar, cuándo vence la cotización, y aprobar.
4. **Pagos** — calendario de pagos y entradas; si cada uno está cubierto y en qué moneda.
5. **Reglas** — las reglas del dueño, editables en lenguaje llano, con cuántas veces se activaron.
6. **Prueba histórica** — "si hubieras usado estas reglas el último año": conversiones sugeridas,
   cuántas ganaron, resultado neto después de costos (con TRM histórica pública).

## Restricciones de diseño

- Español de Colombia. Montos en formato colombiano: `$184.600.000`, `US$ 12.480`, `3.519,54`.
- Cifras con números tabulares; decimales como cadenas, nunca redondeos engañosos.
- Usar la paleta de Belo (ver ronda 2): es una propuesta para Belo. El producto tiene nombre y logo
  propios y dice "conectado a Belo"; no usar el logo ni el nombre de Belo como si fuera su app.
- El riesgo siempre visible junto a cualquier sugerencia, sin tono alarmista.
- **Prohibido el look genérico de IA**: nada de grilla de tarjetas redondeadas idénticas con
  sombra gris, etiquetas en MAYÚSCULAS espaciadas sobre cada título, degradados decorativos,
  "→" pegado a cada botón, crema + terracota, negro + verde ácido, ni estilo periódico de líneas
  finas. Ver la skill frontend-design.
- Responsivo hasta 390 px de ancho, foco de teclado visible, contraste accesible.

## Ronda 2 — lo que aprendimos de la ronda 1

El dueño del proyecto rechazó las tres direcciones de la ronda 1 (instrumento, calendario,
memorando) porque **parecen periódicos**: cuadriculadas, mucho texto, líneas finas, prosa larga.
Lo que quiere es **un software**: una aplicación bonita y moderna, conectada a Belo, que se sienta
como un producto que uno abre todos los días.

Por lo tanto, en esta ronda:
- **Es una app**, con estructura de app: navegación lateral o superior de producto, estado
  "Conectado a Belo" visible, controles reales (botones, interruptores, selectores segmentados,
  pestañas de rango de tiempo), y estados (la propuesta abre un panel o modal de aprobación con la
  cuenta regresiva de la cotización).
- **Visual antes que texto**: cifras grandes, gráficos como protagonistas, frases de una línea.
  Ningún párrafo de más de dos líneas. El agente habla corto, como una notificación bien escrita.
- **Profundidad y color con intención**: superficies con capas, color que signifique algo,
  movimiento que responda a las acciones. Paneles sí (es software), pero con jerarquía: no la
  grilla de tarjetas idénticas con la misma sombra gris.
- **Prohibido el look editorial**: nada de serifas para prosa, nada de reglas finas que separan
  columnas tipo periódico, nada de tablas densas como elemento principal, nada de notas al margen.
- Sigue valiendo todo lo demás: datos reales, español de Colombia, riesgo visible, responsivo a 390 px (en móvil, que se sienta como app móvil).

### Paleta de Belo (tomada de belo.app, 28/11/2026)

| Color | Hex | Uso en Belo |
|---|---|---|
| Morado Belo | `#5B2FE0` | color principal, botones |
| Morado medio | `#4B3FC4` / `#7B46E3` | variantes, acentos |
| Índigo profundo | `#170B4D` / `#170B33` | texto fuerte, fondos oscuros |
| Verde menta | `#00E5A0` | positivo, éxito, acento vivo |
| Lavanda | `#F1EDFB` / `#E7E3F7` / `#F9F8FC` | fondos y superficies suaves |
| Menta clara | `#E4F9F0` | fondo de estados positivos |
| Gris lavanda | `#9C97AE` | texto secundario |
| Azul | `#0099FF` | acento secundario |

Tipografías de Belo: **Inter** (texto) y **Sofia Sans Extra Condensed** (titulares grandes), ambas
en Google Fonts. Las pantallas de su app (fondo casi blanco, bloques blancos con radio amplio,
botón morado grande "Desliza para confirmar") son la referencia de tono: limpia, amable, móvil.
Parte de esta paleta; cada dirección decide cómo usarla (proporciones, modo claro u oscuro,
colores de gráficos validados con el script de dataviz) sin volverse un clon de la app de Belo.
