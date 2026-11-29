# Kairo — backend

API de Kairo (FastAPI, Python 3.13, uv) con arquitectura limpia: `domain/` (puro, `Decimal`),
`application/` (casos de uso y puertos), `infrastructure/` (Belo simulado y MCP, SQLite, reloj,
intérprete de reglas, TRM) e `interfaces/` (API y tarea periódica). Ver `../docs/ARQUITECTURA.md`.

## Instalar

```bash
cd backend
uv sync
```

## Correr

```bash
uv run uvicorn kairo.interfaces.api.app:app --reload   # http://localhost:8000/api, docs en /docs
# o: uv run kairo
```

Con la base vacía siembra los datos del brief (Talleres Quimbaya SAS: pagos, entradas y las 6
reglas) y la serie de 30 días del prototipo, y hace una primera revisión.

## Probar

```bash
uv run pytest
uv run ruff check
```

## Variables de entorno

| Variable | Valores | Por defecto |
|---|---|---|
| `KAIRO_BELO` | `simulado` (demo, sin plata) · `mcp` (cuenta real por `https://b2b.belo.app/mcp`) | `simulado` |
| `KAIRO_DB` | ruta del archivo SQLite (`:memory:` para no guardar) | `kairo.db` |
| `KAIRO_VIGILAR` | `1` · `0` — tarea que cotiza y evalúa reglas cada N minutos (N en `/api/ajustes`) | `1` |
| `KAIRO_TRM` | `simulada` · `datos_abiertos` (TRM oficial de datos.gov.co para la prueba histórica) | `simulada` |
| `KAIRO_BELO_MCP_URL` | URL del servidor MCP de Belo | `https://b2b.belo.app/mcp` |
| `KAIRO_BELO_TOKEN` | archivo de tokens OAuth, cliente registrado y `state` pendientes (0600, ignorado por git) | `.belo-token.json` |
| `KAIRO_BELO_REDIRECT_URI` | callback OAuth registrado en Belo | `http://localhost:8000/api/conexion/callback` |
| `KAIRO_BELO_SCOPES` | permisos que se piden a Belo (separados por espacio) | `account:read transactions:read swaps:execute offline_access` |
| `KAIRO_FRONTEND_URL` | a dónde vuelve el usuario después de conectar | `http://localhost:5173/` |
| `KAIRO_HOST`, `KAIRO_PORT` | solo para `uv run kairo` | `127.0.0.1`, `8000` |
| `KAIRO_IA` | `ninguna` · `claude_local` · `claude_api` — IA por defecto mientras no se elija una en la app | `ninguna` |
| `KAIRO_SECRETO` | clave para cifrar la API key en la base (si falta, se crea `.kairo-secreto`, 0600, ignorado por git) | — |
| `KAIRO_SECRETO_ARCHIVO` | ruta de ese archivo de clave | `.kairo-secreto` |
| `KAIRO_MCP_TOKEN` | token fijo para el MCP HTTP (además del que se genera desde la app) | — |
| `KAIRO_CLAUDE_BIN`, `KAIRO_CLAUDE_MODELO` | binario y modelo (opcional) del CLI para `claude_local` | `claude`, el del CLI |

## Conectar Belo

La conexión se hace desde la app, no desde la terminal (OAuth 2.1 con PKCE, en dos pasos):

1. El frontend llama `POST /api/conexion/iniciar` y redirige al usuario a `url_autorizacion`.
2. El usuario autoriza a Kairo en Belo; Belo vuelve a `GET /api/conexion/callback?code=…&state=…`.
3. El backend valida el `state` (un solo uso, vence a los 10 minutos), cambia el código por tokens
   y redirige a `KAIRO_FRONTEND_URL` con `?conectado=1` o `?error=<mensaje para la persona>`.
4. `GET /api/conexion` dice si está conectado; `POST /api/conexion/desconectar` borra los tokens.

Con `KAIRO_BELO=mcp` el adaptador (`infrastructure/belo/oauth.py`) descubre el servidor de
autorización en `https://b2b.belo.app/.well-known/oauth-protected-resource` (`https://bifrost.belo.app`),
se registra como cliente público (registro dinámico, sin secreto) la primera vez y renueva el access
token con el refresh token cuando está por vencer. Si Belo rechaza el refresh, la app pasa a
desconectada y hay que volver a conectar. El token viaja como `Authorization: Bearer` al servidor MCP.

En modo simulado, `iniciar` devuelve la URL del propio callback con un código de prueba: el frontend
recorre el mismo camino y vuelve conectado sin salir de Kairo.

**Permisos mínimos** (`SCOPES_BELO` en `oauth.py`, configurable con `KAIRO_BELO_SCOPES`):

| Scope | Para qué |
|---|---|
| `account:read` | saldos y rendimientos |
| `transactions:read` | movimientos y estado de una conversión |
| `swaps:execute` | cotizar y confirmar conversiones USDT/COLt |
| `offline_access` | refresh token, para no autorizar cada hora |

Kairo no pide transferencias, tarjetas, pix, vaults, pagos ni contactos. Solo cotiza y confirma
cambios que el usuario aprueba; la confirmación final siempre se hace con el código en la app de Belo.

## IA conectable

La IA **razona y explica**; nunca recibe una herramienta que mueva plata. Las cifras siempre salen
del dominio: las reglas que propone la IA las valida y redacta el código, y una explicación con una
cifra que no venía del dominio se descarta y se usa la plantilla.

