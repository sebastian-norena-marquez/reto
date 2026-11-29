# Dirección C: el criterio del agente

**Idea:** la pantalla "Hoy" es una nota de tesorería escrita por el agente al dueño, como la entregaría un buen analista. Cada afirmación va subrayada en lápiz azul y lleva una letra; la prueba (la cifra, el gráfico, la regla citada) está en el margen de la hoja con la misma letra. La nota termina en un bloque de visto bueno donde decide el dueño.

## Plan de tokens

### Color
| Nombre | Hex | Rol |
|---|---|---|
| Mesa | `#DCE3DF` | fondo detrás de la hoja (gris verdoso frío) |
| Papel | `#F7F9F6` | la hoja de la nota, superficie de los gráficos |
| Tinta | `#18233A` | texto, botón de aprobar, borde del visto bueno |
| Lápiz azul | `#2F57C9` | lo que marca el agente: subrayados, letras de prueba, citas de reglas, serie principal (compra), propuesta |
| A favor | `#0B8466` | cubierto, ganancia, regla que se cumple |
| Riesgo | `#B0640A` | pérdida, regla que aún no se cumple; ocre y no rojo, para no sonar alarmista |

De apoyo: grafito `#566073` (texto secundario), lápiz claro `#7D8FBF` (venta y línea del margen), grises de énfasis `#5B6577 / #8E99AB / #BAC3CF`, regla `#CBD3CE` (grilla).

### Tipografía
- **Literata** (serif de lectura): la voz del agente, o sea la conclusión, los títulos-pregunta, la prosa de la nota y las citas de reglas.
- **Public Sans** (sans sobria): todo lo que es prueba o interfaz, es decir cifras del margen, tablas, gráficos, botones y navegación. Usa números tabulares en las columnas y proporcionales en las cifras sueltas.
- Escala: conclusión 31 px / títulos 23 px / prosa 18 px con interlineado 1,62 / margen 13–14 px. La prosa tiene un ancho máximo de 62 caracteres.

### Layout
Una sola hoja con dos columnas, como un papel de trabajo con margen anotado. Cada fila junta una pregunta del dueño con su prueba, así que la prueba queda siempre a la altura de su afirmación. La línea del margen es de lápiz claro, 2 px. Todo va alineado a la izquierda.

```
┌ Vigía  Talleres Quimbaya SAS ................ Hoy Tasa Propuesta Pagos Reglas ┐
│ Para / De / Fecha                     ║ Leído 10:38 · cómo leer esta nota     │
├───────────────────────────────────────╫───────────────────────────────────────┤
│ CONCLUSIÓN (serif 31)                 ║ a  cobertura por moneda (medidores)    │
│ bajada + riesgo peor caso + "decidir" ║                                       │
│ ¿Están cubiertos los pagos?           ║ b  barra segmentada de los pesos       │
│ prosa con subrayados ᵇ ᶜ  [R1]        ║ c  tabla de pagos y nota del 30/12     │
│ ¿Qué está haciendo el dólar?          ║ d  compra / venta / promedio / regla   │
│ prosa ᵈ ᵉ [R2]                        ║ e  costo de ida y vuelta               │
│ ¿Qué te propongo?                     ║ f  tus reglas frente a la propuesta    │
│ ¿Qué arriesgas?                       ║ g  escenarios en barras divergentes    │
├───────────────────────────────────────╨───────────────────────────────────────┤
│ ┏ TU VISTO BUENO ━━━━━━━━━━━━━━━━━━━━━┳━ mi lectura · [Aprobar] · [Esperar] ┓ │
│ ┃ entregas / recibes / tasa / lo peor ┃  "confirmas en Belo con tu código"   ┃ │
│ ┗ vence en 0:57 ━━━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛ │
│ Tus reglas R1–R6 (texto literal)      ║ Lo que no hago                        │
└───────────────────────────────────────╨───────────────────────────────────────┘
```
En 390 px el margen se mete debajo de cada sección, con sangría y la línea de lápiz a la izquierda.

### Principios
1. **Conclusión primero, pruebas después.** La primera frase responde la pregunta del dueño. Ningún dato aparece suelto: cada uno sostiene una frase.
2. **El lápiz azul es del agente.** Es el único color "de marca": subraya, referencia y cita. La tinta queda para el dueño (el visto bueno, el botón).
3. **El criterio incluye decir que no.** La nota reconoce que la regla del 2 % no se cumple y que no puede garantizar la ganancia (R4). Por eso lo presenta como "propuesta mía, adelantada" y ofrece esperar en igualdad de condiciones.
4. **El riesgo convive con la propuesta.** El peor caso aparece en la bajada, en los escenarios y en el libro del visto bueno.
5. **La decisión es inequívoca.** El bloque de visto bueno es el único de toda la página con borde de tinta de 2 px. Muestra la cotización que vence en 1 minuto y dice qué pasa al aprobar (Belo pide el código; mientras tanto no se mueve plata).

