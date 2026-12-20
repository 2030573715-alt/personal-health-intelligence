// V3.2 browser smoke: requires Vite at 127.0.0.1:5173 + backend 8000 + Chrome CDP 9222.
// The home page is three layers: a one-line conclusion, the weighted score
// donut, and 2-3 change cards. Scores come from the backend; nothing here
// recomputes them.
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
/* about:blank first: a hash-only change to the URL already open does not
   reload, and the page would keep whatever the last run left on it */
async function go(hash) { await send('Page.navigate', { url: 'about:blank' }); await sleep(150); await send('Page.navigate', { url: `http://127.0.0.1:5173/${hash}` }); await sleep(1600); await ev('window.scrollTo(0,0)') }
async function shot(name) { const m = await send('Page.getLayoutMetrics'); const s = m.cssContentSize; const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: Math.ceil(s.width), height: Math.ceil(s.height), scale: 1 } }); fs.writeFileSync(`${outDir}/${name}.png`, Buffer.from(r.data, 'base64')); console.log('SHOT', name) }
function check(name, ok, detail) { console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail === undefined ? '' : ' :: ' + JSON.stringify(detail))); if (!ok) failures.push(name) }
async function state() { return JSON.parse(await ev(`JSON.stringify({url:location.href,innerWidth,innerHeight,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth,textLength:document.body.innerText.length,loading:document.body.innerText.includes('正在加载'),errorText:document.body.innerText.includes('加载失败'),hasCanvas:!!document.querySelector('.metric-chart canvas')})`)) }

/* the ring as the browser sees it: one entry per slice, with the geometry
   read back from the path itself (the drawing's centre is 180,160) */
const RING = `JSON.stringify(Array.from(document.querySelectorAll('.donut-slice')).map((p) => {
  const cs = getComputedStyle(p);
  const n = (p.getAttribute('d').match(/-?\\d+(\\.\\d+)?/g) || []).map(Number);
  const pts = []; for (let k = 0; k + 1 < n.length; k += 2) pts.push([n[k], n[k + 1]]);
  const turn = ([x, y]) => ((Math.atan2(y - 160, x - 180) * 180) / Math.PI + 90 + 360) % 360;
  const reach = ([x, y]) => Math.hypot(x - 180, y - 160);
  const outer = pts.filter((q) => reach(q) > 117.99).map(turn);
  const box = p.getBoundingClientRect();
  const from = Math.min(...outer), to = Math.max(...outer);
  return { label: p.getAttribute('aria-label'), pressed: p.getAttribute('aria-pressed'), dim: p.classList.contains('is-dim'), empty: p.classList.contains('is-empty'), fill: cs.fill, strokeDash: cs.strokeDasharray, opacity: Number(cs.opacity), mid: (from + to) / 2, from, to, reach: Math.max(...pts.map(reach)), left: box.left, right: box.right };
}))`
/* rgb() → hue in degrees, so the red→amber→green order can be checked */
const HUE = (rgb) => { const [r, g, b] = rgb.match(/\d+(\.\d+)?/g).map(Number).map((v) => v / 255); const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min; if (!d) return 0; const h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4; return (h * 60 + 360) % 360 }
const MID = `JSON.stringify({ label: document.querySelector('.donut-fig')?.getAttribute('aria-label'), name: document.querySelector('.donut-name')?.textContent.trim(), rating: document.querySelector('.donut-rating')?.textContent.trim() ?? null, keys: Array.from(document.querySelectorAll('.donut-key')).map((b) => b.textContent.trim()) })`
/* the factor area under the ring, shown for the picked dimension */
const FACTORS = `JSON.stringify({ names: Array.from(document.querySelectorAll('.factor-name')).map((n) => n.textContent.trim()), scores: Array.from(document.querySelectorAll('.factor-score strong')).map((n) => n.textContent.trim()), unscored: document.querySelectorAll('.factor-unscored').length, notices: Array.from(document.querySelectorAll('.factors .notice')).map((n) => n.textContent.trim()), changes: document.querySelectorAll('.change-card').length })`
/* what the backend stores for a dimension, ordered the way the page orders it */
async function storedFactors(dim) {
  const d = await (await fetch(`http://127.0.0.1:8000/api/v1/v3/assessments/${dim}`)).json()
  return [...d.factors]
    .sort((a, b) => Number(b.included_in_dimension) - Number(a.included_in_dimension) || b.weight - a.weight)
    .slice(0, 3)
}
const HOME_TEXT = `document.querySelector('.v3-home')?.innerText ?? ''`

