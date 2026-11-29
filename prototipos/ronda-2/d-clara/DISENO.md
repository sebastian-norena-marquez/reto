# D — Clara y amable · "Cauce"

**Idea:** una app de escritorio en modo claro con la calidez de la app móvil de Belo: el dueño abre
"Hoy", ve la tasa bajando hacia la zona menta de su regla, sabe que sus pagos están cubiertos, y la
propuesta del agente se aprueba deslizando, como en Belo.

Nombre: **Cauce** (por donde corre la plata). Logo: cuadro morado con dos ondas. Dice "Conectado a Belo".

## Tokens

### Color
| Token | Hex | Rol |
|---|---|---|
| `--bg` | `#F1EDFB` | lienzo lavanda (fondo de la app) |
| `--surface` | `#FFFFFF` | paneles; solo el de la tasa lleva sombra (tinte morado) |
| `--surface-2` | `#F9F8FC` | superficies hundidas: datos bajo la gráfica, panel de aprobación |
| `--lav-2` | `#E7E3F7` | pistas, bordes suaves, rejilla |
| `--ink` | `#170B33` | texto fuerte |
| `--ink-2` / `--ink-3` | `#4A4566` / `#6E6887` | texto secundario / terciario (5,26:1 sobre blanco) |
| `--violet` | `#5B2FE0` | acción, línea de compra, pagos en pesos |
| `--violet-soft` | `#EDE7FD` | aviso del agente, pista del deslizador |
| `--mint` | `#00E5A0` | acento vivo: estado "enviado", punto del agente |
| `--mint-mark` | `#00B884` | menta de gráfico: zona de la regla, libre, cobros, ganancia |
| `--mint-soft` / `--mint-ink` | `#E4F9F0` / `#00714F` | fondo y texto de estados positivos (5,5:1) |
| `--blue` | `#0099FF` | precio de venta, pagos en dólares |
| `--rose` / `--rose-soft` / `--rose-ink` | `#E5484D` / `#FDECEE` / `#B4232A` | pérdida en escenarios, aviso del 3 % |
| `--gray` | `#9C97AE` | promedio 7 días, reserva que no se toca |

Color con significado: morado = acción y compra; azul = venta / dólares que salen; menta = lo que
está bien o libre (zona de la regla, excedente, cobros); rosa = pérdida posible. Nada decorativo.

### Tipografía
- **Sofia Sans Extra Condensed** 700–800: solo para las cifras protagonistas (3.519,54 · $23.000.000 ·
  US$ 6.535 · "5 de 5 pagos"), el título "Hoy" y la marca. Es la voz de Belo en titulares.
- **Inter** 400–700: todo lo demás. Números tabulares solo en columnas y ejes.
- Sin mayúsculas sostenidas, sin monoespaciada, sin serifas.

### Layout (escritorio 1440)
```
┌────────────┬────────────────────────────────────────────────────────────┐
│ ≈ Cauce    │ Hoy                              (● Conectado a Belo) (🔔)  │
│            │ ┌ aviso del agente: Convertir $23.000.000  [Ahora no][Revisar]┐
│ ▣ Hoy      │ ┌──────────── TASA (elevado) ────────────┐ ┌ Cobertura ─────┐ │
│   Tasa     │ │ 3.519,54 pesos        [24h|7 días|30d] │ │ 5 de 5 pagos    │ │
│   Propues. │ │ (−1,44 %) (regla 3.499,58)  ◯ venta    │ │ ███▒▒▒░░ pesos  │ │
│   Pagos    │ │  ╭─pico──╮                             │ │ ████░░  dólares │ │
│   Reglas   │ │ ─╯ prom ──╲────────────── ● 3.519,54   │ │ [Libre $69 M]   │ │
│   Prueba   │ │ - - - - - - regla - - - -╲- -          │ └─────────────────┘ │
│            │ │ ░░░ zona menta de compra ░░ ● venta    │  Tus reglas ahora   │
│ ┌saldos──┐ │ │ [venta prov.] [venta banco] [empatar]  │  ▓▓▓▓▓▓░░ 1,44/2 %  │
│ │ $ ₮ MX │ │ └────────────────────────────────────────┘  ░░░░░░░░ 0/2 %    │
│ │ empresa│ │ Lo que viene   ● pesos ● dólares ● cobro      [Todo|Pagos|Cob.]│
│ └────────┘ │ Hoy ━━━━━●━━━●━━━━●━━━━━━━●━━━━━━●━━━━━━━━━━━━━━━━━⬤──       │
└────────────┴────────────────────────────────────────────────────────────┘
Panel de aprobación: cajón a la derecha (520 px) sobre velo lavanda difuminado.
Móvil (390): barra superior con marca + "Conectado a Belo", saldos en carrusel, todo en una
columna, la agenda pasa a lista de tarjetas, navegación inferior flotante; el panel es una hoja inferior.
```
Alineación a la izquierda en todo; solo el bloque "Conviertes / Recibes" del panel va centrado,
porque copia la pantalla de envío de Belo que el dueño ya conoce.

### Principios
1. **Una sola cosa elevada.** La tasa es el único panel con sombra; cobertura es blanca plana,
   las reglas y la agenda viven directo sobre el lavanda. Radios por jerarquía: 30 (cajón),
   28 (tasa), 24 (cobertura), 16–22 (bloques internos), 999 (controles).
2. **La regla se ve, no se lee.** El umbral del dueño es una zona menta en la gráfica, una barra
   de progreso (1,44 de 2 %) y una ventana de 30 días pintada en la línea de tiempo.
