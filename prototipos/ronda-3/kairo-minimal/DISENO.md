# Kairo minimal (ronda 3)

Parte de la dirección F de la ronda 2, que fue la elegida. El cliente pidió menos complejidad. El criterio: **cada pantalla responde una pregunta y muestra lo mínimo para responderla**. Lo demás queda a un toque de distancia, no sale del producto.

| Pantalla | La pregunta | Lo que muestra |
|---|---|---|
| Hoy | ¿Estoy cubierto y hay algo que mover? | Saldo, "Pagos cubiertos hasta el 30/12", el dólar con su contexto, 2 filas |
| Hoja de aprobación | ¿Apruebo esta conversión? | Conviertes / recibes, un resultado por escenario, una línea de riesgo, cotización y deslizador |
| Pagos | ¿Con qué cubro cada pago? | Barra pagos/reserva/libre, monedas, calendario |
| Tasa | ¿Cómo viene el dólar? | Precio, rango, gráfica, distancia a la regla |
| Reglas | ¿Qué vigila el agente? | Seis reglas con interruptor |

## Tokens
**Color.** Hay pocos colores visibles a la vez:
- Morado `#5B2FE0`: encabezado y acción.
- Neutros: texto `#170B33`, secundario `#6E6887`, fondo `#FFFFFF` (`#F9F8FC` en escritorio), pistas `#F6F4FC` y `#EEE9FD`.
- Menta `#00E5A0`: solo lo positivo (cubierto, conectado, vigilando, aprobada). Para texto positivo, `#007A55`.
- Ámbar `#9C6200`: solo el icono de riesgo.
- Coral `#E8603C` y azul `#0099FF`: solo dentro de gráficas (pérdida y serie de venta).

**Tipografía.**
- Sofia Sans Extra Condensed 700: solo el saldo, el monto a convertir y "Aprobada".
- Inter: todo lo demás.

**Layout móvil (390 px).**
```
┌─ morado ─────────────────────┐
│ (o) Kairo     ● Conectado a Belo│
│ Saldo total                  │
│ $228.500.000                 │
│ ✓ Pagos cubiertos hasta el 30/12│  ← tocar abre Pagos
└──────────────────────────────┘
  Dólar ● Vigilando     ╱╲_╲●
  3.519,54
  1,44 % bajo el promedio        ← tocar abre Tasa
  ◔ Convertir $23.000.000 a dólares ›
    En espera
  ⚠ Nómina y prima del 30/12   ›
    Depende del cobro del 10/12
[ Hoy | Tasa | Pagos | Reglas ]
```
Hoja: Conviertes $23.000.000 / ≈ US$ 6.535 recibes, luego [Sube | Se queda | Baja] con el resultado (+$853.000), "Ver cómo cambia" plegado, la línea de riesgo, y el pie con la cotización, el reloj de 60 s, el deslizador y "Terminas en la app de Belo con tu código".

**Escritorio (1440 px).** Barra con logo, pestañas y "Conectado a Belo". A la izquierda, Hoy en 400 px. A la derecha, el mismo detalle en un panel blanco, con el contenido centrado a 520 px. Allí "Ver cómo cambia" arranca abierto porque sobra alto, pero no se agregaron paneles.

## Lo que quité y por qué (pregunta: "¿si lo quito, se entiende igual?")
| Quitado de Hoy | Por qué | Dónde quedó |
|---|---|---|
| Barra tricolor y su leyenda en el encabezado | "Pagos cubiertos hasta el 30/12" ya responde | Pagos |
| Carrusel de píldoras de monedas | Se cortaba y no responde la pregunta de Hoy | Pagos, sección Monedas |
| Avatar de la empresa | No ayuda a decidir nada | — |
| Tarjeta blanca superpuesta de la tasa | Era un fondo y una sombra más | La tasa queda sobre blanco, solo tipografía y sparkline |
| Barra de progreso hacia la regla | El anillo de la propuesta ya lo dice | Tasa ("faltan 19,96") |
| Bloque "Tu agente / Vigilando" y el pulso de 31 barras | Decoraba más de lo que informaba | Un punto menta "Vigilando" junto a "Dólar" |
| Filas "Aprobada: Herrajes" y "Entrada CDMX" | Hoy muestra solo lo que pide atención; máximo 2 filas | Pagos |
| Frase de pie "Nada se mueve sin ti" | Lo dice el pie de la hoja | Hoja |
| Fondos de colores en los iconos (lavanda, ámbar, menta, azul) | Cuatro fondos distintos a la vez | Iconos sin fondo; ámbar solo en el triángulo de riesgo |

