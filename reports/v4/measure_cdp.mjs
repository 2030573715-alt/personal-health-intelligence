// V4.0 page measurement over headless Chrome CDP.
// Requires Vite at 127.0.0.1:5173, backend at 127.0.0.1:8000 and Chrome CDP at 9222.
//
//   node reports/v4/measure_cdp.mjs --tag baseline --shots docs/V4.0/screenshots/baseline
//
// For every page it loads the URL in a fresh document and records, from inside
// the page: when the shell appears, when the core content appears, when the
// page is interactive, and the API calls it made. Screenshots are full-page.
// The same script is used before and after the V4.0 work, on the same machine
// and the same data, so the two runs are comparable.
import fs from 'node:fs'
import path from 'node:path'

const args = Object.fromEntries(process.argv.slice(2).map((a, i, all) => (a.startsWith('--') ? [a.slice(2), all[i + 1]] : null)).filter(Boolean))
const tag = args.tag ?? 'run'
const shotDir = args.shots ?? ''
const outFile = args.out ?? `reports/v4/evidence/${tag}_timing.json`
const base = args.base ?? 'http://127.0.0.1:5173'

/* what counts as "shell", "core" and "ready" on each page */
const PAGES = [
  { name: 'now', hash: '#/dashboard', shell: '.app-layout', core: '.ring-shape', ready: '.ring-key', secondary: '.change-card' },
  /* a dimension is a state of Now now, not a page of its own */
  { name: 'dimension', hash: '#/dashboard?dimension=recovery', shell: '.app-layout', core: '.ring-shape', ready: '.detail.is-open', secondary: '.factor-name' },
  /* the charts are drawn after the cards arrive, so a chart is the last
     thing to appear: that is what "ready" means on this page */
  { name: 'trends', hash: '#/longevity?window=90', shell: '.app-layout', core: '.trend-card', ready: '.trend-card canvas', secondary: '.annual-table tbody tr' },
  { name: 'ai', hash: '#/ai', shell: '.app-layout', core: '.view-stack', ready: '.view-stack', secondary: null },
  /* the record's own facts are the first thing a reader needs; the source
     list needs the slow devices call, so it is what "ready" waits for */
  { name: 'profile', hash: '#/profile', shell: '.app-layout', core: '.record-facts', ready: '.source-row', secondary: '.record-table tbody tr' },
  { name: 'metric', hash: '#/metric/hrv_sdnn?window=90', shell: '.app-layout', core: '.metric-chart canvas', ready: '.window-tab', secondary: null },
]

/* runs before any page script: stamps performance.now() the first time each
   selector matches, so the marks are the page's own clock, not the driver's */
const PROBE = `
window.__marks = {};
window.__mark = function (name) { if (!(name in window.__marks)) window.__marks[name] = Math.round(performance.now() * 10) / 10; };
window.__watch = function (selector, name) {
  var check = function () { if (document.querySelector(selector)) window.__mark(name); };
  check();
  new MutationObserver(check).observe(document, { childList: true, subtree: true, attributes: true });
};
new PerformanceObserver(function (list) { list.getEntries().forEach(function (e) { window.__mark(e.name); }); }).observe({ type: 'paint', buffered: true });
`

const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((p) => p.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let id = 1
const pending = new Map()
const exceptions = []
const consoleErrors = []
/* a resource the browser could not load, or loaded with an error status.
   The guidance asks for these to be recorded alongside exceptions and
   console errors, so a page that silently fails to fetch something cannot
   pass as a clean run. */
const failedRequests = []
const badResponses = []
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const p = pending.get(msg.id)
    pending.delete(msg.id)
    msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result)
  } else if (msg.method === 'Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails?.text ?? 'exception')
  else if (msg.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(msg.params.type)) consoleErrors.push((msg.params.args || []).map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 300))
  else if (msg.method === 'Network.loadingFailed') failedRequests.push(`${msg.params.errorText} ${msg.params.type ?? ''}`.trim())
  else if (msg.method === 'Network.responseReceived' && msg.params.response.status >= 400) {
    badResponses.push(`${msg.params.response.status} ${msg.params.response.url.replace(msg.params.response.url.split('/api/')[0], '')}`)
  }
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const i = id++; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })) }) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }

await send('Page.enable'); await send('Runtime.enable')
await send('Network.enable')
/* A headless page can report visibilityState "hidden". In that state CSS
   transitions do not advance and computed style jumps straight to the end
   value, so anything timed from a transition would be fiction. Focus
   emulation makes the page visible; the check below refuses to measure
   without it. */
await send('Emulation.setFocusEmulationEnabled', { enabled: true })
await send('Page.bringToFront')
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })
if (shotDir) fs.mkdirSync(shotDir, { recursive: true })
fs.mkdirSync(path.dirname(outFile), { recursive: true })

