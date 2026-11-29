# Kairo — frontend

React 19 + Vite + TypeScript. Diseño: `prototipos/ronda-3/kairo-minimal/` (ver `DISENO.md` y `PANTALLAS.md`).
Arquitectura y contrato de la API: `docs/ARQUITECTURA.md`.

## Instalar

```sh
npm install
```

## Correr

Con la API real (el backend en `localhost:8000`; Vite hace proxy de `/api`):

```sh
cd ../backend && uv run uvicorn kairo.interfaces.api.app:app --port 8000   # en otra terminal
npm run dev                                                               # http://localhost:5173
```

Para apuntar el proxy a otro backend: `KAIRO_API=http://localhost:8011 npm run dev` (por defecto, `:8000`).

Con datos simulados en el navegador (sin backend, datos del brief, mismo contrato):

```sh
VITE_API_SIMULADA=1 npm run dev
```

En modo simulado se pueden forzar estados con `?simular=` en la URL:
`fallida`, `fallida-saldo` (`motivo_falla: "saldo"`), `vencida` (al aprobar), `vender` (propuesta de volver a pesos en `/propuestas/pr2`),
`aprobada` (compra ya completada, con volver a pesos planeado), `desconectado`, `error-conexion` (al conectar Belo),
`sin-ia`, `ia-falla` e `ia-rapida` (Pregúntale a Kairo) y `sin-sugerencias` (bienvenida sin pagos detectados en Belo). La conexión simulada se guarda en `sessionStorage` para sobrevivir a la vuelta de Belo.

Conectar Belo (Bienvenida `/inicio`, Hoy desconectado y Ajustes): `POST /api/conexion/iniciar` → el navegador va a
`url_autorizacion` → el backend vuelve a `/?conectado=1` o `?error=…`; la app lo anuncia y limpia la URL.
Una regla escrita se puede abrir ya interpretada con `/reglas/nueva?texto=...`.

## Verificar

```sh
npm run build   # tsc -b + vite build
npm run lint    # oxlint
```

## Estructura

```
src/app/        router, proveedores (TanStack Query, avisos), layout (barra inferior / vista dividida)
src/shared/     api (cliente tipado, hooks, modo simulado), formato es-CO sobre cadenas decimales,
                estilos (tokens del prototipo), componentes (Hoja, DeslizaParaAprobar, gráficas, …)
src/features/   hoy, propuesta, pagos, tasa, reglas, actividad, prueba, ajustes, inicio
```

Los montos llegan como cadenas decimales y se formatean sin pasar por `float`
(`src/shared/formato`). Los números solo se usan para posicionar puntos en las gráficas.