| Quitado de la hoja | Por qué | Dónde quedó |
|---|---|---|
| Chip de estado "En espera: 1,44 % de tu 2 %" | Arriba solo van conviertes y recibes | La fila de Hoy dice "En espera" con el anillo |
| Frase del porqué | Texto de más en el primer vistazo | Implícita en la regla; Reglas |
| Gráfica de pago visible | Un número grande responde la pregunta | "Ver cómo cambia" (plegable) |
| Tres filas de costos y la vía por proveedor | Se resume en el escenario "Se queda" (−$539.000) | Costo y rendimiento dentro de "Ver cómo cambia" |
| Recuadro ámbar de riesgo de dos líneas | Pedido: una línea | "Si baja a 3.334 te aviso para volver a pesos." |
| Resumen de tres filas en el estado "Aprobada" | Ya se vio antes de deslizar | — |

Otros recortes:
- **Tasa:** quité las tres cifras en mosaicos y la banda de costo. Queda una sola línea de dato.
- **Reglas:** acorté los textos y quité los contadores.

## Corrección
Las etiquetas "ganas" y "pierdes" estaban invertidas: "ganas" había quedado en la zona vacía de la izquierda. Ahora "ganas" va dentro del triángulo verde, a la derecha del empate (3.520), y "pierdes" dentro del rojo, a la izquierda. Las dos quedan entre los puntos de los escenarios para que el cursor no las tape.

## Revisión con capturas
- **Ronda 1:**
  - El resultado del escenario salía pequeño por un conflicto de especificidad (`.resultado span` pisaba `.res`).
  - La línea de riesgo tenía espacios dobles.
  - En escritorio el panel quedaba vacío. Lo resolví abriendo la gráfica en vez de agregar paneles.
- **Ronda 2:**
  - Etiquetas corregidas.
  - Resultado en 40 px.
  - La pantalla Hoy cabe entera en 844 px sin desplazarse.

## Validador de paleta (sin cambios respecto de la ronda 2)
`#5B2FE0,#0099FF,#00B37E,#E8603C`, modo claro: pasa todas las pruebas. Avisa contraste bajo de #0099FF y #00B37E contra el fondo, y se compensa con etiquetas directas, leyenda y tabla.

## Datos
Mismos datos que la ronda 2 (total ≈ $228.500.000, brecha de 1,44 %, serie de la ronda 1). El conteo de las 31 revisiones ya no se muestra. Atajos de URL: ver la tabla de "App completa" al final.

## Agregar y editar reglas
**La pregunta:** ¿qué quiero que vigile el agente? En móvil va dentro de la misma hoja; en escritorio, dentro del panel de detalle.

1. **Tus reglas.** Cada fila es la regla como frase. Tocarla abre la edición, y el interruptor la pausa. Las reglas con prueba muestran "Se activó N veces en 30 días". Al final de la lista está "+ Agregar regla".
2. **Nueva regla.** Arriba, un campo para escribirla como uno la diría (Enter o la flecha para enviar). Debajo, "O elige un tipo": seis filas simples, sin tarjetas.
3. **"Así la entendí".**
   - El texto original se repite entre comillas y debajo va la frase que entendió el agente, con huecos editables (chips en morado claro).
   - Si un hueco es un número, se edita con − / +; si es una opción, con un selector segmentado.
   - Si el usuario elige un tipo, el rótulo dice "Así queda tu regla".
   - La interpretación es por expresiones regulares: "baja/sube de N", "N %", "promedio de N días", "en un día", "pierdo/caen", "reserva", "tercio/cuarto/mitad". Si no entiende, dice "No la entendí del todo. Elige un tipo:" y pasa el foco a los tipos.