await send('Page.enable'); await send('Runtime.enable')
/* a previous run may have left dark / reduced-motion emulation on */
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })
await viewport(1440, 1100, false)

/* ── desktop home ─────────────────────────────────────────────────────── */
await go('#/dashboard')
check('home: conclusion line arrives', await waitFor('最值得关注'))
let s = await state(); console.log('desktop/dashboard', JSON.stringify(s))
await waitFor(`document.querySelectorAll('.donut-slice').length === 4 && Array.from(document.querySelectorAll('.donut-slice')).every((p) => Number(getComputedStyle(p).opacity) > 0.99)`, 6000)
const ring = JSON.parse(await ev(RING))
const mid = JSON.parse(await ev(MID))
console.log('ring', JSON.stringify(ring)); console.log('mid', JSON.stringify(mid))
const homeText = await ev(HOME_TEXT)
console.log('home text', JSON.stringify(homeText))

check('home: four slices, real scores, no overflow', ring.length === 4 && !s.loading && !s.errorText && s.scrollWidth <= s.innerWidth && homeText.includes('69.0'), { slices: ring.length, scrollWidth: s.scrollWidth, innerWidth: s.innerWidth })
check('home: slice angles follow the weights 40/30/20/10', (() => {
  /* mid-angles 72/198/288/342, and each outer arc is its span (144/108/72/36)
     less the two rounded corners (about 6° each) */
  const mid = [72, 198, 288, 342]; const span = [144, 108, 72, 36]
  return ring.length === 4 && ring.every((r, i) => Math.abs(r.mid - mid[i]) < 0.5 && Math.abs((r.to - r.from) - (span[i] - 12.11)) < 0.5)
})(), ring.map((r) => [r.label.slice(0, 2), Number(r.mid?.toFixed(1)), Number(r.from?.toFixed(1)), Number(r.to?.toFixed(1))]))
check('home: the overall score is shown once, in the middle', mid.label === '总分 69.0' && mid.name === '总分' && mid.rating === null, mid)
check('home: every dimension figure is on its own key only', mid.keys.join('|') === '恢复65.4|运动81.3|行为62.5|压力59.4', mid.keys)
check('home: 10-second read: score, rating, worst dimension, data date, all above the fold', (() => {
  const scores = mid.keys.map((k) => [k.slice(0, 2), Number(k.slice(2))])
  const worst = scores.reduce((a, b) => (b[1] < a[1] ? b : a))[0]
  return homeText.includes('一般') && worst === '压力' && homeText.includes('压力') && homeText.includes('数据截至 2026-12-16')
})() && (await ev(`document.querySelector('.donut-date').getBoundingClientRect().bottom <= innerHeight && Array.from(document.querySelectorAll('.donut-key')).every((b) => b.getBoundingClientRect().bottom <= innerHeight)`)), { keys: mid.keys, fold: await ev(`innerHeight`) })
check('home: the rating is not repeated inside the ring', !mid.label.includes('一般') && !mid.label.includes('比较健康'), mid.label)
/* the footer is one line of text now, not a row of spans */
check('home: no process labels, no long explanation, one disclaimer line', !/维度有效|数据覆盖 \d|不是临床量表|不是疾病风险|有效 \d+\/\d+ 天|连续 \d+ 天/.test(homeText) && (await ev(`document.querySelector('.app-footer').innerText.trim().split('\\n').length`)) === 1 && await ev(`document.querySelector('.app-footer').innerText.includes('不提供医疗诊断')`), { footer: await ev(`document.querySelector('.app-footer').innerText`) })
check('home: 2-3 change cards with value, comparison and direction only', (await ev(`document.querySelectorAll('.change-card').length`)) === 3 && (await ev(`document.querySelectorAll('.change-why').length`)) === 0 && homeText.includes('上一周期') && homeText.includes('走弱'), await ev(`Array.from(document.querySelectorAll('.change-card')).map((c) => c.innerText.replace(/\\n+/g, ' / '))`))
check('home: colours run red to green by score', (() => {
  const byScore = ring.map((r) => [Number(r.label.match(/([\d.]+)$/)[1]), HUE(r.fill)]).sort((a, b) => a[0] - b[0])
  return byScore.every(([, h], i) => i === 0 || h > byScore[i - 1][1])
})(), ring.map((r) => [r.label.slice(0, 2), r.fill, Math.round(HUE(r.fill))]))
await shot('dashboard-desktop')

