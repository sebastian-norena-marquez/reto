# Arquitectura

Kairo: tesorería multimoneda para empresas, conectada a una cuenta Belo. Un agente vigila la tasa
de cambio, la compara con las reglas del dueño y el calendario de pagos, y **propone** conversiones.
Nada se ejecuta sin que el usuario apruebe y confirme en la app de Belo.

```
frontend/   React 19 + Vite + TypeScript         la app (móvil primero)
backend/    Python 3.13 + uv + FastAPI           arquitectura limpia
prototipos/ diseño aprobado (ronda-3/kairo-minimal) y brief
docs/       este documento
```

## Modelo

- **Pago**: lo que la empresa debe. Nombre, monto, moneda, fecha, repetición (`no`, `quincenal`, `mensual`).
- **Entrada**: plata que se espera recibir. Nombre, monto, moneda, fecha.
- **Regla**: criterio para la plata que sobra. Tipo + parámetros + activa. Tipos:
  - `comprar_bajo_promedio` (pct, dias) · `vender_sobre_promedio` (pct, dias)
  - `umbral` (direccion: baja|sube, tasa, accion: avisar|proponer)
  - `movimiento_diario` (pct) · `perdida_maxima` (pct)
  - `proteger_pagos` (dias, reserva) · `por_partes` (fraccion) · `ganancia_sobre_costo`
- **Cotización**: tasa de compra y de venta USDT/COP en un instante (el historial lo armamos nosotros
  cotizando a Belo cada N minutos; una cotización no mueve plata).
- **Propuesta**: lo que el agente sugiere. Operación (`comprar_usd` | `vender_usd`), monto, motivo
  (reglas que la dispararon), escenarios, estado:
  `en_espera → lista → cotizada → esperando_codigo → completada | fallida | vencida | descartada`.
- **Conversión**: una propuesta ejecutada en Belo (id de transacción, precio, montos).
- **Evento**: lo que pasó, para Actividad (entrada detectada, propuesta, conversión, aviso).

Cálculo central (dominio):

```
excedente = saldo_pesos − pagos_en_pesos(próximos N días) − reserva
cobertura(moneda) = saldo(moneda) + entradas_esperadas(moneda) − pagos(moneda), por fecha
```

**Montos**: `Decimal` en Python, cadenas decimales en JSON (`"184600000"`, `"3519.54"`). Nunca `float`.

## Backend — capas

```
backend/src/kairo/
  domain/          entidades y reglas puras (sin dependencias externas)
  application/     casos de uso + puertos (interfaces que la infraestructura implementa)
  infrastructure/  adaptadores: Belo (MCP y simulado), persistencia SQLite, reloj
  interfaces/      API HTTP (FastAPI) y la tarea periódica que vigila la tasa
```

La dependencia apunta hacia adentro: `interfaces → application → domain`; `infrastructure`
implementa los puertos de `application`. El dominio no conoce FastAPI, SQLite ni Belo.

Puertos principales: `CuentaBelo` (saldos, movimientos), `Cotizador` (cotizar compra/venta),
`EjecutorCambios` (preparar y consultar el cambio en Belo), repositorios (pagos, entradas, reglas,
cotizaciones, propuestas, eventos, ajustes), `Reloj`, `InterpreteReglas` (texto → regla).

Adaptadores de Belo:
- `BeloSimulado`: datos del brief, para desarrollo, pruebas y demo sin plata.
- `BeloMcp`: cliente MCP (streamable HTTP + OAuth) contra `https://b2b.belo.app/mcp`. Regla de
  oro del servidor: todo movimiento es cotizar → confirmar, y la confirmación queda esperando el
  código del usuario en la app de Belo.

Se elige con `KAIRO_BELO=simulado|mcp`.

## API (JSON, prefijo `/api`)