4. **Vista previa.** Dice "Con los datos de los últimos 30 días se habría activado N veces" y lo calcula de verdad: cuenta los cruces, no los puntos. La mini gráfica marca cada activación con un punto menta y dibuja el umbral punteado. Las reglas que no se disparan (proteger, por partes, costo) dicen en cambio lo que permiten hoy.
5. **Guardar regla.** Vuelve a la lista con la regla arriba, activa y resaltada un momento, con el foco en ella y el aviso "Regla guardada". En edición aparece además "Eliminar regla", en gris y discreto.

**Accesibilidad:** cada hueco es un botón con `aria-expanded`; el paso a paso tiene botones de 44 px y un valor `aria-live`; la vista previa usa `aria-live`, y la gráfica lleva `aria-label` con las fechas de activación.

**Sin colores nuevos:** morado para los huecos y la acción, menta-gráfica para umbral y activaciones, ámbar solo en "No la entendí".

**Serie de 30 días:** la ronda 1 solo tenía 7 días, así que generé 37 días más con una semilla fija. Empalman con la serie existente en 3.546 (21/11, 2:00 p. m.). Incluyen una bajada a ≈ 3.418 el 9/11 y un pico de ≈ 3.642 el 17/11. Con las reglas actuales, comprar al 2 % bajo el promedio de 7 días se activa 1 vez y vender al 2 % sobre el promedio, 1 vez. El ejemplo "baja de 3.450" también da 1 vez, y "se mueve más de 1,5 % en un día", 2 veces.

**Revisión con capturas (2 rondas):**
- "Eliminar regla" aparecía en modo nueva: `.btn` pisaba `[hidden]`.
- Después de guardar, el foco saltaba al botón de cerrar.

Capturas: `reglas-movil.png` (lista, nueva, interpretada) y `reglas-escritorio.png`.

---

# App completa (ronda 3b)

Se mantuvieron sin cambios la estética, la hoja de aprobación y el flujo de reglas. Lo nuevo sigue la misma regla: cada pantalla responde una pregunta, morado para la acción, menta solo para lo positivo y ámbar solo para el riesgo.

**Integración.** El encabezado de Hoy ya no es un solo botón, porque adentro va el menú `···` (Actividad, Prueba histórica, Ajustes). El saldo sigue abriendo Pagos. En escritorio el mismo menú queda a la derecha de la barra. El menú funciona con flechas y Escape y, al cerrarse, devuelve el foco al botón.

| Hash | Pantalla o estado |
|---|---|
| `#inicio`, `#inicio-2`, `#inicio-3` | Bienvenida, en cada paso |
| `#desconectado` | Belo desconectado |
| `#propuesta`, `#grafica` | Propuesta de compra (ya existía) |
| `#esperando`, `#aprobada`, `#vencida`, `#fallida`, `#fallida-saldo` | Estados después de deslizar |
| `#vender`, `#vender-esperando`, `#vender-aprobada` | Propuesta de volver a pesos |
| `#tasa`, `#tasa-24`, `#tasa-30` | Tasa con su rango |
| `#pagos`, `#pagos-riesgo`, `#aprobada-pagos` | Pagos (normal, con un pago en riesgo, después de convertir) |
| `#nuevo-pago`, `#nuevo-pago-ejemplo`, `#nueva-entrada`, `#editar-pago` | Formulario |
| `#reglas`, `#nueva-regla`, `#nueva-regla-texto` | Reglas (ya existía) |
| `#actividad`, `#prueba`, `#ajustes`, `#menu` | Pantallas del menú |

