// Burst check that works against either ring: the V3.2 donut and the V4.0
// weighted ring. Requires Vite (5173 for V4.0, 5174 for a V3.2 worktree),
// backend at 127.0.0.1:8000 and Chrome CDP at 9222.
//
//   node reports/v4/burst_ab_cdp.mjs --base http://127.0.0.1:5173 --slice .ring-hit --tag v4
//   node reports/v4/burst_ab_cdp.mjs --base http://127.0.0.1:5174 --slice '.donut-slice, [data-segment]' --tag v32
//
// The question it answers: when four different segments are clicked 110 ms
// apart, does the ring end on the last one clicked?
//
// It answers it twice, because there are two ways to aim a burst:
//   fresh  each point is looked up at the moment of its own click, which is
//          what a person does: they aim at what is on screen.
//   stale  all four points are looked up while the ring is at rest and then
//          clicked in order. Both rings move when a segment is picked, so by
//          the second click the ring is no longer where the points were taken.
//
// The first probe used stale points, and on a page that reported itself
// hidden, where CSS transitions do not advance and the ring therefore never
// moved. That run passed. The same probe on a visible page failed, and the
// failure was the probe's, not the ring's: the clicks landed on the ring's
// background and reset the selection. Running both modes here keeps that
// difference visible instead of letting it read as a defect in either ring.
import fs from 'node:fs'
import path from 'node:path'

const args = Object.fromEntries(process.argv.slice(2).map((a, i, all) => (a.startsWith('--') ? [a.slice(2), all[i + 1]] : null)).filter(Boolean))
const base = args.base ?? 'http://127.0.0.1:5173'
const slice = args.slice ?? '.ring-hit'
const tag = args.tag ?? 'run'
const outFile = args.out ?? `reports/v4/evidence/${tag}_burst.json`
const gap = Number(args.gap ?? 110)
/* pick-and-reset cycles to run before the burst, so the ring has a history */
const cycles = Number(args.cycles ?? 4)

const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((p) => p.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let id = 1
const pending = new Map()
const exceptions = []
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const p = pending.get(msg.id); pending.delete(msg.id)
    msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result)
  } else if (msg.method === 'Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails?.text ?? 'exception')
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const i = id++; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })) }) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }

await send('Page.enable'); await send('Runtime.enable')
/* A headless page can report visibilityState "hidden". In that state CSS
   transitions do not advance, the ring never moves, and a burst aimed at
   stale points passes for the wrong reason. Focus emulation makes the page
   visible; the check below refuses to measure without it. */
await send('Emulation.setFocusEmulationEnabled', { enabled: true })
await send('Page.bringToFront')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false })
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })

/* A point inside segment i that really hits it, found with the browser's own
   hit testing, nearest the middle of everything that hits. */
const HIT = `(function (i, selector) {
  var el = document.querySelectorAll(selector)[i];
  if (!el) return null;
  var b = el.getBoundingClientRect();
  var pts = [];
  for (var y = b.top + 2; y <= b.bottom - 2; y += 4) for (var x = b.left + 2; x <= b.right - 2; x += 4) if (document.elementFromPoint(x, y) === el) pts.push([x, y]);
  if (!pts.length) return null;
  var cx = 0, cy = 0; pts.forEach(function (p) { cx += p[0]; cy += p[1]; }); cx /= pts.length; cy /= pts.length;
  var best = pts[0], bestD = Infinity;
  pts.forEach(function (p) { var d = (p[0] - cx) * (p[0] - cx) + (p[1] - cy) * (p[1] - cy); if (d < bestD) { bestD = d; best = p; } });
  return { x: Math.round(best[0]), y: Math.round(best[1]) };
})`
const UNDER = `(function (x, y, selector) {
  var el = document.elementFromPoint(x, y);
  var all = Array.from(document.querySelectorAll(selector));
  return { index: el ? all.indexOf(el) : -1, tag: el ? el.tagName : null };
})`
const STATE = `JSON.stringify({ picked: Array.from(document.querySelectorAll(${JSON.stringify(slice)})).findIndex((el) => el.getAttribute('aria-pressed') === 'true'), count: document.querySelectorAll(${JSON.stringify(slice)}).length, mid: (document.querySelector('.donut-name, .ring-name') || {}).textContent })`

async function clickAt(point) {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: point.x, y: point.y, button: 'none', buttons: 0 })
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: point.x, y: point.y, button: 'left', buttons: 1, clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: point.x, y: point.y, button: 'left', buttons: 0, clickCount: 1 })
}
const state = async () => JSON.parse(await ev(STATE))
const hit = async (i) => ev(`${HIT}(${i}, ${JSON.stringify(slice)})`)

async function open() {
  await send('Page.navigate', { url: 'about:blank' }); await sleep(250)
  await send('Page.navigate', { url: `${base}/#/dashboard` })
  for (let k = 0; k < 120; k++) { await sleep(150); if ((await ev(`document.querySelectorAll(${JSON.stringify(slice)}).length`)) > 0) break }
  await sleep(1300)
}

await open()
const visibility = await ev('document.visibilityState')
if (visibility !== 'visible') throw new Error(`page is ${visibility}: CSS transitions do not advance, the ring never moves, and the burst would pass for the wrong reason`)
const count = (await state()).count

async function burst(mode) {
  const stalePoints = []
  if (mode === 'stale') for (let i = 0; i < count; i++) stalePoints.push(await hit(i))
  const clicks = []
  for (let i = 0; i < count; i++) {
    const p = mode === 'fresh' ? await hit(i) : stalePoints[i]
    if (!p) { clicks.push({ intended: i, error: 'no hit point' }); continue }
    const u = await ev(`${UNDER}(${p.x}, ${p.y}, ${JSON.stringify(slice)})`)
    clicks.push({ intended: i, at: [p.x, p.y], under: u.index, underTag: u.tag })
    await clickAt(p)
    await sleep(gap)
  }
  await sleep(1800)
  const s = await state()
  return { mode, gapMs: gap, clicks, picked: s.picked, expected: count - 1, ok: s.picked === count - 1, mid: s.mid }
}

const runs = []
for (const mode of ['fresh', 'stale', 'fresh', 'stale']) {
  await open()
  /* a history of picks and resets first, so the ring is not fresh out of the box */
  for (let c = 0; c < cycles; c++) {
    const p = await hit(c % count)
    if (!p) continue
    await clickAt(p); await sleep(1700)
    const back = await hit(c % count)
    if (back) await clickAt(back)
    await sleep(900)
  }
  const r = await burst(mode)
  runs.push(r)
  console.log(mode.padEnd(6), 'ok', r.ok, 'picked', r.picked, 'under', JSON.stringify(r.clicks.map((c) => [c.intended, c.under ?? c.error])), 'mid', r.mid)
}

const summary = { tag, base, slice, visibility, segmentCount: count, cyclesBeforeBurst: cycles, runs, exceptions }
fs.mkdirSync(path.dirname(outFile), { recursive: true })
fs.writeFileSync(outFile, `${JSON.stringify(summary, null, 1)}\n`)
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('OUT', outFile)
ws.close()