| Método | Ruta | Para qué |
|---|---|---|
| GET | `/conexion` | estado de la conexión con Belo, `ultimo_dato` (última cotización leída con éxito) y `conectada_desde` (primera conexión exitosa, persistida; `null` si está desconectada; en simulado, 1/11/2026) |
| POST | `/conexion/iniciar` | `{url_autorizacion}` de Belo (OAuth con PKCE); el frontend redirige ahí |
| GET | `/conexion/callback?code=&state=` | completa la autorización y redirige al frontend con `?conectado=1` o `?error=` |
| POST | `/conexion/desconectar` | borra los tokens; devuelve el estado de la conexión |
| GET | `/hoy` | saldo total, estado de cobertura, tasa actual, propuestas/avisos activos y `serie_7d` (≤ 1 punto por hora, `{instante, compra}`) |
| GET | `/saldos` | saldo y rendimiento por moneda |
| GET | `/tasa?rango=24h\|7d\|30d` | serie de cotizaciones, promedio, pico, regla activa, vías de venta; `promedio_movil`, `umbral_compra_movil` y `umbral_venta_movil` punto a punto (`{instante, valor}`, alineados con `serie`; `null` si no hay regla de ese lado) |
| GET/POST | `/pagos` · PUT/DELETE `/pagos/{id}` | pagos |
| GET | `/pagos/sugeridos` | pagos recurrentes detectados en los movimientos de Belo: `[{nombre, monto, moneda, repeticion, fecha_proxima, origen: "movimientos_belo", confianza: alta\|media, veces}]`; vacía si no hay o Belo no responde |
| GET/POST | `/entradas` · PUT/DELETE `/entradas/{id}` | entradas esperadas |
| GET | `/cobertura` | cobertura por moneda y excedente; por línea `estado`, `depende_de`, `se_repite`, `faltante`; global `cubierto_hasta` |
| POST | `/cobertura/simular` | borrador de pago o entrada (`{tipo, id?, nombre, monto, moneda, fecha, repeticion?, dias?}`) → `{libre, libre_antes, estado, depende_de, faltante, rescata, cobertura}`; no guarda |
| GET/POST | `/reglas` · PUT/DELETE `/reglas/{id}` | reglas |
| POST | `/reglas/interpretar` | `{texto}` → regla propuesta (o tipos sugeridos si no entiende) |
| POST | `/reglas/vista-previa` | regla → veces que se habría activado en 30 días y cuándo, la `serie` evaluada (≤ 1 punto por hora) y la `linea_umbral` en cada punto |
| GET | `/propuestas` · GET `/propuestas/{id}` | propuestas con escenarios; `detalle` (texto para la persona) y `motivo_falla: saldo\|belo\|vencida\|rechazada\|null` (solo en `fallida`) |
| POST | `/propuestas/{id}/cotizar` | pide cotización vigente a Belo (vence ~60 s) |
| POST | `/propuestas/{id}/aprobar` | confirma la cotización; queda esperando el código en Belo |
| POST | `/propuestas/{id}/descartar` | descarta |
| GET | `/actividad` | eventos recientes |
| GET | `/conversiones` · GET `/conversiones/{id_transaccion}` | conversiones hechas en Belo (más reciente primero) con el resultado de cada ciclo compra → venta |
| GET | `/prueba-historica` | resultado de las reglas activas sobre el último año (TRM pública) y `serie: [{fecha, trm}]`, la TRM diaria usada |
| GET/PUT | `/ajustes` | frecuencia de revisión, reserva, `avisos_push`, `avisos_correo`, `moneda_reporte` (COP\|USD); `avisos` se deriva (push o correo) y al escribirlo prende/apaga los dos |
| GET | `/propuestas/{id}/explicacion` | `{texto, fuente}`: por qué se propone, en 1–2 frases (IA o plantilla) |
| GET | `/ia` | `{proveedor, conectado, modelo, disponible_local}` |
| PUT | `/ia` | `{proveedor: ninguna\|claude_local\|claude_api, api_key?}`; la key se valida, se guarda cifrada y nunca se devuelve |
| DELETE | `/ia` | vuelve a `ninguna` y borra la key |
| POST | `/ia/preguntar` | `{pregunta, historial?: [{rol: usuario\|kairo, texto}]}` → `{respuesta, herramientas_usadas, proveedor}` |
| GET | `/mcp/conexion` | URL del MCP HTTP, herramientas y JSON de configuración (stdio y HTTP); `token: null` |
| POST | `/mcp/token` | genera un token nuevo para el MCP HTTP y lo devuelve esa única vez |