## Bienvenida — ¿qué necesito para empezar?
Son tres pasos en una lista, y solo el paso activo está abierto: **Conecta Belo** (al tocar el botón, muestra la empresa y los tres saldos leídos), **Registra tus pagos** (propone la nómina cada 15 y 30, con monto editable y un interruptor) y **Elige tus reglas** (las seis, prendidas). "Listo" lleva a Hoy. Quité la barra de progreso porque los números de los pasos ya la reemplazan. En escritorio es una tarjeta centrada.

## Pagos — ¿llego cubierto?
- El título es la respuesta ("Pagos cubiertos hasta el 30/12" o "Revisa el pago del D/M") y debajo va el conteo ("1 depende de una entrada").
- Hay una barra por moneda: en pesos, pagos de 30 días / reserva / libre; en dólares, pagos / libre. Pesos mexicanos, sin pagos, queda en una sola línea.
- La lista de pagos y entradas es cronológica. Cada fila tiene su estado: **Cubierto** (menta), **Depende del cobro del D/M** (ámbar) o **En riesgo: faltan $X** (ámbar con triángulo). Los pagos recurrentes llevan un ícono ↻, sin texto.
- El cálculo es real y se hace en la página. Recorre los pagos y las entradas en orden y lleva dos saldos: el confirmado y el que cuenta las entradas esperadas. Si el confirmado alcanza, el pago está cubierto; si solo alcanza el otro, el pago depende de la última entrada; si no alcanza ninguno, está en riesgo. Libre = saldo en pesos − pagos en pesos hasta el 28/12 − reserva.
- **Formulario** (nuevo o editar): nombre, monto con moneda (COP/USD/MXN), fecha, se repite (no / cada quincena / cada mes). Mientras escribes, el pie recalcula "Libre para trabajar" (nuevo valor y "antes …") y el estado del pago ("Queda cubierto" o "En riesgo: faltan US$ 10.720"). En una entrada dice qué pago rescata, o "Lo libre cambia cuando la plata llegue a Belo". Al editar aparece "Eliminar". El 30/12 se edita como excepción de la serie de nómina (la prima).

## Tasa — ¿cómo viene el dólar?
- Rango de 24 h, 7 días o 30 días.
- Volvió la **banda entre compra y venta**, en morado al 9 %, porque el cliente la pidió como "el costo". La leyenda la nombra "Costo" y el tooltip da su porcentaje.
- El promedio de 7 días ahora es móvil (calculado punto a punto), y la regla es ese promedio × 0,98.
- Los puntos menta marcan las activaciones de la regla en 30 días (8/11, compra; 16/11, venta).
- **Si vendes hoy:** vía proveedor 3.437,11 (con "Mejor") frente a directo a tu banco 3.406,82, y una línea con la diferencia ($30,29 por dólar, ≈ $378.000 con tus US$ 12.480). El retiro se hace en Belo.

## Después de deslizar — ¿qué pasó con mi conversión?
Todos los estados viven en una sola vista, que se dibuja según la fase:
- **Esperando tu código en Belo:** anillo con los segundos que dura el precio, el resumen, "Abrir Belo" y "Cancelar". Al llegar a 0 pasa solo a **Vencida**.
- **Listo, convertiste:** el chulo y el título en Sofia (el lugar que tenía "Aprobada"), el resumen y cuándo avisa para volver a pesos.
- **Vencida / No se pudo:** ícono neutro, sin ámbar (no es un riesgo, es un hecho), y tres datos fijos: *Qué pasó · ¿Se movió plata? (No) · Qué hacer o Precio nuevo*. Una sola acción principal.
- Después de convertir, la app actualiza los saldos y agrega a Pagos un "Volver a pesos" planeado para el 26/12. Ahora la nómina del 30/12 dice "Depende de volver a pesos el 26/12", que es la verdad.

