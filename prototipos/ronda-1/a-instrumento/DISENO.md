# Dirección A: la tasa como instrumento

**Idea:** la pantalla Hoy es un barógrafo. El dólar se registra como el trazo de una aguja sobre papel de registro, y al final del trazo hay una **regla graduada con dos escalas**: pesos a la izquierda y % frente al promedio de 7 días a la derecha, como una regla de cálculo. La aguja marca la compra de hoy; dentro de la regla, una ventana de latón muestra el costo de hoy (de compra a venta). Las franjas de tus reglas (±2 %) y el aviso del −3 % están grabadas en la misma regla. La cobertura de pagos y la propuesta quedan debajo, subordinadas.

Nombre del producto (inventado): **Fiel**, por el fiel de la balanza, la aguja que indica el equilibrio.

## Tokens

### Color
| Nombre | Hex | Rol |
|---|---|---|
| Papel | `#F3F5F1` | fondo, papel de registro frío (no crema) |
| Esfera | `#FCFDFB` | carátula del instrumento y hoja de la propuesta |
| Tinta | `#17263B` | texto, aguja, borde del instrumento, promedio y reglas |
| Latón | `#B5871A` | banda de costo compra→venta, ventana de la regla, borde de la propuesta |
| Azul de registro | `#2C5E9E` | trazo de compra, excedente convertible |
| Grafito | `#566271` | texto secundario |

Colores de estado (solo cuando significan ganar o perder): ganancia `#1A8A5E`, pérdida `#C4442C`.

### Tipografía
- **Barlow** (400/500/600): texto, titulares, botones. Desciende de la rotulación de señales y carátulas: tiene el tono de un instrumento sin caer en la estética de terminal.
- **Barlow Semi Condensed** (500/600): cifras de las lecturas, marcas de la regla, etiquetas del gráfico. Es la voz grabada del instrumento, de la misma familia y con un ancho claramente distinto.
- Cifras tabulares solo donde se alinean (regla, tablas, listas de pagos); proporcionales en las lecturas grandes.

### Layout
Columna única a 1440 px; el instrumento ocupa todo el ancho y es lo único con marco fuerte (2 px de tinta, esquinas de 14 px, como una carcasa).

```
┌ Fiel | Talleres Quimbaya SAS ............... Hoy Tasa Propuesta Pagos Reglas Prueba ┐
│ Tus pagos de los próximos 30 días están cubiertos.          ● sáb 28 nov, 10:12 a. m. │
│ Hoy no hay nada que te convenga mover. (+ una línea de por qué)                       │
╔═══════════════════════════════════════════════════════════════════════════════════════╗
║ Dólar en pesos, últimos 7 días   leyenda                              [Ver como tabla] ║
║  - - regla de venta 3.642,42 - - - - - - - - - - - - - - - - - - -  ┌──┐ +2 % venta   ║
║            pico 3.612 ●                                             │▒▒│ +1 %         ║
║  ── promedio 3.571 ──────────────────────────────────────────────── │  │  0 %         ║
║  ~~~~ compra ~~~~~~~~~~~~~~~~~~~~~~~~~~~~● compra 3.519,54 ───────▶ │▓▓│ −1 %         ║
║  - - regla de compra 3.499,58 - - - - - - - - - - - - - - - - - - - │▓▓│ −2 % compra  ║
║  ░░░░ banda de costo (latón) ░░░░░░░░░░░  venta 3.437,11            │░░│ −3 %         ║
║                                           3.406,82 a banco          │  │ aviso 3.334  ║
║  dom 22   lun 23   mar 24   mié 25   jue 26   vie 27   sáb 28       └──┘              ║
╟────────────────┬──────────────┬──────────────────┬────────────────────────────────────╢
║ 3.519,54       │ 3.571,00     │ 3.499,58         │ 2,4 % para empatar                 ║
╚════════════════╧══════════════╧══════════════════╧════════════════════════════════════╝
  Cobertura de pagos (5/12)            │  Propuesta del agente (7/12), borde de latón
  Pesos: barra segmentada               │  En espera: se activa en 3.499,58
   pagos | reserva | excedente          │  Convertir $23.000.000 a dólares
  Dólares: medidor 8.200 / 12.480       │  escenarios en barras divergentes (pasar el puntero
  Pesos mexicanos: MX$ 0                │  marca esa tasa en la regla del instrumento)
                                        │  riesgo visible, vía de retiro, Cotizar / Avisarme
```

Alineación: todo a la izquierda; las cifras se alinean a la derecha en listas. A 390 px todo se apila, la regla se angosta (marcas cada 10 pesos, sin rótulos de zona) y el trazo conserva unos 180 px.