/* ── pick a slice ─────────────────────────────────────────────────────── */
await ev(`document.querySelectorAll('.donut-slice')[1].dispatchEvent(new MouseEvent('click',{bubbles:true}))`)
await sleep(900)
const picked = JSON.parse(await ev(MID)); const pickedRing = JSON.parse(await ev(RING))
console.log('picked', JSON.stringify(picked))
check('picked slice: middle rolls to that dimension with its rating', picked.label === '运动与体能 81.3 比较健康' && picked.name === '运动' && picked.rating === '比较健康', picked)
check('picked slice: the others step back to one grey, the picked one keeps its colour', pickedRing[1].pressed === 'true' && [0, 2, 3].every((i) => pickedRing[i].dim) && pickedRing[1].fill !== pickedRing[0].fill, pickedRing.map((r) => [r.pressed, r.dim, r.fill]))
check('picked slice: its own key hands the figure to the middle', picked.keys[1] === '运动', picked.keys)
/* the change cards make way for the picked dimension's factors */
const exerciseFactors = JSON.parse(await ev(FACTORS))
const exerciseStored = await storedFactors('exercise')
console.log('exercise factors', JSON.stringify(exerciseFactors))
check('picked slice: the area under the ring becomes that dimension\'s factors', exerciseFactors.changes === 0 && exerciseFactors.names.length === 3 && exerciseFactors.scores.length === 3 && (await state()).url.includes('dimension=exercise'), exerciseFactors)
/* compared with what the API stores, so the check cannot pass on a hard-coded list */
check('picked slice: the factors are the stored ones, in weight order, with their stored scores',
  exerciseFactors.names.join('|') === exerciseStored.map((f) => f.factor_name).join('|') &&
  exerciseFactors.scores.join('|') === exerciseStored.map((f) => f.score.toFixed(1)).join('|'),
  { shown: exerciseFactors, stored: exerciseStored.map((f) => [f.factor_name, f.score]) })
await shot('dashboard-picked-desktop')

/* ── pick again: back to the total ────────────────────────────────────── */
await ev(`document.querySelectorAll('.donut-slice')[1].dispatchEvent(new MouseEvent('click',{bubbles:true}))`)
await sleep(900)
const back = JSON.parse(await ev(MID))
check('picked again: settles back to the overall score and the change cards', back.label === '总分 69.0' && back.name === '总分' && back.keys.join('|') === '恢复65.4|运动81.3|行为62.5|压力59.4' && (await ev(`document.querySelectorAll('.change-card').length`)) === 3 && !(await state()).url.includes('dimension='), back)

/* ── a real pointer: hit testing, hover swell, the lifted slice on top ──── */
/* a point inside a slice, by its mid-angle, in client coordinates */
const at = async (deg, radius = 90) => JSON.parse(await ev(`(() => { const r = document.querySelector('.donut-plot svg').getBoundingClientRect(); const k = r.width / 360; const a = (${deg} - 90) * Math.PI / 180; return JSON.stringify([r.left + (180 + Math.cos(a) * ${radius}) * k, r.top + (160 + Math.sin(a) * ${radius}) * k]) })()`))
/* what the browser itself would send to: the element under a point */
const under = async ([x, y]) => ev(`(() => { const el = document.elementFromPoint(${x}, ${y}); return el ? (el.getAttribute('aria-label') || el.getAttribute('class') || el.tagName) : null })()`)
/* a move carries no button; a press and a release are two events */
async function move([x, y]) { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 }) }
async function tap([x, y]) {
  await move([x, y])
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 })
}

await move([5, 5]); await sleep(600)
await move(await at(288)); await sleep(800)
const hovered = JSON.parse(await ev(RING))
check('hover swells the slice under the pointer, and only that one', hovered[2].reach > 118.5 && [0, 1, 3].every((i) => hovered[i].reach < 118.5) && hovered.every((r) => r.pressed === 'false'), hovered.map((r) => +r.reach.toFixed(1)))
await tap(await at(288)); await sleep(1000)
check('a real click on a slice picks it', (JSON.parse(await ev(MID))).name === '行为', JSON.parse(await ev(MID)))
/* the lifted slice is drawn again on top, and it takes the pointer too: out
   past the ring's own radius there is only the lifted slice to hit */
