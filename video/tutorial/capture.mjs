// Capturas del panel real de Reparto para el video de la demo.
// Corre contra el contenedor en localhost:8099, así que levántalo antes:
//   docker compose up -d
// Y ejecútalo con el node de la skill:
//   arch -arm64 <node> video/tutorial/capture.mjs
import { execFileSync } from 'node:child_process'
import { join } from 'node:path'
import { openCapture } from '/Users/sebastiannorena/.claude/skills/video-producto/engine/capture-kit.mjs'

const BASE = 'http://localhost:8099'
const JSONH = { 'Content-Type': 'application/json' }
const post = (ruta, cuerpo) =>
  fetch(BASE + ruta, { method: 'POST', headers: JSONH, body: JSON.stringify(cuerpo) })
    .then(r => r.json())

// Deja el ledger como al principio de la demo: saldo, nada repartido y una propuesta
// esperando. Lo hace el comando de ensayo, no la API, para no abrirle una puerta.
execFileSync('docker',
  ['compose', 'exec', '-T', 'reparto', 'python3', 'reparto.py', 'ensayo', '5000000'],
  { stdio: 'ignore' })
await post('/api/belo', {
  saldo: '5000000',
  rendimiento: { total: '38420', hoy: '1950', mes: '38420' },
})

const cap = await openCapture({
  out: join(import.meta.dirname, 'shots'),
  viewport: { width: 1500, height: 1180 },
})
const { page } = cap
const ver = (txt) => page.getByText(txt, { exact: false }).first()

// ---------------------------------------------------------------- 1 · propone
await page.goto(BASE)
await page.waitForTimeout(1200)
await cap.box('propuesta', page.locator('#propuesta .destacada'))
await cap.box('aprobar', page.locator('#bOk'))
await cap.box('libre', page.locator('.cifra.libre'))
await cap.box('leido', page.locator('#leido'))
await cap.shot('01-propone')

// ---------------------------------------------------------------- 2 · aprueba
await page.locator('#bOk').click()
await page.waitForTimeout(1400)
await cap.box('bolsillos', page.locator('#bolsillos'))
await cap.box('nomina', page.locator('#bolsillos .tarjeta').first())
await cap.box('libre', page.locator('.cifra.libre'))
await cap.box('rendido', page.locator('.cifras .cifra').nth(3))
await cap.shot('02-repartido')

// ---------------------------------------------------------------- 3 · reglas
await page.evaluate(() => document.querySelector('.reglas').scrollIntoView({ block: 'center' }))
await page.waitForTimeout(700)
await cap.box('reglas', page.locator('.reglas'))
await cap.box('limites', page.locator('.reglas .tarjeta').nth(1))
await cap.shot('03-reglas')

// ---------------------------------------------------------------- 4 · pagar
await page.evaluate(() => document.querySelector('#fPago').scrollIntoView({ block: 'center' }))
await page.waitForTimeout(500)
await page.locator('#pagoMonto').fill('1200000')
await cap.box('formPago', page.locator('#fPago'))
await cap.box('planear', page.locator('#fPago button'))
await cap.shot('04-pagar')

await page.locator('#fPago button').click()
await page.waitForTimeout(1200)

// Lo que haría el agente contra Belo: cotiza y queda esperando la aprobación.
const est = await fetch(BASE + '/api/estado').then(r => r.json())
const id = est.pagos[0].id
await post('/api/pago-cotizado', { id, comision: '0', vence: 'en 15 min' })
await post('/api/pago-estado', { id, estado: 'esperando' })

await page.goto(BASE)
await page.waitForTimeout(1400)
await cap.box('pago', page.locator('#pagos .destacada'))
await cap.box('comision', page.locator('#pagos table'))
await cap.shot('05-esperando')

// ---------------------------------------------------------------- 5 · pagado
await post('/api/pago-estado', { id, estado: 'pagado', belo_tx: 'demo-tx' })
await page.goto(BASE)
await page.waitForTimeout(1400)
await cap.box('libre', page.locator('.cifra.libre'))
await cap.box('saldo', page.locator('.cifras .cifra').first())
await cap.shot('06-pagado')

await page.evaluate(() => document.querySelector('#movs').scrollIntoView({ block: 'center' }))
await page.waitForTimeout(600)
await cap.box('movs', page.locator('#movs'))
await cap.shot('07-movimientos')

// ---------------------------------------------------------------- 6 · persona
const ana = (await fetch(BASE + '/api/estado').then(r => r.json()))
  .personas.find(p => p.nombre === 'Ana')
await page.goto(BASE + ana.enlace)
await page.waitForTimeout(1300)
await cap.box('cobrado', page.locator('.caja'))
await cap.box('pie', page.locator('.pie'))
await cap.shot('08-persona')

await cap.close()
console.log('capturas listas')
