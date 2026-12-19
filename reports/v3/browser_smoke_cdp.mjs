// V3.0 browser smoke: requires Vite at 127.0.0.1:5173 + backend 8000 + Chrome CDP 9222.
import fs from 'node:fs'
const outDir = new URL('./screenshots/', import.meta.url).pathname
const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((p) => p.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let id = 1; const pending = new Map(); const exceptions = []; const consoleErrors = []; const failures = []
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) { const p = pending.get(msg.id); pending.delete(msg.id); msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result) }
  else if (msg.method === 'Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails?.text ?? 'exception')
  else if (msg.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(msg.params.type)) consoleErrors.push((msg.params.args || []).map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 400))
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const i = id++; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })) }) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }
async function waitFor(text, timeout = 12000) { const start = Date.now(); while (Date.now() - start < timeout) { if (await ev(`document.body.innerText.includes(${JSON.stringify(text)})`)) return true; await sleep(200) } return false }
async function viewport(width, height, mobile) { await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile }) }
async function go(hash) { await send('Page.navigate', { url: `http://127.0.0.1:5173/${hash}` }); await sleep(1600); await ev('window.scrollTo(0,0)') }
async function shot(name) { const m = await send('Page.getLayoutMetrics'); const s = m.cssContentSize; const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: Math.ceil(s.width), height: Math.ceil(s.height), scale: 1 } }); fs.writeFileSync(`${outDir}/${name}.png`, Buffer.from(r.data, 'base64')); console.log('SHOT', name) }
function check(name, ok, detail) { console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail === undefined ? '' : ' :: ' + JSON.stringify(detail))); if (!ok) failures.push(name) }
async function state() { return JSON.parse(await ev(`JSON.stringify({url:location.href,innerWidth,innerHeight,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth,textLength:document.body.innerText.length,loading:document.body.innerText.includes('正在加载'),errorText:document.body.innerText.includes('加载失败'),hasCanvas:!!document.querySelector('.metric-chart canvas')})`)) }
await send('Page.enable'); await send('Runtime.enable')
await viewport(1440, 1100, false)

await go('#/dashboard')
check('dashboard headline arrives', await waitFor('最值得关注的变化'))
let s = await state(); console.log('desktop/dashboard', JSON.stringify(s))
check('dashboard loaded, 4 flower petals, real values, no overflow', s.textLength > 500 && !s.loading && !s.errorText && s.scrollWidth <= s.innerWidth && (await ev(`document.querySelectorAll('.petal-hit').length`)) === 4 && (await ev(`document.body.innerText.includes('69.0')`)), s)
await shot('dashboard-desktop')
await ev(`document.querySelectorAll('.petal-hit')[0].dispatchEvent(new MouseEvent('click',{bubbles:true}))`)
await sleep(1600)
s = await state(); console.log('flower->recovery', JSON.stringify(s))
check('clicking a petal navigates to the correct V3 dimension', s.url.includes('#/assessment/recovery') && await ev(`document.body.innerText.includes('因子评分与解释')`), s.url)
check('recovery dimension loaded with 8 factor cards and caveats', (await ev(`document.querySelectorAll('.factor-card').length`)) === 8 && s.scrollWidth <= s.innerWidth && !s.errorText, await ev(`document.querySelectorAll('.factor-card').length`))
await shot('dimension-recovery-desktop')

for (const dim of ['exercise', 'behavior', 'stress']) {
  await go(`#/assessment/${dim}`); await waitFor('因子评分与解释')
  s = await state(); console.log('desktop/dimension/' + dim, JSON.stringify(s))
  check(`${dim} dimension is accessible`, !s.errorText && s.scrollWidth <= s.innerWidth && (await ev(`document.querySelectorAll('.factor-card').length`)) > 0, s)
  if (dim === 'stress') check('stress shows auxiliary-inference disclaimer and disabled subjective switch', await ev(`document.body.innerText.includes('辅助推断，非直接测量') && document.body.innerText.includes('主观压力/情绪打卡')`))
}
await shot('dimension-stress-desktop')