Parámetros extra: `/propuestas?abiertas=true`, `/cobertura?dias=45` (por defecto). Las respuestas
incluyen además `acciones` (lo que el usuario puede hacer en ese estado), `cotizacion.segundos_restantes`,
`veces_30d` en reglas y `permite_hoy`. Los decimales salen sin ceros sobrantes (`"3450"`).

Transiciones adicionales de la propuesta: `en_espera → cotizada` (aprobar antes de que la regla
cruce, por decisión del usuario) y `cotizada → lista` cuando vence la cotización. Las señales se
evalúan sobre la tasa de compra.

`POST /reglas/interpretar` agrega `fuente: "ia" | "patrones"`.

**Cobertura con estados** (dominio, `cobertura_por_moneda`). Por moneda se llevan dos saldos: el
confirmado (solo el de Belo) y el esperado (más entradas y volver a pesos planeados). El mismo día van
primero los pagos, luego lo planeado y al final las entradas. Cada pago queda `cubierto` (alcanza el
confirmado), `depende` (solo alcanza el esperado; `depende_de` = la última plata esperada: «cobro del
10/12» o «volver a pesos el 26/12») o `en_riesgo` (con `faltante`, tope el monto del pago). Las líneas
de entrada y de volver a pesos traen `estado: null`. `cubierto` (booleano) sigue siendo «alcanza el
esperado». `cubierto_hasta` = fecha del último pago **no recurrente** cubierto (o que depende) antes del
primero en riesgo; si solo hay recurrentes, el último cubierto; sin pagos cubiertos, `null`. Las mismas
claves vienen en `/hoy.cobertura` y `estado`/`depende_de` en `/pagos[].proximas`.

**Volver a pesos.** Al completarse una compra (`CasosPropuestas.planear_vuelta`) se crea una propuesta
`vender_usd` en `en_espera` con los dólares comprados y `fecha_limite` = 4 días antes del pago que la
necesita (`pago_objetivo`: el primer pago en pesos que el saldo de Belo ya no cubre; si todos alcanzan,
el primero después de los días protegidos; sin pagos, el fin de esos días; nunca antes de hoy),
`conversion_origen_id` y `costo_original_pesos`. Mientras está abierta, la cobertura la muestra como
línea `tipo: "volver_a_pesos"` (entran pesos estimados en COP, salen los dólares en USD) y
`CoberturaMoneda.planeado` lleva ese neto. Si una regla de venta cruza, esa propuesta pasa a `lista`
con los mismos dólares. Las propuestas exponen `fecha_limite`, `pago_objetivo {pago_id, nombre, fecha}`,
`conversion_origen_id`, `costo_original_pesos` y `resultado_vs_costo` (= `escenarios.recibes` −
costo; se recalcula con la cotización). Las ventas que dispara una regla sin compra planeada estiman el
costo con el precio de la última compra. Las propuestas se calculan sobre lo que hay en Belo (sin lo
planeado); lo que ve el usuario, con lo planeado.

**Motivo de falla.** El adaptador de Belo deja la causa cruda en `ResultadoTransaccion.causa` (estado de la
aprobación `rejected`/`expired`, `failureReason` o código de error; el simulado usa `rejected` e
`insufficient_funds`) y el dominio la clasifica (`motivo_de_falla`): saldo, rechazada, vencida o, si no se
reconoce, belo. Las fallidas guardadas antes del campo lo derivan de su `detalle`.

