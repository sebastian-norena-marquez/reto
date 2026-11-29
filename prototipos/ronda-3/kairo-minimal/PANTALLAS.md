# Kairo: pantallas para desarrollo (React + backend Python)

El prototipo de referencia es `index.html`, en esta carpeta. Cada pantalla y cada estado se abre directo con su hash (`index.html#pagos`). La estética y los tokens están en `DISENO.md`.

## Principios que el código debe respetar
- **El dinero no se reparte.** La plata vive en Belo y Kairo la lee. Pagos (lo que se debe) y Reglas (el criterio para lo que sobra) son cosas separadas.
- **Libre para trabajar = saldo en pesos − pagos en pesos de los próximos 30 días − reserva** (hoy, $184.600.000 − $98.550.000 − $17.000.000 = $69.050.000).
- **Nunca ejecuta solo.** El agente propone, el usuario desliza y confirma en la app de Belo con su código. Kairo tampoco paga: deja la plata en la moneda correcta, y el pago se hace desde Belo (Belo no permite pagar a bancos colombianos desde la API).
- **Montos como cadenas decimales** de punta a punta (`"23000000.00"`). Nada de floats.
- **Si Belo no responde, no hay números inventados.** Se muestra el estado desconectado.

**Fuentes de datos:**
- **Belo** (API): saldos por moneda, historial de transacciones, cotización (preview de swap, vence en ~60 s) y confirmación del swap (`pending` / `awaiting_approval` → `success` / `failed`).
- **Base propia:** pagos, entradas, reglas, historial de tasas (lo guarda el agente en cada revisión), propuestas, conversiones y eventos.
- **Pública:** TRM histórica (Banco de la República), solo para la prueba histórica.

---

## 1. Bienvenida — `#inicio`, `#inicio-2`, `#inicio-3`
**Pregunta:** ¿qué necesito para empezar?

**Muestra:** tres pasos, con solo el activo abierto.
1. **Conecta Belo** → nombre de la empresa y saldos leídos (Belo: saldos).
2. **Registra tus pagos** → propone la nómina cada 15 y 30 con su monto. Se detecta en el historial de Belo como salidas recurrentes de monto parecido (Belo: historial). El monto es editable y la nómina se puede quitar.
3. **Elige tus reglas** → las seis recomendadas, con interruptor (plantillas de reglas en la base propia).

**Acciones:** Conectar Belo (OAuth o código de Belo), Siguiente, editar el monto, prender o apagar cada regla, Listo → Hoy.

**Estados:**
- *Cargando:* el botón dice "Conectando…".
- *Error al conectar:* mensaje en línea con "Intentar de nuevo"; no se avanza.
- *Sin nómina detectada:* el paso 2 queda con "Agregar pago".

**Backend:** `POST /conexion/belo`, `GET /sugerencias/pagos`, `POST /pagos` (lote), `PUT /reglas` (lote), `POST /onboarding/completar`.

## 2. Hoy — `#` (sin hash)
**Pregunta:** ¿estoy cubierto y hay algo que mover?

**Muestra:**
- Saldo total en la moneda de reporte (Belo: saldos × cotización).
- "Pagos cubiertos hasta el D/M" o "Revisa el pago del D/M" (cálculo de cobertura).
- El dólar con su distancia al promedio de 7 días y una sparkline (historial de tasas).
- Hasta 2 filas: la propuesta activa (y su fase) y el primer pago que no está cubierto.

**Acciones:** el saldo → Pagos; el dólar → Tasa; la propuesta → hoja de propuesta o estado; el pago → Pagos; `···` → menú.

**Estados:**
- *Sin propuesta:* solo la fila del pago, o ninguna fila.
- *Todo cubierto:* sin fila de pago.
- *Cargando:* esqueleto del encabezado.
- *Desconectado:* ver §11.

**Backend:** `GET /resumen` → `{saldo_total, moneda_reporte, cobertura:{estado, fecha}, tasa:{compra, prom7, brecha_pct, serie_24h}, propuesta_activa, primer_aviso}`.

## 3. Pagos — `#pagos`, `#pagos-riesgo`, `#aprobada-pagos`
**Pregunta:** ¿llego cubierto?

**Muestra:**
- Título con la respuesta y el conteo ("1 depende de una entrada").
- Una barra por moneda: pagos de 30 días / reserva / libre en pesos; pagos / libre en dólares (Belo: saldos + pagos propios).
- La lista cronológica de pagos, entradas y "volver a pesos" planeados, con su estado: **Cubierto**, **Depende del cobro del D/M**, **En riesgo: faltan $X**, Entrada esperada o Planeado.