## Revisión contra los defaults de IA, y qué cambié
| Primer impulso | Por qué era un default | Cambio |
|---|---|---|
| Papel crema con serif y acento terracota, por la idea de "memorando" | Es el rasgo 1 de la lista, y el brief lo prohíbe | Papel frío gris verdoso y tinta azul marino. El acento es un lápiz azul de corrector, que tiene sentido en un documento anotado |
| Fila de tres tarjetas KPI arriba (cobertura, tasa, propuesta) | Es el kit de tarjetas SaaS y el "número grande + etiqueta" | La cabecera es una frase de conclusión. Las cifras quedan como pruebas en el margen |
| Etiquetas en versalitas ("COBERTURA", "TASA") sobre cada bloque | Es chrome de plantilla | Los títulos son las preguntas del dueño en sentence case |
| Monoespaciada para las cifras | Es el rasgo 5 | Public Sans con `tabular-nums` |
| Separar secciones con filetes finos tipo periódico | Es el rasgo 3, también prohibido en el brief | Separo con espacio. Hay una sola línea estructural, la del margen, y significa "aquí empiezan las pruebas" |
| Burbujas de chat o un "asistente IA" con destellos | Va contra la dirección C | Un memorando con Para/De/Fecha y reglas citadas como notas al pie |
| Botón "Aprobar →" | Flecha pegada al botón | "Aprobar la conversión de $23.000.000", con el monto en el verbo |
| Números 01/02/03 en las secciones | No es un proceso | Letras a–g, que funcionan como referencias cruzadas entre frase y prueba, y R1–R6 para las reglas |

## Gráficos (skill dataviz)
- **a** Lista de medidores por moneda: comprometido sobre saldo, con el relleno en "a favor" y la pista en el mismo tono aclarado.
- **b** Barra segmentada alta en forma de énfasis: la propuesta en lápiz azul y lo demás en grises. Las etiquetas se miden y se quitan si no caben. Lleva leyenda con los montos.
- **d** Líneas de compra y venta con la banda entre ambas (el costo), el promedio de 7 días, la regla R2 punteada (es un umbral), el pico y la cifra de hoy rotulados al final. Tiene cruz con tooltip que cubre todas las series, navegación con flechas del teclado y una tabla gemela en `<details>`.
- **g** Barras divergentes desde cero (a favor y riesgo, frío contra cálido). El extremo redondeado es el lado opuesto al cero, y cada fila es enfocable con etiqueta accesible.

### Resultado del validador (`validate_palette.js`, modo claro, superficie `#F7F9F6`)
```
Categórica "#2F57C9,#0B8466,#B0640A"
  [PASS] Lightness band   all 3 inside L 0.43–0.78
  [PASS] Chroma floor     all 3 >= 0.1
  [PASS] CVD separation   worst adjacent #B0640A↔#0B8466 ΔE 9.2 (protan)
  [PASS] Normal-vision    worst adjacent ΔE 19.6
  [PASS] Contrast         all 3 >= 3:1
  → ALL CHECKS PASS

Ordinal compra/venta "#7D8FBF,#2F57C9" --ordinal
  [PASS] Lightness monotone · Adjacent ΔL · Light-end contrast 3.03:1 · Single hue
  → ALL CHECKS PASS
```
Antes de llegar a esto, el primer verde (`#1E7A66`) no pasó el piso de croma (0,089) y lo subí a `#0B8466`. Los grises de la barra segmentada son de énfasis, no categóricos: los acompañan la leyenda y las etiquetas.

## Datos inventados o ajustados
- Serie diaria de tasas del 9 al 28/11. Cumple con el brief: pico de 3.612 el 25/11, hoy 3.519,54, promedio de 7 días 3.570,93 (se muestra como 3.571) y venta entre 2,4 % y 3,1 % por debajo de la compra. El último día usa la venta exacta de 3.437,11.
- Umbral de R2 calculado: 3.571 × 0,98 = 3.499,58, a 19,96 pesos de la tasa de hoy.
- La nómina del 30/12 cae fuera de los 30 días. Hice la cuenta: sin convertir quedan $138.050.000; con la conversión, $115.050.000, que no alcanzan para nómina más reserva ($135.900.000). Por eso la nota dice que los dólares vuelven antes del 26/12 (esa fecha la puse yo).
- "Rendimiento que dejas de ganar ≈ $40.000" se dejó como en el brief, aclarado como "por cada 15 días".
- Inventados: el nombre del producto (Vigía), la hora de lectura (10:38/10:42) y la frecuencia de revisión (cada 20 minutos).
