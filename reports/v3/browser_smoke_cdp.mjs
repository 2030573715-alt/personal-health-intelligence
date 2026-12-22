// V4.0 browser smoke: requires Vite at 127.0.0.1:5173 + backend 8000 + Chrome CDP 9222.
// The home page is three layers: a one-line conclusion, the weighted score
// ring with its detail panel, and 2-3 change cards (or the picked dimension's
// factors). Scores come from the backend; nothing here recomputes them.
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
/* The viewport as a phone shows it. A full-page capture stitches the whole
   document together and paints the fixed bottom rail wherever the stitching
   puts it, which looks like the rail covering content when it never does. */
async function shotViewport(name) { const r = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(`${outDir}/${name}.png`, Buffer.from(r.data, 'base64')); console.log('SHOT', name) }
function check(name, ok, detail) { console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail === undefined ? '' : ' :: ' + JSON.stringify(detail))); if (!ok) failures.push(name) }
async function state() { return JSON.parse(await ev(`JSON.stringify({url:location.href,innerWidth,innerHeight,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth,textLength:document.body.innerText.length,loading:document.body.innerText.includes('正在加载'),errorText:document.body.innerText.includes('加载失败'),hasCanvas:!!document.querySelector('.metric-chart canvas')})`)) }

/* the ring as the browser sees it: one entry per segment, with the geometry
   read back from the path itself (the drawing's centre is 180,160). The paths
   never change, so these angles are the ones the weights give, before any
   turn. */
const RING = `JSON.stringify(Array.from(document.querySelectorAll('.ring-segment')).map((g) => {
  const p = g.querySelector('.ring-shape');
  const hit = g.querySelector('.ring-hit');
  const cs = getComputedStyle(p);
  const n = (p.getAttribute('d').match(/-?\\d+(\\.\\d+)?/g) || []).map(Number);
  const pts = []; for (let k = 0; k + 1 < n.length; k += 2) pts.push([n[k], n[k + 1]]);
  const turn = ([x, y]) => ((Math.atan2(y - 160, x - 180) * 180) / Math.PI + 90 + 360) % 360;
  const reach = ([x, y]) => Math.hypot(x - 180, y - 160);
  const outer = pts.filter((q) => reach(q) > 117.99).map(turn);
  const box = p.getBoundingClientRect();
  const from = Math.min(...outer), to = Math.max(...outer);
  return { label: hit.getAttribute('aria-label'), pressed: hit.getAttribute('aria-pressed'), dim: g.classList.contains('is-dim'), empty: g.classList.contains('is-empty'), fill: cs.fill, strokeDash: cs.strokeDasharray, opacity: Number(cs.opacity), mid: (from + to) / 2, from, to, reach: Math.max(...pts.map(reach)), left: box.left, right: box.right };
}))`
const MID = `JSON.stringify({ label: document.querySelector('.ring-figure')?.getAttribute('aria-label'), name: document.querySelector('.ring-name')?.textContent.trim(), keys: Array.from(document.querySelectorAll('.ring-key')).map((b) => b.textContent.trim()) })`
/* where the ring, the connector and the panel are on screen, and how far the
   drawing has been turned */
const GEOM = `JSON.stringify((function () {
  var stage = document.querySelector('.overview-stage').getBoundingClientRect();
  var svg = document.querySelector('.ring-svg').getBoundingClientRect();
  var k = svg.width / 360;
  var m = new DOMMatrix(getComputedStyle(document.querySelector('.ring-turn')).transform);
  var angle = Math.round(Math.atan2(m.b, m.a) * 180 / Math.PI * 100) / 100;
  var slide = new DOMMatrix(getComputedStyle(document.querySelector('.ring')).transform);
  var panel = document.querySelector('.overview-panel');
  var line = document.querySelector('.connector-line');
  var n = line ? (line.getAttribute('d').match(/-?\\d+(\\.\\d+)?/g) || []).map(Number) : [];
  return {
    scale: k, turnDeg: angle, slideX: slide.e,
    centreX: svg.left + 180 * k, centreY: svg.top + 160 * k,
    stageLeft: stage.left, stageWidth: stage.width,
    connector: line ? { open: document.querySelector('.connector').classList.contains('is-open'), opacity: Number(getComputedStyle(document.querySelector('.connector')).opacity), dash: getComputedStyle(line).strokeDashoffset, fromX: stage.left + n[0], fromY: stage.top + n[1], toX: stage.left + n[6], toY: stage.top + n[7] } : null,
    panel: panel ? { open: panel.classList.contains('is-open'), left: panel.getBoundingClientRect().left, textLeft: panel.querySelector('.detail-name').getBoundingClientRect().left, name: panel.querySelector('.detail-name').textContent.trim(), rating: panel.querySelector('.detail-rating').textContent.trim(), bar: panel.querySelector('.energy-fill').style.transform, panelText: panel.innerText.replace(/\\n+/g, ' / ') } : null
  };
})())`
/* the factor area under the ring, shown for the picked dimension */
const FACTORS = `JSON.stringify({ names: Array.from(document.querySelectorAll('.factor-name')).map((n) => n.textContent.trim()), scores: Array.from(document.querySelectorAll('.factor-score strong')).map((n) => n.textContent.trim()), unscored: document.querySelectorAll('.factor-unscored').length, notices: Array.from(document.querySelectorAll('.factors .notice')).map((n) => n.textContent.trim()), changes: document.querySelectorAll('.change-card').length })`
/* what the backend stores for a dimension, ordered the way the page orders it */
async function storedFactors(dim) {
  const d = await (await fetch(`http://127.0.0.1:8000/api/v1/v3/assessments/${dim}`)).json()
  return [...d.factors]
    .sort((a, b) => Number(b.included_in_dimension) - Number(a.included_in_dimension) || b.weight - a.weight)
    .slice(0, 3)
}
/* a point that really hits segment i, found with the browser's own hit
   testing, nearest the middle of everything that hits. The ring turns and
   slides, so this is looked up again before every click. */
const hitPoint = async (i) => JSON.parse(await ev(`JSON.stringify((function () {
  var el = document.querySelectorAll('.ring-hit')[${i}];
  if (!el) return null;
  var b = el.getBoundingClientRect();
  var pts = [];
  for (var y = b.top + 2; y <= b.bottom - 2; y += 4) for (var x = b.left + 2; x <= b.right - 2; x += 4) if (document.elementFromPoint(x, y) === el) pts.push([x, y]);
  if (!pts.length) return null;
  var cx = 0, cy = 0; pts.forEach(function (p) { cx += p[0]; cy += p[1]; }); cx /= pts.length; cy /= pts.length;
  var best = pts[0], bestD = Infinity;
  pts.forEach(function (p) { var d = (p[0] - cx) * (p[0] - cx) + (p[1] - cy) * (p[1] - cy); if (d < bestD) { bestD = d; best = p; } });
  return [Math.round(best[0]), Math.round(best[1])];
})())`))
/* a point in the ring's own box that is not on any segment: the hole, or the
   air outside the band */