const out = await at(288, 132)
check('the lifted slice is on top where it has grown out past the ring', (await under(out)) === 'donut-cap', { hit: await under(out) })
await tap(out); await sleep(1000)
check('a click on the lifted slice settles it back', (JSON.parse(await ev(MID))).name === '总分', JSON.parse(await ev(MID)))
await tap(await at(342)); await sleep(1000)
check('a click on a neighbour while one is lifted picks the neighbour', (JSON.parse(await ev(MID))).name === '压力', JSON.parse(await ev(MID)))
await move([5, 5]); await tap(await at(0, 40)); await sleep(1000)
check('a click in the hole settles it back', (JSON.parse(await ev(MID))).name === '总分', JSON.parse(await ev(MID)))

/* ── keyboard path ────────────────────────────────────────────────────── */
await ev(`document.querySelectorAll('.donut-key')[3].click()`); await sleep(700)
const viaKey = JSON.parse(await ev(MID))
check('key under the ring picks a dimension too', viaKey.name === '压力' && viaKey.label === '心理与压力状态 59.4 一般', viaKey)
await ev(`document.querySelector('.donut-plot').dispatchEvent(new MouseEvent('click',{bubbles:true}))`); await sleep(700)
check('a tap on the hole settles it back', (JSON.parse(await ev(MID))).name === '总分')
await ev(`document.querySelectorAll('.donut-slice')[0].focus()`)
await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
await sleep(700)
check('Enter on a focused slice picks it', (JSON.parse(await ev(MID))).name === '恢复')

/* ── the four dimensions, from the ring ───────────────────────────────── */
/* a retired page address must land on Now with that dimension picked, and
   Back must not walk back through it */
for (const dim of ['recovery', 'exercise', 'behavior', 'stress']) {
  await go(`#/assessment/${dim}`)
  await waitFor(`document.querySelectorAll('.factor-name').length > 0`, 8000)
  s = await state(); console.log('desktop/dimension/' + dim, JSON.stringify(s))
  const f = JSON.parse(await ev(FACTORS))
  check(`an old link to ${dim} opens Now with that dimension picked`, s.url.includes('#/dashboard?dimension=' + dim) && (JSON.parse(await ev(MID))).name !== '总分' && f.names.length === 3 && s.scrollWidth <= s.innerWidth && !s.errorText, { url: s.url, f })
  if (dim === 'stress') check('stress shows its own auxiliary-inference caveat', f.notices.some((n) => n.includes('辅助推断')) && !f.notices.some((n) => n.includes('临床量表')), f.notices)
  await shot(`now-${dim}-desktop`)
}
/* picking through the dimensions must not fill the history */
await go('#/dashboard'); await waitFor('最值得关注')
const depthBefore = await ev('history.length')
for (const dim of ['recovery', 'exercise', 'behavior', 'stress']) {
  await ev(`document.querySelectorAll('.donut-key')[['recovery','exercise','behavior','stress'].indexOf('${dim}')].click()`); await sleep(400)
}
await sleep(900)
check('picking through four dimensions adds no history entries', (await ev('history.length')) === depthBefore && (JSON.parse(await ev(MID))).name === '压力' && (await state()).url.includes('dimension=stress'), { before: depthBefore, after: await ev('history.length') })

