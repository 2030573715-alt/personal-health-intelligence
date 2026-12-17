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
const exceptions = []
const consoleMessages = []
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id)
    pending.delete(msg.id)
    if (msg.error) reject(new Error(JSON.stringify(msg.error)))
    else resolve(msg.result)
  } else if (msg.method === 'Runtime.exceptionThrown') {
    exceptions.push(msg.params.exceptionDetails?.exception?.description ?? msg.params.exceptionDetails?.text ?? 'exception')
  } else if (msg.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(msg.params.type)) {
    consoleMessages.push({ type: msg.params.type, text: (msg.params.args || []).map((arg) => arg.value ?? arg.description ?? '').join(' ').slice(0, 400) })
  }
}
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = nextId++
    pending.set(id, { resolve, reject })
    ws.send(JSON.stringify({ id, method, params }))
  })
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
async function evalValue(expression) {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails))
  return result.result.value
}
async function waitFor(text, timeout = 9000) {
  const start = Date.now()
  while (Date.now() - start < timeout) {
    if (await evalValue(`document.body.innerText.includes(${JSON.stringify(text)})`)) return true
    await sleep(250)
  }
  return false
}
async function setViewport(width, height, mobile) {
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile })
}
async function go(url) {
  await send('Page.navigate', { url })
  await sleep(1700)
  await evalValue(`window.scrollTo(0,0)`)
}
async function state() {
  return JSON.parse(await evalValue(`JSON.stringify({
    url: location.href, innerWidth, innerHeight,
    scrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    textLength: document.body.innerText.length,
    loading: document.body.innerText.includes('正在加载数据') || document.body.innerText.includes('正在加载趋势数据'),
    errorText: document.body.innerText.includes('加载失败'),
    hasCanvas: !!document.querySelector('.metric-chart canvas'),
    hasGap: document.body.innerText.includes('未绘制趋势图') || document.body.innerText.includes('不展示周期比较'),
    hasInsufficient: document.body.innerText.includes('数据不足'),
  })`))
}
async function shot(name, full = true) {
  let params = { format: 'png', captureBeyondViewport: full }
  if (full) {
    const metrics = await send('Page.getLayoutMetrics')
    const size = metrics.cssContentSize
    params = { ...params, clip: { x: 0, y: 0, width: Math.ceil(size.width), height: Math.ceil(size.height), scale: 1 } }
  }
  const result = await send('Page.captureScreenshot', params)
  fs.writeFileSync(`${outDir}/${name}.png`, Buffer.from(result.data, 'base64'))
  console.log('SHOT', name)
}
function report(name, data) {
  console.log(name, JSON.stringify(data))
}
await send('Page.enable')
await send('Runtime.enable')
await setViewport(1440, 1100, false)

await go('http://127.0.0.1:5173/#/dashboard?window=30')
await waitFor('指标覆盖')
let s = await state()
report('desktop/dashboard-30', s)
if (!s.scrollWidth || s.scrollWidth > 1440) throw new Error('dashboard overflow')
await shot('dashboard-desktop')
await evalValue(`Array.from(document.querySelectorAll('.window-option')).find(b => b.textContent.includes('7 天')).click()`)
await sleep(1500)
s = await state()
console.log('dashboard-window-switch', JSON.stringify({ ...s, has7: await evalValue(`document.body.innerText.includes('7 天窗口')`), has30: await evalValue(`document.body.innerText.includes('30 天窗口')`) }))
if (!s.url.includes('window=7')) throw new Error('window switch did not update URL')
if (!(await evalValue(`document.body.innerText.includes('7 天窗口')`))) throw new Error('7-day real data did not load')

await go('http://127.0.0.1:5173/#/trends?metric=heart_rate&window=30')
await waitFor('每日值走势')
s = await state()
report('desktop/trends-heart-30', s)
if (!s.hasCanvas) throw new Error('heart_rate chart missing')
await shot('trends-heart-30-desktop')
await evalValue(`(() => { const el = document.querySelector('#trend-metric'); el.value = 'vo2max'; el.dispatchEvent(new Event('change', {bubbles:true})) })()`)
await sleep(1700)
s = await state()
console.log('trends-vo2max-30', JSON.stringify({ ...s, hasVo2: await evalValue(`document.body.innerText.includes('最大摄氧量')`) }))
if (s.hasCanvas) throw new Error('insufficient trend should not render chart')
if (!s.hasGap) throw new Error('insufficient trend message missing')
await shot('trends-vo2max-30-insufficient-desktop')

await go('http://127.0.0.1:5173/#/assessment/heart?window=30')
await waitFor('指标走势')
s = await state()
console.log('assessment-heart-30', JSON.stringify({ ...s, members: await evalValue(`document.querySelectorAll('.member-card').length`), hasDefaultHRV: await evalValue(`document.body.innerText.includes('指标走势 · HRV (SDNN)')`) }))
if (!s.hasCanvas) throw new Error('heart assessment chart missing')
await shot('assessment-heart-30-desktop')
// Switch dimension window through the visible controls and confirm real reload.
await evalValue(`Array.from(document.querySelectorAll('.window-option')).find(b => b.textContent.includes('7 天')).click()`)
await sleep(1500)
s = await state()
console.log('assessment-heart-7', JSON.stringify({ ...s, has7: await evalValue(`document.body.innerText.includes('数据期间 2026-12-10 — 2026-12-16')`) }))
if (!s.url.includes('window=7')) throw new Error('dimension window switch did not update URL')