const blankPoint = async (dx, dy) => JSON.parse(await ev(`JSON.stringify((function () {
  var r = document.querySelector('.ring-svg').getBoundingClientRect();
  var k = r.width / 360;
  return [r.left + (180 + ${dx}) * k, r.top + (160 + ${dy}) * k];
})())`))
const under = async ([x, y]) => ev(`(() => { const el = document.elementFromPoint(${x}, ${y}); return el ? (el.getAttribute('aria-label') || el.getAttribute('class') || el.tagName) : null })()`)
/* a move carries no button; a press and a release are two events */
async function move([x, y]) { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 }) }
async function tap([x, y]) {
  await move([x, y])
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 })
}
const HOME_TEXT = `document.querySelector('.v3-home')?.innerText ?? ''`
const hexToRgb = (hex) => { const h = hex.trim().replace('#', ''); return `rgb(${parseInt(h.slice(0, 2), 16)}, ${parseInt(h.slice(2, 4), 16)}, ${parseInt(h.slice(4, 6), 16)})` }
const offTarget = (deg) => { const d = (((90 - deg) % 360) + 540) % 360 - 180; return Math.abs(d) }

await send('Page.enable'); await send('Runtime.enable')
/* A headless page can report visibilityState "hidden". In that state CSS
   transitions do not advance and computed style jumps straight to the end
   value, so anything timed from a transition would be fiction. Focus
   emulation makes the page visible; the check below refuses to measure
   without it. */
await send('Emulation.setFocusEmulationEnabled', { enabled: true })
await send('Page.bringToFront')
/* a previous run may have left dark / reduced-motion emulation on */
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })
await viewport(1440, 1100, false)

/* ── desktop home ─────────────────────────────────────────────────────── */
await go('#/dashboard')
check('home: conclusion line arrives', await waitFor('最值得关注'))
let s = await state(); console.log('desktop/dashboard', JSON.stringify(s))
await waitFor(`document.querySelectorAll('.ring-shape').length === 4 && Number(getComputedStyle(document.querySelector('.ring-svg')).opacity) > 0.99`, 8000)
const ring = JSON.parse(await ev(RING))
const mid = JSON.parse(await ev(MID))
console.log('ring', JSON.stringify(ring)); console.log('mid', JSON.stringify(mid))
const homeText = await ev(HOME_TEXT)
console.log('home text', JSON.stringify(homeText))

check('home: four segments, real scores, no overflow', ring.length === 4 && !s.loading && !s.errorText && s.scrollWidth <= s.innerWidth && homeText.includes('69.0'), { slices: ring.length, scrollWidth: s.scrollWidth, innerWidth: s.innerWidth })
check('home: segment angles follow the weights 40/30/20/10', (() => {
  /* mid-angles 72/198/288/342, and each outer arc is its span (144/108/72/36)
     less the two rounded corners (about 6° each) */
  const mid = [72, 198, 288, 342]; const span = [144, 108, 72, 36]
  return ring.length === 4 && ring.every((r, i) => Math.abs(r.mid - mid[i]) < 0.5 && Math.abs((r.to - r.from) - (span[i] - 12.11)) < 0.5)
})(), ring.map((r) => [r.label.slice(0, 2), Number(r.mid?.toFixed(1)), Number(r.from?.toFixed(1)), Number(r.to?.toFixed(1))]))
check('home: the overall score is shown once, in the middle', mid.label === '总分 69.0' && mid.name === '总分' && (homeText.match(/69\.0/g) || []).length === 1, mid)
check('home: every dimension figure is on its own key only', mid.keys.join('|') === '恢复65.4|运动81.3|行为62.5|压力59.4', mid.keys)
check('home: 10-second read: score, rating, worst dimension, data date, all above the fold', (() => {
  const scores = mid.keys.map((k) => [k.slice(0, 2), Number(k.slice(2))])
  const worst = scores.reduce((a, b) => (b[1] < a[1] ? b : a))[0]
  return homeText.includes('一般') && worst === '压力' && homeText.includes('压力') && homeText.includes('数据截至 2026-12-16')
})() && (await ev(`document.querySelector('.ring-date').getBoundingClientRect().bottom <= innerHeight && Array.from(document.querySelectorAll('.ring-key')).every((b) => b.getBoundingClientRect().bottom <= innerHeight)`)), { keys: mid.keys, fold: await ev(`innerHeight`) })
check('home: the rating is not repeated inside the ring', !mid.label.includes('一般') && !mid.label.includes('比较健康'), mid.label)
check('home: no panel and no connector at rest', (await ev(`!document.querySelector('.detail') && !document.querySelector('.connector')`)))
/* the footer is one line of text now, not a row of spans */
check('home: no process labels, no long explanation, one disclaimer line', !/维度有效|数据覆盖 \d|不是临床量表|不是疾病风险|有效 \d+\/\d+ 天|连续 \d+ 天/.test(homeText) && (await ev(`document.querySelector('.app-footer').innerText.trim().split('\\n').length`)) === 1 && await ev(`document.querySelector('.app-footer').innerText.includes('不提供医疗诊断')`), { footer: await ev(`document.querySelector('.app-footer').innerText`) })
check('home: 2-3 change cards with value, comparison and direction only', (await ev(`document.querySelectorAll('.change-card').length`)) === 3 && (await ev(`document.querySelectorAll('.change-why').length`)) === 0 && homeText.includes('上一周期') && homeText.includes('走弱'), await ev(`Array.from(document.querySelectorAll('.change-card')).map((c) => c.innerText.replace(/\\n+/g, ' / '))`))
/* a dimension's colour says which dimension it is, the same on every page;
   the score is a number and never a hue */
check('home: each segment wears its own dimension colour', await (async () => {
  const tokens = JSON.parse(await ev(`JSON.stringify(['--color-recovery', '--color-activity', '--color-behavior', '--color-mental'].map((t) => getComputedStyle(document.documentElement).getPropertyValue(t)))`))
  return ring.every((r, i) => r.fill === hexToRgb(tokens[i]))
})(), ring.map((r) => [r.label.slice(0, 2), r.fill]))
check('home: a segment carries its name, weight and score for a reader that cannot see it', ring.every((r) => /权重 \d+%/.test(r.label) && /[\d.]+ 分$/.test(r.label)), ring.map((r) => r.label))
await shot('now-default-desktop')