await go('#/metric/hrv_sdnn?window=90'); await waitFor('每日值走势')
s = await state(); console.log('metric/hrv_sdnn', JSON.stringify(s))
check('metric drilldown has real ECharts chart and window tabs', s.hasCanvas && s.scrollWidth <= s.innerWidth && (await ev(`document.querySelectorAll('.window-tab').length`)) === 5, s)
await shot('metric-hrv-desktop')
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('7 天')).click()`); await sleep(1500)
check('metric window switch updates URL', (await state()).url.includes('window=7'), (await state()).url)
await ev(`document.querySelector('.change-card')?.click()`); await sleep(200)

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

/* ── mobile pass ──────────────────────────────────────────────────────── */
await viewport(390, 844, true)
const routes = [['dashboard', '#/dashboard', '最值得关注'], ['longevity', '#/longevity?window=90', '长期趋势'], ['recovery', '#/assessment/recovery', '最值得关注'], ['stress', '#/assessment/stress', '最值得关注'], ['metric', '#/metric/hrv_sdnn?window=90', '每日值走势'], ['ai', '#/ai', 'AI 洞察与对话'], ['profile', '#/profile', '健康档案']]
for (const [name, hash, marker] of routes) {
  await go(hash); await waitFor(marker); s = await state(); console.log('mobile/' + name, JSON.stringify(s)); check(`mobile ${name}: no horizontal overflow`, s.scrollWidth <= s.innerWidth && !s.errorText, {scrollWidth:s.scrollWidth,innerWidth:s.innerWidth})
}
await go('#/dashboard'); await waitFor('最值得关注'); await sleep(1200)
const mRing = JSON.parse(await ev(RING))
check('mobile: four slices, all inside the viewport', mRing.length === 4 && mRing.every((r) => r.left >= -1 && r.right <= 391), mRing.map((r) => [Math.round(r.left), Math.round(r.right)]))
await shot('dashboard-mobile')
/* a real press at the slice's centre, where a finger would land */
await tap(await at(198)); await sleep(1000)
const mPicked = JSON.parse(await ev(MID))
check('mobile: tapping a slice shows that dimension in the middle and its factors below', mPicked.name === '运动' && mPicked.label === '运动与体能 81.3 比较健康' && (await ev(`document.querySelectorAll('.factor-name').length`)) === 3 && (await state()).scrollWidth <= (await state()).innerWidth, mPicked)
await shot('dashboard-picked-mobile')

/* ── canvas and reduced motion ────────────────────────────────────────── */
/* There is no dark theme in V4.0: the palette is a white canvas with light
   glass cards. What is checked here is that a dark preference changes
   nothing, and that reduced motion still lands the ring at once. */
await viewport(1440, 1100, false)
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }, { name: 'prefers-reduced-motion', value: 'reduce' }] })
await go('#/dashboard'); await waitFor('最值得关注'); await sleep(600)
const dark = JSON.parse(await ev(`JSON.stringify({dark:matchMedia('(prefers-color-scheme: dark)').matches, reduced:matchMedia('(prefers-reduced-motion: reduce)').matches, canvas:getComputedStyle(document.documentElement).getPropertyValue('--color-canvas').trim(), body:getComputedStyle(document.body).backgroundColor, glass:getComputedStyle(document.querySelector('.glass-card')).backgroundColor, transition:getComputedStyle(document.querySelector('.donut-slice')).transitionDuration, landed:Array.from(document.querySelectorAll('.donut-slice')).every((p)=>Number(getComputedStyle(p).opacity)>0.99)})`))
console.log('theme', JSON.stringify(dark))
check('the canvas stays pure white and the cards stay light under a dark preference', dark.dark && dark.canvas === '#ffffff' && dark.body === 'rgb(255, 255, 255)' && dark.glass === 'rgba(255, 255, 255, 0.72)', dark)
check('reduced-motion media takes effect and the ring is already at rest', dark.reduced && dark.landed && !dark.transition.includes('0.26s'), dark)
const before = await ev(`Array.from(document.querySelectorAll('.donut-slice')).map((p)=>p.getAttribute('d')).join('|')`)
await ev(`document.querySelectorAll('.donut-slice')[2].dispatchEvent(new MouseEvent('click',{bubbles:true}))`)
await sleep(300)
const after = await ev(`Array.from(document.querySelectorAll('.donut-slice')).map((p)=>p.getAttribute('d')).join('|')`)
check('reduced motion: the pick is placed at once and does not keep moving', after !== before && (JSON.parse(await ev(MID))).name === '行为' && (await ev(`Array.from(document.querySelectorAll('.donut-slice')).map((p)=>p.getAttribute('d')).join('|')`)) === after, JSON.parse(await ev(MID)))
await shot('dashboard-reduced-motion-desktop')
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('CONSOLE_ERRORS', JSON.stringify(consoleErrors)); console.log('FAILURES', JSON.stringify(failures)); console.log('FINAL', JSON.stringify({failures:failures.length, exceptions:exceptions.length, consoleErrors:consoleErrors.length}))
ws.close(); if (failures.length || exceptions.length || consoleErrors.length) process.exitCode = 1