await go('http://127.0.0.1:5173/#/assessment/sleep?window=30')
await waitFor('指标走势')
s = await state()
console.log('assessment-sleep-30-partial', JSON.stringify({ ...s, partialWarning: await evalValue(`document.body.innerText.includes('本维度有数据不足的指标')`), members: await evalValue(`document.querySelectorAll('.member-card').length`) }))
if (!(await evalValue(`document.body.innerText.includes('本维度有数据不足的指标')`))) throw new Error('partial warning missing')
if (!s.hasCanvas) throw new Error('sufficient member chart missing on partial dimension')
await shot('assessment-sleep-30-partial-desktop')

await go('http://127.0.0.1:5173/#/assessment/fitness?window=30')
await waitFor('指标走势')
s = await state()
console.log('assessment-fitness-30', JSON.stringify({ ...s, members: await evalValue(`document.querySelectorAll('.member-card').length`), hasPartial: await evalValue(`document.body.innerText.includes('本维度有数据不足的指标')`) }))

await go('http://127.0.0.1:5173/#/profile')
await waitFor('指标档案')
s = await state()
console.log('profile', JSON.stringify({ ...s, metricRows: await evalValue(`document.querySelectorAll('.data-table:not(.imports-table) tbody tr').length`), hasImport: await evalValue(`document.body.innerText.includes('导入历史')`), hasHealth: await evalValue(`document.body.innerText.includes('后端连接检查')`) }))
await shot('profile-desktop')

await go('http://127.0.0.1:5173/#/ai')
await waitFor('洞察历史')
await sleep(1800)
s = await state()
console.log('ai', JSON.stringify({ ...s, history: await evalValue(`document.querySelectorAll('.history-item').length`), hasDetail: await evalValue(`document.body.innerText.includes('数据依据')`), hasValidation: await evalValue(`document.body.innerText.includes('输出结构：通过')`), selectedSuccess: await evalValue(`document.querySelector('.history-item.active')?.innerText.includes('成功')`) }))
await shot('ai-desktop')
await evalValue(`document.querySelector('.history-item')?.click()`)
await sleep(1200)
console.log('ai-failed-history', JSON.stringify({ hasErrorCode: await evalValue(`/ai_(model_busy|rate_limited|invalid_output)/.test(document.body.innerText)`), hasAnswer: await evalValue(`!!document.querySelector('.answer-block')`), hasAuditId: await evalValue(`document.body.innerText.includes('INSIGHT #10')`) }))
await shot('ai-failed-history-desktop')

await go('http://127.0.0.1:5173/#/does-not-exist')
s = await state()
console.log('not-found', JSON.stringify({ ...s, notFound: await evalValue(`document.body.innerText.includes('页面不存在')`) }))
if (!(await evalValue(`document.body.innerText.includes('页面不存在')`))) throw new Error('404 route missing')
await shot('not-found-desktop')

// Mobile pass: check all main pages for overflow and required content.
await setViewport(390, 844, true)
const mobileRoutes = [
  ['dashboard', '#/dashboard?window=30', '指标覆盖'],
  ['trends', '#/trends?metric=heart_rate&window=30', '每日值走势'],
  ['heart', '#/assessment/heart?window=30', '指标走势'],
  ['sleep', '#/assessment/sleep?window=30', '指标走势'],
  ['fitness', '#/assessment/fitness?window=30', '指标走势'],
  ['activity', '#/assessment/activity?window=30', '指标走势'],
  ['vitality', '#/assessment/vitality?window=30', '指标走势'],
  ['ai', '#/ai', '洞察历史'],
  ['profile', '#/profile', '指标档案'],
]
for (const [name, hash, marker] of mobileRoutes) {
  await go(`http://127.0.0.1:5173/${hash}`)
  await waitFor(marker)
  s = await state()
  report(`mobile/${name}`, s)
  if (s.scrollWidth > s.innerWidth) throw new Error(`${name} mobile overflow`)
}
await go('http://127.0.0.1:5173/#/dashboard?window=30')
await waitFor('指标覆盖')
await shot('dashboard-mobile', false)
await evalValue(`document.querySelector('.menu-button').click()`)
await sleep(350)
console.log('mobile-drawer-open', JSON.stringify({ open: await evalValue(`document.querySelector('.sidebar').classList.contains('open')`), backdrop: await evalValue(`!!document.querySelector('.nav-backdrop')`), overflow: await evalValue(`document.body.style.overflow`) }))
await shot('dashboard-mobile-drawer', false)
await evalValue(`document.querySelector('a[href="#/assessment/sleep"]').click()`)
await sleep(1600)
console.log('mobile-nav-to-sleep', JSON.stringify({ ...(await state()), sidebarOpen: await evalValue(`document.querySelector('.sidebar').classList.contains('open')`), hasSleep: await evalValue(`document.body.innerText.includes('睡眠与恢复')`) }))
if (await evalValue(`document.querySelector('.sidebar').classList.contains('open')`)) throw new Error('mobile nav did not close')
await shot('assessment-sleep-mobile', false)
await go('http://127.0.0.1:5173/#/ai')
await waitFor('洞察历史')
await sleep(1500)
await shot('ai-mobile', false)

console.log('EXCEPTIONS', JSON.stringify(exceptions))
console.log('CONSOLE_ERRORS', JSON.stringify(consoleMessages.slice(0, 20)))
ws.close()
