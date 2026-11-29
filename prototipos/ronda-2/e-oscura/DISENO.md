# E — Oscura premium: «Faro»

Faro vigila la tasa como un faro vigila el mar: de noche, en el índigo de Belo, y lo único que
brilla son los datos. Es la pantalla que una empresa deja abierta todo el día.

## Tokens

### Color
| Token | Hex | Rol |
|---|---|---|
| canvas | `#170B33` | fondo de la app (índigo profundo de Belo) |
| s1 | `#1E1150` | paneles (derivado de `#170B4D`) |
| hero | `#201256` | panel de la tasa, un paso más claro: la capa más alta del día |
| s2 | `#281A63` | filas, aviso del agente, controles dentro de paneles |
| s3 | `#33247A` | seleccionado (pestaña, segmento) |
| modal | `#22144F` / `#1A0E44` | modal y su columna de cotización (más hundida) |
| t1 / t2 / t3 | `#F5F2FF` / `#BDB6D9` / `#9790B8` | texto: principal, secundario, terciario (≥ 4,5:1 sobre s1) |
| belo | `#5B2FE0` | botones primarios, logo, avatar del agente |
| menta | `#00E5A0` | señal viva en la interfaz: «Conectado a Belo», punto en vivo, anillo de cuenta regresiva, foco de teclado |
| d-compra | `#9476F5` | serie de compra y su banda hasta la venta; pagos en las barras |
| d-regla / d-gana | `#00B886` | reglas del 2 %, zona de compra, plata libre, ganancia |
| d-pico | `#2E95F0` | marcador del pico |
| d-reserva | `#C98A1E` | reserva de $17.000.000 |
| d-pierde | `#E35FCB` | pérdida y riesgo |

La menta de marca (`#00E5A0`) es demasiado clara para marcas de gráfico en oscuro (L 0,815);
en gráficos se usa su paso validado `#00B886`. La de marca queda para la interfaz.

### Tipografía
- **Sofia Sans Extra Condensed** 700 (la de titulares de Belo): la tasa (116 px), la cifra de la
  propuesta (76 px), montos de saldo y el titular «Cubiertos hasta el 30/12». La condensada deja
  que una cifra enorme quepa al lado de su contexto: es el elemento memorable.
- **Inter** 400–600: todo lo demás. Cifras alineadas en columnas con `tabular-nums`.
- Nada de mayúsculas espaciadas, nada de monoespaciada, nada de serifas.

### Radios por jerarquía
Tasa 28 px · paneles 22 px · filas 14 px · aviso y botones píldora · modal 30 px.

### Layout (1440 px)
```
[Faro] (Hoy|Tasa|Pagos|Reglas|Prueba histórica)        (● Conectado a Belo) (TQ)
Sábado 28 de noviembre                 ( ◐ Dejé lista una compra… [Revisar propuesta] )
┌──────────── Dólar en tu cuenta (hero) ───────┐ ┌──── Cobertura de pagos ────┐
│ 3.519,54  pesos por dólar   [regla: 72 %▮]   │ │ Cubiertos hasta el 30/12   │
│ ~~~~ banda compra–venta, prom., reglas ● ~~~ │ │ Pesos  ███████|▓|██████    │
│ leyenda                         [24h|7d|30d] │ │ Dólares ████████|████      │
└──────────────────────────────────────────────┘ └────────────────────────────┘
┌──── Tus pesos hasta fin de año (escalones) ──┐ ┌──── Lo que viene ──────────┐
│ saldo proyectado, reserva, [◯ con propuesta] │ │ 1 dic Arriendo  $9.800.000 │
└──────────────────────────────────────────────┘ └────────────────────────────┘
```
Alineación a la izquierda; dos columnas apiladas (8 + 4). En 390 px: una columna en el orden
tasa → cobertura → escalones → lista, barra de pestañas abajo, y el modal se vuelve hoja
inferior con el botón de confirmar fijo.

### Principios
1. Profundidad por capas de índigo, no por sombras grises: cada nivel es un paso de luminancia.
2. El color significa: morado = precio, verde = regla/libre/gana, ámbar = reserva, magenta = riesgo.
3. Un solo movimiento no pedido: el punto en vivo de la tasa. El resto responde a acciones
   (abrir el modal, cambiar rango, simular la propuesta, mover el deslizador).
4. El agente habla en una línea; el riesgo va siempre junto a la acción.

## Qué cambié tras revisar contra los defaults de IA y la ronda 1
- **Negro + verde ácido** → el fondo es índigo con tinte de Belo y el color dominante de los datos
  es morado; la menta es minoritaria y nunca hay neón ni brillos.
- **Grilla de tarjetas iguales** → un panel héroe más claro y con radio mayor; el resto en capas
  distintas; la lista usa filas, no tarjetas.
- **Periódico (ronda 1)** → sin reglas finas entre columnas, sin tablas como protagonista (la tabla
  de la tasa existe pero tras un botón), sin prosa: cada texto es una línea.
- **Primera captura**: el medidor de la regla caía bajo la cifra y dejaba un hueco; las etiquetas
  de promedio y reglas pisaban las líneas. Las pasé a píldoras en el canal derecho y la cifra al
  lado del medidor.
- **Columnas desbalanceadas**: «Lo que viene» subió a la columna derecha.
- Quité los degradados que había puesto en el panel héroe y en el medidor (decorativos).
- **Móvil**: el selector de rango se partía; el botón de confirmar quedaba fuera de vista (ahora
  fijo abajo); la cobertura sube justo después de la tasa.

## Validador de paleta (dataviz, modo oscuro, superficie `#1E1150`)
- `#9476F5,#00B886,#2E95F0,#F2697E` (series de la tasa): **todas las pruebas pasan**.
- `#9476F5,#C98A1E,#00B886` (pagos, reserva, libre): **todas pasan** (peor CVD ΔE 10,6).
- `#00B886,#E35FCB` (gana / pierde): **todas pasan** (CVD deutan ΔE 9,9). El par verde–coral
  `#00B886,#F2697E` falló (ΔE 2,8 deutan), por eso la pérdida es magenta. Las barras de
  escenarios además llevan dirección (izquierda/derecha del cero) y signo.
- Compra y venta usan el mismo morado (banda), porque morado + azul falló CVD (ΔE 0,9).

## Datos
Reales del brief. Serie de 7 días reutilizada de la ronda 1. Inventado: los 23 días previos de la
vista «30 días» (caminata con semilla que empalma con la serie real), «hace 4 minutos», y el
retorno de la propuesta el 29/12 en la simulación de saldo.