/* ── the hit area is wider than the drawn band ─────────────────────────── */
/* at rest the ring is centred and unturned, so a point can be placed by angle */
const at = async (deg, radius) => blankPoint(Math.cos(((deg - 90) * Math.PI) / 180) * radius, Math.sin(((deg - 90) * Math.PI) / 180) * radius)
const stressHit = (await ev(`document.querySelectorAll('.ring-hit')[3].getAttribute('aria-label')`))
check('the hit area reaches past the visible band, so a narrow segment is not a narrow target', (await under(await at(342, 126))) === stressHit && (await under(await at(342, 140))) !== stressHit, { inside: await under(await at(342, 126)), outside: await under(await at(342, 140)) })

/* ── pick a segment ────────────────────────────────────────────────────── */
await ev(`document.querySelectorAll('.ring-hit')[1].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`)
await sleep(1000)
const picked = JSON.parse(await ev(MID)); const pickedRing = JSON.parse(await ev(RING)); const geom = JSON.parse(await ev(GEOM))
console.log('picked', JSON.stringify(picked)); console.log('geom', JSON.stringify(geom))
check('picked: the middle hands over to that dimension', picked.label === '运动与体能 81.3' && picked.name === '运动', picked)
check('picked: the segment is turned to three o\'clock', offTarget(pickedRing[1].mid + geom.turnDeg) < 0.5, { mid: pickedRing[1].mid, turn: geom.turnDeg })
check('picked: the ring slides left to make room, in the same motion', geom.slideX < -100 && Math.abs(geom.centreX - (geom.stageLeft + (geom.stageWidth - 440) / 2)) < 1.5, { slideX: geom.slideX, centreX: geom.centreX })
check('picked: the others step back to one grey, the picked one keeps its colour', pickedRing[1].pressed === 'true' && [0, 2, 3].every((i) => pickedRing[i].dim) && pickedRing[1].fill !== pickedRing[0].fill, pickedRing.map((r) => [r.pressed, r.dim, r.fill]))
check('picked: its own key hands the figure to the middle', picked.keys[1] === '运动' && picked.keys.join('|') === '恢复65.4|运动|行为62.5|压力59.4', picked.keys)
check('picked: the connector runs from the segment\'s outer edge to the panel\'s left edge', geom.connector !== null && geom.connector.open && geom.connector.opacity > 0.99 && Math.abs(geom.connector.fromX - (geom.centreX + 118 * 1.04 * geom.scale)) < 1.5 && Math.abs(geom.connector.fromY - geom.centreY) < 1.5 && Math.abs(geom.connector.toX - geom.panel.left) < 1.5 && Math.abs(geom.connector.toY - geom.centreY) < 1.5 && geom.connector.toX > geom.connector.fromX, geom.connector)
check('picked: the panel opens with the dimension, its rating and a bar as long as its score', geom.panel !== null && geom.panel.open && geom.panel.name === '运动与体能' && geom.panel.rating === '比较健康' && geom.panel.bar === 'scaleX(0.8126)', geom.panel)
check('picked: the panel prints no figure the ring already shows', !/\d+\.\d/.test(geom.panel.panelText) && !geom.panel.panelText.includes('81.3'), geom.panel.panelText)
check('picked: the connector\'s dot lands on the panel\'s edge, not on its text', geom.panel.textLeft > geom.connector.toX + 3.5, { dot: geom.connector.toX, text: geom.panel.textLeft })
/* the change cards make way for the picked dimension's factors */
const exerciseFactors = JSON.parse(await ev(FACTORS))
const exerciseStored = await storedFactors('exercise')
console.log('exercise factors', JSON.stringify(exerciseFactors))
check('picked: the area under the ring becomes that dimension\'s factors', exerciseFactors.changes === 0 && exerciseFactors.names.length === 3 && exerciseFactors.scores.length === 3 && (await state()).url.includes('dimension=exercise'), exerciseFactors)
/* compared with what the API stores, so the check cannot pass on a hard-coded list */
check('picked: the factors are the stored ones, in weight order, with their stored scores',
  exerciseFactors.names.join('|') === exerciseStored.map((f) => f.factor_name).join('|') &&
  exerciseFactors.scores.join('|') === exerciseStored.map((f) => f.score.toFixed(1)).join('|'),
  { shown: exerciseFactors, stored: exerciseStored.map((f) => [f.factor_name, f.score]) })
await shot('now-exercise-desktop')

/* ── pick again: back to the total ────────────────────────────────────── */
await ev(`document.querySelectorAll('.ring-hit')[1].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`)
await sleep(1000)
const back = JSON.parse(await ev(MID)); const backGeom = JSON.parse(await ev(GEOM))
check('picked again: settles back to the overall score and the change cards', back.label === '总分 69.0' && back.name === '总分' && back.keys.join('|') === '恢复65.4|运动81.3|行为62.5|压力59.4' && (await ev(`document.querySelectorAll('.change-card').length`)) === 3 && !(await state()).url.includes('dimension='), back)
check('picked again: the ring is upright and centred, the panel closed, the connector gone', backGeom.turnDeg === 0 && backGeom.slideX === 0 && backGeom.panel !== null && !backGeom.panel.open && backGeom.connector !== null && !backGeom.connector.open && backGeom.connector.opacity < 0.01, { turn: backGeom.turnDeg, slide: backGeom.slideX, connector: backGeom.connector })

/* ── a real pointer ───────────────────────────────────────────────────── */
await move([5, 5]); await sleep(400)
let point = await hitPoint(2)
await tap(point); await sleep(1000)
check('a real click on a segment picks it', (JSON.parse(await ev(MID))).name === '行为', JSON.parse(await ev(MID)))
/* the picked segment has turned to three o'clock: its hit area is there now */
point = await hitPoint(2)
await tap(point); await sleep(1000)
check('a real click on the picked segment settles it back', (JSON.parse(await ev(MID))).name === '总分', JSON.parse(await ev(MID)))
point = await hitPoint(3)
await tap(point); await sleep(1000)
check('a real click on the narrowest segment, 10 % of the ring, picks it', (JSON.parse(await ev(MID))).name === '压力', JSON.parse(await ev(MID)))
point = await hitPoint(0)
await tap(point); await sleep(1000)
check('a real click on a neighbour while one is picked switches to it', (JSON.parse(await ev(MID))).name === '恢复', JSON.parse(await ev(MID)))
await move([5, 5]); await tap(await blankPoint(0, 0)); await sleep(1000)
check('a real click in the hole settles it back', (JSON.parse(await ev(MID))).name === '总分', JSON.parse(await ev(MID)))
await ev(`document.querySelectorAll('.ring-key')[3].click()`); await sleep(1000)
check('a key under the ring picks a dimension too', (JSON.parse(await ev(MID))).name === '压力')
await tap(await blankPoint(0, -140)); await sleep(1000)
check('a real click on the air outside the band settles it back', (JSON.parse(await ev(MID))).name === '总分', JSON.parse(await ev(MID)))

