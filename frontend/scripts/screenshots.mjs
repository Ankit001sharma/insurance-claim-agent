// Screenshots for the README and the welcome page, taken from the public pages only (/welcome and the /demo
// sample), so no API, no sign-in and no data/app are needed.
//
//   npm run screenshots          (from frontend/; uses Microsoft Edge, or SCREENSHOT_BROWSER=chrome|chromium)
//
// Writes docs/screenshots/*.png and the welcome page's pictures, frontend/public/screenshots/*.jpg.
// Fails if any page asks the API for anything: these pages must work for a visitor.
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const FRONTEND = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const DOCS = resolve(FRONTEND, '../docs/screenshots')
const PUBLIC = resolve(FRONTEND, 'public/screenshots')
const PORT = 4317 // a scratch port: never 5173 (the dev server) or 8000 (the API)
const DESKTOP = { width: 1280, height: 800 }
const PHONE = { width: 390, height: 844 }

// [file name, path, phone too?, copy for the welcome page?]
const SAMPLE = [
  ['cases', '/demo/cases', false, false],
  ['case-overview', '/demo/cases/CF-0001', true, true],
  ['case-debate', '/demo/cases/CF-0001#debate', false, 'debate'],
  ['case-looks-valid', '/demo/cases/CF-0003', false, false],
  ['draft', '/demo/cases/CF-0001/drafts/insurer_complaint', true, true],
]

async function serve() {
  process.env.API_URL = 'http://127.0.0.1:9' // nothing listens there: a stray /api call fails, never reaches a real API
  const server = await createServer({ root: FRONTEND, logLevel: 'warn', server: { port: PORT, strictPort: true, host: '127.0.0.1' } })
  await server.listen()
  return server
}

const apiCalls = []

async function shoot(browser, path, viewport, outputs) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: viewport === PHONE ? 2 : 1 })
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api')) apiCalls.push(`${path}: ${r.url()}`)
  })
  await page.goto(`http://127.0.0.1:${PORT}${path}`)
  await page.locator('h1').first().waitFor()
  await page.evaluate(() => document.fonts.ready)
  await page.waitForLoadState('networkidle')
  if (path.includes('#')) {
    // a case tab: show the tabs and the tab's content, not the top of the page
    await page.locator('[aria-label="Case sections"]').evaluate((tabs) => tabs.scrollIntoView({ block: 'start' }))
  }
  await page.waitForTimeout(400)
  for (const { file, type } of outputs) {
    await page.screenshot({ path: file, type, ...(type === 'jpeg' ? { quality: 82 } : {}) })
    console.log(`  ${file.slice(resolve(FRONTEND, '..').length + 1)}`)
  }
  await page.close()
}

mkdirSync(DOCS, { recursive: true })
mkdirSync(PUBLIC, { recursive: true })
const browser = await chromium.launch({ channel: process.env.SCREENSHOT_BROWSER ?? 'msedge' })
try {
  // The sample first: the welcome page shows some of these pictures, so it is taken after, on a fresh server.
  let server = await serve()
  for (const [name, path, phone, forWelcome] of SAMPLE) {
    const outputs = [{ file: `${DOCS}/${name}.png`, type: 'png' }]
    if (forWelcome) outputs.push({ file: `${PUBLIC}/${forWelcome === true ? name : forWelcome}.jpg`, type: 'jpeg' })
    await shoot(browser, path, DESKTOP, outputs)
    if (phone) await shoot(browser, path, PHONE, [{ file: `${DOCS}/${name}-phone.png`, type: 'png' }])
  }
  await server.close()
  server = await serve()
  await shoot(browser, '/welcome', DESKTOP, [{ file: `${DOCS}/welcome.png`, type: 'png' }])
  await shoot(browser, '/welcome', PHONE, [{ file: `${DOCS}/welcome-phone.png`, type: 'png' }])
  await server.close()
} finally {
  await browser.close()
}
if (apiCalls.length) {
  console.error(`These public pages called the API:\n  ${apiCalls.join('\n  ')}`)
  process.exit(1)
}
console.log('No API calls on /welcome or /demo.')
