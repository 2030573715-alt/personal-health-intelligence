import type { V3DimensionKey } from './api/v3'

/* One colour per dimension, the same on every page: the ring segment, the
   energy bar and the dimension's dot all read from here, so a dimension never
   changes colour between pages or between states.

   This is identity, not health. The colour says which dimension it is; how
   well it scored is a number, and a number is not a hue. The names come from
   the V4.0 palette: recovery blue, activity orange, behavior green, mental
   violet. */
export const DIMENSION_COLOR_VAR: Record<V3DimensionKey, string> = {
  recovery: 'var(--color-recovery)',
  exercise: 'var(--color-activity)',
  behavior: 'var(--color-behavior)',
  stress: 'var(--color-mental)',
}

export function dimensionColor(key: string | null | undefined): string {
  if (!key) return 'var(--color-text-tertiary)'
  return DIMENSION_COLOR_VAR[key as V3DimensionKey] ?? 'var(--color-text-tertiary)'
}