/* ── a burst: four clicks, no pause, must end on the last ─────────────── */
/* The ring turns and slides while it is clicked, so a point looked up before
   the press can be off the segment by the time the press arrives. The probe
   therefore records what the browser actually delivered each press to, and
   looks the point up again when the press missed the segment it aimed at.
   What is asserted is the ring's state after four presses that all landed;
   a press that landed on the background is a probe miss, not a ring fault. */
await ev(`(function () { window.__pressed = []; document.addEventListener('mousedown', (e) => { window.__pressed.push(Array.from(document.querySelectorAll('.ring-hit')).indexOf(e.target)); }, true); return true; })()`)
const burstLanded = []
for (let i = 0; i < 4; i++) {
  let landed = -1
  for (let attempt = 0; attempt < 4 && landed !== i; attempt++) {
    const p = await hitPoint(i)
    if (!p) break
    const seen = (await ev('window.__pressed.length'))
    await tap(p)
    const target = JSON.parse(await ev(`JSON.stringify(window.__pressed.slice(${seen}))`))[0]
    if (target === i) landed = i
  }
  burstLanded.push(landed)
  await sleep(90)
}
check('a burst: every press landed on the segment it aimed at', burstLanded.join(',') === '0,1,2,3', burstLanded)

await sleep(1300)
const burstMid = JSON.parse(await ev(MID)); const burstRing = JSON.parse(await ev(RING)); const burstGeom = JSON.parse(await ev(GEOM))
check('a burst of four clicks ends on the last segment, turned to three o\'clock', burstMid.name === '压力' && burstRing[3].pressed === 'true' && offTarget(burstRing[3].mid + burstGeom.turnDeg) < 0.5 && burstGeom.panel?.name === '心理与压力状态', { mid: burstMid, turn: burstGeom.turnDeg, panel: burstGeom.panel?.name })
await ev(`document.querySelectorAll('.ring-hit')[3].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`); await sleep(900)

/* A press that starts on one segment and releases over the next — which is
   what the ring's own turning does to a second press — must still pick the
   segment it started on. Delivering the pick on the click instead sent it to
   the ring's background, and the press was lost. */
await ev(`document.querySelectorAll('.ring-hit')[0].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`); await sleep(1200)
const straddleDown = await hitPoint(1)
await move(straddleDown); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: straddleDown[0], y: straddleDown[1], button: 'left', buttons: 1, clickCount: 1 })
await sleep(260) /* the ring is turning: the next segment is moving under the pointer */
const straddleUp = (await hitPoint(2)) ?? straddleDown
await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: straddleUp[0], y: straddleUp[1], button: 'left', buttons: 0, clickCount: 1 })
await sleep(1200)
const straddleName = (JSON.parse(await ev(MID))).name
check('a press that starts on one segment and releases over the next still picks the one it started on', straddleName === '运动', { name: straddleName, releasedOver: straddleUp })
await ev(`document.querySelectorAll('.ring-hit')[1].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`); await sleep(1000)