**Pagos sugeridos.** `CasosCalendario.pagos_sugeridos` lee ~120 días de movimientos por el puerto
`CuentaBelo` y el dominio (`detectar_pagos_recurrentes`, puro) agrupa las salidas por nombre normalizado y
moneda, con monto dentro del ±10 % de la mediana y ritmo de 12–18 días (quincenal) o 26–35 (mensual); se
descartan las que no se repiten hace más de dos periodos. Confianza alta con 3+ veces y montos a ±2 %.
`fecha_proxima` sigue la regla de `Pago.ocurrencias`. `BeloSimulado` trae 4 meses de movimientos del brief
(nómina de $61.300.000 el 15 y el 30, arriendo de $9.800.000 el 1, y sueltos que no se repiten).

**Primera conexión.** `CasosConexion` guarda `conectada_desde` (tabla `configuracion`, clave `conexion`) al
completar la primera autorización, o la primera vez que la ve conectada; no se borra al desconectar.

**Series para gráficas.** `muestrear` (≤ 1 punto por intervalo, conserva el último), `promedios_moviles`
(sumas acumuladas; idéntico a `Serie.promedio`) y `linea_movil` (umbral de la regla punto a punto,
idéntico a `condicion_en(...).linea`; móvil para las reglas sobre el promedio, fijo para `umbral`,
`null` para `movimiento_diario`).

Códigos: 422 validación, 409 transición inválida, 502 Belo no responde, 503 la IA no responde.

Errores: `{"error": {"mensaje": "...", "se_movio_plata": false, "accion": "..."}}` con el código HTTP
que corresponda. El mensaje es para la persona, en español.

## IA y MCP

Regla de oro: la IA razona y explica; **nunca recibe una herramienta que confirme movimientos de plata**,
y las cifras salen del dominio, no del modelo.

- Puerto `AsistenteIA` (application): `interpretar_regla`, `explicar_propuesta` (solo cifras del
  contexto; si aparece otra, se usa la plantilla) y `responder` (con las herramientas de Kairo).
  Caso de uso `CasosIA`: proveedor activo (en la base, o `KAIRO_IA` por defecto), API key cifrada
  (`Cifrador` Fernet), caída a patrones/plantilla si la IA falla.
- Adaptadores (`infrastructure/ia/`): `ninguna` (patrones), `claude_local` (CLI `claude -p` aislado:
  solo el MCP stdio de Kairo, sin settings, plugins, hooks ni herramientas integradas) y `claude_api`
  (SDK `anthropic`, `claude-opus-5-5`, structured outputs para reglas, Tool Runner para responder,
  fallback de rechazo del servidor).
- Herramientas (`interfaces/herramientas.py`): una sola implementación de solo lectura y simulación
  sobre los casos de uso; la exponen el **servidor MCP de Kairo** (`interfaces/mcp/`, stdio con
  `uv run kairo-mcp` y streamable HTTP en `/mcp` con token Bearer; OAuth en producción) y el Tool Runner
  de `claude_api`. Cualquier IA con MCP (Claude, ChatGPT, Cursor) puede enlazarse.

## Frontend

```
frontend/src/
  app/        router, proveedores (TanStack Query), layout (barra inferior / vista dividida)
  shared/     tokens.css (del prototipo), formato es-CO, componentes (Hoja, DeslizaParaAprobar,
              Sparkline, Segmentado, Interruptor, Fila, Aviso), cliente de la API
  features/   inicio, hoy, tasa, pagos, reglas, propuesta, actividad, prueba, ajustes
```

El diseño de referencia es `prototipos/ronda-3/kairo-minimal/` (ver su `DISENO.md` y `PANTALLAS.md`).
En desarrollo, Vite hace proxy de `/api` al backend en `localhost:8000`.