**Algoritmo de cobertura (en el backend, el mismo que el prototipo):**
1. Ordena las ocurrencias por fecha: el mismo día van primero los pagos, luego las conversiones planeadas y al final las entradas.
2. Por moneda lleva dos saldos: el confirmado (solo el saldo de Belo) y el esperado (más las entradas esperadas y los "volver a pesos" planeados).
3. En cada pago: si el confirmado alcanza, está cubierto; si solo alcanza el esperado, depende de la última entrada de esa moneda; si no alcanza ninguno, está en riesgo, con el faltante.
4. Las recurrencias (cada quincena = 15 y 30, o el último día si el mes es corto; cada mes = mismo día) se expanden hasta el horizonte, que es fin de mes o la fecha más lejana registrada. Una ocurrencia puede tener una excepción de monto o nombre (la prima del 30/12).

**Acciones:** tocar una fila → editar; Agregar pago; Agregar entrada esperada.

**Estados:**
- *Vacío:* "Aún no tienes pagos" con los dos botones.
- *Cargando:* esqueleto de barras.
- *Error:* "No pude leer tus saldos" con Reintentar; la lista se muestra sin estados.
- *Desconectado:* lista sin estados y el título "Conecta Belo para ver tu cobertura".

**Backend:** `GET /cobertura?hasta=` → `{monedas:[{moneda, saldo, pagos_30d, reserva, libre}], ocurrencias:[{pago_id|entrada_id, fecha, nombre, monto, moneda, estado, detalle}], libre}`.

## 4. Agregar o editar pago / entrada — `#nuevo-pago`, `#nuevo-pago-ejemplo`, `#nueva-entrada`, `#editar-pago`
**Pregunta:** ¿cómo queda mi cobertura si registro esto?

**Campos:** nombre, monto, moneda (COP/USD/MXN), fecha, se repite (no / cada quincena / cada mes).

**Muestra en vivo:**
- "Libre para trabajar" (el nuevo valor y "antes …").
- En un pago, su estado ("Queda cubierto" / "En riesgo: faltan …").
- En una entrada, qué pago rescata, o "Lo libre cambia cuando la plata llegue a Belo".

**Acciones:** Guardar (vuelve a Pagos con un aviso que trae el nuevo libre) y Eliminar (solo al editar). Al editar una ocurrencia con excepción, se cambia solo esa ocurrencia.

**Estados:**
- *Validación:* falta nombre, monto o fecha → mensaje en línea y foco en el campo.
- *Guardando:* botón deshabilitado.
- *Error al guardar:* mensaje y los datos se conservan.

**Backend:** `POST /cobertura/simular` (borrador → `{libre, estado}`, con debounce de 300 ms), `POST/PUT/DELETE /pagos/{id}`, `POST/PUT/DELETE /entradas/{id}`, `PUT /pagos/{id}/excepciones/{fecha}`.

## 5. Tasa — `#tasa`, `#tasa-24`, `#tasa-30`
**Pregunta:** ¿cómo viene el dólar?

**Muestra:**
- Compra de hoy y promedio de 7 días.
- Rango 24 h / 7 días / 30 días.
- Gráfica con compra, venta, la banda entre ambas (el costo), el promedio móvil de 7 días, la línea de la regla (promedio × 0,98) y puntos donde una regla se activó (historial de tasas propio + reglas).
- "Tu regla compra en 3.499,58, faltan 19,96".
- Tabla accesible.
- **Si vendes hoy:** vía proveedor frente a directo a banco (Belo: cotización de cada vía), con la mejor marcada y la diferencia con tus dólares.

**Acciones:** cambiar el rango, explorar la gráfica (puntero o flechas), abrir la tabla.

**Estados:**
- *Cargando:* esqueleto de la gráfica.
- *Historial corto* (cuenta nueva): "Llevo N días guardando la tasa"; se oculta el promedio si hay menos de 7 días.
- *Desconectado:* gráfica hasta el último dato, con el aviso "datos hasta las HH:MM".

**Backend:** `GET /tasas?rango=24h|7d|30d` → `[{ts, compra, venta_proveedor, venta_banco}]`, `GET /tasas/activaciones?rango=`, `GET /tasas/vias-venta`.

## 6. Propuesta de compra — `#propuesta`, `#grafica`
**Pregunta:** ¿apruebo esta conversión?

**Muestra:**
- Conviertes / recibes.
- Resultado por escenario (sube, se queda, baja) y la gráfica "Ver cómo cambia".
- Costo de ida y vuelta y rendimiento que se deja de ganar.
- Una línea de riesgo.
- Cotización con un reloj de 60 s y el deslizador.

**Datos:** propuesta (base propia: monto = libre / 3, según la regla "por partes") y cotización (Belo: preview de swap; se renueva al vencer).

**Acciones:** cambiar el escenario, deslizar para aprobar (con teclado, Enter en la perilla) y cerrar.

