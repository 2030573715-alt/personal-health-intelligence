// Hit coverage probe over headless Chrome CDP: wherever a segment's visible
// band is on screen, a click there must reach that same segment. Not a
// neighbour, and not nothing. Runs against either ring.
//
//   node reports/v4/hitcover_cdp.mjs --base http://127.0.0.1:5173 --ring v4
//   node reports/v4/hitcover_cdp.mjs --base http://127.0.0.1:5174 --ring v32
//
// V4.0 needs Vite on 5173, V3.2 a worktree of commit 69ce643 served on 5174;
// both need the backend on 8000 and Chrome CDP on 9222.
//
// Two measurements, because "the click reaches the band" and "the click
// reaches the segment the reader meant" are different questions:
//
//   band     Over the whole ring, every point where a segment's visible shape
//            is on screen is checked against the hit target on top of it.
//            V4.0 draws a hit path wider than the visible band, so a
//            neighbour's hit path could in principle sit over this band; the
//            probe would count that as stolen. V3.2 draws each slice as its
//            own shape and hit target, so its band is trivially its own and
//            the probe reports zero by construction: for V3.2 the meaningful
//            measurement is the second one.
//
//   original Phase 0 recorded that with a segment lifted, clicking where it
//            used to be picks the neighbour. That is measured here directly:
//            pick a segment, then click the very point the pick was made at,
//            and see what is under it now and what the click does. Only a
//            click that lands on a different segment is the recorded defect.
import fs from 'node:fs'
import path from 'node:path'

const args = Object.fromEntries(process.argv.slice(2).map((a, i, all) => (a.startsWith('--') ? [a.slice(2), all[i + 1]] : null)).filter(Boolean))
const base = args.base ?? 'http://127.0.0.1:5173'
const ring = args.ring ?? 'v4'
const outFile = args.out ?? `reports/v4/evidence/${ring}_hitcover.json`
const hitSel = ring === 'v4' ? '.ring-hit' : '.donut-slice'
const svgSel = ring === 'v4' ? '.ring-svg' : '.donut-plot svg'

const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((p) => p.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let id = 1
const pending = new Map()
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const p = pending.get(msg.id); pending.delete(msg.id)
    msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result)
  }
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const i = id++; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })) }) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }

await send('Page.enable'); await send('Runtime.enable')
/* A headless page can report visibilityState "hidden". In that state CSS
   transitions do not advance, a picked segment never moves, and the original
   position of a segment is still its current one: the measurement would be
   meaningless. Focus emulation makes the page visible; the check below
   refuses to measure without it. */
await send('Emulation.setFocusEmulationEnabled', { enabled: true })
await send('Page.bringToFront')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false })
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })

async function open() {
  await send('Page.navigate', { url: 'about:blank' }); await sleep(250)
  await send('Page.navigate', { url: `${base}/#/dashboard` })
  for (let k = 0; k < 120; k++) { await sleep(150); if ((await ev(`document.querySelectorAll(${JSON.stringify(hitSel)}).length`)) > 0) break }
  await sleep(1300)
}

/* a point that really hits segment i, nearest the middle of everything that
   hits, found with the browser's own hit testing */
const hitPoint = (i) => ev(`(function () {
  var el = document.querySelectorAll(${JSON.stringify(hitSel)})[${i}];
  if (!el) return null;
  var b = el.getBoundingClientRect();
  var pts = [];
  for (var y = b.top + 2; y <= b.bottom - 2; y += 4) for (var x = b.left + 2; x <= b.right - 2; x += 4) if (document.elementFromPoint(x, y) === el) pts.push([x, y]);
  if (!pts.length) return null;
  var cx = 0, cy = 0; pts.forEach(function (p) { cx += p[0]; cy += p[1]; }); cx /= pts.length; cy /= pts.length;
  var best = pts[0], bestD = Infinity;
  pts.forEach(function (p) { var d = (p[0] - cx) * (p[0] - cx) + (p[1] - cy) * (p[1] - cy); if (d < bestD) { bestD = d; best = p; } });
  return [Math.round(best[0]), Math.round(best[1])];
})()`)
async function clickAt(p) {
  if (!p) return
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: p[0], y: p[1], button: 'none', buttons: 0 })
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: p[0], y: p[1], button: 'left', buttons: 1, clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: p[0], y: p[1], button: 'left', buttons: 0, clickCount: 1 })
}
const picked = () => ev(`Array.from(document.querySelectorAll(${JSON.stringify(hitSel)})).findIndex((el) => el.getAttribute('aria-pressed') === 'true')`)
const under = (p) => ev(`(function () {
  var el = document.elementFromPoint(${p[0]}, ${p[1]});
  var all = Array.from(document.querySelectorAll(${JSON.stringify(hitSel)}));
  return { segment: el ? all.indexOf(el) : -1, tag: el ? el.tagName.toLowerCase() : null, cls: el ? (el.getAttribute('class') || '') : null };
})()`)

/* every point where a visible band is on screen, against the hit target on
   top of it */