### Principios
1. **El ancho de la banda es el costo.** Nunca se muestra la compra sin la venta al lado.
2. **Una sola escala para todo.** Tasa, reglas, pico, aviso y escenarios viven en la misma regla; la propuesta se lee contra el instrumento, no aparte.
3. **La osadía se gasta en un solo lugar:** la regla con aguja. Todo lo demás es tipografía sobria sobre papel, sin tarjetas.
4. **Un solo movimiento:** al cargar, la aguja baja amortiguada desde el promedio hasta la compra de hoy, como una aguja real (se desactiva con movimiento reducido).
5. **El riesgo va pegado a la sugerencia**, en tono informativo, en la misma hoja.

## Revisión contra el brief y contra los defaults de IA

| Primer impulso | Por qué era default | Cambio |
|---|---|---|
| Fondo marfil cálido con acento cobre, por lo de "instrumento antiguo" | Es el default 1 (crema + terracota) | Papel frío gris verdoso y **latón** como acento: color de instrumento, no de marca editorial |
| Carátula circular tipo manómetro como héroe | Un medidor circular esconde la historia y se parece a los velocímetros de cualquier tablero | Barógrafo lineal: el trazo de 7 días termina **en** la regla, así la historia y la lectura de hoy comparten eje |
| Fila de 4 tarjetas KPI redondeadas con sombra | Default 4 (kit SaaS) | Las lecturas son la franja inferior de la carcasa del instrumento, separadas por filetes; sin sombras |
| Etiquetas de datos en monoespaciada | Default 5 | Barlow Semi Condensed, que es la voz de las carátulas |
| Rótulos en mayúsculas espaciadas sobre cada bloque ("COBERTURA") | Default 5 | Titulares en minúscula de oración; nada de cejas |
| Metadatos con puntos medios ("10:12 · cada 20 min") | Default 5 | Frases cortas y comas |
| Zona de la regla del 2 % sombreada en todo el gráfico | En la primera captura era un bloque grande sin explicación | Las franjas viven solo dentro de la regla, como las zonas de color de una carátula |
| Dos ejes Y para pesos y porcentaje | Anti-patrón de doble eje | No es un segundo eje sino la misma escala en otra unidad (transformación lineal fija sobre 3.571), dibujada en el otro borde de la regla |
| Morado | Es la marca de Belo, prohibido | Azul de registro + latón |

## Validador de paleta (dataviz)

Series del gráfico sobre la carátula `#F3F5F1`:

```
node validate_palette.js "#2C5E9E,#B5871A,#C8402F" --mode light --surface "#F3F5F1" --pairs all
  [PASS] Lightness band, Chroma floor, CVD (ΔE 8,5), Normal-vision (ΔE 16,5)
  [WARN] Contrast vs surface: #B5871A 2,97:1, se compensa con etiquetas directas y la vista de tabla
  → ALL CHECKS PASS
```
(El rojo `#C8402F` se probó como color de aguja; al final la aguja quedó en tinta y el rojo pasó a ser solo "pérdida".)

Compra, latón y estados sobre la esfera `#FCFDFB`:

```
node validate_palette.js "#2C5E9E,#B5871A,#1A8A5E,#C4442C" --mode light --surface "#FCFDFB"
  [PASS] Lightness band, Chroma floor, Normal-vision (ΔE 17,8), Contrast (todos ≥ 3:1)
  [WARN] CVD #C4442C↔#1A8A5E ΔE 7,3 (deutan): se acepta con codificación secundaria;
         la ganancia crece a la derecha y la pérdida a la izquierda del cero, con monto firmado.
```
Solo modo claro: el concepto es papel de registro; no se hizo modo oscuro.

## Datos ajustados o inventados
- **Serie de 7 días sintética** (cada 2 h, sáb 21/11 14:00 a sáb 28/11 10:00): pico 3.612 el mié 25/11 a las 10 a. m., cierre 3.519,54, promedio real de la serie ≈ 3.571,2. Venta por proveedor entre 2,3 % y 2,7 % bajo la compra; venta a banco entre 3,0 % y 3,3 %.
- **1,44 % y no 1,5 %:** con 3.519,54 y promedio 3.571 la distancia es 1,44 %. Se muestra el valor exacto para no redondear de forma engañosa.
- **Excedente $69.050.000** (exacto) en lugar de "≈ $69.000.000".
- Umbrales derivados: regla de compra 3.499,58 (−2 %), de venta 3.642,42 (+2 %), faltan 19,96 pesos.
- "≈ $198.000 más por proveedor que a banco" = US$ 6.534,94 × (3.437,11 − 3.406,82).
- Nombre del producto "Fiel", la hora 10:12 a. m. y "el agente revisa cada 20 minutos" son inventados.
- La propuesta se muestra **en espera** (la señal aún no cruza el 2 %), con la opción de cotizar ya o pedir un aviso.