const results = []
for (const viewport of [{ name: 'desktop', width: 1440, height: 1100, mobile: false }, { name: 'mobile', width: 390, height: 844, mobile: true }]) {
  await send('Emulation.setDeviceMetricsOverride', { width: viewport.width, height: viewport.height, deviceScaleFactor: 1, mobile: viewport.mobile })
  for (const p of PAGES) {
    if (viewport.mobile && !['now', 'trends', 'ai', 'profile'].includes(p.name)) continue
    await send('Page.navigate', { url: 'about:blank' })
    await sleep(200)
    /* one probe per document, removed again afterwards: a probe left behind
       would watch the previous page's selectors on every later page */
    const probe = await send('Page.addScriptToEvaluateOnNewDocument', { source: `${PROBE}\nwindow.__watch(${JSON.stringify(p.shell)}, 'shell'); window.__watch(${JSON.stringify(p.core)}, 'core'); window.__watch(${JSON.stringify(p.ready)}, 'ready');${p.secondary ? ` window.__watch(${JSON.stringify(p.secondary)}, 'secondary');` : ''}` })
    const t0 = Date.now()
    await send('Page.navigate', { url: `${base}/${p.hash}` })
    /* wait for the page's own marks, not for a quiet spell: a slow API call
       looks exactly like "nothing changed" while the spinner is still up */
    const wanted = ['shell', 'core', 'ready']
    let last = '{}'
    for (let k = 0; k < 160; k++) {
      await sleep(100)
      last = await ev(`JSON.stringify(window.__marks || {})`).catch(() => '{}')
      if (wanted.every((name) => name in JSON.parse(last))) break
    }
    /* then let anything deferred (lazy rows, charts) finish */
    const before = last
    let stable = 0
    for (let k = 0; k < 40 && stable < 6; k++) {
      await sleep(150)
      const now = await ev(`JSON.stringify(window.__marks || {})`).catch(() => '{}')
      if (now === before) stable += 1
      else { stable = 0; last = now }
    }
    const marks = JSON.parse(last || '{}')
    await send('Page.removeScriptToEvaluateOnNewDocument', { identifier: probe.identifier })
    const resources = JSON.parse(await ev(`JSON.stringify(performance.getEntriesByType('resource').filter((r) => r.name.includes('/api/')).map((r) => ({ name: r.name.replace(location.origin, ''), start: Math.round(r.startTime), end: Math.round(r.responseEnd), size: r.transferSize || 0 })))`))
    const layout = JSON.parse(await ev(`JSON.stringify({ scrollWidth: document.documentElement.scrollWidth, innerWidth, scrollHeight: document.documentElement.scrollHeight, textLength: document.body.innerText.length, nodes: document.getElementsByTagName('*').length, visibility: document.visibilityState })`))
    if (layout.visibility !== 'visible') throw new Error(`page is ${layout.visibility}: CSS transitions do not advance, timings would be fiction`)
    if (shotDir) {
      const m = await send('Page.getLayoutMetrics')
      const s = m.cssContentSize
      const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: Math.ceil(s.width), height: Math.ceil(s.height), scale: 1 } })
      fs.writeFileSync(path.join(shotDir, `${p.name}-${viewport.name}.png`), Buffer.from(r.data, 'base64'))
    }
    const row = { page: p.name, viewport: viewport.name, url: p.hash, marks, api: resources, layout, wallMs: Date.now() - t0 }
    results.push(row)
    /* the failures are read per page and then cleared, so the summary says
       which page had them rather than only that some page did */
    const failed = failedRequests.splice(0)
    const bad = badResponses.splice(0)
    row.failedRequests = failed
    row.badResponses = bad
    console.log(viewport.name.padEnd(8), p.name.padEnd(10), JSON.stringify(marks), `api=${resources.length}`, `nodes=${layout.nodes}`, `scroll=${layout.scrollWidth}/${layout.innerWidth}`, failed.length || bad.length ? `FAILED=${failed.length} BAD=${bad.length}` : '')
  }
}
const summary = { tag, base, chrome: await ev('navigator.userAgent'), results, exceptions, consoleErrors }
fs.writeFileSync(outFile, `${JSON.stringify(summary, null, 1)}\n`)
const totalFailed = results.reduce((n, r) => n + r.failedRequests.length + r.badResponses.length, 0)
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('CONSOLE_ERRORS', JSON.stringify(consoleErrors))
console.log('FAILED_REQUESTS', totalFailed, JSON.stringify(results.flatMap((r) => r.failedRequests.map((f) => `${r.page}/${r.viewport}: ${f}`))))
console.log('BAD_RESPONSES', JSON.stringify(results.flatMap((r) => r.badResponses.map((f) => `${r.page}/${r.viewport}: ${f}`))))
console.log('OUT', outFile)
ws.close()
