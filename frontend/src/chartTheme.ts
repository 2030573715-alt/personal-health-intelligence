/* ══ Chart colours ═══════════════════════════════════════════════════════
   Charts take their colours from the design tokens like everything else in
   the app, but a canvas cannot resolve `var(--…)` or `color-mix(…)`. So the
   browser is asked to resolve the expression once, through a throwaway
   element, and the chart is painted with the token's real value.

   No colour is written down here. A hex in this file would be a second
   source of truth that drifts from tokens.css the next time it changes. */

/* Which metric family a metric belongs to, by the token that names it. A
   metric with no family of its own takes the neutral info colour rather
   than a made-up one. */
const DOMAIN_TOKEN: Record<string, string> = {
  heart_rate: '--color-heart',
  resting_heart_rate: '--color-heart',
  hrv_sdnn: '--color-hrv',
  oxygen_saturation: '--color-oxygen',
  sleep_total: '--color-sleep',
  sleep_core: '--color-sleep',
  sleep_deep: '--color-sleep',
  sleep_rem: '--color-sleep',
  sleep_awake: '--color-sleep',
  sleep_inbed: '--color-sleep',
  sleeping_breathing_disturbances: '--color-sleep',
  steps: '--color-daily-activity',
  active_energy: '--color-daily-activity',
  stand_hours: '--color-daily-activity',
  walking_speed: '--color-daily-activity',
  exercise_time: '--color-exercise',
  workout_count: '--color-exercise',
  workout_duration: '--color-exercise',
  workout_distance: '--color-exercise',
  vo2max: '--color-exercise',
  environmental_audio: '--color-environment',
  headphone_audio: '--color-environment',
  respiratory_rate: '--color-info',
  wrist_temperature: '--color-info',
}

let probe: HTMLElement | null = null

/** The token that names a metric's family. Exported so the mapping can be
    checked without a browser: resolving it needs computed style, which a
    test environment does not provide for `var()` and `color-mix()`. */
export function domainToken(metric: string | null | undefined): string {
  return (metric ? DOMAIN_TOKEN[metric] : undefined) ?? '--color-info'
}

/** Resolve any CSS colour expression, tokens and `color-mix` included, to a
    value a canvas can paint.

    The result is always `rgb()`/`rgba()` with 0–255 channels. A browser may
    return `color(srgb 0.59 0.70 0.90)` for a `color-mix()` expression, and
    a canvas fill cannot take that form: the part would be drawn in whatever
    the painter falls back to, which is how three legend swatches came out
    the same colour. */
export function resolveColor(expression: string): string {
  if (typeof document === 'undefined' || !document.body) return expression
  if (!probe) {
    probe = document.createElement('span')
    probe.setAttribute('aria-hidden', 'true')
    probe.style.cssText = 'position:absolute;width:0;height:0;opacity:0;pointer-events:none'
    document.body.appendChild(probe)
  }
  probe.style.color = expression
  return toPaintable(getComputedStyle(probe).color)
}

/** Read a computed colour into 0–255 channels. Handles `rgb()`, `rgba()` and
    the `color(srgb …)` form a `color-mix()` result may come back in. */
function channels(computed: string): [number, number, number, number] | null {
  const parts = computed.match(/-?[\d.]+(?:e-?\d+)?/gi)
  if (!parts || parts.length < 3) return null
  const numbers = parts.map(Number)
  if (numbers.some((n) => !Number.isFinite(n))) return null
  const isUnit = /^color\(/i.test(computed)
  const scale = isUnit ? 255 : 1
  const alpha = numbers.length > 3 ? numbers[3] : 1
  return [numbers[0] * scale, numbers[1] * scale, numbers[2] * scale, isUnit ? alpha : alpha]
}

function toPaintable(computed: string): string {
  const read = channels(computed)
  if (!read) return computed
  const [r, g, b, a] = read
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)))
  return a >= 1
    ? `rgb(${clamp(r)}, ${clamp(g)}, ${clamp(b)})`
    : `rgba(${clamp(r)}, ${clamp(g)}, ${clamp(b)}, ${Math.round(a * 1000) / 1000})`
}

export function tokenColor(token: string): string {
  return resolveColor(`var(${token})`)
}

export function domainColor(metric: string | null | undefined): string {
  return tokenColor(domainToken(metric))
}

/* The sleep stages share one hue: the stack is read as one night split into
   parts, so the parts are told apart by weight rather than by four unrelated
   colours. The part that is not a stage at all is neutral, because it is the
   absence of a classification, not a fourth kind of sleep.

   Measured on the real tokens: four steps of one hue cannot be told apart by
   colour alone (the best ramp reaches 1.32:1 between neighbours), so the
   stack also draws a hairline between its parts. The boundary is what
   separates them; the colour says which family they belong to.

   The unclassified part is real sleep, up to 270 minutes of it on a night,
   so it is drawn in a neutral that can be seen against the card rather than
   in the token that means "empty". */
export function sleepStageColors(): string[] {
  return [
    tokenColor('--color-sleep'),
    resolveColor('color-mix(in srgb, var(--color-sleep) 78%, var(--color-surface-solid))'),
    resolveColor('color-mix(in srgb, var(--color-sleep) 56%, var(--color-surface-solid))'),
    resolveColor('color-mix(in srgb, var(--color-text-secondary) 70%, var(--color-surface-solid))'),
  ]
}

/** The hairline drawn between the parts of a stack. */
export function stackSeparator(): string {
  return tokenColor('--color-surface-solid')
}

/** Everything a chart draws that is not data. */
export function chartChrome(): { grid: string; axis: string; text: string; band: string; tooltip: string } {
  return {
    grid: tokenColor('--color-chart-grid'),
    axis: tokenColor('--color-chart-axis'),
    text: tokenColor('--color-text-secondary'),
    band: tokenColor('--color-chart-band'),
    tooltip: tokenColor('--color-surface-solid'),
  }
}
