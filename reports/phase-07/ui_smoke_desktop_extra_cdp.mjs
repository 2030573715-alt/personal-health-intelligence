// Manual Phase 7 desktop extra smoke (activity/vitality). Same Chrome CDP prerequisites as ui_smoke_cdp.mjs.
import fs from 'node:fs'
const outDir = new URL('./screenshots/', import.meta.url).pathname
const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((item) => item.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let nextId = 1; const pending = new Map(); const exceptions = []
ws.onmessage = (event) => { const msg = JSON.parse(event.data); if (msg.id && pending.has(msg.id)) { const {resolve, reject} = pending.get(msg.id); pending.delete(msg.id); if (msg.error) reject(new Error(JSON.stringify(msg.error))); else resolve(msg.result) } else if (msg.method === 'Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails?.text ?? 'exception') }
function send(method, params = {}) { return new Promise((resolve, reject) => { const id = nextId++; pending.set(id, {resolve, reject}); ws.send(JSON.stringify({id, method, params})) }) }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true}); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }
await send('Page.enable'); await send('Runtime.enable'); await send('Emulation.setDeviceMetricsOverride', {width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false})
for (const [name, hash] of [['activity', '#/assessment/activity?window=30'], ['vitality', '#/assessment/vitality?window=30']]) {
  await send('Page.navigate', {url: `http://127.0.0.1:5173/${hash}`})
  await sleep(2400)
  const s = JSON.parse(await ev(`JSON.stringify({url:location.href, scrollWidth:document.documentElement.scrollWidth, innerWidth, hasMarker:document.body.innerText.includes('指标走势'), members:document.querySelectorAll('.member-card').length, canvas:!!document.querySelector('.metric-chart canvas'), hasPartial:document.body.innerText.includes('本维度有数据不足的指标')})`))
  console.log('desktop/' + name, JSON.stringify(s))
  if (s.scrollWidth > s.innerWidth) throw new Error(name + ' overflow')
  if (!s.hasMarker) throw new Error(name + ' missing page')
  const m = await send('Page.getLayoutMetrics'); const size = m.cssContentSize
  const shot = await send('Page.captureScreenshot', {format:'png', captureBeyondViewport:true, clip:{x:0,y:0,width:Math.ceil(size.width),height:Math.ceil(size.height),scale:1}})
  fs.writeFileSync(`${outDir}/assessment-${name}-30-desktop.png`, Buffer.from(shot.data,'base64'))
}
console.log('EXCEPTIONS', JSON.stringify(exceptions))
ws.close()