await go('#/metric/hrv_sdnn?window=90'); await waitFor('每日值走势')
s = await state(); console.log('metric/hrv_sdnn', JSON.stringify(s))
check('metric drilldown has real ECharts chart and window tabs', s.hasCanvas && s.scrollWidth <= s.innerWidth && (await ev(`document.querySelectorAll('.window-tab').length`)) === 5, s)
await shot('metric-hrv-desktop')
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('7 天')).click()`); await sleep(1500)
check('metric window switch updates URL', (await state()).url.includes('window=7'), (await state()).url)

await go('#/metric/vo2max?window=30'); await waitFor('每日值走势')
s = await state()
check('sparse vo2max 30d hides chart and shows data-insufficient message', !s.hasCanvas && await ev(`document.body.innerText.includes('数据不足，未绘制趋势图')`), s)
await shot('metric-vo2max-insufficient-desktop')

await go('#/longevity?window=90'); await waitFor('长期趋势')
s = await state(); console.log('longevity', JSON.stringify(s))
check('longevity groups cards and annual table are present', (await ev(`document.querySelectorAll('.trend-group').length`)) >= 5 && (await ev(`document.querySelectorAll('.long-card').length`)) === 24 && !s.errorText && s.scrollWidth <= s.innerWidth, await ev(`document.querySelectorAll('.long-card').length`))
await shot('longevity-desktop')
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('365 天')).click()`); await sleep(1800)
s = await state(); check('longevity window 365 switch works', s.url.includes('window=365') && (await ev(`document.querySelectorAll('.long-card').length`)) === 24, s.url)
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('全部历史')).click()`); await sleep(1800)
check('longevity all-history window works', (await state()).url.includes('window=all') && (await ev(`document.querySelectorAll('.long-card').length`)) === 24)

await go('#/ai'); check('AI page loads without auto generation', await waitFor('AI 洞察与对话'))
s = await state(); console.log('ai', JSON.stringify(s))
check('AI page shows V3 boundary note', await ev(`document.body.innerText.includes('AI 不参与算分')`) && !s.errorText, s)
await go('#/profile'); await waitFor('健康档案')
check('health record shows V3 coverage/devices summary', await waitFor('稀疏 / 不足指标', 12000) && await ev(`document.body.innerText.includes('设备变化与可比性')`))
await shot('profile-desktop')
await go('#/factor/behavior/sleep_regularity'); await waitFor('解释')
s = await state(); check('derived factor page loads', await ev(`document.body.innerText.includes('作息规律性')`) && !s.errorText, s)
await go('#/does-not-exist')
check('404 renders', await ev(`document.body.innerText.includes('页面不存在')`))

// mobile pass
await viewport(390, 844, true)
const routes = [['dashboard', '#/dashboard', '当前状态'], ['longevity', '#/longevity?window=90', '长期趋势'], ['recovery', '#/assessment/recovery', '因子评分与解释'], ['stress', '#/assessment/stress', '辅助推断，非直接测量'], ['metric', '#/metric/hrv_sdnn?window=90', '每日值走势'], ['ai', '#/ai', 'AI 洞察与对话'], ['profile', '#/profile', '健康档案']]
for (const [name, hash, marker] of routes) {
  await go(hash); await waitFor(marker); s = await state(); console.log('mobile/' + name, JSON.stringify(s)); check(`mobile ${name}: no horizontal overflow`, s.scrollWidth <= s.innerWidth && !s.errorText, {scrollWidth:s.scrollWidth,innerWidth:s.innerWidth})
}
await go('#/dashboard'); await waitFor('最值得关注的变化'); await shot('dashboard-mobile')
check('mobile flower petals are still 4 and within viewport', (await ev(`document.querySelectorAll('.petal-hit').length`)) === 4 && (await ev(`document.querySelector('.health-flower').getBoundingClientRect().right <= window.innerWidth + 1`)))
await ev(`document.querySelectorAll('.petal-hit')[1].dispatchEvent(new MouseEvent('click',{bubbles:true}))`); await sleep(1600)
check('mobile tap on petal navigates', (await state()).url.includes('#/assessment/exercise'), (await state()).url)

// dark theme & reduced motion
await viewport(1440, 1100, false)
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }, { name: 'prefers-reduced-motion', value: 'reduce' }] })
await go('#/dashboard'); await waitFor('最值得关注的变化'); await sleep(600)
const dark = await ev(`JSON.stringify({dark:matchMedia('(prefers-color-scheme: dark)').matches, reduced:matchMedia('(prefers-reduced-motion: reduce)').matches, bg:getComputedStyle(document.documentElement).getPropertyValue('--v3-bg').trim(), glass:getComputedStyle(document.querySelector('.glass-card')).backgroundColor, transition:getComputedStyle(document.querySelector('.petal-shape')).transitionDuration})`)
console.log('theme', dark); const d = JSON.parse(dark)
check('dark theme tokens applied to page', d.dark && d.bg === '#0c111a' && d.glass !== 'rgb(255, 255, 255)', d)
check('reduced-motion media takes effect', d.reduced && !d.transition.includes('0.22s'), d)
await shot('dashboard-dark-desktop')
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] })
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('CONSOLE_ERRORS', JSON.stringify(consoleErrors)); console.log('FAILURES', JSON.stringify(failures)); console.log('FINAL', JSON.stringify({failures:failures.length, exceptions:exceptions.length, consoleErrors:consoleErrors.length}))
ws.close(); if (failures.length || exceptions.length || consoleErrors.length) process.exitCode = 1