## Volver a pesos — ¿vendo ya los dólares?
Es la misma hoja que la compra: Vendes US$ 6.535, ≈ $23.272.000 recibes, **+$272.000 frente a $23.000.000**, la fecha límite (antes del 26/12, para la nómina) y una línea de riesgo ("Si esperas y vuelve a 3.437, quedas en −$539.000"). El pie trae la cotización y "Desliza para vender". La pantalla simula un día cercano (22/12) con venta en 3.561,20.

## Actividad — ¿qué pasó?
Una línea por evento, agrupada por día: el título con su ícono (conversión, aviso, entrada detectada, cuenta) y, debajo, la hora con el detalle. A la derecha va el monto o el resultado, y solo los resultados positivos van en menta. Las conversiones del 8/11 y del 17/11 coinciden con las activaciones de la gráfica de 30 días.

## Prueba histórica — ¿me habrían servido mis reglas?
El resultado neto va grande (+$344.000), con el conteo debajo (4 conversiones · 3 ganaron · 1 perdió). La gráfica muestra el año con compras (aro morado) y ventas (menta si ganó, coral si perdió), y cada tramo comprado va resaltado. Tiene tooltip con cruz y tabla de conversiones, que en escritorio arranca abierta. La simulación se corre en la página: compra al 2 % bajo el promedio de 7 días, vende al 2 % sobre el promedio, sale si cae 3 % o a los 30 días, cada vez con $23.000.000, 2,4 % de ida y vuelta y el rendimiento perdido (4,23 % al año). La nota aclara que la TRM es una **serie de ejemplo** y que no son datos de Belo.

## Ajustes
Cuenta Belo (Desconectar o Conectar), cada cuánto revisa el agente (10 min / 20 min / 1 hora), avisos en el celular y por correo, reserva mínima con − / + (mueve la regla "proteger" y lo libre en vivo) y moneda de reporte (cambia el saldo de Hoy).

## Desconectado — ¿qué pasa si Belo no responde?
Hoy cambia el encabezado: "Belo está desconectado", "No veo tu saldo ni el dólar. El agente está en pausa." y el botón blanco "Volver a conectar". Se ocultan el dólar y la propuesta, y no se muestra ningún número viejo como si fuera actual. El indicador pasa a "Belo desconectado" con un punto hueco. Pagos muestra la lista sin estados ("Conecta Belo para ver tu cobertura"). En escritorio, el panel dice "El agente está en pausa".

## Datos inventados en esta ronda
Las entradas detectadas (Muebles Andinos $8.400.000, distribuidor CDMX US$ 3.000) y las conversiones del 8/11 y del 17/11 (US$ 4.300, +$442.000, con precios tomados de la serie de 30 días). También el precio renovado (3.522,08), la venta simulada del 22/12 (3.561,20), la fecha de conexión (1/11), el "Volver a pesos" planeado ($22.461.000, a la venta de hoy) y la serie anual de TRM (generada con semilla fija).

## Revisión con capturas
- **Ronda 1:**
  - En el formulario, "Libre para trabajar" se partía en dos líneas; ahora el valor nuevo va arriba y "antes …" debajo.
  - En la hoja de volver a pesos, "−$539.000" se cortaba en el signo.
  - La frase junto al +$272.000 ocupaba tres líneas.
  - Los eventos de Actividad ocupaban dos líneas; ahora el título va en una y el detalle pasa a la hora.
  - El foco programático dibujaba un borde alrededor del título de la bienvenida.
  - "Este pago queda: en riesgo:" tenía dos puntos dobles.
- **Ronda 2:** revisé todo en 390 × 844 y en 1440. Probé por script estos flujos: agregar, editar y eliminar un pago; agregar una entrada; deslizar → esperando → listo; cambiar la reserva; desconectar y reconectar; el menú con teclado. No hay errores de consola en ninguno de los 30 hashes, ni en móvil ni en escritorio.

Capturas: `movil.png`, `escritorio.png` (Hoy con el menú), `movil-bienvenida.png`, `movil-pagos.png`, `movil-tasa.png`, `movil-estados.png`, `movil-vender.png`, `movil-menu.png`, `escritorio-pagos.png` y `escritorio-prueba.png`.