**Estados:**
- *Cotización renovándose:* destello en el precio.
- *Propuesta ya no válida* (el libre cambió): se recalcula o se retira con un aviso.

**Backend:** `GET /propuestas/activa`, `POST /propuestas/{id}/cotizar` → `{quote_id, tasa, recibe, vence_en}`, `POST /propuestas/{id}/aprobar {quote_id}` → crea la conversión y llama a Belo confirm (queda en `awaiting_approval`).

## 7. Estados después de deslizar — `#esperando`, `#aprobada`, `#vencida`, `#fallida`, `#fallida-saldo` (y `#vender-esperando`, `#vender-aprobada`)
**Pregunta:** ¿qué pasó con mi conversión?

- **Esperando tu código en Belo:** anillo con los segundos que quedan del precio, el resumen, "Abrir Belo" (deep link) y "Cancelar". El cliente consulta `GET /conversiones/{id}` cada 2–3 s, o recibe los cambios por SSE.
- **Listo, convertiste:** el resumen y cuándo avisará para volver a pesos. La app recarga los saldos y crea en Pagos el "volver a pesos" planeado (antes del pago que lo necesita).
- **La cotización venció:** Qué pasó / ¿Se movió plata? No / Precio nuevo → "Actualizar precio" (cotiza otra vez y vuelve a la propuesta).
- **No se pudo** (Belo no respondió / saldo insuficiente): Qué pasó / ¿Se movió plata? No / Qué hacer → "Intentar de nuevo" o "Revisar pagos".

**Regla:** ante una respuesta dudosa (timeout), el backend consulta la transacción en Belo antes de decir "no se movió plata". Un confirm repetido no duplica la operación, pero devuelve la respuesta original, así que la verdad siempre se lee de la transacción.

**Backend:** `GET /conversiones/{id}` → `{fase: esperando|lista|vencida|fallida, motivo, belo_tx_id, tasa, monto_origen, monto_destino}`, `POST /conversiones/{id}/cancelar`.

## 8. Propuesta de volver a pesos — `#vender`
**Pregunta:** ¿vendo ya los dólares?

**Muestra:**
- Vendes US$ X, ≈ $Y recibes.
- Resultado frente a lo que costaron (conversión de compra: monto de origen).
- Fecha límite (el pago que lo necesita menos 4 días hábiles).
- Riesgo de esperar.
- Cotización y deslizador.

**Datos:** conversión de compra (base propia), cotización de venta (Belo) y pago objetivo (base propia).

**Acciones y estados:** los mismos de §6 y §7.

**Backend:** el mismo flujo de propuesta con `tipo: "venta"` y `conversion_origen_id`.

## 9. Actividad — `#actividad`
**Pregunta:** ¿qué pasó?

**Muestra:** eventos agrupados por día, una línea cada uno, con hora y detalle, y el monto o resultado a la derecha. Hay cuatro tipos: conversión, aviso del agente, entrada o salida detectada en Belo, y cuenta.

**Datos:** tabla de eventos (base propia). Las entradas detectadas salen de cruzar el historial de Belo con las entradas esperadas (si coinciden, la entrada esperada se marca como recibida).

**Estados:**
- *Vacío:* "Aquí verás lo que haga el agente".
- *Cargando:* esqueleto.
- *Paginación:* "Ver más" al final.

**Backend:** `GET /eventos?antes=&limite=30`.

## 10. Prueba histórica — `#prueba`
**Pregunta:** ¿me habrían servido mis reglas el último año?

**Muestra:**
- Resultado neto después de costos y el conteo (conversiones, cuántas ganaron, cuántas perdieron).
- Gráfica anual de la TRM con las compras y las ventas (ganó o perdió).
- Tabla de conversiones y una nota sobre la fuente.

**Datos:** TRM histórica pública + reglas activas. El backtest corre en el backend, con los mismos parámetros que el agente: monto por conversión = un tercio del libre, 2,4 % de ida y vuelta (o el costo medido) y rendimiento perdido. El prototipo usa una serie sintética con semilla fija.

**Estados:**
- *Calculando:* esqueleto con "Probando tus reglas…".
- *Sin conversiones:* "Con estas reglas no habría convertido nada en el año".
- *Error de fuente:* "No pude traer la TRM".

**Backend:** `POST /backtest {reglas, desde, hasta}` → `{neto, conversiones:[{fecha_compra, tasa_compra, fecha_venta, tasa_venta, resultado, motivo_salida}], serie:[{fecha, trm}]}`. Se cachea por versión de reglas.

## 11. Desconectado — `#desconectado`
**Pregunta:** ¿qué pasa si Belo no está?