3. **El agente habla como notificación**: un título y una línea. El "por qué" cabe en una frase.
4. **Confirmar es un gesto**, como en Belo: deslizar envía la conversión a la app de Belo, donde
   se termina con el código. Cuenta regresiva circular de 60 s; al vencer, el deslizador se apaga
   y aparece "Cotizar de nuevo".

## Lo memorable
La línea de compra bajando hacia la **zona menta** de la regla, con el punto vivo que late y el
corchete menta que mide los 19,96 pesos que faltan; y el **deslizador "Desliza para enviar a
Belo"** que se vuelve menta con "Lista en tu app de Belo".

## Qué cambié tras revisar el plan contra los defaults de IA
- Plan inicial: tres tarjetas blancas iguales (tasa, cobertura, propuesta) con la misma sombra.
  Es el kit SaaS de tarjetas. Cambio: una sola superficie elevada; la propuesta salió de la
  rejilla y quedó como aviso de una línea arriba + cajón al abrirla.
- Quité "→" de los botones, las etiquetas en mayúsculas y las cadenas con puntos medios
  (`A · B · C`); los metadatos van en frases cortas.
- El "número grande + etiqueta + degradado" lo evité: la cifra grande va con dos fichas de
  señal que significan algo (distancia al promedio y a la regla), sin degradados.
- La primera captura tenía cuatro datos bajo la gráfica; quité "Pico" porque la gráfica ya lo
  rotula (consejo de Chanel). También quité de la leyenda la zona menta, que ya va rotulada.
- Los rótulos de promedio y zona chocaban con las líneas: ahora van en placas blancas y el del
  promedio se movió al extremo derecho, donde la compra ya está por debajo.
- El pago en dólares era morado en la cobertura y azul en la agenda: unifiqué a azul.
- El marcador azul del 4/12 quedaba oculto bajo el cobro del mismo día: lo desplacé 9 px.

## Qué cambié contra el rechazo de la ronda 1 ("parecen periódicos")
- Estructura de app: barra lateral con iconos y contador, estado "Conectado a Belo", campana,
  saldos con monedas de bandera, selector de rango, interruptor de precio de venta, filtros
  segmentados, cajón modal con velo, deslizador y cuenta regresiva.
- Cero reglas finas separando columnas, cero tablas como protagonista, cero prosa: cada texto
  cabe en una línea (dos como máximo, en el aviso).
- Profundidad por capas de color (lavanda → blanco → blanco hundido), no por líneas.
- Pagos: de tabla a línea de tiempo con marcadores proporcionales al monto; en móvil, tarjetas.

## Interacciones
- Gráfica: cruz que sigue el puntero con tooltip (compra, venta, % frente al promedio); flechas
  ← → con foco en la gráfica. Rangos 24 h / 7 días / 30 días con transición de opacidad.
- Interruptor "Precio de venta" muestra u oculta la banda compra–venta (el costo).
- Agenda: filtro Todo / Pagos / Cobros atenúa lo demás.
- Panel: se abre con "Revisar propuesta", con "Propuestas" en la navegación, o cargando
  `index.html#aprobar`. `#enviada` lo abre ya confirmado (para capturas). Esc o el velo lo cierran.
  El deslizador se arrastra (85 % lo completa) o se activa con Enter / Espacio / →.

## Validador de paleta (dataviz)
Series de la gráfica (compra, venta, regla), modo claro:
```
node validate_palette.js "#5B2FE0,#0099FF,#00B884" --mode light
  [PASS] Lightness band   [PASS] Chroma floor
  [PASS] CVD separation   worst adjacent #0099FF↔#5B2FE0 ΔE 15.9 (deutan)
  [PASS] Normal-vision floor  worst #00B884↔#0099FF ΔE 22.5
  [WARN] Contrast vs surface  #0099FF 3.0, #00B884 2.56 → relief: rótulos directos al final de cada línea + tooltip
  → ALL CHECKS PASS
```
Estados de escenarios (ganancia / pérdida):
```
node validate_palette.js "#00B884,#E5484D" --mode light
  [PASS] Lightness, Chroma, Normal-vision (ΔE 32.8)
  [WARN] CVD ΔE 8.0 (deutan) → codificación secundaria: barra a la derecha o izquierda del cero y signo +/−
  → ALL CHECKS PASS
```
La reserva usa `#9C97AE` a propósito como neutro de desénfasis (no es una serie categórica; el
validador la marca baja en croma, que es justo lo que se busca para "no se toca").
Contrastes de texto: `#6E6887`/blanco 5,26 · `#00714F`/`#E4F9F0` 5,50 · blanco/`#5B2FE0` 7,17 ·
`#B4232A`/`#FDECEE` 5,73.

## Datos
Todos del brief. Serie de 7 días reutilizada de la ronda 1 (cada 2 h, termina en 3.519,54 /
3.437,11 / 3.406,82). Inventados o ajustados: los 23 días previos de la vista "30 días" (caminata
sintética con semilla que empalma con la serie real); "Andrea Ospina, finanzas" como usuaria;
"hace 2 min" y "próxima revisión 10:32 a. m."; la distancia a la regla se muestra como 1,44 %
(cálculo exacto 3.519,54 / 3.571) en lugar del 1,5 % redondeado del brief.

## Archivos
- `index.html` — prototipo autocontenido (solo Google Fonts externo).
- `escritorio.png`, `aprobar.png`, `movil.png`, `movil-aprobar.png` — capturas.
