// Manual Phase 7 browser smoke. Requires Vite at 127.0.0.1:5173 and headless Chrome remote debugging at 127.0.0.1:9222.
// Example Chrome: Google Chrome --headless=new --disable-gpu --remote-debugging-port=9222 --user-data-dir=/tmp/phi-chrome-cdp --window-size=1440,1100 about:blank
import fs from 'node:fs'
const outDir = new URL('./screenshots/', import.meta.url).pathname
const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((item) => item.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let nextId = 1
const pending = new Map()
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id); pending.delete(msg.id)
    if (msg.error) reject(new Error(JSON.stringify(msg.error))); else resolve(msg.result)
  }
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const id = nextId++; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params })) }) }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
async function evalValue(expression) { const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails)); return result.result.value }
async function waitFor(text, timeout = 7000) { const start = Date.now(); while (Date.now() - start < timeout) { if (await evalValue(`document.body.innerText.includes(${JSON.stringify(text)})`)) return true; await sleep(250) } return false }
async function shot(name) { const m = await send('Page.getLayoutMetrics'); const size = m.cssContentSize; const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: Math.ceil(size.width), height: Math.ceil(size.height), scale: 1 } }); fs.writeFileSync(`${outDir}/${name}.png`, Buffer.from(r.data, 'base64')) }
await send('Page.enable'); await send('Runtime.enable')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false })

const permissionScript = `(() => { const original = window.fetch; window.fetch = (input, init) => { const url = typeof input === 'string' ? input : input.url; if (url.includes('/api/v1/assessments/overview')) return Promise.resolve(new Response(JSON.stringify({ error: { code: 'permission_denied', message: '无权读取该数据。' } }), { status: 403, headers: { 'Content-Type': 'application/json' } })); return original(input, init); }; })();`
const p = await send('Page.addScriptToEvaluateOnNewDocument', { source: permissionScript })
await send('Page.navigate', { url: 'about:blank' })
await sleep(300)
await send('Page.navigate', { url: 'http://127.0.0.1:5173/#/dashboard?window=30' })
await sleep(2000)
console.log('permission-state', JSON.stringify({ permissionTitle: await evalValue(`document.body.innerText.includes('无权访问此数据')`), hint: await evalValue(`document.body.innerText.includes('HTTP 401/403')`), hasContent: await evalValue(`document.body.innerText.includes('核心指标') || document.body.innerText.includes('指标覆盖')`) }))
await shot('dashboard-permission-state-desktop')
await send('Page.removeScriptToEvaluateOnNewDocument', { identifier: p.identifier })

const emptyScript = `(() => { const original = window.fetch; window.fetch = (input, init) => { const url = typeof input === 'string' ? input : input.url; if (url.includes('/api/v1/insights?')) return Promise.resolve(new Response(JSON.stringify({ items: [], total: 0, limit: 20, offset: 0 }), { status: 200, headers: { 'Content-Type': 'application/json' } })); return original(input, init); }; })();`
const e = await send('Page.addScriptToEvaluateOnNewDocument', { source: emptyScript })
await send('Page.navigate', { url: 'about:blank' })
await sleep(300)
await send('Page.navigate', { url: 'http://127.0.0.1:5173/#/ai' })
await sleep(2200)
console.log('empty-state', JSON.stringify({ hasEmpty: await evalValue(`document.body.innerText.includes('还没有 AI 洞察')`), hasSelectionEmpty: await evalValue(`document.body.innerText.includes('选择一条洞察')`), statusVisible: await evalValue(`document.body.innerText.includes('AI 可用')`) }))
await shot('ai-empty-state-desktop')
await send('Page.removeScriptToEvaluateOnNewDocument', { identifier: e.identifier })

const loadingScript = `(() => { const original = window.fetch; window.fetch = (input, init) => { const url = typeof input === 'string' ? input : input.url; if (url.includes('/api/v1/assessments/overview')) return new Promise(() => {}); return original(input, init); }; })();`
const l = await send('Page.addScriptToEvaluateOnNewDocument', { source: loadingScript })
await send('Page.navigate', { url: 'about:blank' })
await sleep(300)
await send('Page.navigate', { url: 'http://127.0.0.1:5173/#/dashboard?window=30' })
await sleep(1200)
console.log('loading-state', JSON.stringify({ hasLoading: await evalValue(`document.body.innerText.includes('正在加载数据')`), hasSpinner: await evalValue(`!!document.querySelector('.state-spinner')`) }))
await send('Page.removeScriptToEvaluateOnNewDocument', { identifier: l.identifier })
await send('Page.navigate', { url: 'about:blank' })
await sleep(300)
await send('Page.navigate', { url: 'http://127.0.0.1:5173/#/dashboard?window=30' })
await sleep(2000)
console.log('recovered', JSON.stringify({ hasCoverage: await evalValue(`document.body.innerText.includes('指标覆盖')`), hasPermission: await evalValue(`document.body.innerText.includes('无权访问此数据')`) }))
ws.close()