const BAND = ring === 'v4' ? `(function () {
  var segs = Array.from(document.querySelectorAll('.ring-segment'));
  var svg = document.querySelector(${JSON.stringify(svgSel)}).getBoundingClientRect();
  var total = 0, stolen = 0, uncovered = 0, cases = {};
  for (var y = Math.floor(svg.top); y <= Math.ceil(svg.bottom); y += 3) {
    for (var x = Math.floor(svg.left); x <= Math.ceil(svg.right); x += 3) {
      var stack = document.elementsFromPoint(x, y);
      var shape = null, hit = null;
      for (var k = 0; k < stack.length; k++) {
        var e = stack[k];
        if (!shape && e.matches && e.matches('.ring-shape')) shape = e;
        if (!hit && e.matches && e.matches('.ring-hit')) hit = e;
      }
      if (!shape) continue;
      total += 1;
      var si = segs.indexOf(shape.closest('.ring-segment'));
      if (!hit) { uncovered += 1; continue; }
      var hi = segs.indexOf(hit.closest('.ring-segment'));
      if (hi !== si) { stolen += 1; var key = si + '→' + hi; cases[key] = (cases[key] || 0) + 1; }
    }
  }
  return { pointsOnVisibleBand: total, stolen: stolen, uncovered: uncovered, cases: cases };
})()` : `(function () {
  /* each slice is its own shape and hit target, and a lifted slice is drawn
     again as a cap with the same path data: the band on screen and the hit
     target there are the same element by construction */
  var slices = Array.from(document.querySelectorAll('.donut-slice'));
  var ds = slices.map(function (s) { return s.getAttribute('d'); });
  var svg = document.querySelector(${JSON.stringify(svgSel)}).getBoundingClientRect();
  var total = 0, stolen = 0, uncovered = 0, cases = {};
  for (var y = Math.floor(svg.top); y <= Math.ceil(svg.bottom); y += 3) {
    for (var x = Math.floor(svg.left); x <= Math.ceil(svg.right); x += 3) {
      var stack = document.elementsFromPoint(x, y);
      var top = null;
      for (var k = 0; k < stack.length; k++) { var e = stack[k]; if (e.matches && e.matches('.donut-slice, .donut-cap')) { top = e; break; } }
      if (!top) continue;
      var ti = ds.indexOf(top.getAttribute('d'));
      if (ti < 0) continue;
      total += 1;
      /* a cap is the lifted copy of one slice, drawn over it: it is that
         slice, not a neighbour */
      if (top.classList.contains('donut-cap')) continue;
      if (top !== slices[ti]) { stolen += 1; var key = ti + '→?'; cases[key] = (cases[key] || 0) + 1; }
    }
  }
  return { pointsOnVisibleBand: total, stolen: stolen, uncovered: uncovered, cases: cases, caps: document.querySelectorAll('.donut-cap').length };
})()`

await open()
const visibility = await ev('document.visibilityState')
if (visibility !== 'visible') throw new Error(`page is ${visibility}: CSS transitions do not advance, a picked segment never moves, and the measurement would be meaningless`)
const count = await ev(`document.querySelectorAll(${JSON.stringify(hitSel)}).length`)

/* ── band ─────────────────────────────────────────────────────────────── */
const band = [{ state: 'rest', ...JSON.parse(await ev(`JSON.stringify(${BAND})`)) }]
for (let i = 0; i < count; i++) {
  await clickAt(await hitPoint(i)); await sleep(1300)
  band.push({ state: `picked ${i}`, ...JSON.parse(await ev(`JSON.stringify(${BAND})`)) })
  await clickAt(await hitPoint(i)); await sleep(1000)
}
for (const b of band) console.log('band    ', b.state.padEnd(10), JSON.stringify(b))

/* ── original position ────────────────────────────────────────────────── */
const original = []
for (let i = 0; i < count; i++) {
  await open()
  const p = await hitPoint(i)
  if (!p) { original.push({ segment: i, error: 'no hit point at rest' }); continue }
  await clickAt(p); await sleep(1300)
  const afterPick = await picked()
  const nowUnder = await under(p)
  await clickAt(p); await sleep(1300)
  const afterSecond = await picked()
  /* the recorded defect: the click lands on a different segment */
  const outcome = afterSecond === -1 ? 'reset' : afterSecond === i ? 'unchanged' : 'neighbour'
  original.push({ segment: i, point: p, pickedAfterFirstClick: afterPick, pointNowUnder: nowUnder, pickedAfterSecondClick: afterSecond, outcome })
  console.log('original', String(i).padEnd(10), JSON.stringify(original.at(-1)))
}

const summary = { ring, base, visibility, segmentCount: count, band, original, defects: original.filter((r) => r.outcome === 'neighbour').length }
fs.mkdirSync(path.dirname(outFile), { recursive: true })
fs.writeFileSync(outFile, `${JSON.stringify(summary, null, 1)}\n`)
console.log('defects', summary.defects, 'OUT', outFile)
ws.close()
