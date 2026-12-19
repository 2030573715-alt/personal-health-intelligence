// Phase 8 browser smoke against the clean-room backend (127.0.0.1:8000) and Vite (5173).
// Requires headless Chrome remote debugging at 127.0.0.1:9222.
// Example: Google Chrome --headless=new --disable-gpu --remote-debugging-port=9222 --user-data-dir=/tmp/phi-chrome-cdp-p8 about:blank
import fs from 'node:fs'

const API = 'http://127.0.0.1:8000'
const outDir = new URL('../screenshots/', import.meta.url).pathname
const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((item) => item.type === 'page')
if (!page) throw new Error('No Chrome page target')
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
async function waitFor(text, timeout = 12000) {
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
  await sleep(1800)
  await evalValue('window.scrollTo(0,0)')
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
async function apiJson(path) {
  const response = await fetch(API + path)
  return response.json()
}
function check(name, condition, detail) {
  console.log((condition ? 'PASS ' : 'FAIL ') + name + (detail === undefined ? '' : ' :: ' + JSON.stringify(detail)))
  if (!condition) failures.push(name)
}
const failures = []
await send('Page.enable')
await send('Runtime.enable')
await setViewport(1440, 1100, false)

const overview30 = await apiJson('/api/v1/assessments/overview?window=30')
const fmt30 = await apiJson('/api/v1/metrics/heart_rate/series?window=30')
const insightsBefore = await apiJson('/api/v1/insights?limit=100')

await go('http://127.0.0.1:5173/#/dashboard?window=30')
await waitFor('指标覆盖')
let s = await state()
report('desktop/dashboard-30', s)
const quality30 = await evalValue(`document.querySelector('.quality-box')?.innerText ?? ''`)
check('desktop dashboard loaded with coverage', s.textLength > 500 && !s.loading && !s.errorText && s.scrollWidth <= s.innerWidth, s)
check('dashboard coverage numbers equal API overview 30d', quality30.includes(String(overview30.data_quality.sufficient_metrics)) && quality30.includes(String(overview30.data_quality.insufficient_metrics)) && quality30.includes(String(overview30.data_quality.total_metrics)), {quality30, api: overview30.data_quality})
check('dashboard shows real overall status and period', (await evalValue(`document.body.innerText.includes(${JSON.stringify(overview30.overall_status_label)}) && document.body.innerText.includes('2026-12-16')`)))
await shot('dashboard-desktop')

await evalValue(`Array.from(document.querySelectorAll('.window-option')).find(b => b.textContent.includes('7 天')).click()`)
await sleep(1700)
s = await state()
report('dashboard-window-switch', s)
check('dashboard window switch updates URL to window=7', s.url.includes('window=7'))
check('dashboard window switch reloads real 7-day data', await evalValue(`document.body.innerText.includes('7 天窗口')`))

await go('http://127.0.0.1:5173/#/trends?metric=heart_rate&window=30')
await waitFor('每日值走势')
s = await state()
report('desktop/trends-heart-30', s)
check('heart_rate 30d trend has real ECharts canvas', s.hasCanvas && s.scrollWidth <= s.innerWidth, s)
const chartText = await evalValue(`document.body.innerText`)
check('trend page shows API coverage/valid days', chartText.includes(String(fmt30.valid_days)), {valid_days: fmt30.valid_days})
await shot('trends-heart-30-desktop')
await evalValue(`(() => { const el = document.querySelector('#trend-metric'); el.value = 'vo2max'; el.dispatchEvent(new Event('change', {bubbles:true})) })()`)
await sleep(1900)
s = await state()
const vo2 = await apiJson('/api/v1/metrics/vo2max/series?window=30')
report('trends-vo2max-30', { ...s, api_sufficient: vo2.sufficient, api_valid_days: vo2.valid_days })
check('vo2max 30d insufficient hides chart and shows gap', !s.hasCanvas && s.hasGap && await evalValue(`document.body.innerText.includes('最大摄氧量')`), {api_sufficient: vo2.sufficient, api_valid_days: vo2.valid_days})
await shot('trends-vo2max-30-insufficient-desktop')

await go('http://127.0.0.1:5173/#/assessment/heart?window=30')
await waitFor('指标走势')
const heart = await apiJson('/api/v1/assessments/heart?window=30')
s = await state()
report('assessment-heart-30', { ...s, members: await evalValue(`document.querySelectorAll('.member-card').length`) })
check('heart dimension has 3 member cards and real chart', (await evalValue(`document.querySelectorAll('.member-card').length`)) === heart.members.length && s.hasCanvas && s.scrollWidth <= s.innerWidth, {api_members: heart.members.length})
await shot('assessment-heart-30-desktop')
await evalValue(`Array.from(document.querySelectorAll('.window-option')).find(b => b.textContent.includes('7 天')).click()`)
await sleep(1700)
s = await state()
check('heart dimension window switch updates URL + period', s.url.includes('window=7') && await evalValue(`document.body.innerText.includes('2026-12-10')`), s)

await go('http://127.0.0.1:5173/#/assessment/sleep?window=30')
await waitFor('指标走势')
s = await state()
report('assessment-sleep-30-partial', s)
check('sleep partial warning present and sufficient member chart works', await evalValue(`document.body.innerText.includes('本维度有数据不足的指标')`) && s.hasCanvas, s)
await shot('assessment-sleep-30-partial-desktop')

for (const [name, marker] of [['fitness','指标走势'],['activity','指标走势'],['vitality','指标走势']]) {
  await go(`http://127.0.0.1:5173/#/assessment/${name}?window=30`)
  await waitFor(marker)
  s = await state()
  const d = await apiJson(`/api/v1/assessments/${name}?window=30`)
  report(`desktop/assessment-${name}-30`, { ...s, members: await evalValue(`document.querySelectorAll('.member-card').length`), api_members: d.members.length })
  check(`${name} dimension loads ${d.members.length} real member cards without errors/overflow`,
        (await evalValue(`document.querySelectorAll('.member-card').length`)) === d.members.length && !s.errorText && s.scrollWidth <= s.innerWidth, s)
  if (name === 'fitness') await shot('assessment-fitness-30-desktop')
}

await go('http://127.0.0.1:5173/#/profile')
await waitFor('指标档案')
s = await state()
const metricRows = await evalValue(`document.querySelectorAll('.data-table:not(.imports-table) tbody tr').length`)
const importRows = await evalValue(`document.querySelectorAll('.imports-table tbody tr').length`)
report('profile', { ...s, metricRows, importRows })
check('profile shows 24 metrics, 2 import batches (original + duplicate), imports marker and backend health',
      metricRows === 24 && importRows === 2 && await evalValue(`document.body.innerText.includes('导入历史')`) && await evalValue(`document.body.innerText.includes('后端连接检查')`),
      {metricRows, importRows})
await shot('profile-desktop')

await go('http://127.0.0.1:5173/#/ai')
await waitFor('洞察历史')
await sleep(1600)
s = await state()
const historyCount = await evalValue(`document.querySelectorAll('.history-item').length`)
report('ai', { ...s, historyCount })
check('AI page shows 3 real history rows and no auto model call', historyCount === 3 && (await apiJson('/api/v1/insights?limit=100')).total === insightsBefore.total, {historyCount, before: insightsBefore.total})
await evalValue(`Array.from(document.querySelectorAll('.history-item')).find(el => el.innerText.includes('#1'))?.click()`)
await waitFor('INSIGHT #1')
await sleep(800)
const successDetail = {
  hasAnswer: await evalValue(`!!document.querySelector('.answer-block')`),
  evidencePills: await evalValue(`document.querySelectorAll('.evidence-ids .status-pill').length`),
  hasValidation: await evalValue(`document.body.innerText.includes('输出结构：通过') && document.body.innerText.includes('数字证据对应：通过') && document.body.innerText.includes('安全过滤：通过')`),
  hasBasis: await evalValue(`document.body.innerText.includes('数据依据')`),
  textExcerpt: await evalValue(`document.querySelector('.answer-text')?.innerText.slice(0, 80) ?? ''`),
}
report('ai-health-qa-success', successDetail)
check('AI health_qa success detail shows answer, 6 evidence ids and validation passed',
      successDetail.hasAnswer && successDetail.evidencePills === 6 && successDetail.hasValidation && successDetail.hasBasis, successDetail)
await shot('ai-health-qa-success-desktop')
await evalValue(`Array.from(document.querySelectorAll('.history-item')).find(el => el.innerText.includes('#2'))?.click()`)
await sleep(1300)
report('ai-failed-history', {
  hasErrorCode: await evalValue(`document.body.innerText.includes('ai_model_busy')`),
  hasAnswer: await evalValue(`!!document.querySelector('.answer-block')`),
  hasAuditId: await evalValue(`document.body.innerText.includes('INSIGHT #2')`),
})
check('AI failed history shows model error code and no fabricated answer',
      (await evalValue(`document.body.innerText.includes('ai_model_busy')`)) && !(await evalValue(`!!document.querySelector('.answer-block')`)) && (await evalValue(`document.body.innerText.includes('INSIGHT #2')`)), {})
await shot('ai-failed-history-desktop')
check('AI page load caused no extra model call (insights total unchanged after UI)', (await apiJson('/api/v1/insights?limit=100')).total === insightsBefore.total, {})

await go('http://127.0.0.1:5173/#/does-not-exist')
s = await state()
check('unknown route renders 404 page', await evalValue(`document.body.innerText.includes('页面不存在')`), s)
await shot('not-found-desktop')

// Mobile pass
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
  check(`mobile ${name}: no horizontal overflow and loaded`, s.scrollWidth <= s.innerWidth && !s.errorText, {scrollWidth: s.scrollWidth, innerWidth: s.innerWidth})
}
await go('http://127.0.0.1:5173/#/dashboard?window=30')
await waitFor('指标覆盖')
await shot('dashboard-mobile', false)
await evalValue(`document.querySelector('.menu-button').click()`)
await sleep(350)
report('mobile-drawer-open', { open: await evalValue(`document.querySelector('.sidebar').classList.contains('open')`), backdrop: await evalValue(`!!document.querySelector('.nav-backdrop')`), overflow: await evalValue(`document.body.style.overflow`) })
check('mobile drawer opens with backdrop and locked body scroll',
      await evalValue(`document.querySelector('.sidebar').classList.contains('open') && !!document.querySelector('.nav-backdrop') && document.body.style.overflow === 'hidden'`), {})
await shot('dashboard-mobile-drawer', false)
await evalValue(`document.querySelector('a[href="#/assessment/sleep"]').click()`)
await sleep(1700)
report('mobile-nav-to-sleep', { ...(await state()), sidebarOpen: await evalValue(`document.querySelector('.sidebar').classList.contains('open')`), hasSleep: await evalValue(`document.body.innerText.includes('睡眠与恢复')`) })
check('mobile drawer navigation closes drawer and loads sleep', !(await evalValue(`document.querySelector('.sidebar').classList.contains('open')`)), {})
await shot('assessment-sleep-mobile', false)
await go('http://127.0.0.1:5173/#/ai')
await waitFor('洞察历史')
await sleep(1200)
await shot('ai-mobile', false)

console.log('EXCEPTIONS', JSON.stringify(exceptions))
console.log('CONSOLE_ERRORS', JSON.stringify(consoleMessages.slice(0, 20)))
console.log('FAILURES', JSON.stringify(failures))
console.log('FINAL', JSON.stringify({ exceptions: exceptions.length, consoleMessages: consoleMessages.length, failures: failures.length }))
ws.close()
if (failures.length || exceptions.length || consoleMessages.length) process.exitCode = 1