**Muestra:**
- En Hoy, "Belo está desconectado", "El agente está en pausa" y "Volver a conectar". Se ocultan el dólar y la propuesta.
- En Pagos, la lista sin estados. En Tasa, el último dato con su hora. En escritorio, el panel dice "El agente está en pausa".

**Disparadores:** token revocado o vencido, o N fallas seguidas de la API de Belo. El agente deja de proponer y crea un evento.

**Acción:** reconectar (el mismo flujo del paso 1 de la bienvenida).

**Backend:** `GET /conexion` → `{estado: conectada|desconectada|error, desde, ultimo_dato}`.

## 12. Ajustes — `#ajustes`
**Pregunta:** ¿cómo quiero que trabaje el agente?

**Muestra y acciones:**
- Cuenta Belo (empresa, desde cuándo) con Desconectar.
- Cada cuánto revisa el agente (10 / 20 / 60 min).
- Avisos push y por correo.
- Reserva mínima (− / +, mueve la regla "proteger" y recalcula lo libre).
- Moneda de reporte (pesos / dólares).

**Estados:**
- *Guardando:* aviso breve.
- *Error:* el control vuelve a su valor anterior, con un aviso.

**Backend:** `GET/PUT /ajustes`, `DELETE /conexion/belo`.

## 13. Reglas — `#reglas`, `#nueva-regla`, `#nueva-regla-texto`
Ya documentado en `DISENO.md` ("Agregar y editar reglas"). En el backend: `GET/POST/PUT/DELETE /reglas`, `POST /reglas/interpretar {texto}` → `{tipo, parametros}` y `POST /reglas/previa {regla}` → `{activaciones_30d:[ts], linea:[...]}`.

## Menú `···` — `#menu`
Da acceso a Actividad, Prueba histórica y Ajustes. Es un `role="menu"` con flechas y Escape, y al cerrarse devuelve el foco al botón.

---

## Modelo de datos mínimo

Los montos van en `Decimal` (cadena en JSON), las fechas en ISO 8601 y la zona horaria es America/Bogotá.

**Empresa**: `id`, `nombre`, `belo_cuenta_id`, `conexion_estado` (conectada | desconectada | error), `conectada_desde`, `moneda_reporte` (COP | USD), `frecuencia_revision_min` (10 | 20 | 60), `avisos_push` (bool), `avisos_correo` (bool), `reserva_minima`.

**Pago**: `id`, `empresa_id`, `nombre`, `monto`, `moneda` (COP | USD | MXN), `fecha` (primera ocurrencia), `repite` (no | quincena | mes), `excepciones` (lista de `{fecha, nombre?, monto?}`), `origen` (manual | sugerido_historial), `activo`, `creado`, `actualizado`.

**Entrada**: `id`, `empresa_id`, `nombre` (de quién), `monto`, `moneda`, `fecha`, `repite`, `estado` (esperada | recibida | vencida), `belo_tx_id` (cuando se detecta), `creado`.

**Regla**: `id`, `empresa_id`, `tipo` (proteger | promedio | nivel | movimiento | perdida | partes | costo), `parametros` (JSON: `pct`, `dir`, `dias`, `nivel`, `reserva`, `frac`…), `texto_original` (lo que escribió el usuario), `activa`, `orden`, `creado`.

**Cotizacion** (historial propio de tasas): `id`, `ts`, `par` (USDT/COP…), `compra`, `venta_proveedor`, `venta_banco`, `fuente` (belo). Índice por (`par`, `ts`).

**Propuesta**: `id`, `empresa_id`, `tipo` (compra | venta), `monto_origen`, `moneda_origen`, `moneda_destino`, `regla_ids` (las que la activaron), `motivo` (frase corta), `escenarios` (JSON), `fecha_limite` (en ventas), `pago_objetivo_id`, `conversion_origen_id` (en ventas), `estado` (activa | aprobada | descartada | expirada), `creada`.

**Conversion**: `id`, `propuesta_id`, `quote_id`, `tasa`, `monto_origen`, `monto_destino`, `belo_tx_id`, `fase` (esperando | lista | vencida | fallida | cancelada), `motivo_falla` (sin_respuesta | saldo_insuficiente | cotizacion_vencida | …), `resultado_cop` (al cerrar el ciclo compra→venta), `creada`, `confirmada`.

**Evento**: `id`, `empresa_id`, `ts`, `tipo` (conversion | aviso | entrada_detectada | salida_detectada | cuenta), `titulo`, `detalle`, `monto`, `moneda`, `ref_tipo` y `ref_id` (propuesta, conversión, entrada…).

**Relaciones:**
- Propuesta 1—N Conversion (una por cada intento o recotización).
- Conversion de venta → `conversion_origen_id` (la compra que cierra).
- Entrada → `belo_tx_id` cuando llega.
- Evento → cualquier entidad, por `ref_tipo`/`ref_id`.