/* ── keyboard path ────────────────────────────────────────────────────── */
await ev(`document.querySelectorAll('.ring-hit')[0].focus()`)
await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
await sleep(900)
check('Enter on a focused segment picks it', (JSON.parse(await ev(MID))).name === '恢复')
await send('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 })
await send('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 })
await sleep(900)
check('Space on the picked segment settles it back', (JSON.parse(await ev(MID))).name === '总分')

/* ── the four dimensions, from the ring ───────────────────────────────── */
/* a retired page address must land on Now with that dimension picked, and
   Back must not walk back through it */
for (const dim of ['recovery', 'exercise', 'behavior', 'stress']) {
  await go(`#/assessment/${dim}`)
  await waitFor(`document.querySelectorAll('.factor-name').length > 0`, 8000)
  s = await state(); console.log('desktop/dimension/' + dim, JSON.stringify(s))
  const f = JSON.parse(await ev(FACTORS)); const g = JSON.parse(await ev(GEOM)); const r = JSON.parse(await ev(RING)); const m = JSON.parse(await ev(MID))
  const i = ['recovery', 'exercise', 'behavior', 'stress'].indexOf(dim)
  check(`an old link to ${dim} opens Now with that dimension picked`, s.url.includes('#/dashboard?dimension=' + dim) && m.name !== '总分' && f.names.length === 3 && s.scrollWidth <= s.innerWidth && !s.errorText, { url: s.url, f })
  check(`${dim}: turned to three o'clock, panel open, bar as long as the score`, offTarget(r[i].mid + g.turnDeg) < 0.5 && g.panel?.open && g.panel.name === r[i].label.slice(0, 4) + r[i].label.slice(4).split('，')[0] && g.connector?.open, { turn: g.turnDeg, panel: g.panel?.name, bar: g.panel?.bar })
  if (dim === 'stress') check('stress shows its own auxiliary-inference caveat', f.notices.some((n) => n.includes('辅助推断')) && !f.notices.some((n) => n.includes('临床量表')), f.notices)
  await shot(`now-${dim}-desktop`)
}
/* picking through the dimensions must not fill the history */
await go('#/dashboard'); await waitFor('最值得关注')
const depthBefore = await ev('history.length')
for (const dim of ['recovery', 'exercise', 'behavior', 'stress']) {
  await ev(`document.querySelectorAll('.ring-key')[['recovery','exercise','behavior','stress'].indexOf('${dim}')].click()`); await sleep(400)
}
await sleep(900)
check('picking through four dimensions adds no history entries', (await ev('history.length')) === depthBefore && (JSON.parse(await ev(MID))).name === '压力' && (await state()).url.includes('dimension=stress'), { before: depthBefore, after: await ev('history.length') })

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

/* ── Trends: the charts, and what they must not do ─────────────────────── */
await go('#/longevity?window=90'); await waitFor('长期趋势')
s = await state(); console.log('longevity', JSON.stringify(s))
const TRENDS = `JSON.stringify({
  cards: document.querySelectorAll('.trend-card').length,
  empty: document.querySelectorAll('.trend-card.is-empty').length,
  drawn: document.querySelectorAll('.trend-card canvas').length,
  titles: Array.from(document.querySelectorAll('.trend-card h3')).map((h) => h.textContent),
  emptyTitles: Array.from(document.querySelectorAll('.trend-card.is-empty h3')).map((h) => h.textContent),
  /* a section with more than three cards is a ring, and the rest are grids */
  sections: Array.from(document.querySelectorAll('.trend-group')).map((g) => ({
    label: g.querySelector('h2').textContent.trim(),
    cards: g.querySelectorAll('.trend-card').length,
    ring: g.querySelectorAll('.car-slot').length,
    grid: g.querySelectorAll('.card-grid .trend-card').length,
    /* the card at the front of a ring is the first one that has data */
    front: (function () {
      var slots = Array.from(g.querySelectorAll('.car-slot'));
      if (!slots.length) return null;
      var best = slots.reduce((a, b) => (Number(b.style.zIndex || 0) > Number(a.style.zIndex || 0) ? b : a));
      return { title: (best.querySelector('h3') || {}).textContent, empty: best.querySelector('.trend-card.is-empty') !== null };
    })(),
  })),
  wide: Array.from(document.querySelectorAll('.trend-card.is-wide h3')).map((h) => h.textContent),
  figures: Array.from(document.querySelectorAll('.trend-card .figure-value')).map((f) => f.textContent),
  banded: Array.from(document.querySelectorAll('.trend-card')).filter((c) => (c.textContent || '').includes('个人基线四分位区间')).length,
  clipped: Array.from(document.querySelectorAll('.trend-card h3')).filter((h) => h.scrollWidth > h.clientWidth + 1).map((h) => h.textContent),
  shapes: Array.from(document.querySelectorAll('.trend-card .trend-chart')).map((d) => { const l = d.getAttribute('aria-label') || ''; return /柱状图/.test(l) ? 'bar' : /折线图/.test(l) ? 'line' : /点阵图/.test(l) ? 'scatter' : l.includes('每晚睡眠') ? 'stack' : l.includes('四个维度') ? 'radar' : 'other'; }),
  /* the backend's own codes for a unit; a symbol like mL/min·kg is read as
     itself and is not one of them */
  unitCode: Array.from(document.querySelectorAll('.trend-card .trend-chart')).map((d) => d.getAttribute('aria-label') || '').filter((l) => ['count/min', 'dBASPL', 'km/h'].some((code) => l.includes(code))),
})`
const trends = JSON.parse(await ev(TRENDS))
check('longevity groups cards and annual table are present', (await ev(`document.querySelectorAll('.trend-group').length`)) >= 5 && trends.cards === 23 && !s.errorText && s.scrollWidth <= s.innerWidth, { cards: trends.cards, empty: trends.empty, drawn: trends.drawn })
/* every card in the grid has a chart, and the rest say why they have none */
check('longevity: each card either draws a chart or explains why it has none', trends.drawn + trends.empty === trends.cards && trends.empty > 0, { drawn: trends.drawn, cards: trends.cards, empty: trends.empty })
/* the point of the page: the charts are not all the same shape */
check('longevity: the charts are chosen by data, not all one kind', ['bar', 'line', 'scatter', 'stack', 'radar'].every((k) => trends.shapes.includes(k)), trends.shapes.reduce((a, k) => ({ ...a, [k]: (a[k] || 0) + 1 }), {}))
/* a chart's name is read out by a screen reader, so the unit is spoken in
   Chinese rather than read as the backend's code */
check('longevity: no chart name speaks a unit as a code', trends.unitCode.length === 0, trends.unitCode)
/* one card for the night, not a card per stage */
check('longevity: the sleep stages share one card, and the routine card is an empty state', trends.titles.includes('日均睡眠时长') && !trends.titles.includes('核心睡眠') && !trends.titles.includes('深睡') && trends.emptyTitles.includes('作息规律'), { titles: trends.titles, empty: trends.emptyTitles })
check('longevity: the radar and the sleep stack take the row', trends.wide.includes('四维得分') && trends.wide.includes('日均睡眠时长'), trends.wide)
/* more than three cards go on a ring; three or fewer stay a grid */
check('longevity: a section with more than three cards is a ring, the rest are grids', trends.sections.every((s) => (s.cards > 3 ? s.ring === s.cards && s.grid === 0 : s.ring === 0 && s.grid === s.cards)), trends.sections)
/* the ring opens on a card that has something to show */
check('longevity: the front card of a ring is never an empty one', trends.sections.filter((s) => s.ring > 0).every((s) => s.front && !s.front.empty), trends.sections.filter((s) => s.ring > 0).map((s) => s.front))
check('longevity: no metric name is cut off', trends.clipped.length === 0, trends.clipped)
await shot('longevity-desktop')
/* the sleep card shows the average sleep per day, and the window before it is
   measured the same way */
const sleepFigure = JSON.parse(await ev(`JSON.stringify((function () {
  var c = Array.from(document.querySelectorAll('.trend-card')).find(function (x) { return (x.querySelector('h3') || {}).textContent === '日均睡眠时长'; });
  if (!c) return null;
  return {
    figure: (c.querySelector('.figure-value') || {}).textContent || '',
    reference: (c.querySelector('.figure-reference') || {}).textContent || '',
    change: (c.querySelector('.figure-change') || {}).textContent || '',
  };
})())`))
const sleepApi = JSON.parse(await ev(`(async function () {
  var card = await (await fetch('/api/v1/v3/longevity/cards?window=90')).json();
  var sleep = card.groups.flatMap(function (g) { return g.cards; }).find(function (c) { return c.metric === 'sleep_total'; });
  var mean = function (v) { var n = v.filter(function (x) { return x !== null; }); return n.length ? n.reduce(function (a, b) { return a + b; }, 0) / n.length : null; };
  var end = new Date(sleep.period_start + 'T00:00:00Z'); end.setUTCDate(end.getUTCDate() - 1);
  var prev = await (await fetch('/api/v1/metrics/sleep_total/series?window=90&end_date=' + end.toISOString().slice(0, 10))).json();
  return JSON.stringify({
    dailyMean: mean(sleep.sparkline.map(function (p) { return p.value; })),
    referenceMean: mean(prev.points.map(function (p) { return p.value; })),
  });
})()`))
/* the card reads in hours; the backend stores minutes */
check('longevity: the sleep card shows the average sleep per day in hours, compared the same way', sleepFigure && sleepApi.dailyMean !== null && Math.abs(Number(sleepFigure.figure.replace(/[^\d.]/g, '')) - sleepApi.dailyMean / 60) < 0.01 && Math.abs(Number(sleepFigure.reference.replace(/[^\d.]/g, '')) - sleepApi.referenceMean / 60) < 0.01, { card: sleepFigure, api: sleepApi })
/* A tooltip must print what the backend sent. The reader is pointed at a day
   with a value and the tooltip text is read back, then compared with the
   API's own value for that date. The tooltip prints two decimals, so the API
   value is compared at that precision rather than by string identity. */
await ev(`Array.from(document.querySelectorAll('.trend-card')).find((c) => (c.querySelector('h3') || {}).textContent === '静息心率').scrollIntoView({ block: 'center' })`); await sleep(400)
const hrBox = JSON.parse(await ev(`JSON.stringify((function () { var b = Array.from(document.querySelectorAll('.trend-card')).find((c) => (c.querySelector('h3') || {}).textContent === '静息心率').querySelector('canvas').getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; })())`))
await move([hrBox.x + hrBox.w * 0.5, hrBox.y + hrBox.h * 0.5]); await sleep(350)
const tipText = await ev(`(function () { var t = Array.from(document.querySelectorAll('div')).filter((d) => { var s = getComputedStyle(d); return s.position === 'absolute' && s.visibility === 'visible' && /^\\d{4}-\\d{2}-\\d{2}/.test((d.textContent || '').trim()) && (d.textContent || '').includes('静息心率'); }); return t.length ? (t[t.length - 1].textContent || '').replace(/\\s+/g, ' ').trim() : ''; })()`)
const tipDate = (tipText.match(/^\d{4}-\d{2}-\d{2}/) || [''])[0]
const tipNumber = (tipText.match(/静息心率\s*([\d,.]+)/) || ['', ''])[1].replace(/,/g, '')
const apiValue = tipDate ? await ev(`fetch('/api/v1/v3/longevity/cards?window=90').then((r) => r.json()).then((d) => { const c = d.groups.flatMap((g) => g.cards).find((x) => x.metric === 'resting_heart_rate'); const p = c.sparkline.find((x) => x.date === ${JSON.stringify(tipDate)}); return p ? p.value : null; })`) : null
check('trends: the tooltip shows the value the backend sent for that date', tipDate !== '' && apiValue !== null && Number(tipNumber) === Math.round(apiValue * 100) / 100, { tip: tipText, api: apiValue, read: tipNumber })

/* A bar chart frames the column under the pointer and steps the rest of the
   plot back. The frame is placed from the geometry the chart itself drew, so
   it has to sit on the bar the tooltip names. */
const frameCheck = JSON.parse(await ev(`JSON.stringify((function () {
  var c = Array.from(document.querySelectorAll('.trend-card')).find(function (x) { return (x.querySelector('h3') || {}).textContent === '步数'; });
  if (!c) return null;
  c.scrollIntoView({ block: 'center' });
  return true;
})())`))
await sleep(300)
const barBox = JSON.parse(await ev(`JSON.stringify((function () { var c = Array.from(document.querySelectorAll('.trend-card')).find(function (x) { return (x.querySelector('h3') || {}).textContent === '步数'; }); var b = c.querySelector('canvas').getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; })())`))
await move([barBox.x + barBox.w * 0.5, barBox.y + barBox.h * 0.55]); await sleep(400)
const frame = JSON.parse(await ev(`JSON.stringify((function () {
  var c = Array.from(document.querySelectorAll('.trend-card')).find(function (x) { return (x.querySelector('h3') || {}).textContent === '步数'; });
  var box = c.querySelector('.trend-chart-box');
  var ring = box.querySelector('.bar-ring');
  var veils = Array.from(box.querySelectorAll('.bar-veil'));
  if (!ring) return { present: false };
  var b = ring.getBoundingClientRect();
  var plot = box.getBoundingClientRect();
  return {
    present: true,
    opacity: Number(getComputedStyle(ring).opacity),
    /* the frame is inside the plot, and narrower than the plot */
    inside: b.left >= plot.left - 1 && b.right <= plot.right + 1 && b.top >= plot.top - 1 && b.bottom <= plot.bottom + 1,
    veils: veils.map(function (v) { return Number(getComputedStyle(v).opacity); }),
  };
})())`))
check('trends: a bar chart frames the column under the pointer and steps the rest back', frame && frame.present && frame.opacity === 1 && frame.inside && frame.veils.length === 2 && frame.veils.every((o) => o === 1), frame)
await move([5, 5]); await sleep(300)
const frameGone = JSON.parse(await ev(`JSON.stringify((function () { var c = Array.from(document.querySelectorAll('.trend-card')).find(function (x) { return (x.querySelector('h3') || {}).textContent === '步数'; }); var r = c.querySelector('.trend-chart-box .bar-ring'); return r ? Number(getComputedStyle(r).opacity) : null; })())`))
check('trends: the frame goes when the pointer leaves', frameGone === 0, { opacity: frameGone })
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('365 天')).click()`); await sleep(1800)
s = await state(); check('longevity window 365 switch works', s.url.includes('window=365') && (await ev(`document.querySelectorAll('.trend-card').length`)) === 23, s.url)
await ev(`Array.from(document.querySelectorAll('.window-tab')).find(b=>b.textContent.includes('全部历史')).click()`); await sleep(1800)
check('longevity all-history window works', (await state()).url.includes('window=all') && (await ev(`document.querySelectorAll('.trend-card').length`)) === 23)

await go('#/ai'); check('AI page loads without auto generation', await waitFor('AI 洞察与对话'))
s = await state(); console.log('ai', JSON.stringify(s))
/* the page no longer carries a paragraph about the scoring boundary; what it
   still has to do is load, say whether AI is available, and show no error */
check('AI page loads, says whether AI is available, and shows no error', (await ev(`(document.querySelector('.status-pill') || {}).textContent || ''`)).includes('AI') && !s.errorText, { pill: await ev(`(document.querySelector('.status-pill') || {}).textContent || ''`) })

/* ── AI: the answer is read, and read once ─────────────────────────────── */
await sleep(1500)
const AI = JSON.parse(await ev(`JSON.stringify({
  hasAnswer: !!document.querySelector('.conclusion-text'),
  titles: Array.from(document.querySelectorAll('.insight-detail .section-title')).map((h) => h.textContent.trim()),
  conclusion: (document.querySelector('.conclusion-text') || {}).textContent || '',
  findings: Array.from(document.querySelectorAll('.findings > .claim-list > li')).map((li) => li.textContent.trim()),
  foldedFindings: Array.from(document.querySelectorAll('.findings .fold-list li')).map((li) => li.textContent.trim()),
  reading: Array.from(document.querySelectorAll('.reading li')).map((li) => li.textContent.trim()),
  advice: Array.from(document.querySelectorAll('.advice li')).map((li) => li.textContent.trim()),
  gaps: Array.from(document.querySelectorAll('.gap-note li')).map((li) => li.textContent.trim()),
  notes: Array.from(document.querySelectorAll('.closing-note')).map((p) => p.textContent.trim()),
  historyText: (document.querySelector('.history-list') || {}).textContent || '',
  rawText: (document.querySelector('.answer-text') || {}).textContent || '',
  overflow: document.documentElement.scrollWidth > window.innerWidth,
})`))
/* the page leads with one conclusion and the sections the guidance asks for */
check('ai: the answer leads with a conclusion, then findings, reading, advice and gaps', AI.hasAnswer && AI.titles.join('|') === '结论|观测到的事实|AI 的解释|可以尝试的方向|数据不足', AI.titles)
/* what the model made of the facts is kept apart from what was observed */
check('ai: no observation is also shown as an explanation', AI.reading.length > 0 && AI.findings.every((f) => !AI.reading.some((r) => r.includes(f.slice(0, 24)))), { findings: AI.findings.length, reading: AI.reading.length })
/* every sentence is on the page once: the rendered text is folded away, so
   the page holds it only in the laid-out form */
const aiSentences = [...AI.findings, ...AI.foldedFindings, ...AI.reading, ...AI.advice, ...AI.gaps]
check('ai: every sentence the backend wrote is shown once', aiSentences.length > 0 && aiSentences.every((text) => { const key = text.replace(/\[E\d+\]/g, '').trim().slice(0, 24); return AI.rawText.includes(key) }), { sentences: aiSentences.length })
check('ai: the history list does not repeat the answer', AI.conclusion !== '' && !AI.historyText.includes(AI.conclusion.replace(/\[E\d+\]/g, '').trim().slice(0, 24)), { history: AI.historyText.slice(0, 60) })
check('ai: no horizontal overflow', !AI.overflow, { overflow: AI.overflow })
/* a failed request must not read as an insight */
await ev(`(function () { var b = Array.from(document.querySelectorAll('.history-item')).find(function (x) { return x.textContent.includes('失败'); }); if (b) b.click(); return true; })()`); await sleep(1600)
const aiFailed = JSON.parse(await ev(`JSON.stringify({ conclusion: !!document.querySelector('.conclusion-text'), findings: !!document.querySelector('.findings'), reading: !!document.querySelector('.reading'), alert: (document.querySelector('.insight-detail [role=alert]') || {}).textContent || '' })`))
check('ai: a failed request shows the failure and no insight', !aiFailed.conclusion && !aiFailed.findings && !aiFailed.reading && aiFailed.alert.includes('这次请求没有产生可读的回答'), aiFailed)
await shot('ai-desktop')

await go('#/profile'); await waitFor('健康档案')
/* the AI settings sit at the foot of the page, and the key is never in the DOM */
await waitFor('AI 设置', 12000); await sleep(1500)
const AI_SETTINGS = JSON.parse(await ev(`JSON.stringify({
  present: !!document.querySelector('.ai-settings'),
  last: (function () { var kids = Array.from(document.querySelectorAll('.view-stack > *')); return kids.length > 0 && kids[kids.length - 1].classList.contains('ai-settings'); })(),
  fields: ['ai-base-url', 'ai-model', 'ai-key'].map(function (id) { return !!document.getElementById(id); }),
  keyIsPassword: (document.getElementById('ai-key') || {}).type === 'password',
  keyFieldEmpty: ((document.getElementById('ai-key') || {}).value || '') === '',
  testButton: Array.from(document.querySelectorAll('.ai-settings button')).some(function (b) { return b.textContent.includes('测试连通性'); }),
  note: (document.querySelector('.ai-settings .field-note') || {}).textContent || '',
})`))
check('profile: the AI settings are the last thing on the page, with an address, a model and a key field', AI_SETTINGS.present && AI_SETTINGS.last && AI_SETTINGS.fields.every(Boolean) && AI_SETTINGS.testButton, AI_SETTINGS)
check('profile: the key field is a password field, starts empty, and the page is told no more than its last four characters', AI_SETTINGS.keyIsPassword && AI_SETTINGS.keyFieldEmpty && (!AI_SETTINGS.note.includes('密钥') || /尾号 ….{0,4}$/.test(AI_SETTINGS.note) || AI_SETTINGS.note.includes('还没有')), { note: AI_SETTINGS.note })
/* the source list follows the slow devices call, which took 3.6-5.7s cold:
   wait for the rows themselves rather than a fixed spell, so a slow backend
   is not read as a missing source */
await waitFor('数据来源与覆盖', 12000)
for (let k = 0; k < 150 && (await ev(`document.querySelectorAll('.source-row').length`)) === 0; k++) await sleep(100)
await sleep(300)
const REC = JSON.parse(await ev(`JSON.stringify({
  sources: Array.from(document.querySelectorAll('.source-row .source-name')).map((n) => n.textContent.trim()),
  sourceRecords: Array.from(document.querySelectorAll('.source-row .source-records')).map((n) => Number(n.textContent.replace(/[^\\d]/g, ''))),
  limited: Array.from(document.querySelectorAll('.record-table tbody tr td:first-child')).map((n) => n.textContent.trim()),
  limitedNote: Array.from(document.querySelectorAll('.record-table tbody tr .status-pill')).map((n) => n.textContent.trim()),
  facts: Array.from(document.querySelectorAll('.record-facts div')).map((d) => d.textContent.replace(/\\s+/g, ' ').trim()),
  metricRows: document.querySelectorAll('.metrics-detail tbody tr').length,
  metricSummary: (document.querySelector('.metrics-detail > summary') || {}).textContent || '',
  pageText: document.body.innerText,
  overflow: document.documentElement.scrollWidth > window.innerWidth,
})`))
/* every source the backend knows is listed, including the ones with a handful
   of records: a source that is not shown is a source the reader cannot see */
const apiSources = JSON.parse(await ev(`fetch('/api/v1/v3/health-record/devices').then((r) => r.json()).then((d) => JSON.stringify(d.sources))`))
const apiNames = [...new Set(apiSources.map((s) => s.source_name))].sort()
check('profile: every data source the backend knows is listed', REC.sources.length === apiNames.length && apiNames.every((n) => REC.sources.includes(n)), { shown: REC.sources, backend: apiNames })
/* and no record is lost by grouping them */
const apiRecords = apiSources.reduce((sum, s) => sum + s.record_count, 0)
check('profile: the sources account for every record', REC.sourceRecords.reduce((a, b) => a + b, 0) === apiRecords, { shown: REC.sourceRecords.reduce((a, b) => a + b, 0), backend: apiRecords })
/* what the data cannot tell is stated, and not hidden in a fold */
check('profile: the limited metrics are named with why', REC.limited.length > 0 && REC.limitedNote.length === REC.limited.length && REC.limitedNote.every((t) => t.includes('数据不足') || t.includes('稀疏')), { limited: REC.limited, notes: REC.limitedNote })
/* the raw table is a reference: folded, but complete */
check('profile: the metric table is folded away and still complete', REC.metricSummary.includes('指标档案') && REC.metricRows === 24, { summary: REC.metricSummary, rows: REC.metricRows })
/* a fact is stated once, and the page shows no internal name */
check('profile: no internal name or endpoint is rendered', !['/api/v1/metrics', 'source_hash', 'daily_metrics', 'metrics.items', 'sample_count', 'heart_rate'].some((w) => REC.pageText.includes(w)), null)
check('profile: no horizontal overflow', !REC.overflow, { overflow: REC.overflow })
await shot('profile-desktop')
await go('#/factor/behavior/sleep_regularity'); await waitFor('解释')
s = await state(); check('derived factor page loads', await ev(`document.body.innerText.includes('作息规律性')`) && !s.errorText, s)
await go('#/does-not-exist')
check('404 renders', await ev(`document.body.innerText.includes('页面不存在')`))

/* ── mobile pass ──────────────────────────────────────────────────────── */
await viewport(390, 844, true)
const routes = [['dashboard', '#/dashboard', '最值得关注'], ['longevity', '#/longevity?window=90', '长期趋势'], ['recovery', '#/dashboard?dimension=recovery', '最值得关注'], ['stress', '#/dashboard?dimension=stress', '最值得关注'], ['metric', '#/metric/hrv_sdnn?window=90', '每日值走势'], ['ai', '#/ai', 'AI 洞察与对话'], ['profile', '#/profile', '健康档案']]
for (const [name, hash, marker] of routes) {
  await go(hash); await waitFor(marker); s = await state(); console.log('mobile/' + name, JSON.stringify(s)); check(`mobile ${name}: no horizontal overflow`, s.scrollWidth <= s.innerWidth && !s.errorText, { scrollWidth: s.scrollWidth, innerWidth: s.innerWidth })
}
await go('#/dashboard'); await waitFor('最值得关注'); await sleep(1200)
const mRing = JSON.parse(await ev(RING))
check('mobile: four segments, all inside the viewport', mRing.length === 4 && mRing.every((r) => r.left >= -1 && r.right <= 391), mRing.map((r) => [Math.round(r.left), Math.round(r.right)]))
await shotViewport('now-default-mobile')
/* a real press at the segment's middle, where a finger would land */
await tap(await hitPoint(1)); await sleep(1100)
const mPicked = JSON.parse(await ev(MID)); const mGeom = JSON.parse(await ev(GEOM))
check('mobile: tapping a segment shows that dimension in the middle, its panel under the ring and its factors below', mPicked.name === '运动' && mPicked.label === '运动与体能 81.3' && mGeom.panel?.open && mGeom.slideX === 0 && mGeom.connector === null && (await ev(`document.querySelectorAll('.factor-name').length`)) === 3 && (await state()).scrollWidth <= (await state()).innerWidth, { mid: mPicked, panel: mGeom.panel?.name, slide: mGeom.slideX })
check('mobile: the segment still turns to three o\'clock without the ring leaving the screen', offTarget(mRing[1].mid + mGeom.turnDeg) < 0.5 && (await ev(`document.querySelector('.ring-svg').getBoundingClientRect().right <= innerWidth`)), { turn: mGeom.turnDeg })
await shotViewport('now-exercise-mobile')
/* scrolled to the foot of the page, the last line must clear the rail */
await ev(`window.scrollTo(0, document.documentElement.scrollHeight)`); await sleep(400)
const rail = JSON.parse(await ev(`JSON.stringify((function () {
  var r = document.querySelector('.rail').getBoundingClientRect();
  var f = document.querySelector('.app-footer').getBoundingClientRect();
  return { railTop: r.top, footerBottom: f.bottom };
})())`))
check('mobile: the bottom rail never covers the page\'s last line', rail.footerBottom <= rail.railTop, rail)
await shotViewport('now-exercise-mobile-foot')
await ev('window.scrollTo(0,0)')

/* ── canvas and reduced motion ────────────────────────────────────────── */
/* There is no dark theme in V4.0: the palette is a white canvas with light
   glass cards. What is checked here is that a dark preference changes
   nothing, and that reduced motion still lands the ring at once. */
await viewport(1440, 1100, false)
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }, { name: 'prefers-reduced-motion', value: 'reduce' }] })
await go('#/dashboard'); await waitFor('最值得关注'); await sleep(600)
const dark = JSON.parse(await ev(`JSON.stringify({dark:matchMedia('(prefers-color-scheme: dark)').matches, reduced:matchMedia('(prefers-reduced-motion: reduce)').matches, canvas:getComputedStyle(document.documentElement).getPropertyValue('--color-canvas').trim(), body:getComputedStyle(document.body).backgroundColor, glass:getComputedStyle(document.querySelector('.glass-card')).backgroundColor, transition:getComputedStyle(document.querySelector('.ring-turn')).transitionDuration, landed:Number(getComputedStyle(document.querySelector('.ring-svg')).opacity) > 0.99})`))
console.log('theme', JSON.stringify(dark))
check('the canvas stays pure white and the cards stay light under a dark preference', dark.dark && dark.canvas === '#ffffff' && dark.body === 'rgb(255, 255, 255)' && dark.glass === 'rgba(255, 255, 255, 0.72)', dark)
check('reduced-motion media takes effect and the ring is already at rest', dark.reduced && dark.landed && !dark.transition.includes('0.62s'), dark)
await ev(`document.querySelectorAll('.ring-hit')[2].dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))`)
await sleep(120)
const reducedFirst = JSON.parse(await ev(GEOM))
await sleep(500)
const reducedAgain = JSON.parse(await ev(GEOM))
check('reduced motion: the pick is placed at once and does not keep moving', reducedFirst.panel?.open && reducedFirst.turnDeg === reducedAgain.turnDeg && reducedFirst.slideX === reducedAgain.slideX && (JSON.parse(await ev(MID))).name === '行为' && reducedAgain.panel?.bar === 'scaleX(0.6253)', { first: reducedFirst.turnDeg, again: reducedAgain.turnDeg, bar: reducedAgain.panel?.bar })
await shot('now-reduced-motion-desktop')
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('CONSOLE_ERRORS', JSON.stringify(consoleErrors)); console.log('FAILURES', JSON.stringify(failures)); console.log('FINAL', JSON.stringify({failures:failures.length, exceptions:exceptions.length, consoleErrors:consoleErrors.length}))
ws.close(); if (failures.length || exceptions.length || consoleErrors.length) process.exitCode = 1