Cada empresa conecta su IA desde la app (`PUT /api/ia`), o por defecto con `KAIRO_IA`:

| Proveedor | Qué hace |
|---|---|
| `ninguna` | intérprete por patrones, explicaciones con plantilla; «Pregúntale a Kairo» dice que no hay IA |
| `claude_local` | demo sin API key: el Claude Code de este computador (`claude -p`), aislado |
| `claude_api` | SDK `anthropic`, modelo `claude-opus-5-5`, con la API key de la empresa (cifrada en la base) |

Si la IA falla, `POST /api/reglas/interpretar` y `GET /api/propuestas/{id}/explicacion` caen a
patrones/plantilla e indican `fuente: "ia" | "patrones"`.

```bash
# Conectar Claude por API (la key se valida con una llamada mínima, se guarda cifrada y nunca se devuelve)
curl -X PUT localhost:8000/api/ia -H 'content-type: application/json' \
  -d '{"proveedor": "claude_api", "api_key": "sk-ant-..."}'
# Preguntar
curl -X POST localhost:8000/api/ia/preguntar -H 'content-type: application/json' \
  -d '{"pregunta": "¿Cuánto excedente tengo?", "historial": []}'
# → {"respuesta": "...", "herramientas_usadas": ["kairo_resumen_hoy"], "proveedor": "claude_api"}
```

### Modo demo con `claude_local`

Requisitos: Claude Code instalado y con sesión iniciada (`claude` en la terminal). Luego
`PUT /api/ia {"proveedor": "claude_local"}` (o `KAIRO_IA=claude_local`). Cada consulta corre:

```
claude -p "<pregunta>" --output-format stream-json --verbose \
  --restricted --setting-sources "" --strict-mcp-config --mcp-config <tmp>/mcp.json \
  --tools "" --allowedTools "mcp__kairo__*" --permission-mode dontAsk \
  --disable-slash-commands --no-session-persistence --system-prompt "<instrucciones de Kairo>"
```

desde un directorio temporal vacío, con timeout de 120 s y un entorno mínimo (PATH, HOME, USER,
TMPDIR, LANG…; sin variables de Kairo ni tokens de Belo). El único MCP es el stdio de Kairo, apuntando a
la misma base. No se cargan los MCP, hooks, plugins, skills ni CLAUDE.md personales. No se usa
`--safe-mode` (también apaga `--mcp-config`) ni `--bare` (exige `ANTHROPIC_API_KEY` y no lee el login).
Interpretar reglas usa `--json-schema` y no abre el MCP. Una pregunta simple tarda ~6–8 s.

## Servidor MCP de Kairo

Cualquier IA que hable MCP (Claude, ChatGPT, Cursor…) puede enlazarse a Kairo. Solo lectura y simulación:

| Herramienta | Para qué |
|---|---|
| `kairo_resumen_hoy` | saldo, cobertura, excedente, tasa, señal, propuestas y avisos |
| `kairo_cobertura(dias)` | cobertura por moneda con el detalle por fecha y el excedente |
| `kairo_listar_pagos` · `kairo_listar_entradas` | calendario |
| `kairo_tasa(rango=24h\|7d\|30d)` | tasa actual, promedio, pico, mínimo, regla activa |
| `kairo_listar_reglas` · `kairo_listar_propuestas(abiertas)` · `kairo_ver_propuesta(id)` | reglas y propuestas |
| `kairo_actividad(limite)` · `kairo_prueba_historica` | eventos y prueba sobre la TRM del último año |
| `kairo_simular_escenario(...)` | «¿y si?»: pago extra y/o entrada que se atrasa → cobertura resultante (no guarda) |
| `kairo_vista_previa_regla(tipo, parametros)` | veces que se habría activado una regla (no guarda) |
| `kairo_proponer_regla(texto)` | interpreta una regla y la devuelve **sin guardarla** |

No existe ninguna herramienta para cotizar, aprobar, confirmar, guardar ni borrar (hay una prueba que
lo verifica). Las mismas funciones las usa `claude_api` con el Tool Runner (`interfaces/herramientas.py`).

**stdio** (local): `uv run kairo-mcp` (o `python -m kairo.interfaces.mcp`).

```json
{"mcpServers": {"kairo": {"command": "uv",
  "args": ["run", "--directory", "/ruta/a/reto/backend", "kairo-mcp"],
  "env": {"KAIRO_DB": "/ruta/a/reto/backend/kairo.db", "KAIRO_BELO": "simulado"}}}}
```

**Streamable HTTP** (IA remota): montado en la API en `http://localhost:8000/mcp`, protegido con un
token de Kairo como `Authorization: Bearer`. El token se genera en la app (`POST /api/mcp/token`,
se muestra una sola vez; generar otro invalida el anterior) o se fija con `KAIRO_MCP_TOKEN`.
`GET /api/mcp/conexion` devuelve la URL, las herramientas y la configuración lista para pegar.

```json
{"mcpServers": {"kairo": {"type": "http", "url": "http://localhost:8000/mcp",
  "headers": {"Authorization": "Bearer kairo_..."}}}}
```

Claude Code: `claude mcp add --transport http kairo http://localhost:8000/mcp --header "Authorization: Bearer kairo_..."`.
Para una IA en la nube (ChatGPT, claude.ai) la URL tiene que ser pública (túnel o despliegue).

> En producción el MCP HTTP sería un recurso protegido con **OAuth 2.1** (el SDK `mcp` trae
> `AuthSettings` + `TokenVerifier`); el token simple es para la demo.
